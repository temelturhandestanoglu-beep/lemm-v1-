#!/usr/bin/env python3
"""Execute bridge's real present-queue handoff with native fence wait boundaries."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
from swapchain_lifetime_140 import function

PREFIX=r'''
#include "with_dx12/BridgeCopyPolicy.h"
#include <cassert>
#include <cstdint>
#include <string>
#include <vector>
using UINT=unsigned;using UINT64=std::uint64_t;
#define FAILED(x) ((x)<0)
#define LOG_ERROR(...) ((void)0)
std::uint64_t GetTickCount64(){return 1;}
struct Fence{};
struct Queue{unsigned waits=0;bool fail=false;Fence* seen=nullptr;UINT64 value=0;
 int Wait(Fence* f,UINT64 v){++waits;seen=f;value=v;return fail?-1:0;}};
struct Provider{Queue* queue=nullptr;Queue* GetCommandQueue(){return queue;}};
struct Dx11wDx12SC{
 Fence* _copyFence=nullptr;BridgeCopy::Timeline _copyTimeline;BridgeCopy::Recovery _bridgeRecovery;
 UINT64 _lastInteropCopyFenceValue=19;Queue* _dx12CommandQueue=nullptr;Provider* _fg=nullptr;
 bool _WaitForInteropCopyOnPresentQueue();
};
'''
MAIN=r'''
int main(int argc,char** argv){
 assert(argc==2);const std::string mode=argv[1];
 Fence fence;Queue copy,present;Provider provider{&present};Dx11wDx12SC sc;
 sc._copyFence=&fence;sc._dx12CommandQueue=&copy;sc._fg=&provider;
 bool expected=true;
 if(mode=="provider-missing-queue"){provider.queue=nullptr;expected=false;}
 else if(mode=="no-provider")sc._fg=nullptr;
 else if(mode=="same-queue")provider.queue=&copy;
 else if(mode=="failed-wait"){present.fail=true;expected=false;}
 else if(mode=="no-copy-yet")sc._lastInteropCopyFenceValue=0;
 else if(mode=="null-fence"){sc._copyFence=nullptr;expected=false;}
 else if(mode=="poisoned"){
  std::vector<UINT64> sources(1),allocators(1);UINT64 serial=18;
  assert(!sc._copyTimeline.Submitted(sources,allocators,0,0,serial,[](UINT64){return false;}));expected=false;
 }else assert(mode=="different-queue");
 assert(sc._WaitForInteropCopyOnPresentQueue()==expected);
 const bool wait=mode=="different-queue"||mode=="failed-wait";
 assert(copy.waits==0&&present.waits==unsigned(wait));
 if(wait)assert(present.seen==&fence&&present.value==19);
}
'''


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--out',type=Path,required=True);a=p.parse_args()
    a.out.mkdir(parents=True,exist_ok=True);root=Path(__file__).resolve().parents[1]
    source=root/'OptiScaler/with_dx12/dx11_with_dx12_sc.cpp'
    body=function(str(source),'bool Dx11wDx12SC::_WaitForInteropCopyOnPresentQueue()')
    cpp,exe=a.out/'queue.cpp',a.out/'queue';cpp.write_text(PREFIX+body+MAIN)
    cases=['provider-missing-queue','no-provider','same-queue','different-queue','failed-wait','no-copy-yet','null-fence','poisoned']
    commands=[('compile',['g++','-std=c++20','-Wall','-Wextra','-Werror','-fsanitize=undefined','-fno-sanitize-recover=all',
        '-I'+str(root/'OptiScaler'),str(cpp),'-o',str(exe)])]+[(name,[str(exe),name])for name in cases]
    results=[]
    for name,cmd in commands:
        r=subprocess.run(cmd,text=True,capture_output=True,timeout=30)
        (a.out/(name+'.log')).write_text(r.stdout+r.stderr);print(name,r.returncode,r.stdout+r.stderr)
        results.append(dict(name=name,exit_code=r.returncode,command=cmd))
        if name=='compile' and r.returncode:break
    passed=len(results)==len(commands) and all(not r['exit_code'] for r in results)
    (a.out/'results.json').write_text(json.dumps(dict(passed=passed,results=results,
        production_sha256=hashlib.sha256(body.encode()).hexdigest(),
        scope='Actual bridge present-queue handoff + BridgeCopy timeline; native Wait/provider queue boundaries modeled; no Windows/GPU execution'),indent=2)+'\n')
    return int(not passed)

if __name__=='__main__':raise SystemExit(main())
