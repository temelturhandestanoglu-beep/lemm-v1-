#!/usr/bin/env python3
"""Exercise LocalPresent's actual native forwarding and paired cleanup.

The production queue-begin, deferred-submission, native Present/Present1,
cleanup and result-logging block is compiled unchanged. COM, menu and presenter observations are
boundary spies. This is a CPU control-flow regression, not a GPU/game test.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess

from swapchain_lifetime_140 import function


FIXTURE = r'''
#include <algorithm>
#include <cstdint>
#include <functional>
#include <iostream>
#include <stdexcept>
#include <string>
#include <vector>
#include <dlssnr/backend/LegacyFrameHistory.h>
#include <low_latency/ProducerFrameRole.h>
using UINT=unsigned;
using HRESULT=std::int32_t;
using HWND=void*;
constexpr HRESULT S_OK=0;
constexpr HRESULT DXGI_ERROR_WAS_STILL_DRAWING=static_cast<HRESULT>(0x887A000Au);
constexpr HRESULT DXGI_ERROR_DEVICE_REMOVED=static_cast<HRESULT>(0x887A0005u);
constexpr HRESULT NativeFailure=DXGI_ERROR_DEVICE_REMOVED;
constexpr UINT DXGI_PRESENT_TEST=1;
static unsigned nativeErrorLogs=0,callingOriginalLogs=0;
template<class... Args> void DebugLog(const char* text,Args...){
    if(std::string(text)=="Calling original present")++callingOriginalLogs;
}
template<class... Args> void ErrorLog(const char* text,Args...){
    if(std::string(text)=="Original present result: {:X}")++nativeErrorLogs;
}
#define LOG_DEBUG(...) DebugLog(__VA_ARGS__)
#define LOG_ERROR(...) ErrorLog(__VA_ARGS__)
#define IID_PPV_ARGS(ptr) ptr
static std::vector<std::string> calls;
static std::uint64_t _frameCounter=0;
void Check(bool value,const char* message){if(!value)throw std::runtime_error(message);}
struct DXGI_PRESENT_PARAMETERS { int sentinel=57; };
struct IDXGISwapChain {
    DlssNr::LegacyFrame::SourceStamp source{};
    unsigned presents=0,presents1=0,lastInterval=0,lastFlags=0;
    const DXGI_PRESENT_PARAMETERS* lastParameters=nullptr;
    HRESULT result=S_OK;
    virtual ~IDXGISwapChain()=default;
    HRESULT Present(UINT interval,UINT flags){
        ++presents;lastInterval=interval;lastFlags=flags;calls.push_back("Present");return result;
    }
};
struct IDXGISwapChain1:IDXGISwapChain {
    HRESULT Present1(UINT interval,UINT flags,const DXGI_PRESENT_PARAMETERS* parameters){
        ++presents1;lastInterval=interval;lastFlags=flags;lastParameters=parameters;
        calls.push_back("Present1");return result;
    }
};
namespace DlssNr::LegacyFrame {
SourceStamp SwapchainSource(IDXGISwapChain* chain){return chain?chain->source:SourceStamp{};}
}
namespace ProducerFrameRole {
Source ReadSource(IDXGISwapChain* chain){return chain?Source{chain->source.identity,chain->source.generation}:Source{};}
}
struct FG {
    virtual ~FG()=default;
    bool IsActive()const{return true;}
    bool IsPaused()const{return false;}
    unsigned GetInterpolatedFrameCount()const{return 2;}
};
struct DLSSG_Dx12:FG {
    bool safe=false,guideSafe=true;
    mutable unsigned queries=0;
    bool DanielPresentSafe()const{++queries;calls.push_back("Safety");return safe;}
    template<class Forward> HRESULT ForwardWithGuideSafety(Forward forward){
        const bool ready=DanielPresentSafe();
        if(!guideSafe || !ready)return DXGI_ERROR_WAS_STILL_DRAWING;
        return forward();
    }
    // LocalPresent can be called under the native Streamline Present lock.
    bool PrepareDanielPresentation()=delete;
};
struct Feature {
    std::function<void()> duringSubmit;
    unsigned submissions=0;
    void TickFrozenCheck(unsigned=1){}
    void SubmitDeferredCommandLists(){
        ++submissions;calls.push_back("Submit");if(duringSubmit)duringSubmit();
    }
};
enum class FGOutput {NoFG,DLSSG,FSRFG,XeFG};
struct NativeDevice { unsigned removedQueries=0; };
namespace Util { void GetDeviceRemovedReason(NativeDevice* device){++device->removedQueries;} }
struct State {
    FG* currentFG=nullptr;
    IDXGISwapChain* currentFGSwapchain=nullptr;
    Feature* currentFeature=nullptr;
    NativeDevice* currentD3D11Device=nullptr;
    NativeDevice* currentD3D12Device=nullptr;
    FGOutput activeFgOutput=FGOutput::DLSSG;
    std::uint64_t frameCount=0;
    static State& Instance(){static State state;return state;}
};
struct ID3D12CommandQueue {
    unsigned begins=0,ends=0,releases=0,beginMultiplier=0,endMultiplier=0;
    std::optional<bool> beginRole;
    unsigned Release(){++releases;calls.push_back("Release");return 1;}
};
struct IUnknown {
    ID3D12CommandQueue* queue=nullptr;
    HRESULT QueryInterface(ID3D12CommandQueue** out){*out=queue;return queue?S_OK:-1;}
};
namespace MenuOverlayDx {
void Present(IDXGISwapChain*,UINT,UINT,const DXGI_PRESENT_PARAMETERS*,IUnknown*,HWND,bool,IUnknown*){}
}
namespace InputAntiLag2 { void injectAl2Context(IDXGISwapChain*,bool){} }
enum class LowLatencyMode { None, AntiLag2 };
namespace InputCommon {
LowLatencyMode active_output(){return LowLatencyMode::None;}
static std::vector<std::optional<bool>> dlssgRoles;
void fg_output_present(ID3D12CommandQueue* queue,bool end,unsigned multiplier,std::optional<bool> role={}){
    if(end){Check(!role,"paired end invented a new role");++queue->ends;queue->endMultiplier=multiplier;calls.push_back("End");}
    else {queue->beginRole=role;++queue->begins;queue->beginMultiplier=multiplier;calls.push_back("Begin");}
}
void dlssg_present(std::optional<bool> role={}){dlssgRoles.push_back(role);calls.push_back("DlssgMarker");}
}
namespace DeferredRelease {
static unsigned processes=0;
void Process(){++processes;calls.push_back("DeferredRelease");}
}
static HRESULT ExtractedLocalPresent(IDXGISwapChain* pSwapChain,UINT SyncInterval,UINT Flags,
    const DXGI_PRESENT_PARAMETERS* pPresentParameters,IUnknown* pDevice,bool isD3D11=false)
{
    // @ROLE_BOUNDARY@
    HWND hWnd=nullptr;
    bool isUWP=false;
    IUnknown* nativeOwner=nullptr;
    HRESULT presentResult;
    // @WILL_PRESENT@
    // @FG_SNAPSHOT@
    // @PRODUCTION@
    return presentResult;
}
void Run(const std::string& name){
    IDXGISwapChain1 native,owner;
    native.source={17,3,DlssNr::LegacyFrame::Transfer::Sdr};
    owner.source=native.source;
    DLSSG_Dx12 presenter,replacement;
    FG otherProvider;
    Feature feature;
    ID3D12CommandQueue queue;
    IUnknown device{&queue};
    NativeDevice device11,device12;
    DXGI_PRESENT_PARAMETERS parameters;
    auto& state=State::Instance();
    state.currentFG=&presenter;
    state.currentFGSwapchain=&native;
    state.currentFeature=&feature;
    state.currentD3D11Device=&device11;
    state.currentD3D12Device=&device12;
    const DXGI_PRESENT_PARAMETERS* params=nullptr;
    UINT flags=0x20u;
    bool blocked=true,queueAcquired=false,safetyExpected=true;
    if(name=="owned-present1" || name=="safe-present1" || name=="probe-present1")params=&parameters;
    if(name=="alias-owner")state.currentFGSwapchain=&owner;
    if(name=="safe-present" || name=="safe-present1" || name=="native-error"){
        presenter.safe=true;blocked=false;
    }
    if(name=="native-error")native.result=NativeFailure;
    if(name=="guide-deferred"){presenter.safe=true;presenter.guideSafe=false;}
    if(name=="foreign-chain"){
        state.currentFGSwapchain=&owner;native.source.identity=88;blocked=false;safetyExpected=false;
    }
    if(name=="unknown-alias" || name=="foreign-probe"){
        state.currentFGSwapchain=&owner;native.source={};
        if(name=="unknown-alias")owner.source={};
        blocked=false;safetyExpected=false;
    }
    if(name=="stale-generation" || name=="different-transfer"){
        state.currentFGSwapchain=&owner;
        if(name=="stale-generation")++native.source.generation;
        else native.source.transfer=DlssNr::LegacyFrame::Transfer::NonSdr;
        blocked=false;safetyExpected=false;
    }
    if(name=="probe-present" || name=="probe-present1"){
        flags|=DXGI_PRESENT_TEST;blocked=false;safetyExpected=false;
    }
    if(name=="missing-owner"){
        state.currentFGSwapchain=nullptr;blocked=false;safetyExpected=false;
    }
    if(name=="missing-provider"){
        state.currentFG=nullptr;blocked=false;safetyExpected=false;
    }
    if(name=="other-provider"){
        state.currentFG=&otherProvider;blocked=false;safetyExpected=false;
    }
    if(name=="other-output"){
        state.activeFgOutput=FGOutput::NoFG;blocked=false;safetyExpected=false;
    }
    if(name=="replaced-provider"){
        feature.duringSubmit=[&]{state.currentFG=&replacement;};blocked=false;safetyExpected=false;
    }
    if(name=="replaced-chain"){
        owner.source.identity=99;
        feature.duringSubmit=[&]{state.currentFGSwapchain=&owner;};blocked=false;safetyExpected=false;
    }
    if(name=="late-native-error"){
        presenter.safe=true;feature.duringSubmit=[&]{presenter.safe=false;};
    }
    if(name=="blocked-queue-cleanup"){
        state.activeFgOutput=FGOutput::FSRFG;
        // Queue acquisition precedes the safety decision. A local deferral
        // releases that reference without inventing a native begin/end pair.
        feature.duringSubmit=[&]{state.activeFgOutput=FGOutput::DLSSG;};queueAcquired=true;
    }
    if(name=="queue-native-error"){
        state.activeFgOutput=FGOutput::XeFG;native.result=NativeFailure;
        blocked=false;safetyExpected=false;queueAcquired=true;
    }
    const bool scoped=name=="scoped-dlssg" || name=="scoped-xefg" || name=="blocked-scoped-dlssg";
    const bool scopedXe=name=="scoped-xefg";
    if(name=="scoped-dlssg"){presenter.safe=true;blocked=false;}
    if(scopedXe){state.activeFgOutput=FGOutput::XeFG;blocked=false;safetyExpected=false;queueAcquired=true;}
    std::optional<ProducerFrameRole::Scope> producer;
    const auto producerKind=scopedXe?ProducerFrameRole::Provider::XeFG:ProducerFrameRole::Provider::Dlssg;
    if(scoped)producer.emplace(producerKind,ProducerFrameRole::ReadSource(&native),true);
    const bool isD3D11=name=="native-error";
    const auto result=ExtractedLocalPresent(&native,2,flags,params,&device,isD3D11);
    Check(result==(blocked?DXGI_ERROR_WAS_STILL_DRAWING:native.result),
          "unsafe owned Daniel forwarded native Present, or native result changed");
    const auto expectedSequence = blocked || (flags & DXGI_PRESENT_TEST) ? 0u : 1u;
    Check(_frameCounter == expectedSequence && state.frameCount == expectedSequence,
          "a deferred/probe call consumed a native presentation sequence, or forwarding did not consume one");
    Check(native.presents==(blocked||params?0u:1u),"native Present count differs");
    Check(native.presents1==(blocked||!params?0u:1u),"native Present1 count differs");
    if(!blocked){
        Check(native.lastInterval==2 && native.lastFlags==flags,"native arguments changed");
        Check(native.lastParameters==params,"Present1 parameter identity changed");
    }
    Check(safetyExpected?presenter.queries<=1:presenter.queries==0,
          "foreign/probe/provider safety query changed or duplicated");
    if(blocked)Check(presenter.queries==1,"native rejection lacked its owner health observation");
    Check(replacement.queries==0,"stale local provider queried its replacement");
    Check(feature.submissions==1,"deferred title work was skipped or duplicated");
    Check(DeferredRelease::processes==1,"shared deferred cleanup skipped or duplicated");
    const bool queueBegun=queueAcquired && !blocked;
    Check(queue.begins==(queueBegun?1u:0u) && queue.ends==queue.begins && queue.releases==(queueAcquired?1u:0u),
          "paired output callback or queue Release leaked or duplicated");
    const bool dlssgNotified=!blocked && !(flags&DXGI_PRESENT_TEST) && !queueAcquired;
    Check(InputCommon::dlssgRoles.size()==(dlssgNotified?1u:0u),"local rejection/probe emitted a DLSSG marker or forwarding lost it");
    if(dlssgNotified)Check(InputCommon::dlssgRoles.back()==(scoped?std::optional<bool>(true):std::nullopt),
                          "explicit/unknown DLSSG role changed at native forwarding");
    if(queueBegun)Check(queue.beginRole==(scopedXe?std::optional<bool>(true):std::nullopt),
                        "explicit/unknown XeFG role changed at native forwarding");
    if(scoped)Check(ProducerFrameRole::Scope::Take(producerKind,ProducerFrameRole::ReadSource(&native))==
                       (blocked?std::optional<bool>(true):std::nullopt),
                   "local deferral consumed producer evidence, or forwarding did not consume it");
    Check(nativeErrorLogs==(!blocked && native.result!=S_OK?1u:0u),
          "intentional Daniel deferral logged a native error, or real native error was hidden");
    Check(callingOriginalLogs==(blocked?0u:1u),"native-call debug was emitted without calling native Present");
    const bool removed=!blocked && native.result==DXGI_ERROR_DEVICE_REMOVED;
    Check(device11.removedQueries==(removed && isD3D11?1u:0u) &&
          device12.removedQueries==(removed && !isD3D11?1u:0u),"native device-removed diagnostic changed");
    if(queueBegun){
        Check(queue.beginMultiplier==3 && queue.endMultiplier==3,"paired multiplier changed");
        Check(calls.size()>=3 && calls[calls.size()-3]=="DeferredRelease" &&
              calls[calls.size()-2]=="End" && calls.back()=="Release","common cleanup order changed");
    }
    else if(queueAcquired)Check(calls.size()>=2 && calls[calls.size()-2]=="DeferredRelease" && calls.back()=="Release",
                               "deferred acquired queue did not release after common cleanup");
    if(name=="native-error"){
        // The same HRESULT from the real native call is still a native error.
        native.result=DXGI_ERROR_WAS_STILL_DRAWING;
        Check(ExtractedLocalPresent(&native,2,flags,params,&device,true)==native.result,
              "native WAS_STILL_DRAWING changed");
        Check(nativeErrorLogs==2 && callingOriginalLogs==2,"real native deferral diagnostic was suppressed");
        Check(device11.removedQueries==1 && device12.removedQueries==0,
              "ordinary native deferral queried a removed device");
        Check(DeferredRelease::processes==2,"native deferral skipped common cleanup");
    }
}
int main(int argc,char** argv){
    try{if(argc!=2)return 2;Run(argv[1]);std::cout<<"PASS "<<argv[1]<<'\n';return 0;}
    catch(const std::exception& error){std::cerr<<error.what()<<'\n';return 1;}
}
'''


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out', type=Path, required=True)
    args = parser.parse_args()
    repo = Path(__file__).resolve().parents[1]
    out = args.out.resolve()
    out.mkdir(parents=True, exist_ok=True)
    path = repo/'OptiScaler/wrapped/wrapped_swapchain.cpp'
    body = function(str(path), 'static HRESULT LocalPresent(')
    block = body[body.index('    ID3D12CommandQueue* fgPresentQueue = nullptr;'):
                 body.rindex('    return presentResult;')]
    will_present = next(line for line in body.splitlines() if 'auto willPresent =' in line)
    fg_snapshot = next(line for line in body.splitlines() if 'auto fg = State::Instance().currentFG;' in line)
    role_boundary = next(line for line in body.splitlines() if 'Scope::Boundary producerBoundary;' in line)
    source = out/'wrapped_present.cpp'
    source.write_text(f'#include "{repo / "tests/host_progress_boundary_stub.h"}"\n#include "{repo / "tests/native_owner103_boundary_fake.h"}"\n'+FIXTURE.replace('    // @WILL_PRESENT@',will_present)
                            .replace('    // @FG_SNAPSHOT@',fg_snapshot)
                            .replace('    // @ROLE_BOUNDARY@',role_boundary)
                            .replace('    // @PRODUCTION@',block))
    binary = out/'wrapped_present'
    command = ['c++','-std=c++20','-O1','-g','-Wall','-Wextra','-Wno-unused-parameter',
               '-fsanitize=address,undefined','-fno-sanitize-recover=all',
               '-fno-omit-frame-pointer','-fno-pie','-no-pie','-I'+str(repo/'OptiScaler'),
               str(source),'-o',str(binary)]
    build = subprocess.run(command,capture_output=True,text=True)
    (out/'compile.log').write_text(build.stdout+build.stderr)
    records=[]
    cases=['owned-present','owned-present1','alias-owner','late-native-error','blocked-queue-cleanup',
           'safe-present','safe-present1','native-error','foreign-chain','unknown-alias','foreign-probe',
           'stale-generation','different-transfer','probe-present','probe-present1','missing-owner',
           'missing-provider','other-provider','other-output','replaced-provider','replaced-chain',
           'queue-native-error','scoped-dlssg','scoped-xefg','blocked-scoped-dlssg','guide-deferred']
    if build.returncode:
        print(build.stderr)
    else:
        for case in cases:
            result = subprocess.run([str(binary),case],capture_output=True,text=True,timeout=20,
                                    env={**os.environ,'ASAN_OPTIONS':'detect_leaks=0'})
            record=dict(case=case,exit_code=result.returncode,output=result.stdout+result.stderr)
            records.append(record)
            (out/(case+'.log')).write_text(record['output'])
            print(case,result.returncode,record['output'].strip())
    report=dict(compile_exit_code=build.returncode,compile_command=command,cases=records,
                production_sha256={str(path.relative_to(repo)):hashlib.sha256(path.read_bytes()).hexdigest()},
                scope='Actual LocalPresent queue begin, deferred submission, native forwarding, cleanup and result logging; boundary spies',
                gpu_executed=False,real_host_executed=False,windows_executed=False)
    (out/'results.json').write_text(json.dumps(report,indent=2)+'\n')
    return int(bool(build.returncode) or len(records)!=len(cases) or any(row['exit_code'] for row in records))


if __name__=='__main__':
    raise SystemExit(main())
