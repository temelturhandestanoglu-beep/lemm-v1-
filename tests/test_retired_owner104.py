#!/usr/bin/env python3
"""Actual final Release and owner scopes with pending native cleanup boundaries."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
from swapchain_lifetime_140 import menu_generation_fixture, function

MAIN = r'''
int main(int argc,char** argv){
 assert(argc==2);std::string mode=argv[1];
 Real native;Resource menu{&native};auto* w=new WrappedIDXGISwapChain4(&native);
 const auto raw=reinterpret_cast<std::uintptr_t>(&native),alias=reinterpret_cast<std::uintptr_t>(w);
 const bool delegated=mode=="delegated";
 const auto owner=delegated?std::uintptr_t(104):alias;
 w->_lifecycleNative=raw;w->_lifecycleRegistration=!delegated;
 const auto old=FrameLifecycle::Owners().Claim(raw,owner,2);
 assert(old&&FrameLifecycle::Owners().AddAlias(alias,raw));
 activate(w,nullptr);bind(menu);w->idle=-5;
 if(mode=="maintenance"){
  FrameLifecycle::Dx12::MaintenanceScope maintenance(&native,owner);
  assert(maintenance);w->Release();
  // A failed/late native resize cannot reopen the now retired owner.
  assert(!maintenance.Renew());
 }else if(mode=="present-forward"){
  FrameLifecycle::Dx12::PresentScope present(&native,owner);assert(present);
  FrameLifecycle::Dx12::NativeForwardScope forward(&native);
  w->Release();
  assert(!FrameLifecycle::Dx12::PresentScope(&native,owner));
 }else w->Release();
 assert(native.count==1&&menu.live&&WrappedIDXGISwapChain4::destroyed==0);
 const auto held=FrameLifecycle::Owners().Snapshot(raw);assert(held&&held->session==old->session);
 assert(!FrameLifecycle::Owners().Frame(alias,8));
 if(delegated){
  assert(FrameLifecycle::Owners().Frame(raw,8));
  assert(FrameLifecycle::Owners().Claim(raw,owner,2));
 }else{
  assert(!FrameLifecycle::Owners().Frame(raw,8));
  assert(!FrameLifecycle::Owners().Renew(raw,owner));
  assert(!FrameLifecycle::Owners().Claim(raw,owner,2));
  assert(!FrameLifecycle::Owners().Claim(raw,owner+1,2));
  assert(!FrameLifecycle::Owners().AddAlias(raw+8,raw));
  assert(!FrameLifecycle::Dx12::PresentScope(&native,owner));
  assert(!FrameLifecycle::Dx12::MaintenanceScope(&native,owner));
 }
 // A pending or unknown native fence preserves all resources and the tombstone.
 DeferredRelease::Collect();assert(native.count==1&&menu.live);
 w->idle=-19;DeferredRelease::Collect();assert(native.count==1&&menu.live);
 w->idle=0;menuCleanupResult=-7;DeferredRelease::Collect();assert(native.count==1&&menu.live);
 menuCleanupResult=0;DeferredRelease::Collect();assert(native.count==0&&!menu.live);
 assert(WrappedIDXGISwapChain4::destroyed==1);
 if(delegated)assert(FrameLifecycle::Owners().Remove(raw,owner));
 else assert(!FrameLifecycle::Owners().Snapshot(raw));
 assert(!FrameLifecycle::Owners().Snapshot(alias));
 const auto replacement=FrameLifecycle::Owners().Claim(raw,owner+1,2);
 assert(replacement&&replacement->session!=old->session&&replacement->generation==1);
 assert(FrameLifecycle::Owners().Frame(raw,9));assert(FrameLifecycle::Owners().Remove(raw,owner+1));
}
'''


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--out',required=True,type=Path)
    a=p.parse_args();a.out.mkdir(parents=True,exist_ok=True)
    root=Path(__file__).resolve().parents[1]
    fixture=menu_generation_fixture()
    source=root/'OptiScaler/wrapped/wrapped_swapchain.cpp'
    lifecycle=root/'OptiScaler/framegen/lifecycle/FrameLifecycleDx12.h'
    scopes=lifecycle.read_text();scopes=scopes[scopes.index('inline std::optional<FrameIdentity> Frame('):]
    fixture += '\nnamespace FrameLifecycle::Dx12 {\ninline std::uintptr_t Identity(IUnknown* p){return reinterpret_cast<std::uintptr_t>(p);}\n'+scopes
    # The native fixture owns the registry entry just as the real destructor;
    # optional provider/Menu/COM cleanup remains independently controllable.
    destructor=function(str(source),'WrappedIDXGISwapChain4::~WrappedIDXGISwapChain4()')
    destructor=destructor.replace('    if (_device) _device->Release();','    ++destroyed;')
    fixture=fixture.replace('~WrappedIDXGISwapChain4(){++destroyed;}ULONG Release();','~WrappedIDXGISwapChain4();ULONG Release();')
    fixture += '\n'+destructor+MAIN
    cpp,exe=a.out/'retired.cpp',a.out/'retired';cpp.write_text(fixture)
    commands=[('compile',['g++','-std=c++20','-g','-Wall','-Wextra','-Wno-unused-parameter','-pthread','-fsanitize=address,undefined','-no-pie',
        '-include',str(root/'OptiScaler/misc/StageTiming103.h'),str(cpp),'-o',str(exe)])]
    commands += [(name,[str(exe),name]) for name in ['pending','maintenance','present-forward','delegated']]
    rows=[]
    for name,cmd in commands:
        r=subprocess.run(cmd,text=True,capture_output=True,timeout=30,env={**os.environ,'ASAN_OPTIONS':'detect_leaks=0'})
        (a.out/(name+'.log')).write_text(r.stdout+r.stderr);print(name,r.returncode,r.stdout+r.stderr)
        rows.append(dict(name=name,exit_code=r.returncode,command=cmd))
        if name=='compile' and r.returncode:break
    passed=len(rows)==len(commands) and all(not row['exit_code'] for row in rows)
    paths=[source,lifecycle,root/'OptiScaler/framegen/lifecycle/FrameBundle.h']
    (a.out/'results.json').write_text(json.dumps(dict(passed=passed,results=rows,
        scope='Actual final Release, destructor registry branch and owner scopes; native queue/menu/provider/COM/DeferredRelease boundaries modeled; no Windows/GPU execution',
        source_sha256={str(p.relative_to(root)):hashlib.sha256(p.read_bytes()).hexdigest() for p in paths}),indent=2)+'\n')
    return int(not passed)

if __name__=='__main__':raise SystemExit(main())
