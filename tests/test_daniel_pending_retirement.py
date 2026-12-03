#!/usr/bin/env python3
"""Execute actual DLSSG shutdown/retirement after an SDK off refusal.

Boundary resource counters establish release and return-value behavior only.
They do not establish a GPU use-after-free or vendor SDK work in flight.
"""
import argparse
import ast
import hashlib
import json
import os
from pathlib import Path
import subprocess


def function(source,signature):
    start=source.index(signature);end=source.index('{',start)+1;depth=1
    while depth:
        depth+=(source[end]=='{')-(source[end]=='}');end+=1
    return source[start:end]


def compose(repo):
    astroot=ast.parse((repo/'tests/test_anr_guide_hold.py').read_text())
    fixture=next(ast.literal_eval(n.value) for n in astroot.body if isinstance(n,ast.Assign)
                 and any(isinstance(t,ast.Name) and t.id=='out' for t in n.targets))
    common=(repo/'OptiScaler/framegen/dlssg/DLSSG_Common.cpp').read_text()
    dx=(repo/'OptiScaler/framegen/dlssg/DLSSG_Dx12.cpp').read_text()
    generic=(repo/'OptiScaler/framegen/IFGFeature.cpp').read_text()
    mutex=(repo/'OptiScaler/OwnedMutex.h').read_text()
    fixture=fixture.replace('/* OWNED_MUTEX */',mutex[mutex.index('class OwnedMutex'):])
    header=(repo/'OptiScaler/framegen/dlssg/DLSSG_Dx12.h').read_text()
    if 'enum class GuidePresentState' in header:
        publication=header[header.index('    enum class GuidePresentState'):header.index('    uint32_t _guideHoldSince')]
        fixture=fixture.replace('/* GUIDE_PRESENT_PUBLICATION */',publication)
    fixture=fixture.replace(' /* CONSTANT_TAIL */',' return true;')
    if 'bool TryReleaseObjects(bool);' not in fixture:
        fixture=fixture.replace('void ReleaseObjects();','void ReleaseObjects();bool TryReleaseObjects(bool);')
    fixture=fixture.replace('struct DummyMutex{int getOwner(){return -1;}', 'struct DummyMutex{int owner=-1;int getOwner(){return owner;}')
    functions=[]
    for signature in ['bool IFGFeature::IsActive()', 'void IFGFeature::UpdateTarget()']:
        functions.append(function(generic,signature).replace('IFGFeature::','DLSSG_Common::'))
    for signature in ['bool DLSSG_Common::ApplyOptions(', 'bool DLSSG_Common::DanielInterpolationBlocked()',
                      'bool DLSSG_Common::DanielPresentSafe()', 'bool DLSSG_Common::PrepareDanielPresentation()',
                      'bool DLSSG_Common::DisableInterpolation(', 'void DLSSG_Common::Deactivate(',
                      'void DLSSG_Common::SetOptions(', 'bool DLSSG_Common::TrySetOptions(',
                      'void DLSSG_Common::Activate(', 'void DLSSG_Common::PauseAfterError(']:
        functions.append(function(common,signature))
    for signature in ['void DLSSG_Dx12::EvaluateState(', 'void DLSSG_Dx12::PauseForMissingHostGuides(', 'bool DLSSG_Dx12::GuideHoldExpired(', 'bool DLSSG_Dx12::HostGuidePresentSafe(',
                      'void DLSSG_Dx12::ReleaseGuideHold(', 'void DLSSG_Dx12::Deactivate(',
                      'bool DLSSG_Dx12::FreeForHostSwitch(', 'void DLSSG_Dx12::ReleaseObjects(',
                      'void DLSSG_Dx12::DestroyFGContext(', 'bool DLSSG_Dx12::Shutdown(',
                      'bool DLSSG_Dx12::ReleaseSwapchain(', 'DLSSG_Dx12::~DLSSG_Dx12(']:
        functions.append(function(dx,signature))
    for signature in ['bool DLSSG_Dx12::DeactivateForIdle(', 'bool DLSSG_Dx12::TryReleaseObjects(', 'bool DLSSG_Dx12::TryDestroyFGContext(', 'void DLSSG_Dx12::EvaluateStateUnderLock(']:
        if signature in dx:functions.append(function(dx,signature))
    for signature in ['void DLSSG_Dx12::DeactivateUnderLock(', 'bool DLSSG_Dx12::FreeGuideResources(']:
        if signature in dx:functions.append(function(dx,signature))
    if 'bool DLSSG_Dx12::ApplyOptions(' in dx:
        fixture=fixture.replace('/* DERIVED_OPTIONS */','bool ApplyOptions(const sl::DLSSGOptions&,bool,uint64_t=0,const DlssgOptions::IdleShutdown* = nullptr) override; bool PrepareDanielPresentation() override;')
        for signature in ['bool DLSSG_Dx12::ApplyOptions(', 'bool DLSSG_Dx12::PrepareDanielPresentation(']:
            functions.append(function(dx,signature))
    return 'constexpr int S_OK=0;\n'+fixture+'\n'+'\n'.join(functions), functions


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--repo',type=Path,default=Path(__file__).resolve().parents[1]);p.add_argument('--out',type=Path,required=True)
    a=p.parse_args();repo=a.repo.resolve();out=a.out.resolve();out.mkdir(parents=True,exist_ok=True)
    fixture, functions = compose(repo)
    fixture+=r'''
#include <iostream>
#include <stdexcept>
void Check(bool yes,const char* message){if(!yes)throw std::runtime_error(message);}
int main(int argc,char**argv){try{
 Check(argc==2,"case required");std::string name=argv[1];
 State::Instance().activeFgNvngx=FGNvngxReplacement::Daniel;
 DLSSG_Dx12 presenter;
 presenter._renderUI=std::make_unique<Probe>();presenter._mvFlip=std::make_unique<Probe>();
 Check(presenter.TrySetOptions(true),"initial SDK on not accepted");
 bool expected=true,actual=false,checkedReturn=true;
 if(name=="healthy-shutdown")actual=presenter.Shutdown();
 else if(name=="healthy-release-swapchain"){
   presenter.Deactivate();actual=presenter.ReleaseSwapchain(presenter._hwnd);
 }else if(name=="refused-shutdown"){
   sim::failFullOff=true;expected=false;actual=presenter.Shutdown();
 }else if(name=="refused-release-swapchain"){
   sim::failFullOff=true;expected=false;presenter.Deactivate();actual=presenter.ReleaseSwapchain(presenter._hwnd);
 }else if(name=="native-fault-off-refused"){
   DanielEvaluationHealth::Observe(NVSDK_NGX_Result_FAIL_PlatformError);
   sim::failSet=true;expected=false;actual=presenter.Shutdown();
 }else if(name=="guide-held-off-refused"){
   presenter._guideHolding=true;sim::failSet=true;expected=false;actual=presenter.Shutdown();
 }else if(name=="direct-release-refused"){
   sim::failFullOff=true;expected=false;checkedReturn=false;presenter.ReleaseObjects();
 }else if(name=="destroy-context-refused"){
   sim::failFullOff=true;expected=false;checkedReturn=false;presenter.DestroyFGContext();
 }else if(name=="retry-shutdown" || name=="retry-release-swapchain"){
   sim::failFullOff=true;
   if(name=="retry-release-swapchain")presenter.Deactivate();
   const bool first=name=="retry-shutdown"?presenter.Shutdown():presenter.ReleaseSwapchain(presenter._hwnd);
   Check(!first && sim::released==0 && sim::destroyed==0 && sim::cleanup==0,"refused retirement did not retain resources for retry");
   sim::failFullOff=false;
   actual=name=="retry-shutdown"?presenter.Shutdown():presenter.ReleaseSwapchain(presenter._hwnd);
   Check(!sim::sdkOn && presenter._pendingDisable.load()==0 && sim::released==2 && sim::destroyed==2,
         "successful retirement retry did not finish the retained resources exactly once");
 }else if(name=="destructor-off-refused"){
   sim::failFullOff=true;expected=false;checkedReturn=false;
   auto* doomed=new DLSSG_Dx12;
   doomed->_renderUI=std::make_unique<Probe>();doomed->_mvFlip=std::make_unique<Probe>();
   delete doomed;
 }else if(name=="release-already-in-progress"){
   expected=false;Config::Instance()->FGUseMutexForSwapchain=true;presenter.Mutex.lock(1);
   actual=presenter.ReleaseSwapchain(presenter._hwnd);
   presenter.Mutex.unlockThis(1);
 }else if(name=="evaluate-disable-retry" || name=="evaluate-busy-disable-retry"){
   Config::Instance()->enabled=false;
   sim::failFullOff=name=="evaluate-disable-retry";
   presenter._optionsBusy=name=="evaluate-busy-disable-retry";
   ID3D12Device device;FG_Constants constants;
   presenter.EvaluateState(&device,constants);
   Check(sim::sdkOn && presenter._pendingDisable.load()==2 && sim::released==0 && sim::destroyed==0,
         "menu disable released copies before SDK off acknowledgement");
   sim::failFullOff=false;presenter._optionsBusy=false;
   presenter.EvaluateState(&device,constants);
   Check(!sim::sdkOn && presenter._pendingDisable.load()==0 && sim::released==1,
         "inactive menu disable did not retry the required off before releasing copies");
   actual=true;
 }else if(name=="menu-shutdown-retry" || name=="menu-swapchain-retry"){
   sim::failCleanup=true;
   bool first=name=="menu-shutdown-retry"?presenter.Shutdown():presenter.ReleaseSwapchain(presenter._hwnd);
   Check(!first && sim::released==0 && sim::destroyed==0 && sim::cleanup==1 && sim::shut==0,
         "failed overlay retirement released FG resources or reported success");
   sim::failCleanup=false;
   actual=name=="menu-shutdown-retry"?presenter.Shutdown():presenter.ReleaseSwapchain(presenter._hwnd);
   Check(sim::released==2 && sim::destroyed==2 && sim::cleanup==2,
         "overlay retry did not retire the retained FG resources exactly once");
 }else throw std::runtime_error("unknown case");
 const auto pending=presenter._pendingDisable.load();
 const bool sdkOn=sim::sdkOn;
 const int released=sim::released,destroyed=sim::destroyed;
 std::cout<<"case="<<name<<" actual="<<actual<<" expected="<<expected<<" sdk_on="<<sdkOn
          <<" checked_return="<<checkedReturn<<" pending_disable="<<pending<<" release_operations="<<released<<" deleted_helpers="<<destroyed
          <<" present_safe="<<presenter.DanielPresentSafe()<<'\n';
 // Restore the boundary so ordinary C++ fixture destruction has no pending error.
 sim::failSet=sim::failFullOff=false;presenter.DisableInterpolation(false);
 Check(actual==expected,"retirement reported success while required SDK off remained unconfirmed");
 Check(expected || (sim::cleanup==0 && sim::shut==0),"unconfirmed retirement cleaned the overlay or shut down the SDK");
 Check(expected || (released==0 && destroyed==0),"local helpers/resources released before the rejected off was resolved");
 return 0;
}catch(const std::exception&e){std::cerr<<e.what()<<'\n';return 1;}}
'''
    source=out/'pending_retirement.cpp';source.write_text(fixture);binary=out/'pending_retirement'
    command=['g++','-std=c++20','-O1','-g','-Wall','-Wextra','-Wno-unused-parameter','-Wno-unused-variable',
             '-fsanitize=address,undefined','-fno-sanitize-recover=all','-fno-pie','-no-pie','-pthread',
             '-I'+str(repo/'OptiScaler'),'-I'+str(repo/'external/streamline'),'-I'+str(repo/'external/nvngx_dlss_sdk'),str(source),'-o',str(binary)]
    built=subprocess.run(command,capture_output=True,text=True);(out/'compile.log').write_text(built.stdout+built.stderr)
    cases=['healthy-shutdown','healthy-release-swapchain','refused-shutdown','refused-release-swapchain',
           'native-fault-off-refused','guide-held-off-refused','direct-release-refused','destroy-context-refused',
           'retry-shutdown','retry-release-swapchain','destructor-off-refused','release-already-in-progress',
           'evaluate-disable-retry','evaluate-busy-disable-retry','menu-shutdown-retry','menu-swapchain-retry']
    rows=[]
    if built.returncode:print(built.stderr)
    else:
        for name in cases:
            run=subprocess.run([str(binary),name],capture_output=True,text=True,timeout=20,
                env={**os.environ,'ASAN_OPTIONS':'detect_leaks=0','LSAN_OPTIONS':'detect_leaks=0'})
            row=dict(case=name,exit_code=run.returncode,output=run.stdout+run.stderr);rows.append(row)
            (out/(name+'.log')).write_text(row['output']);print(name,run.returncode,row['output'].strip(),flush=True)
    report=dict(compile_exit_code=built.returncode,command=command,cases=rows,
        production_sha256={str(path.relative_to(repo)):hashlib.sha256(path.read_bytes()).hexdigest() for path in
            [repo/'OptiScaler/framegen/dlssg/DLSSG_Common.cpp',repo/'OptiScaler/framegen/dlssg/DLSSG_Dx12.cpp',repo/'OptiScaler/framegen/IFGFeature.cpp']},
        extracted_functions_sha256=hashlib.sha256('\n'.join(functions).encode()).hexdigest(),
        scope='Actual Common option/deactivate methods and actual D3D12 release/shutdown/destructor/guide-retirement methods. SDK/reflex, queue idle and local helper/resource destruction are modeled boundaries.',
        windows_executed=False,gpu_executed=False,real_host_executed=False)
    (out/'results.json').write_text(json.dumps(report,indent=2)+'\n')
    return int(bool(built.returncode) or any(row['exit_code'] for row in rows))
if __name__=='__main__':raise SystemExit(main())
