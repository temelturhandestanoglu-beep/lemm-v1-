#!/usr/bin/env python3
"""Real FG admission, Menu evaluation branch, DLSSG state body and OwnedMutex.

Graphics/SDK boundaries use the lifecycle fixture. This composes the exact
lease handoff; it does not execute the full Menu/FGPresent or native graphics.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
from test_daniel_pending_retirement import compose, function


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--repo',type=Path,default=Path(__file__).resolve().parents[1])
    p.add_argument('--out',type=Path,required=True)
    a=p.parse_args();repo=a.repo.resolve();out=a.out.resolve();out.mkdir(parents=True,exist_ok=True)
    fixture,methods=compose(repo)
    mutex=(repo/'OptiScaler/OwnedMutex.h').read_text()
    mutex=mutex[mutex.index('class OwnedMutex'):]
    fixture=re.sub(r'struct OwnedTryLockGuard\{[^\n]+\n','',fixture)
    fixture=re.sub(r'struct DummyMutex\{[^\n]+\n',mutex+'\nusing DummyMutex=OwnedMutex;\n',fixture)
    fixture='#include "'+str(repo/'tests/fg_lifecycle_boundary103.h')+'"\n#include <diagnostics/HostProgress.h>\n#include <shared_mutex>\n#include <thread>\n'+fixture
    fixture=fixture.replace('struct State{','struct DLSSG_Dx12;struct State{')
    assert 'DLSSG_Common* currentFG=nullptr;' in fixture
    fixture=fixture.replace('DLSSG_Common* currentFG=nullptr;','DLSSG_Dx12* currentFG=nullptr;')
    fixture=fixture.replace('void*currentFGSwapchain=this;','IUnknown* currentFGSwapchain=reinterpret_cast<IUnknown*>(this);')
    hook=(repo/'OptiScaler/hooks/FG_Hooks.cpp').read_text()
    menu=(repo/'OptiScaler/menu/menu_overlay_dx.cpp').read_text()
    early=function(hook,'    if ((Flags & DXGI_PRESENT_DO_NOT_WAIT) != 0 && state.activeFgOutput == FGOutput::DLSSG &&')
    match=function(hook,'template<class Current>\nstatic DlssgSourceMatch MatchDlssgSource(')
    route=function(menu,'    if (usable || fg->FrameGenerationContext() == nullptr || !fgEnabled)')
    fixture=fixture.replace('bool IsPaused(){','void* FrameGenerationContext(){return _device;}\nbool IsPaused(){')
    fixture+=r'''
#include <iostream>
#include <stdexcept>
using IFGFeature=DLSSG_Dx12;
constexpr unsigned DXGI_PRESENT_DO_NOT_WAIT=8;
constexpr int DXGI_ERROR_WAS_STILL_DRAWING=static_cast<int>(0x887a000au);
void Check(bool ok,const char* message){if(!ok)throw std::runtime_error(message);}
// Owner identity/native graphics are controlled; admission keeps its real matcher.
using IDXGISwapChain1=IUnknown;
enum class DlssgSourceMatch {Owner,Foreign,Unknown};
static std::uintptr_t FGSwapchainIdentity(IUnknown* source){return reinterpret_cast<std::uintptr_t>(source);}
'''+match+r'''
int o_FGSCPresent(void*,unsigned,unsigned){std::abort();}
int o_FGSCPresent1(void*,unsigned,unsigned,const void*){std::abort();}
namespace MenuOverlayDx {
void FinalImageFrameGen(void*,IFGFeature* sourceLease){
 auto* fg=State::Instance().currentFG;DLSSG_Dx12* cutOwner=nullptr;
 bool fgEnabled=Config::Instance()->enabled,usable=fgEnabled,dlssg=true;(void)dlssg;
 struct {ID3D12Device value;ID3D12Device* Get(){return &value;}}device;
 FG_Constants constants;
'''+route+r'''
}
}
int Run(const std::string& name){
 State::Instance().activeFgNvngx=FGNvngxReplacement::Daniel;
 DLSSG_Dx12 presenter;State::Instance().currentFG=&presenter;
 Check(presenter.TrySetOptions(true),"initial on rejected");
 auto& state=State::Instance();auto* config=Config::Instance();
 auto* This=state.currentFGSwapchain;const unsigned SyncInterval=0;const void* pPresentParameters=nullptr;
 const bool preleased=name!="ordinary-evaluation";
 Check(name=="fg-on-changed" || name=="fg-off" || name=="ordinary-evaluation","unknown case");
 config->enabled=name!="fg-off";config->FGEnabled=config->enabled;
 config->FGUseMutexForSwapchain=true;state.fgChanged=true;
 const unsigned Flags=preleased?DXGI_PRESENT_DO_NOT_WAIT:0;
 bool mutexUsed=false;IFGFeature* mutexOwner=nullptr;IFGFeature* nativeSourceLease=nullptr;
 // This composition selects only DLSSG; it has no SDK transaction entry.
 const auto lifecycleRole=FrameLifecycle::PresentRole::Physical;
'''+function(hook,'    const auto forwardOriginal =')+';\n'+early+r'''
 struct LeaseCleanup{IFGFeature*& owner;~LeaseCleanup(){if(owner && owner->Mutex.isOwnedByCurrentThread())owner->Mutex.unlockThis(2);}}cleanup{mutexOwner};
'''+next(line.strip() for line in hook.splitlines() if 'MenuOverlayDx::FinalImageFrameGen(This,nativeSourceLease);' in line)+r'''
 Check(!state.fgChanged,"actual state evaluation did not consume the changed flag");
 if(preleased){
   Check(mutexUsed && mutexOwner==&presenter && nativeSourceLease==&presenter,"exact provider lease was not forwarded");
   Check(presenter.Mutex.isOwnedByCurrentThread() && presenter.Mutex.getOwner()==2,"inner state update released the caller's Present lease");
   bool entered=false;std::thread other([&]{entered=presenter.Mutex.try_lock(999);if(entered)presenter.Mutex.unlockThis(999);});other.join();
   Check(!entered,"another thread entered before Present released its lease");
   mutexOwner->Mutex.unlockThis(2);
 }else Check(presenter.Mutex.getOwner()==0,"ordinary EvaluateState leaked its own mutex");
 std::cout<<"case="<<name<<" pass=1 caller_lease_preserved="<<preleased<<" mutex_owner="<<presenter.Mutex.getOwner()<<'\n';
 return 0;
}
int main(int argc,char**argv){try{if(argc!=2)return 2;return Run(argv[1]);}catch(const std::exception&e){std::cerr<<e.what()<<'\n';return 1;}}
'''
    source=out/'menu_lease.cpp';source.write_text(fixture);binary=out/'menu_lease'
    cmd=['g++','-std=c++20','-O1','-g','-Wall','-Wextra','-Wno-unused-parameter','-Wno-unused-variable','-fsanitize=address,undefined','-fno-sanitize-recover=all','-fno-pie','-no-pie','-pthread','-I'+str(repo/'OptiScaler'),'-I'+str(repo/'external/streamline'),'-I'+str(repo/'external/nvngx_dlss_sdk'),str(source),'-o',str(binary)]
    build=subprocess.run(cmd,capture_output=True,text=True);(out/'compile.log').write_text(build.stdout+build.stderr)
    cases=['fg-on-changed','fg-off','ordinary-evaluation'];rows=[]
    if build.returncode:print(build.stderr)
    else:
        for case in cases:
            try:
                run=subprocess.run([str(binary),case],capture_output=True,text=True,timeout=10,env={**os.environ,'ASAN_OPTIONS':'detect_leaks=0','LSAN_OPTIONS':'detect_leaks=0'})
                row=dict(case=case,exit_code=run.returncode,output=run.stdout+run.stderr)
            except subprocess.TimeoutExpired:row=dict(case=case,exit_code=124,output='timeout after10seconds')
            rows.append(row);print(case,row['exit_code'],row['output'].strip(),flush=True)
            (out/(case+'.log')).write_text(row['output'])
    report=dict(compile_exit_code=build.returncode,command=cmd,cases=rows,scope=__doc__,
        production_sha256={str(p.relative_to(repo)):hashlib.sha256(p.read_bytes()).hexdigest() for p in [repo/'OptiScaler/OwnedMutex.h',repo/'OptiScaler/hooks/FG_Hooks.cpp',repo/'OptiScaler/menu/menu_overlay_dx.cpp',repo/'OptiScaler/framegen/dlssg/DLSSG_Dx12.cpp',repo/'OptiScaler/framegen/dlssg/DLSSG_Common.cpp',repo/'OptiScaler/diagnostics/HostProgress.h',repo/'OptiScaler/diagnostics/HostProgressState.h']},
        windows_executed=False,gpu_executed=False,real_host_executed=False)
    (out/'results.json').write_text(json.dumps(report,indent=2)+'\n')
    return int(bool(build.returncode) or len(rows)!=len(cases) or any(r['exit_code'] for r in rows))

if __name__=='__main__':raise SystemExit(main())
