#!/usr/bin/env python3
"""Run production D3D12 Streamline admission against bounded SDK boundary failures."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess

from test_custom_fg_runtime import block


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out', type=Path, required=True)
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[1]
    out = args.out.resolve()
    out.mkdir(parents=True, exist_ok=True)
    production = block((root / 'OptiScaler/proxies/Streamline_Proxy.h').read_text(), '    static bool InitWithD3D12(')
    unit = r'''
#include <atomic>
#include <chrono>
#include <iostream>
#include <mutex>
#include <string>
#include <thread>
#define LOG_ERROR(...)
using ID3D12Device=int;
namespace sl {enum class RenderAPI{eD3D12};enum class Result{eOk,eErrorFeatureMissing};}
enum GameQuirk{CreateSLOnThe2ndDevice=1};
struct State{int gameQuirks=0;static State&Instance(){static State s;return s;}};
std::string mode;
std::atomic<int>initCalls{0},bindCalls{0};
bool nestedResult=true;
struct StreamlineProxy {
 inline static bool _isD3D12Inited=false,_isD3D12Requested=false,_isVulkanRequested=false;
 inline static std::recursive_mutex _initializationMutex;
 static bool InitStreamline(sl::RenderAPI){
  const int count=++initCalls;
  if(mode=="recursive-init"&&count==1){int d=1;nestedResult=InitWithD3D12(&d);}
  if(mode=="concurrent-init")std::this_thread::sleep_for(std::chrono::milliseconds(30));
  return mode!="failed-base";
 }
 static sl::Result SetD3DDeviceAndBind(void*){++bindCalls;return mode=="missing-feature"?sl::Result::eErrorFeatureMissing:sl::Result::eOk;}
 static bool DisableReflex(){return mode!="failed-reflex";}
// @PRODUCTION@
};
void check(bool v,const char*m){if(!v){std::cerr<<m<<'\n';std::exit(1);}}
int main(int argc,char**argv){mode=argv[1];int device=1;
 if(mode=="concurrent-init"){
  bool a=false,b=false;std::thread first([&]{a=StreamlineProxy::InitWithD3D12(&device);});
  while(initCalls.load()==0)std::this_thread::yield();
  std::thread second([&]{b=StreamlineProxy::InitWithD3D12(&device);});first.join();second.join();
  check(a&&b&&initCalls==1&&bindCalls==1,"concurrent requests initialized SDK more than once");return 0;
 }
 const bool expected=mode=="success"||mode=="recursive-init";
 check(StreamlineProxy::InitWithD3D12(&device)==expected,"initial feature admission result mismatch");
 check(StreamlineProxy::InitWithD3D12(&device)==expected,"repeat request changed feature admission result");
 check(initCalls==1,"slInit repeated after prior attempt");
 check(bindCalls==(mode=="failed-base"?0:1),"device/plugin initialization repeated");
 if(mode=="recursive-init")check(!nestedResult,"recursive request claimed ready before outer initialization completed");
}
'''.replace('// @PRODUCTION@', production)
    source = out / 'streamline-init.cpp'
    source.write_text(unit)
    binary = out / 'streamline-init'
    subprocess.run(['c++', '-std=c++23', '-pthread', '-fsanitize=undefined', '-fno-sanitize-recover=all', str(source), '-o', str(binary)], check=True)
    records = []
    for case in ('success', 'failed-base', 'missing-feature', 'failed-reflex', 'recursive-init', 'concurrent-init'):
        result = subprocess.run([str(binary), case], capture_output=True, text=True, timeout=10)
        records.append(dict(case=case, exit_code=result.returncode, output=result.stdout + result.stderr))
        print(records[-1])
    (out / 'results.json').write_text(json.dumps(dict(cases=records, production_sha256=hashlib.sha256(production.encode()).hexdigest(), windows_executed=False, gpu_executed=False, feature_initialized=False, modeled_boundaries=['slInit', 'slSetD3DDevice plus feature binding', 'Reflex disable']), indent=2) + '\n')
    return int(any(r['exit_code'] for r in records))


if __name__ == '__main__':
    raise SystemExit(main())
