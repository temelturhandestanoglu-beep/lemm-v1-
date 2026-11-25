#!/usr/bin/env python3
"""Audit native ANR Vulkan option rejection using actual Common and Vulkan bodies.

A failure is an intentional regression signal. No Windows/GPU/vendor DLL executes.
The real Daniel provider is included solely as support for the shared Common fixture;
the exercised provider selection is native ANR, never the private Daniel Vulkan host.
"""
import argparse
import ast
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import xml.etree.ElementTree as ET


def strip_includes(text):
    return re.sub(r'^\s*#(?:include|pragma once).*$', '', text, flags=re.M)


def function(source, signature):
    start = source.index(signature)
    end = source.index('{', start) + 1
    depth = 1
    while depth:
        depth += (source[end] == '{') - (source[end] == '}')
        end += 1
    return source[start:end]


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--repo', type=Path, default=Path(__file__).resolve().parents[1])
    p.add_argument('--out', type=Path, required=True)
    a = p.parse_args()
    repo, out = a.repo.resolve(), a.out.resolve()
    out.mkdir(parents=True, exist_ok=True)
    ngx = repo/'OptiScaler/framegen/nvngx'
    dlssg = repo/'OptiScaler/framegen/dlssg'
    boundary = (repo/'tests/daniel_ngx_bridge.cpp.in').read_text().split('void CheckNoDependentCalls')[0]
    boundary = boundary.replace('struct ID3D12Device { int identity = 1; };', '''struct ID3D12Device {
        int identity=1,references=1;
        unsigned long AddRef(){return ++references;}
        unsigned long Release(){return --references;}
    };''')
    boundary = re.sub(r'Check\(app == h.expectedAppId[\s\S]*?"public core Init argument order/identity changed"\);',
        '''Check(app==h.expectedAppId && path && std::wstring(path)==h.expectedPath && device==&h.device &&
                 info && version==h.expectedVersion,"public Init arguments changed");''', boundary)
    # Keep the shared provider/runtime diagnostic prefix intact. Its capture is
    # fixture state, separate from native Vulkan admission and semaphore state.
    boundary += '\nstatic thread_local std::vector<std::string> diagnosticEvents;\n'
    runtime = (repo/'tests/daniel_game_flow.cpp.in').read_text().split('// @PRODUCTION@')[0]
    runtime = runtime.replace('enum class FGNvngxReplacement {None=0,Daniel=6};',
                              'enum class FGNvngxReplacement {None=0,Daniel=6,Custom=5};')
    runtime = runtime.replace('using VkInstance=void*;using VkPhysicalDevice=void*;using VkDevice=void*;using VkCommandBuffer=void*;\nusing PFN_vkGetInstanceProcAddr=void(*)();using PFN_vkGetDeviceProcAddr=void(*)();', '#include <vulkan/vulkan_core.h>')
    provider = '\n'.join(strip_includes((ngx/name).read_text()) for name in
                         ['IFGNvngx.h','Nvngx_Daniel.h','Nvngx_Daniel.cpp'])
    common_source = (dlssg/'DLSSG_Common.cpp').read_text()
    common = common_source[common_source.index('feature_version DLSSG_Common::Version()'):
                           common_source.index('void DLSSG_Common::ClearTemporalCamera()')]
    header = (dlssg/'DLSSG_Common.h').read_text()
    for signature in ['PresentedRate::PresentScope BeginPresentObservation()',
                      'std::optional<double> PresentedFps(double now) const',
                      'PresentedRate::Observation PresentedSample(double now) const']:
        body = function(header, signature)
        pos = body.index(signature.split(' ', 1)[1].split('(')[0])
        # Qualify only the final method identifier before the opening parenthesis.
        paren = body.index('(')
        name_start = body.rfind(' ', 0, paren) + 1
        common += '\n' + body[:name_start] + 'DLSSG_Common::' + body[name_start:] + '\n'
    original_test = ast.parse((repo/'tests/test_daniel_present_failure.py').read_text())
    literals = [n.value.value for n in ast.walk(original_test)
                if isinstance(n, ast.Assign) and isinstance(n.value, ast.Constant)
                and isinstance(n.value.value, str)
                and any(isinstance(t, ast.Name) and t.id == 'fixture' for t in n.targets)]
    assert len(literals) == 1
    fixture = literals[0].split('// @COMMON@')[0]
    fixture = fixture.replace('static inline bool refuseOff=false;',
        'static inline bool refuseOff=false,refuseOn=false,refuseReflex=false,sdkOn=false;\n'
        '    static inline unsigned acceptedCount=0;')
    fixture = fixture.replace(
        'return refuseOff && next.mode==sl::DLSSGMode::eOff ? sl::Result::eErrorInvalidParameter : sl::Result::eOk;',
        'const bool refused=(refuseOff && next.mode==sl::DLSSGMode::eOff) || (refuseOn && next.mode!=sl::DLSSGMode::eOff);\n'
        '        if(!refused){sdkOn=next.mode!=sl::DLSSGMode::eOff;acceptedCount=sdkOn?next.numFramesToGenerate:0;}\n'
        '        return refused ? sl::Result::eErrorInvalidParameter : sl::Result::eOk;')
    fixture = fixture.replace(
        'static auto ReflexSetOptions(){return +[](const sl::ReflexOptions&){return sl::Result::eOk;};}',
        'static auto ReflexSetOptions(){return +[](const sl::ReflexOptions&){return refuseReflex?sl::Result::eErrorInvalidParameter:sl::Result::eOk;};}')
    fixture = fixture.replace('struct ScopedOptiScalerReflex {};', 'struct ScopedOptiScalerReflex {~ScopedOptiScalerReflex(){}};')
    fixture = fixture.replace('bool IsPaused()const{return paused;}',
                              'bool IsPaused()const{return paused;}\n    bool IsActive()const{return _isActive || _waitingNewFrameData;}')
    fixture = fixture.replace('bool _waitingNewFrameData=true;', 'bool _waitingNewFrameData=false;')
    fixture = fixture.replace('struct State {', 'struct State {\n    void* currentVkFG=nullptr;')
    fixture = fixture.replace('struct StreamlineProxy {', '''
#include "external/streamline/sl_pcl.h"
#include <framegen/StreamlineInputGeneration.h>
#include <vulkan/vulkan_core.h>
struct NativeToken:sl::FrameToken {unsigned id=20;operator uint32_t()const override{return id;}};
static NativeToken nativeToken;
struct StreamlineProxy {
    static inline unsigned tokenCalls=0,markerCalls=0,sleepCalls=0,tagCalls=0;
    static inline bool nullToken=false,refuseToken=false;
    static inline std::function<void()> duringToken,duringMarker,duringSleep,duringTag;
    static inline bool refuseTag=false;
    static void Invoke(std::function<void()>& hook){if(hook){auto callback=std::exchange(hook,{});callback();}}
    static auto SetTagForFrame(){return +[](const sl::FrameToken& token,const sl::ViewportHandle&,const sl::ResourceTag* tags,unsigned count,sl::CommandBuffer* cmd){
        Check(unsigned(token)==20 && count==1 && tags && tags->resource && !cmd,"incorrect tag boundary arguments");
        Check(tags->lifecycle==sl::ResourceLifecycle::eValidUntilPresent,"Vulkan tag lifetime changed");
        ++tagCalls;Invoke(duringTag);return refuseTag?sl::Result::eErrorInvalidParameter:sl::Result::eOk;
    };}
    static auto GetNewFrameToken(){return +[](sl::FrameToken*& out,uint32_t* id){++tokenCalls;Invoke(duringToken);nativeToken.id=*id;out=nullToken?nullptr:&nativeToken;return refuseToken?sl::Result::eErrorInvalidParameter:sl::Result::eOk;};}
    static auto PCLSetMarker(){return +[](sl::PCLMarker,const sl::FrameToken&){++markerCalls;Invoke(duringMarker);return sl::Result::eOk;};}
    static auto ReflexSleep(){return +[](const sl::FrameToken&){++sleepCalls;Invoke(duringSleep);return sl::Result::eOk;};}
''')
    fixture += r'''
using UINT64=std::uint64_t;
#define LOG_FUNC() ((void)0)
static unsigned nativePresents=0;
static bool imageAcquired=true,waitSemaphoreSignalled=true;
static VkResult nativeResult=VK_SUCCESS,nativePerResult=VK_SUCCESS;
static std::function<void()> duringNative;
static const VkPresentInfoKHR* expectedPresentInfo=nullptr;
static const VkQueue testQueue=reinterpret_cast<VkQueue>(0x10);
static VkResult NativePresent(VkQueue queue,const VkPresentInfoKHR* info) {
    Check(queue==testQueue && info==expectedPresentInfo,"native arguments were substituted");
    Check(info->waitSemaphoreCount==1 && info->pWaitSemaphores[0]==reinterpret_cast<VkSemaphore>(0x30),"wait semaphore changed");
    Check(info->pImageIndices[0]==2,"acquired image index changed");
    Check(imageAcquired && waitSemaphoreSignalled,"native presentation reused consumed image or semaphore");
    ++nativePresents;
    if(nativeResult==VK_SUCCESS || nativeResult==VK_SUBOPTIMAL_KHR || nativeResult==VK_ERROR_OUT_OF_DATE_KHR) {
        imageAcquired=false;waitSemaphoreSignalled=false;
    }
    if(info->pResults)for(uint32_t i=0;i<info->swapchainCount;++i)info->pResults[i]=nativePerResult;
    StreamlineProxy::Invoke(duringNative);
    return nativeResult;
}
enum class FG_ResourceType {Depth,Velocity,HudlessColor,UIColor};
struct TestResource {
    unsigned width=1920,height=1080,imageWidth=1920,imageHeight=1080,left=0,top=0;
    VkImage image=reinterpret_cast<VkImage>(0x40);
    VkImageView view=reinterpret_cast<VkImageView>(0x50);
    VkImageLayout layout=VK_IMAGE_LAYOUT_SHADER_READ_ONLY_OPTIMAL;
    VkFormat format=VK_FORMAT_R32_SFLOAT;
    std::optional<uint32_t> streamlineDepthType;
};
class DLSSG_Vk:public DLSSG_Common {
public:
    UINT64 _frameCount=20;
    unsigned constantsAccepted=0;
    unsigned& tagsAccepted=StreamlineProxy::tagCalls;
    TestResource mv;
    bool allResources=false;
    StreamlineInputGeneration streamlineInputGeneration;
    VkSwapchainKHR _swapchain=reinterpret_cast<VkSwapchainKHR>(0x20);
    std::function<void()> duringConstants;
    struct SlBoundary {PFN_vkQueuePresentKHR queuePresent=&NativePresent;} _sl;
    DLSSG_Vk(){State::Instance().currentVkFG=this;}

    int GetDispatchIndex(UINT64& frame){frame=_frameCount;return 0;}
    TestResource* GetResource(FG_ResourceType type,int){return allResources || type==FG_ResourceType::Depth || type==FG_ResourceType::Velocity?&mv:nullptr;}
    bool HasResource(FG_ResourceType,int){return true;}
    UINT64 FrameCount()const{return _frameCount;}
    int GetInterpolatedFrameCount()const{return _framesToInterpolate;}
    bool SetConstants(int,UINT64,unsigned,unsigned,sl::FrameToken*& token){++constantsAccepted;StreamlineProxy::Invoke(duringConstants);token=&nativeToken;return true;}
    bool TagResources(int,const sl::FrameToken&);
    bool Dispatch();
    VkResult QueuePresent(VkQueue,const VkPresentInfoKHR*);
};
'''
    vk_source=(dlssg/'DLSSG_Vk.cpp').read_text()
    dispatch=function(vk_source,'bool DLSSG_Vk::Dispatch(')
    present=function(vk_source,'VkResult DLSSG_Vk::QueuePresent(')
    tags=function(vk_source,'bool DLSSG_Vk::TagResources(')
    body=r'''
static void AcquireAgain(){imageAcquired=waitSemaphoreSignalled=true;}
static void Run(const std::string& name) {
    State::Instance().activeFgNvngx=FGNvngxReplacement::Custom;
    DLSSG_Vk presenter;
    const VkSwapchainKHR chains[]={presenter._swapchain,reinterpret_cast<VkSwapchainKHR>(0x21)};
    const uint32_t indices[]={2,1};
    const VkSemaphore semaphores[]={reinterpret_cast<VkSemaphore>(0x30)};
    VkResult perResults[]={VK_NOT_READY,VK_NOT_READY,VK_NOT_READY};
    VkPresentInfoKHR info{VK_STRUCTURE_TYPE_PRESENT_INFO_KHR,nullptr,1,semaphores,1,chains,indices,perResults};
    expectedPresentInfo=&info;
    struct Report {
        const std::string& name;DLSSG_Vk& p;VkResult* results;
        ~Report(){std::cout<<"case="<<name<<" constants="<<p.constantsAccepted<<" tags="<<p.tagsAccepted
            <<" sdk_on="<<StreamlineProxy::sdkOn<<" accepted_generated="<<StreamlineProxy::acceptedCount
            <<" sdk_calls="<<StreamlineProxy::options.size()<<" pending_off="<<p._pendingDisable.load()
            <<" busy="<<p._optionsBusy.load()<<" native_presents="<<nativePresents
            <<" acquired="<<imageAcquired<<" semaphore_signalled="<<waitSemaphoreSignalled
            <<" tokens="<<StreamlineProxy::tokenCalls<<" markers="<<StreamlineProxy::markerCalls
            <<" sleeps="<<StreamlineProxy::sleepCalls<<" per_result="<<results[0]<<'\n';}
    } report{name,presenter,perResults};
    const auto present=[&]{return presenter.QueuePresent(testQueue,&info);};
    const auto warm=[&]{Check(presenter.Dispatch(),"healthy initial Dispatch rejected");};
    const auto blocked=[&](VkResult result){
        Check(result==VK_ERROR_UNKNOWN,"pre-enqueue failure must report allowed implementation error");
        Check(nativePresents==0 && imageAcquired && waitSemaphoreSignalled,
              "blocked Present consumed an acquired image or wait semaphore");
        if(info.pResults)for(uint32_t i=0;i<info.swapchainCount;++i)
            Check(perResults[i]==VK_ERROR_UNKNOWN,"blocked Present did not publish every pResults entry");
        Check(perResults[2]==VK_NOT_READY,"pResults write escaped swapchainCount");
        Check(!presenter._optionsBusy.load(),"admission gate leaked after rejection");
    };
    if(name=="healthy-2x-6x") {
        for(int generated=1;generated<=5;++generated) {
            AcquireAgain();Config::Instance()->FGDLSSGInterpolationCount=generated;warm();
            Check(StreamlineProxy::acceptedCount==unsigned(generated),"healthy multiplier not accepted");
            Check(presenter._framesToInterpolate==generated,"accepted multiplier was not published");
            Check(present()==VK_SUCCESS && perResults[0]==VK_SUCCESS,"healthy Vulkan native result changed");
            Check(!imageAcquired && !waitSemaphoreSignalled,"successful native Present was not reached");
            Check(!presenter._optionsBusy.load(),"successful presentation leaked admission gate");
        }
        Check(nativePresents==5 && StreamlineProxy::markerCalls==10 && StreamlineProxy::sleepCalls==5,
              "healthy presentation/marker count changed");
    } else if(name=="healthy-all-guide-tags") {
        presenter.allResources=true;warm();
        Check(presenter.tagsAccepted==4 && present()==VK_SUCCESS && nativePresents==1,
              "healthy depth/motion/hudless/UI tag set failed");
    } else if(name=="initial-on-rejected" || name=="reflex-rejected") {
        StreamlineProxy::refuseOn=name=="initial-on-rejected";
        StreamlineProxy::refuseReflex=name=="reflex-rejected";
        Check(!presenter.Dispatch(),"Dispatch accepted rejected On/Reflex configuration");
        Check(presenter.constantsAccepted==0 && presenter.tagsAccepted==0,"rejected configuration submitted frame data");
        Check(!StreamlineProxy::sdkOn,"partial configuration failed to disable SDK");
        Check(present()==VK_SUCCESS && perResults[0]==VK_SUCCESS,"acknowledged fallback should preserve native Present");
    } else if(name=="multiplier-change-rejected") {
        warm();Config::Instance()->FGDLSSGInterpolationCount=5;StreamlineProxy::refuseOn=true;
        Check(!presenter.Dispatch(),"Dispatch accepted rejected multiplier change");
        Check(presenter.constantsAccepted==1 && presenter.tagsAccepted==2,"rejected multiplier submitted frame data");
    } else if(name=="partial-on-and-off-rejected") {
        StreamlineProxy::refuseReflex=StreamlineProxy::refuseOff=true;
        Check(!presenter.Dispatch(),"Dispatch accepted partial On and failed Off");
        blocked(present());
        Check(StreamlineProxy::sdkOn && presenter._pendingDisable.load()!=0,"ambiguous SDK state was discarded");
    } else if(name=="healthy-accepted-off") {
        warm();presenter.Deactivate();
        Check(present()==VK_SUCCESS && nativePresents==1 && !StreamlineProxy::sdkOn,"accepted Off fallback failed");
        Check(StreamlineProxy::markerCalls==0 && StreamlineProxy::sleepCalls==0,"inactive fallback emitted FG markers");
    } else if(name=="off-rejected-blocks-native-present" || name=="off-rejected-null-results" || name=="off-rejected-all-results") {
        warm();StreamlineProxy::refuseOff=true;presenter.Deactivate();
        if(name=="off-rejected-null-results")info.pResults=nullptr;
        if(name=="off-rejected-all-results")info.swapchainCount=2;
        blocked(present());
    } else if(name=="off-retry-before-native-present") {
        warm();StreamlineProxy::refuseOff=true;presenter.Deactivate();
        StreamlineProxy::refuseOff=false;
        Check(present()==VK_SUCCESS && nativePresents==1 && !StreamlineProxy::sdkOn && presenter.DanielPresentSafe(),
              "pending Off was not accepted before native Present");
    } else if(name=="retry-after-rejection") {
        StreamlineProxy::refuseOn=true;presenter.Dispatch();StreamlineProxy::refuseOn=false;presenter.Activate();
        warm();Check(StreamlineProxy::acceptedCount==1 && presenter.constantsAccepted==1,
                     "rejected configuration was counted or recovery failed");
    } else if(name=="option-callback-retires-owner") {
        StreamlineProxy::duringOn=[&]{presenter.streamlineInputGeneration.Renew();};
        Check(!presenter.Dispatch() && presenter.constantsAccepted==0 && presenter.tagsAccepted==0,
              "retired option callback owner submitted frame data");
        Check(StreamlineProxy::options.size()==1,"retired Dispatch disabled its successor");
    } else if(name=="constants-callback-retires-owner") {
        presenter.duringConstants=[&]{presenter.streamlineInputGeneration.Renew();};
        Check(!presenter.Dispatch() && presenter.constantsAccepted==1 && presenter.tagsAccepted==0,
              "retired constants callback owner submitted tags");
    } else if(name=="constants-callback-options-changed" || name=="tags-callback-options-changed") {
        auto callback=[&]{DlssgOptions::MutationClock::Mutation changed;StreamlineProxy::acceptedCount=5;};
        if(name=="constants-callback-options-changed")presenter.duringConstants=callback;else StreamlineProxy::duringTag=callback;
        Check(!presenter.Dispatch(),"changed SDK options were accepted as the original Dispatch");
        Check(presenter.tagsAccepted==(name=="constants-callback-options-changed"?0u:1u),
              "invalidated SDK call submitted a later tag");
        Check(!StreamlineProxy::sdkOn && !presenter.IsActive(),"invalidated Dispatch left uncertain SDK state enabled");
        Check(present()==VK_SUCCESS && nativePresents==1 && !StreamlineProxy::sdkOn,
              "invalidated Dispatch did not allow an acknowledged Off fallback");
    } else if(name=="tag-callback-retires-owner" || name=="tag-callback-replaces-chain" || name=="tag-error-retires-owner") {
        StreamlineProxy::duringTag=[&]{
            if(name=="tag-callback-replaces-chain")presenter._swapchain=chains[1];else presenter.streamlineInputGeneration.Renew();
            if(name=="tag-error-retires-owner")StreamlineProxy::refuseTag=true;
        };
        Check(!presenter.Dispatch() && presenter.tagsAccepted==1,"retired tag callback owner submitted another resource");
        Check(StreamlineProxy::options.size()==1,"retired tag owner disabled its successor");
    } else if(name=="tag-rejected-disables") {
        StreamlineProxy::refuseTag=true;
        Check(!presenter.Dispatch() && presenter.tagsAccepted==1 && !StreamlineProxy::sdkOn,
              "rejected tag did not stop and disable the current frame");
        Check(StreamlineProxy::options.size()==2,"tag failure retried an already acknowledged Off");
        Check(present()==VK_SUCCESS && nativePresents==1 && !StreamlineProxy::sdkOn,
              "acknowledged tag failure prevented real-frame fallback");
    } else if(name=="token-deactivate-rejected" || name=="marker-deactivate-rejected") {
        warm();StreamlineProxy::refuseOff=true;
        auto callback=[&]{presenter.Deactivate();};
        if(name=="token-deactivate-rejected")StreamlineProxy::duringToken=callback;else StreamlineProxy::duringMarker=callback;
        blocked(present());
        Check(StreamlineProxy::markerCalls==(name=="token-deactivate-rejected"?0u:1u) && StreamlineProxy::sleepCalls==0,
              "rejected admission emitted dependent markers");
        StreamlineProxy::refuseOff=false;
        Check(present()==VK_SUCCESS && nativePresents==1 && !StreamlineProxy::sdkOn,
              "caller retry with original acquired image failed after acknowledged Off");
        Check(!presenter._optionsBusy.load(),"recovered presentation leaked gate");
    } else if(name=="token-generation-changed" || name=="marker-generation-changed" ||
              name=="token-provider-replaced" || name=="marker-chain-replaced" || name=="marker-global-options-changed") {
        warm();
        auto callback=[&]{
            if(name=="token-provider-replaced")State::Instance().currentVkFG=nullptr;
            else if(name=="marker-chain-replaced")presenter._swapchain=chains[1];
            else if(name=="marker-global-options-changed"){
                DlssgOptions::MutationClock::Mutation changed;
                StreamlineProxy::acceptedCount=5;
            }else presenter.streamlineInputGeneration.Renew();
        };
        if(name.starts_with("token-"))StreamlineProxy::duringToken=callback;else StreamlineProxy::duringMarker=callback;
        blocked(present());Check(StreamlineProxy::sleepCalls==0,"invalidated admission called sleep");
        if(name=="marker-global-options-changed"){
            Check(presenter._pendingDisable.load()!=0,"changed options did not retain required Off acknowledgement");
            Check(present()==VK_SUCCESS && nativePresents==1 && !StreamlineProxy::sdkOn,
                  "caller retry forwarded uncertain enabled SDK state");
        }
    } else if(name=="marker-on-reentry-refused") {
        warm();bool reentered=true;
        StreamlineProxy::duringMarker=[&]{Config::Instance()->FGDLSSGInterpolationCount=5;reentered=presenter.TrySetOptions(false);};
        Check(present()==VK_SUCCESS && nativePresents==1,"unchanged guarded native presentation failed");
        Check(!reentered && StreamlineProxy::acceptedCount==1,"On reentry changed settings while presentation was admitted");
        Check(!presenter._optionsBusy.load(),"healthy guarded presentation leaked gate");
    } else if(name=="token-nested-present-refused") {
        warm();VkResult nested=VK_SUCCESS;
        StreamlineProxy::duringToken=[&]{nested=present();};
        Check(present()==VK_SUCCESS && nativePresents==1 && nested==VK_ERROR_UNKNOWN,
              "token callback recursively consumed the same image/semaphore");
        Check(perResults[0]==VK_SUCCESS,"outer native result did not supersede nested failed attempt");
    } else if(name=="native-callback-deactivate") {
        warm();duringNative=[&]{presenter.Deactivate();};
        Check(present()==VK_SUCCESS && nativePresents==1 && perResults[0]==VK_SUCCESS,
              "post-forward callback fabricated a different native result");
        Check(!imageAcquired && !waitSemaphoreSignalled,"native result ownership was not preserved");
        Check(StreamlineProxy::markerCalls==1 && StreamlineProxy::sleepCalls==0,
              "retired post-present callback reused token or emitted sleep");
        Check(!presenter._optionsBusy.load(),"post-forward callback leaked gate");
        AcquireAgain();Check(present()==VK_SUCCESS && nativePresents==2 && !StreamlineProxy::sdkOn,
                             "next acquired image failed after pending disable retry");
    } else if(name=="off-callback-retires-owner") {
        warm();StreamlineProxy::refuseOff=true;presenter.Deactivate();StreamlineProxy::refuseOff=false;
        StreamlineProxy::duringOff=[&]{presenter.streamlineInputGeneration.Renew();};
        blocked(present());Check(StreamlineProxy::tokenCalls==0,"retired prepare callback obtained a token");
    } else if(name=="end-marker-callback-retires-owner") {
        warm();
        StreamlineProxy::duringMarker=[&]{
            StreamlineProxy::duringMarker=[&]{presenter.streamlineInputGeneration.Renew();};
        };
        Check(present()==VK_SUCCESS && perResults[0]==VK_SUCCESS && nativePresents==1,
              "post-present marker callback changed native result");
        Check(StreamlineProxy::markerCalls==2 && StreamlineProxy::sleepCalls==0,
              "retired end-marker callback reused borrowed frame token for sleep");
        Check(!presenter._optionsBusy.load(),"end-marker invalidation leaked gate");
    } else if(name=="busy-options-blocks-present" || name=="busy-options-blocks-dispatch") {
        std::promise<void> entered,release;
        auto ready=entered.get_future();auto resume=release.get_future();
        StreamlineProxy::duringOn=[&]{entered.set_value();resume.wait();};
        bool configured=false;
        std::thread setter([&]{configured=presenter.TrySetOptions(false);});
        ready.wait();
        // Always release/join before assertions so a real regression cannot
        // strand the SDK setter or terminate while std::thread is joinable.
        const bool dispatchCase=name=="busy-options-blocks-dispatch";
        bool dispatched=false;VkResult presented=VK_NOT_READY;
        if(dispatchCase)dispatched=presenter.Dispatch();else presented=present();
        const auto nativesBeforeRelease=nativePresents;
        const bool imageBeforeRelease=imageAcquired,waitBeforeRelease=waitSemaphoreSignalled;
        release.set_value();setter.join();
        Check(nativesBeforeRelease==0 && imageBeforeRelease && waitBeforeRelease,
              "busy SDK options allowed native presentation");
        if(dispatchCase) {
            Check(!dispatched && presenter.constantsAccepted==0 && presenter.tagsAccepted==0 && !configured,
                  "busy options admitted Dispatch or lost its pending disable");
        } else Check(presented==VK_ERROR_UNKNOWN && perResults[0]==VK_ERROR_UNKNOWN && configured,
                     "busy options did not reject only the current Present attempt");
        Check(!presenter._optionsBusy.load(),"real SDK setter failed to release gate");
        Check(present()==VK_SUCCESS && nativePresents==1,"retry after real SDK setter completion failed");
        if(dispatchCase)Check(!StreamlineProxy::sdkOn,"busy Dispatch failed to retry pending disable");
    } else if(name=="native-suboptimal-passthrough" || name=="native-out-of-date-passthrough") {
        warm();nativeResult=nativePerResult=name=="native-suboptimal-passthrough"?VK_SUBOPTIMAL_KHR:VK_ERROR_OUT_OF_DATE_KHR;
        Check(present()==nativeResult && perResults[0]==nativePerResult && nativePresents==1,
              "real native result or pResults was rewritten");
        Check(!imageAcquired && !waitSemaphoreSignalled,"real presentation-engine rejection lost queued wait ownership");
        Check(!presenter._optionsBusy.load(),"native error result leaked gate");
    } else if(name=="healthy-token-error-unmarked" || name=="healthy-null-token-unmarked") {
        warm();StreamlineProxy::refuseToken=name=="healthy-token-error-unmarked";StreamlineProxy::nullToken=!StreamlineProxy::refuseToken;
        Check(present()==VK_SUCCESS && nativePresents==1,"optional marker token failure blocked healthy SDK presentation");
        Check(StreamlineProxy::markerCalls==0 && StreamlineProxy::sleepCalls==0,"invalid marker token was dereferenced");
    } else throw std::runtime_error("unknown case");
}
int main(int argc,char**argv){try{if(argc!=2)return 2;Run(argv[1]);return 0;}catch(const std::exception&e){std::cerr<<e.what()<<'\n';return 1;}}

'''
    source=out/'native_vk_options.cpp'
    source.write_text(boundary+runtime+provider+fixture+common+'\n'+dispatch+'\n'+present+'\n'+tags+'\n'+body)
    binary=out/'native_vk_options'
    command=['g++','-std=c++20','-O1','-g','-Wall','-Wextra','-Werror','-Wno-unused-parameter',
             '-fsanitize=address,undefined','-fno-sanitize-recover=all','-fno-omit-frame-pointer','-fno-pie','-no-pie','-pthread',
             '-I'+str(repo),'-I'+str(repo/'OptiScaler'),'-I'+str(repo/'external/nvngx_dlss_sdk'),'-I'+str(repo/'external/streamline'),'-I'+str(repo/'external/vulkan/include'),str(source),'-o',str(binary)]
    compiled=subprocess.run(command,capture_output=True,text=True)
    (out/'compile.log').write_text(compiled.stdout+compiled.stderr)
    records=[]
    cases=['healthy-2x-6x', 'initial-on-rejected', 'multiplier-change-rejected', 'reflex-rejected', 'partial-on-and-off-rejected', 'healthy-accepted-off', 'off-rejected-blocks-native-present', 'off-rejected-null-results', 'off-rejected-all-results', 'off-retry-before-native-present', 'retry-after-rejection', 'option-callback-retires-owner', 'constants-callback-retires-owner', 'token-deactivate-rejected', 'marker-deactivate-rejected', 'token-generation-changed', 'marker-generation-changed', 'token-provider-replaced', 'marker-chain-replaced', 'marker-global-options-changed', 'marker-on-reentry-refused', 'token-nested-present-refused', 'native-callback-deactivate', 'native-suboptimal-passthrough', 'native-out-of-date-passthrough', 'healthy-token-error-unmarked', 'healthy-null-token-unmarked', 'off-callback-retires-owner', 'end-marker-callback-retires-owner', 'busy-options-blocks-present', 'busy-options-blocks-dispatch', 'constants-callback-options-changed', 'tags-callback-options-changed', 'tag-callback-retires-owner', 'tag-callback-replaces-chain', 'tag-rejected-disables', 'tag-error-retires-owner', 'healthy-all-guide-tags']
    if compiled.returncode:
        print(compiled.stderr)
    else:
        for case in cases:
            run=subprocess.run([str(binary),case],capture_output=True,text=True,timeout=20,
                               env={**os.environ,'ASAN_OPTIONS':'detect_leaks=0','LSAN_OPTIONS':'detect_leaks=0'})
            row=dict(case=case,exit_code=run.returncode,output=run.stdout+run.stderr)
            records.append(row)
            (out/(case+'.log')).write_text(row['output'])
            print(case,run.returncode,row['output'].strip(),flush=True)
    paths=[dlssg/'DLSSG_Common.cpp',dlssg/'DLSSG_Common.h',dlssg/'DLSSG_Vk.cpp',repo/'OptiScaler/hooks/Vulkan_Hooks.cpp',
           repo/'external/streamline/sl_dlss_g.h',repo/'external/streamline/sl_core_api.h',repo/'external/streamline/sl_core_types.h']
    registry=repo/'external/vulkan/registry/vk.xml'
    command_contract=next(c for c in ET.parse(registry).getroot().findall('./commands/command') if c.findtext('./proto/name')=='vkQueuePresentKHR')
    paths.append(registry)
    report=dict(vulkan_queue_present_registry=command_contract.attrib,compile_exit_code=compiled.returncode,command=command,cases=records,
        commit=subprocess.check_output(['git','rev-parse','HEAD'],cwd=repo,text=True).strip(),
        production_sha256={str(x.relative_to(repo)):hashlib.sha256(x.read_bytes()).hexdigest() for x in paths},
        extracted_sha256={'dispatch':hashlib.sha256(dispatch.encode()).hexdigest(),'present':hashlib.sha256(present.encode()).hexdigest(),'common':hashlib.sha256(common.encode()).hexdigest(),'tags':hashlib.sha256(tags.encode()).hexdigest()},
        windows_executed=False,gpu_executed=False,real_host_executed=False,
        scope='Unmodified complete Common option bodies + complete native ANR Vulkan Dispatch, TagResources and QueuePresent. Native provider selection is Custom (production value 5, the ANR replacement route). Runtime/NGX support fixture is not initialized. SDK exported calls, Vulkan queuePresent, resource-ready selection, pause-time progression and SetConstants are controlled boundaries; each SetTagForFrame call is an external boundary around the real TagResources body. Vulkan types come from the local SDK. The acquisition/semaphore ledger observes whether the production native call occurred; it is not a driver simulation or a guarantee that a game retries after VK_ERROR_UNKNOWN. Native Windows/GPU/private Daniel host execution is not claimed.')
    (out/'results.json').write_text(json.dumps(report,indent=2)+'\n')
    return int(bool(compiled.returncode) or any(x['exit_code'] for x in records))

if __name__=='__main__':raise SystemExit(main())
