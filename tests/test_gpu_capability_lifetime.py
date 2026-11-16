#!/usr/bin/env python3
"""Exercise the actual AMD capability probe against independently owned device refs.

Linux CPU threads execute; COM and the AMD SDK are explicit counted boundaries.
This is not a native AMD-driver or Windows swapchain reproduction.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess

from test_custom_fg_runtime import block

ROOT = Path(__file__).resolve().parents[1]
PRODUCTION = 'OptiScaler/misc/IdentifyGpu.cpp'
MARKER = 'if (localDevice && (State::Instance().isRunningOnLinux || !res.isVkd3dProton) &&'

HARNESS = r'''
#include <atomic>
#include <cstdio>
#include <cstdlib>
#include <functional>
#include <string>
#include <thread>
#include <utility>
#include <vector>
using ULONG = unsigned long;
using HRESULT = long;
constexpr HRESULT S_OK=0, E_FAIL=-1;
#define SUCCEEDED(value) ((value)>=0)
#define IID_PPV_ARGS(address) 0, reinterpret_cast<void**>(address)
enum class FSR4Support { None, FP8 };
constexpr int AmdExtD3DShaderIntrinsicsSupport_Float8Conversion=1;
struct State { bool isRunningOnLinux=false; static State& Instance(){static State s;return s;} };
struct Result { bool isVkd3dProton=false; FSR4Support realFsr4Support=FSR4Support::None; };

// Logical destruction is recorded without freeing the sentinel, so a premature
// final Release can be reported without relying on undefined behaviour in a test.
struct Device {
    std::atomic<long> refs{0};
    std::atomic<bool> destroyed{false};
    std::atomic<unsigned> releasesAfterDeath{0};
    ULONG AddRef(){ if(destroyed.load()) std::abort();return ++refs; }
    ULONG Release(){
        if(destroyed.load()){++releasesAfterDeath;return 0;}
        const long remaining=--refs;
        if(remaining<0)std::abort();
        if(!remaining)destroyed=true;
        return static_cast<ULONG>(remaining);
    }
};
template<class T> struct ComPtr {
    T* value=nullptr;
    ComPtr()=default;
    explicit ComPtr(T* p):value(p){if(value)value->AddRef();}
    ComPtr(const ComPtr&)=delete;
    ComPtr& operator=(const ComPtr&)=delete;
    ~ComPtr(){if(value)value->Release();}
    T* Get()const{return value;}
    T* operator->()const{return value;}
    explicit operator bool()const{return value!=nullptr;}
    T** operator&(){if(value)std::abort();return &value;}
};
struct Scenario {
    unsigned externalOwners=0;
    bool failFactory=false, failIntrinsics=false, float8=true;
    bool acquired=false;
    unsigned factories=0,intrinsics=0;
    std::vector<Device*> external;
    void AcquireIndependently(Device* device){
        if(acquired)return;
        acquired=true;
        // Separate CPU thread owns these refs. The probe cannot release them.
        std::thread independent([&]{
            for(unsigned i=0;i<externalOwners;++i){device->AddRef();external.push_back(device);}
        });
        independent.join();
    }
};
Scenario* scenario=nullptr;
struct IAmdExtD3DShaderIntrinsics {
    Device* device;
    explicit IAmdExtD3DShaderIntrinsics(Device* d):device(d){device->AddRef();++scenario->intrinsics;}
    ULONG AddRef(){std::abort();}
    ULONG Release(){device->Release();--scenario->intrinsics;delete this;return 0;}
    HRESULT CheckSupport(int){scenario->AcquireIndependently(device);return scenario->float8?S_OK:E_FAIL;}
};
struct IAmdExtD3DFactory {
    Device* device;
    explicit IAmdExtD3DFactory(Device* d):device(d){device->AddRef();++scenario->factories;}
    ULONG AddRef(){std::abort();}
    ULONG Release(){device->Release();--scenario->factories;delete this;return 0;}
    HRESULT CreateInterface(Device*,int,void** output){
        *output=nullptr;
        if(scenario->failIntrinsics){scenario->AcquireIndependently(device);return E_FAIL;}
        *output=new IAmdExtD3DShaderIntrinsics(device);return S_OK;
    }
};
HRESULT CreateFactory(Device* device,int,void** output){
    *output=nullptr;
    if(scenario->failFactory){scenario->AcquireIndependently(device);return E_FAIL;}
    *output=new IAmdExtD3DFactory(device);return S_OK;
}
auto AmdExtD3DCreateInterface=&CreateFactory;
Result Probe(Device& device){
    ComPtr<Device> localDevice(&device);
    Result res;
    // @PRODUCTION_PROBE@
    return res;
}
int main(int argc,char** argv){
    if(argc!=2)return 2;
    const std::string name=argv[1];
    Scenario current;
    if(name=="supported-no-overlap"){}
    else if(name=="unsupported-no-overlap"){current.float8=false;}
    else if(name=="parallel-one-owner"){current.externalOwners=1;}
    else if(name=="parallel-device-and-queue"){current.externalOwners=2;}
    else if(name=="factory-failure-owner"){current.externalOwners=1;current.failFactory=true;}
    else if(name=="intrinsics-failure-owner"){current.externalOwners=1;current.failIntrinsics=true;}
    else if(name=="unsupported-owner"){current.externalOwners=1;current.float8=false;}
    else return 2;
    scenario=&current;
    Device device;
    const Result result=Probe(device);
    const auto refsBeforeOwnerRelease=device.refs.load();
    const bool destroyedBeforeOwnerRelease=device.destroyed.load();
    const bool expectedFp8=current.float8&&!current.failFactory&&!current.failIntrinsics;
    bool ok=refsBeforeOwnerRelease==current.externalOwners &&
        destroyedBeforeOwnerRelease==(current.externalOwners==0) &&
        ((result.realFsr4Support==FSR4Support::FP8)==expectedFp8) &&
        current.factories==0 && current.intrinsics==0;
    for(Device* owned:current.external)owned->Release();
    ok=ok&&device.refs==0&&device.destroyed&&device.releasesAfterDeath==0;
    std::printf("%s external_owners=%u refs_after_probe=%ld destroyed_with_owner=%d "
                "release_after_death=%u fp8=%d factory_live=%u intrinsics_live=%u result=%s\n",
        name.c_str(),current.externalOwners,refsBeforeOwnerRelease,
        current.externalOwners&&destroyedBeforeOwnerRelease,device.releasesAfterDeath.load(),
        result.realFsr4Support==FSR4Support::FP8,current.factories,current.intrinsics,ok?"PASS":"FAIL");
    return ok?0:1;
}
'''


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out',type=Path,required=True)
    args=parser.parse_args()
    out=args.out.resolve()
    out.mkdir(parents=True,exist_ok=True)
    original=(ROOT/PRODUCTION).read_text()
    body=block(original,MARKER)
    source=out/'gpu_capability_lifetime.cpp'
    source.write_text(HARNESS.replace('// @PRODUCTION_PROBE@',body))
    binary=out/'gpu_capability_lifetime'
    command=['c++','-std=c++20','-g','-O1','-Wall','-Wextra','-Werror',
             '-fsanitize=address,undefined','-fno-sanitize-recover=all',
             '-fno-omit-frame-pointer','-fno-pie','-no-pie','-pthread',str(source),'-o',str(binary)]
    compiled=subprocess.run(command,capture_output=True,text=True)
    (out/'compile.log').write_text(compiled.stdout+compiled.stderr)
    cases=['supported-no-overlap','unsupported-no-overlap','parallel-one-owner',
           'parallel-device-and-queue','factory-failure-owner','intrinsics-failure-owner','unsupported-owner']
    rows=[]
    if compiled.returncode==0:
        for name in cases:
            result=subprocess.run([str(binary),name],capture_output=True,text=True,
                                  env={**os.environ,'ASAN_OPTIONS':'detect_leaks=0'})
            output=result.stdout+result.stderr
            (out/(name+'.log')).write_text(output)
            rows.append(dict(case=name,exit_code=result.returncode,output=output))
            print(output.strip(),flush=True)
    else:
        print(compiled.stdout+compiled.stderr,flush=True)
    report=dict(passed=compiled.returncode==0 and len(rows)==len(cases) and
                all(row['exit_code']==0 for row in rows),compile_exit_code=compiled.returncode,
                compile_command=command,cases=rows,production_sha256={PRODUCTION:hashlib.sha256(original.encode()).hexdigest()},
                extracted_probe_sha256=hashlib.sha256(body.encode()).hexdigest(),
                fixture_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
                windows_executed=False,gpu_executed=False,real_driver_executed=False,
                scope='Exact production AMD capability probe; real CPU thread acquires independent device refs; counted COM/AMD boundaries, not native Windows or crash causality proof')
    (out/'results.json').write_text(json.dumps(report,indent=2)+'\n')
    return int(not report['passed'])


if __name__=='__main__':
    raise SystemExit(main())
