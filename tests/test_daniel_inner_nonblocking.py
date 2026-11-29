#!/usr/bin/env python3
"""Compose real wrapper Present methods with real FGHooks FG lock admission.

The internal actual OwnedMutex is deliberately held by an EvaluateState-like
operation 555 on another CPU thread. Nonblocking calls must not wait for it.
Graphics/frame preparation are boundary substitutes. No Windows/GPU/vendor DLL.
"""
import argparse
import ast
import hashlib
import json
import os
from pathlib import Path
import subprocess


def function(source, signature):
    start=source.index(signature)
    end=source.index('{',start)+1
    depth=1
    while depth:
        depth+=(source[end]=='{')-(source[end]=='}');end+=1
    return source[start:end]


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--repo',type=Path,default=Path(__file__).resolve().parents[1])
    p.add_argument('--out',type=Path,required=True)
    a=p.parse_args();repo=a.repo.resolve();out=a.out.resolve();out.mkdir(parents=True,exist_ok=True)
    parsed=ast.parse((repo/'tests/test_wrapper_nonblocking_s1.py').read_text())
    fixture=next(ast.literal_eval(n.value) for n in parsed.body if isinstance(n,ast.Assign)
                 and any(isinstance(t,ast.Name) and t.id=='FIXTURE' for t in n.targets))
    fixture=f'#include "{repo / "tests/native_owner103_boundary_fake.h"}"\n#include <diagnostics/HostProgress.h>\n'+fixture[:fixture.index('int main(')]
    spy_start=fixture.index('struct MutexSpy{');spy_end=fixture.index('// @mutex@',spy_start)
    fixture=fixture[:spy_start]+fixture[spy_end:]
    fixture=fixture.replace('#include <iostream>','#include <iostream>\n#include <future>\n#include <chrono>\n#include <framegen/StreamlineInputGeneration.h>')
    fixture=fixture.replace('#define LOG_WARN(...) ((void)0)','#define LOG_WARN(...) ((void)0)\n#define LOG_TRACE(...) ((void)0)')
    fixture=fixture.replace('struct State{bool reflexLimitsFps=false;',
        'struct IFGFeature {OwnedMutex Mutex;StreamlineInputGeneration streamlineInputGeneration;bool IsActive()const{return true;}bool IsPaused()const{return false;}};\n'
        'template<class T> struct Setting {T value{};T value_or_default()const{return value;}};\n'
        'struct Config {Setting<bool> FGUseMutexForSwapchain{true};static Config* Instance(){static Config c;return &c;}};\n'
        'struct State{IFGFeature* currentFG=nullptr;Native* currentFGSwapchain=nullptr;bool reflexLimitsFps=false;')
    wrapped=(repo/'OptiScaler/wrapped/wrapped_swapchain.cpp').read_text()
    hook=(repo/'OptiScaler/hooks/FG_Hooks.cpp').read_text()
    mutexraw=(repo/'OptiScaler/OwnedMutex.h').read_text()
    mutex=mutexraw[mutexraw.index('class OwnedMutex'):]
    present=function(wrapped,'HRESULT WrappedIDXGISwapChain4::PresentImpl(')
    present1=function(wrapped,'HRESULT WrappedIDXGISwapChain4::Present1Impl(')
    lock=function(hook,'    if (willPresent && fg != nullptr && fg->IsActive() && !fg->IsPaused() &&\n        config->FGUseMutexForSwapchain')
    early_signature='    if ((Flags & DXGI_PRESENT_DO_NOT_WAIT) != 0 && state.activeFgOutput == FGOutput::DLSSG &&'
    early=function(hook,early_signature) if early_signature in hook else ''
    match=function(hook,'template<class Current>\nstatic DlssgSourceMatch MatchDlssgSource(')
    unlock=hook[hook.index('    frameLock.Release();'):hook.index('    // End/Sleep')]
    assert 'if ((Flags & DXGI_PRESENT_DO_NOT_WAIT) != 0 && xefgOwner)' in hook
    old=function(fixture,'HRESULT LocalPresent(')
    new='''// Native COM identity is a controlled boundary; admission uses the actual matcher.
using IUnknown=Native;using IDXGISwapChain1=Native;
enum class DlssgSourceMatch {Owner,Foreign,Unknown};
static std::uintptr_t FGSwapchainIdentity(IUnknown* source){return reinterpret_cast<std::uintptr_t>(source);}
'''+match+'''
HRESULT o_FGSCPresent(Native* source,UINT sync,UINT flags){return source->Present(sync,flags);}
HRESULT o_FGSCPresent1(Native* source,UINT sync,UINT flags,const DXGI_PRESENT_PARAMETERS* p){return source->Present1(sync,flags,p);}
int bookkeeping=0;
HRESULT LocalPresent(Native* real,UINT sync,UINT flags,const DXGI_PRESENT_PARAMETERS* p,void*,HWND,bool,Native*){
 ++localCalls;
 auto* This=real;const auto SyncInterval=sync;const auto* pPresentParameters=p;
 const auto Flags=flags;auto& state=State::Instance();(void)Flags;(void)state;
 const bool willPresent=(flags & DXGI_PRESENT_TEST)==0;
 auto* config=Config::Instance();auto* fg=State::Instance().currentFG;
 const auto forwardOriginal=[&]{return p?real->Present1(sync,flags,p):real->Present(sync,flags);};
 LmvEvidence::PresentMutexLease<IFGFeature> guideLock, frameLock;IFGFeature* nativeSourceLease=nullptr;(void)nativeSourceLease;
'''+early+'''\n ++bookkeeping;\n'''+lock+'''
 const auto result=p?real->Present1(sync,flags,p):real->Present(sync,flags);
'''+unlock+'''
 return result;
}
'''
    fixture=fixture.replace(old,new)
    fixture=fixture.replace('// @mutex@',mutex).replace('// @present@',present).replace('// @present1@',present1)
    fixture+=r'''
int main(int argc,char**argv){try{
 Check(argc==3,"case and entry required");std::string name=argv[1];const bool p1=std::string(argv[2])=="1";
 Native native;WrappedIDXGISwapChain4 wrapper{&native,&native};IFGFeature fg;DXGI_PRESENT_PARAMETERS params;
 State::Instance().currentFG=&fg;State::Instance().currentFGSwapchain=&native;State::Instance().activeFgOutput=FGOutput::DLSSG;
 const bool busy=name!="free-nonblocking";
 const bool nonblocking=name!="busy-normal" && name!="busy-foreign-normal";
 const bool probe=name=="busy-probe";
 Check(name=="busy-nonblocking" || name=="free-nonblocking" || name=="busy-normal" || name=="busy-probe" || name=="busy-foreign-present" || name=="busy-foreign-normal","unknown case");
 const unsigned owner=name=="busy-foreign-present" || name=="busy-foreign-normal" ? 2 : 555;
 UINT flags=(nonblocking?DXGI_PRESENT_DO_NOT_WAIT:0)|(probe?DXGI_PRESENT_TEST:0);
 std::promise<void> held,release;auto heldFuture=held.get_future();auto releaseFuture=release.get_future();
 std::thread holder;
 if(busy){holder=std::thread([&]{fg.Mutex.lock(owner);held.set_value();releaseFuture.wait();fg.Mutex.unlockThis(owner);});heldFuture.wait();}
 std::promise<void> starting;auto startingFuture=starting.get_future();
 auto task=std::async(std::launch::async,[&]{starting.set_value();return p1?wrapper.Present1Impl(0,flags,&params):wrapper.PresentImpl(0,flags);});
 startingFuture.wait();
 const bool waited=task.wait_for(std::chrono::milliseconds(150))!=std::future_status::ready;
 if(busy){release.set_value();holder.join();}
 const auto result=task.get();
 const bool expectedWait=busy&&!nonblocking&&!probe;
 const HRESULT expectedResult=busy&&nonblocking&&!probe?DXGI_ERROR_WAS_STILL_DRAWING:S_OK;
 std::cout<<"case="<<name<<" Present1="<<p1<<" flags="<<flags<<" blocked_until_fg_mutex_release="<<waited
          <<" expected_wait="<<expectedWait<<" native_calls="<<native.calls<<" local_calls="<<localCalls
          <<" result="<<std::hex<<std::uint32_t(result)<<" expected_result="<<std::uint32_t(expectedResult)<<std::dec<<'\n';
 Check(waited==expectedWait,"DO_NOT_WAIT waited on the inner FG mutex");
 Check(result==expectedResult,"busy nonblocking call was forwarded after waiting instead of returning WAS_STILL_DRAWING");
 Check(native.calls==(expectedResult==S_OK?1:0),"rejected admission called native Present");
 Check(bookkeeping==(probe || expectedResult!=S_OK?0:1),"rejected admission changed frame bookkeeping");
 Check(fg.Mutex.getOwner()==0 && wrapper._localMutex.getOwner()==0,"mutex ownership leaked");
 return 0;
}catch(const std::exception&e){std::cerr<<e.what()<<'\n';return 1;}}
'''
    source=out/'present_nonblocking.cpp';source.write_text(fixture);binary=out/'present_nonblocking'
    command=['g++','-std=c++20','-O1','-g','-Wall','-Wextra','-Wno-missing-field-initializers',
             '-fsanitize=address,undefined','-fno-sanitize-recover=all','-fno-pie','-no-pie','-pthread','-I'+str(repo/'OptiScaler'),str(source),'-o',str(binary)]
    build=subprocess.run(command,capture_output=True,text=True);(out/'compile.log').write_text(build.stdout+build.stderr)
    rows=[]
    if build.returncode:print(build.stderr)
    else:
        for name in ['busy-nonblocking','free-nonblocking','busy-normal','busy-probe','busy-foreign-present','busy-foreign-normal']:
            for entry in ['0','1']:
                run=subprocess.run([str(binary),name,entry],capture_output=True,text=True,timeout=10,
                    env={**os.environ,'ASAN_OPTIONS':'detect_leaks=0','LSAN_OPTIONS':'detect_leaks=0'})
                row=dict(case=name,present1=entry=='1',exit_code=run.returncode,output=run.stdout+run.stderr)
                rows.append(row);(out/(name+'-'+entry+'.log')).write_text(row['output'])
                print(name,entry,run.returncode,row['output'].strip(),flush=True)
    report=dict(compile_exit_code=build.returncode,command=command,cases=rows,
        production_sha256={str(path.relative_to(repo)):hashlib.sha256(path.read_bytes()).hexdigest()
            for path in [repo/'OptiScaler/wrapped/wrapped_swapchain.cpp',repo/'OptiScaler/hooks/FG_Hooks.cpp',repo/'OptiScaler/OwnedMutex.h',
                         repo/'OptiScaler/diagnostics/HostProgress.h',repo/'OptiScaler/diagnostics/HostProgressState.h']},
        extracted_sha256={name:hashlib.sha256(value.encode()).hexdigest() for name,value in [('PresentImpl',present),('Present1Impl',present1),('early_nonblocking',early),('source_match',match),('lock_block',lock),('unlock_block',unlock),('OwnedMutex',mutex)]},
        scope='Complete actual wrapper methods + actual FGHooks FG mutex acquisition/release blocks + actual OwnedMutex. Intervening LocalPresent/FGPresent frame preparation and native graphics are substitutes. Does not execute the complete FGPresent body.',
        windows_executed=False,gpu_executed=False,real_host_executed=False)
    (out/'results.json').write_text(json.dumps(report,indent=2)+'\n')
    return int(bool(build.returncode) or any(row['exit_code'] for row in rows))
if __name__=='__main__':raise SystemExit(main())
