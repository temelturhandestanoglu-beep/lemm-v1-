#!/usr/bin/env python3
"""CPU replay of the actual per-output adapter; no vendor/Windows/GPU execution."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
from test_xefg_batch_status import block

FIXTURE=r'''
#include <array>
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <functional>
#include <memory>
#include <optional>
#include <string>
#include <thread>
#include "low_latency/ProducerFrameRole.h"
struct IDXGISwapChain { ProducerFrameRole::Source source{7,3}; };
namespace ProducerFrameRole {
unsigned reads=0;std::function<void()> duringRead;
Source ReadSource(IDXGISwapChain* c){++reads;if(duringRead)duringRead();return c?c->source:Source{};}
}
namespace XeFGFrameRoleHook {
using PresentFn=std::int32_t (*)(void*,std::uint32_t,std::uint32_t,std::uint64_t,void*,void*,std::uint64_t);
PresentFn original=nullptr;
// @adapter@
}
using ProducerFrameRole::Scope;
using ProducerFrameRole::Provider;
static unsigned failures=0,calls=0;
void Check(bool value,const char* text){if(!value){++failures;std::printf("FAIL %s\n",text);}}
struct Args{void* ctx;uint32_t sync,flags;uint64_t frame;void* params;void* admitted;uint64_t role;} expected{};
std::function<void()> inside;
std::int32_t Native(void* ctx,uint32_t sync,uint32_t flags,uint64_t frame,void* p,void* a,uint64_t role){
    ++calls;
    Check(ctx==expected.ctx && sync==expected.sync && flags==expected.flags && frame==expected.frame &&
          p==expected.params && a==expected.admitted && role==expected.role,"all seven ABI arguments remain exact");
    if(inside)inside();
    return -0x1234567;
}
int main(int argc,char** argv){
    const std::string name=argc>1?argv[1]:"generated";
    IDXGISwapChain chain,foreign;foreign.source={9,4};
    std::array<unsigned char,64> context{};
    auto* chainPtr=&chain;std::memcpy(context.data()+0x18,&chainPtr,sizeof(chainPtr));
    uint64_t admitted=1;
    expected={context.data(),2,0x208,0x123456789abcdef0ULL,reinterpret_cast<void*>(3),&admitted,1};
    XeFGFrameRoleHook::original=Native;
    std::optional<bool> want=true;
    if(name=="original"){expected.role=0;want=false;}
    if(name=="high_bits")expected.role=0x100000001ULL;
    if(name=="invalid_role"){expected.role=2;want.reset();}
    if(name=="missing_source"){chain.source={};want.reset();}
    if(name=="not_admitted"){admitted=0;chainPtr=reinterpret_cast<IDXGISwapChain*>(1);
        std::memcpy(context.data()+0x18,&chainPtr,sizeof(chainPtr));want.reset();}
    std::unique_ptr<Scope> enclosing;
    if(name=="lookup_reentry"){
        enclosing=std::make_unique<Scope>(Provider::XeFG,chain.source,false);
        ProducerFrameRole::duringRead=[&]{
            Check(!Scope::Take(Provider::XeFG,chain.source).has_value(),"COM metadata callback cannot steal outer role");
        };
    }
    inside=[&]{
        if(name=="foreign")Check(!Scope::Take(Provider::XeFG,foreign.source).has_value(),"foreign swapchain cannot steal role");
        if(name=="resize"){
            ++chain.source.generation;
            Check(!Scope::Take(Provider::XeFG,chain.source).has_value(),"resize invalidates previous evidence");return;
        }
        if(name=="nested"){
            {Scope other(Provider::Dlssg,foreign.source,false);
             Check(!Scope::Take(Provider::XeFG,chain.source).has_value(),"nested call cannot consume enclosing producer");}
        }
        if(name=="threads"){
            std::optional<bool> result;
            std::thread other([&]{result=Scope::Take(Provider::XeFG,chain.source);});other.join();
            Check(!result.has_value(),"thread cannot borrow another thread's receipt");
        }
        if(name=="deferred")return;
        Check(Scope::Take(Provider::XeFG,chain.source)==want,"explicit producer role survives unchanged");
        Check(!Scope::Take(Provider::XeFG,chain.source).has_value(),"receipt can label only one native attempt");
    };
    const auto result=XeFGFrameRoleHook::Observe(expected.ctx,expected.sync,expected.flags,expected.frame,
                                                expected.params,expected.admitted,expected.role);
    Check(result==-0x1234567 && calls==1,"exactly-one native call and result are preserved");
    if(name=="not_admitted")Check(ProducerFrameRole::reads==0,"closed native admission adds no COM access");
    if(name=="lookup_reentry"){
        ProducerFrameRole::duringRead={};
        Check(Scope::Take(Provider::XeFG,chain.source)==std::optional<bool>(false),"outer role remains owned after metadata callback");
        enclosing.reset();
    }
    Check(!Scope::Take(Provider::XeFG,chain.source).has_value(),"receipt expires at producer return");
    if(name=="retry"){
        const auto second=XeFGFrameRoleHook::Observe(expected.ctx,expected.sync,expected.flags,expected.frame,
                                                    expected.params,expected.admitted,expected.role);
        Check(second==result && calls==2,"retry has a fresh explicit observation");
    }
    return failures?1:0;
}
'''

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--repo',type=Path,default=Path(__file__).resolve().parents[1])
    parser.add_argument('--out',type=Path,required=True)
    args=parser.parse_args()
    repo,out=args.repo.resolve(),args.out.resolve()
    out.mkdir(parents=True,exist_ok=True)
    path=repo/'OptiScaler/proxies/XeFGFrameRoleHook.h'
    adapter=block(path.read_text(),'inline std::int32_t Observe(')
    cpp,exe=out/'fixture.cpp',out/'fixture'
    cpp.write_text(FIXTURE.replace('// @adapter@',adapter))
    command=['c++','-std=c++20','-O1','-g','-fsanitize=address,undefined','-fno-sanitize-recover=all',
             '-fno-pie','-no-pie','-pthread','-I'+str(repo/'OptiScaler'),str(cpp),'-o',str(exe)]
    build=subprocess.run(command,capture_output=True,text=True)
    (out/'compile.log').write_text(build.stdout+build.stderr)
    cases=['generated','original','high_bits','invalid_role','missing_source','foreign','resize',
           'nested','threads','deferred','retry','not_admitted','lookup_reentry']
    rows=[]
    if build.returncode==0:
        for name in cases:
            run=subprocess.run([str(exe),name],capture_output=True,text=True,timeout=15,
                               env={**os.environ,'ASAN_OPTIONS':'detect_leaks=0','LSAN_OPTIONS':'detect_leaks=0'})
            rows.append(dict(case=name,exit_code=run.returncode))
            (out/(name+'.log')).write_text(run.stdout+run.stderr)
            print(('PASS ' if run.returncode==0 else 'FAIL ')+name)
    else:print(build.stdout+build.stderr)
    result=dict(passed=build.returncode==0 and len(rows)==len(cases) and all(r['exit_code']==0 for r in rows),
                compile_exit_code=build.returncode,cases=rows,command=command,
                adapter_sha256=hashlib.sha256(path.read_bytes()).hexdigest(),
                extracted_sha256=hashlib.sha256(adapter.encode()).hexdigest(),
                windows_executed=False,gpu_executed=False,vendor_binary_executed=False)
    (out/'results.json').write_text(json.dumps(result,indent=2)+'\n')
    return 0 if result['passed'] else 1

if __name__=='__main__':raise SystemExit(main())
