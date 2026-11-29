#!/usr/bin/env python3
"""Run production DLSSG observation across adversarial owner Present intervals.

The meter header, observer body, mutex, hook ownership gates, probe branch and
recursion wrappers are production code. Only Windows/SDK/time/log interfaces
and work unrelated to this telemetry boundary are replaced. A no-op scope
adapter lets the original implementation compile and fail behaviorally.
No Streamline DLL, Windows game, GPU work or physical display FPS is measured.
"""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--repo', type=Path, default=Path(__file__).resolve().parents[1])
parser.add_argument('--out', type=Path, required=True)
parser.add_argument('--case', action='append', dest='selected')
args = parser.parse_args()
root, out = args.repo.resolve(), args.out.resolve()
out.mkdir(parents=True, exist_ok=False)

def block(text, marker):
    start = text.index(marker)
    end = text.index('{', start) + 1
    depth = 1
    while depth:
        depth += (text[end] == '{') - (text[end] == '}')
        end += 1
    return text[start:end]

hooks = (root/'OptiScaler/hooks/FG_Hooks.cpp').read_text()
start_present = hooks.index('HRESULT FGHooks::FGPresent(')
present_entry = hooks[hooks.index('    auto* xefgOwner = ', start_present):
                      hooks.index('    const bool probe = ', start_present)]
common = (root/'OptiScaler/framegen/dlssg/DLSSG_Common.cpp').read_text()
common_h = (root/'OptiScaler/framegen/dlssg/DLSSG_Common.h').read_text()
owned = (root/'OptiScaler/OwnedMutex.h').read_text()
scoped = 'BeginPresentObservation' in common_h
declaration = common_h[common_h.index('    void ObservePresent('):]
declaration = declaration[:declaration.index(';')+1]
begin = ''
if scoped:
    begin = block(common_h, '    PresentedRate::PresentScope BeginPresentObservation(')
boundary = ''
boundary_end = ''
if '    auto* dlssgObservationOwner' in hooks:
    start = hooks.index('    auto* dlssgObservationOwner')
    boundary = hooks[start:hooks.index('    HRESULT result;', start)]
    end = hooks.index('    dlssgPresentObservation.End();', start)
    boundary_end = hooks[end:hooks.index('\n', end)]
fragments = {
    'observer': block(common, 'void DLSSG_Common::ObservePresent('),
    'declaration': declaration,
    'begin_method': begin,
    'interval_begin': boundary,
    'interval_end': boundary_end,
    'lock': block(hooks, '    if (willPresent && fg != nullptr && fg->IsActive() && !fg->IsPaused() &&\n        config->FGUseMutexForSwapchain'),
    'gate': block(hooks, '    if (state.activeFgOutput == FGOutput::DLSSG && finalImageOwned'),
    'unlock': hooks[hooks.index('    frameLock.Release();'):hooks.index('    // End/Sleep')],
    'probe': block(hooks, '    if ((Flags & DXGI_PRESENT_TEST) != 0)'),
    'present_entry': present_entry,
    'nested': block(hooks,'template<class Forward>\nstatic HRESULT ForwardNestedPresent('),
    'wrapper': block(hooks, 'HRESULT FGHooks::hkFGPresent('),
    'wrapper1': block(hooks, 'HRESULT FGHooks::hkFGPresent1('),
    'mutex': block(owned, 'class OwnedMutex')+';',
}
fragments['daniel_health'] = ''
if 'bool DLSSG_Common::ApplyOptions(' in common:
    fragments['daniel_health'] = block(common, 'bool DLSSG_Common::ApplyOptions(')+'\n'
if 'bool DLSSG_Common::PrepareDanielPresentation()' in common:
    fragments['daniel_health'] += '\n'.join(block(common, signature) for signature in [
        'bool DLSSG_Common::DisableInterpolation(',
        'bool DLSSG_Common::DanielInterpolationBlocked()',
        'bool DLSSG_Common::DanielPresentSafe()',
        'bool DLSSG_Common::CanObservePresentedRate()',
        'bool DLSSG_Common::PrepareDanielPresentation()'])
code = r'''
#include "tests/fg_lifecycle_boundary103.h"
#include <atomic>
#include <framegen/dlssg/GuideFormatState.h>
#include <framegen/dlssg/DLSSGStateQuery103.h>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <condition_variable>
#include <functional>
#include <limits>
#include <mutex>
#include <shared_mutex>
#include <string>
#include <thread>
#include <utility>
#include <vector>
#include <format>
#if __has_include(<framegen/nvngx/DanielEvaluationHealth.h>)
#include <framegen/nvngx/DanielEvaluationHealth.h>
#endif
#include <framegen/dlssg/PresentedRate.h>
#include <framegen/xefg/XeFGPresentObservation.h>
#include <telemetry/FrameDropTrace.h>
#include <hooks/PresentRecursion.h>
#include <sl_dlss_g.h>
#include <sl_reflex.h>
#if __has_include(<framegen/dlssg/DanielOptionsCache.h>)
#include <framegen/dlssg/DanielOptionsCache.h>
#define LMV_OPTIONS_CACHE_S7 1
#endif

namespace DanielRuntime::Gpu {bool HasCompletedOutput(){return true;}}
namespace DanielRuntime {void SetProviderStatus(const std::string&) {}}
struct ScopedOptiScalerReflex {};
namespace ReflexHooks {bool gameIsSendingMarkers(){return false;}}
void Require(bool ok,const char* why){if(!ok){std::fprintf(stderr,"FAIL %s\n",why);std::exit(1);}}
std::atomic<unsigned> logs{0};
thread_local std::function<void()> duringLog;
template<class... Args>void Log(Args&&...){++logs;if(duringLog){auto run=std::exchange(duringLog,{});run();}}
#define LOG_INFO(...) Log(__VA_ARGS__)
#define LOG_ERROR(...) ((void)0)
#define LOG_WARN(...) ((void)0)
#define LOG_TRACE(...) ((void)0)
// @mutex@
namespace Util { thread_local double now=0; double MillisecondsNow(){return now;} }
struct FakeSdk {
    static inline std::atomic<unsigned> latest{1},queries{0},presents{0};
    static inline thread_local std::function<void()> duringGet,duringPresent,afterPresent;
    static inline thread_local bool apiOk=true,statusOk=true,available=true;
    static inline thread_local unsigned nextCount=2;
    static inline thread_local int result=0;
    static sl::Result Get(const sl::ViewportHandle&,sl::DLSSGState& state,const sl::DLSSGOptions* options){
        Require(options==nullptr,"telemetry query must not request VRAM estimation");
        ++queries;
        if(duringGet){auto run=std::exchange(duringGet,{});run();}
        state.status=statusOk?sl::DLSSGStatus::eOk:sl::DLSSGStatus::eFailCommonConstantsInvalid;
        state.numFramesActuallyPresented=latest.load();
        return apiOk?sl::Result::eOk:sl::Result::eErrorFeatureMissing;
    }
};
struct StreamlineProxy {
    static auto DLSSGGetState(){return FakeSdk::available?&FakeSdk::Get:nullptr;}
    static auto DLSSGSetOptions(){return +[](const sl::ViewportHandle&,const sl::DLSSGOptions&){return sl::Result::eOk;};}
    static auto ReflexSetOptions(){return +[](const sl::ReflexOptions&){return sl::Result::eOk;};}
};
struct IFGFeature {
    int _framesToInterpolate=1;
    OwnedMutex Mutex;
    virtual ~IFGFeature()=default;
    bool _isActive=true,paused=false,_waitingNewFrameData=false;
    bool IsActive()const{return _isActive;}
    bool IsPaused()const{return paused;}
};
enum class FGOutput{DLSSG,XeFG,FSRFG};
enum class FGNvngxReplacement{None,Daniel,Custom};
struct State {struct SL {template<class T>void modernSkipPresent(T*){assert(false && "DLSSG must not expire XeFG input");}} slFGInputs;FGOutput activeFgOutput=FGOutput::DLSSG;FGNvngxReplacement activeFgNvngx=FGNvngxReplacement::None;std::string activeFgNvngxCustom;int dlssgDetectedInterpolationCount=0;IFGFeature* currentFG;void* currentFGSwapchain;static State& Instance();} state;
State& State::Instance(){return state;}
struct DLSSG_Common:IFGFeature {
    sl::ViewportHandle _viewport{0};
    PresentedRate _presentedRate;
    // Input ownership is an independent boundary in this telemetry fixture;
    // actual tag/Present/fence joins run in test_ifg_copy_consumers103.py.
    void BeginInputPresent103(std::uint64_t) {}
    bool NeedsInputPresent103(std::uint64_t) const { return false; }
    void CaptureInputPresent103(std::uint64_t, const sl::DLSSGState&) {}
    void EndInputPresent103(std::uint64_t, bool) {}

    std::atomic<bool> _danielOffConfirmed{false};
    std::atomic<bool> _optionsBusy{false};
    std::atomic<unsigned> _pendingDisable{0};
#ifdef LMV_OPTIONS_CACHE_S7
    DlssgOptions::DanielCache _danielOptionsCache;
#endif

    int _framesToInterpolate = -1;
    GuideFormatState _guideFormat;
    bool ApplyOptions(const sl::DLSSGOptions&,bool,uint64_t=0,const DlssgOptions::IdleShutdown* = nullptr);
    bool DisableInterpolation(bool);bool PrepareDanielPresentation();
    bool DanielInterpolationBlocked()const;bool DanielPresentSafe()const;bool CanObservePresentedRate()const;
    // @declaration@
    // @begin_method@
};
// This fixture exercises observation intervals; the format guard has its own
// production-body tests in test_anr_guide_hold.py --format-review.
struct DLSSG_Dx12:DLSSG_Common{
    template<class Forward> HRESULT ForwardWithGuideSafety(Forward forward,bool=true,GuideFormatState::NativeMask* = nullptr){return forward();}
};
// @daniel_health@
// @observer@
struct Setting {bool value=true;bool value_or_default()const{return value;}};
struct Config {Setting FGUseMutexForSwapchain,ShowFps;} configObject;
using UINT=unsigned;using IDXGISwapChain=void;using IDXGISwapChain1=void;
static std::uintptr_t FGSwapchainIdentity(void* source){return reinterpret_cast<std::uintptr_t>(source);}
// This suite isolates interval attribution; the actual ownership and format
// admission helper is covered by test_anr_guide_hold --format-review.
template<class Forward> HRESULT ForwardDlssgDisplay(IDXGISwapChain*,Forward forward,const void* = nullptr,bool=false){return forward();}
struct DXGI_PRESENT_PARAMETERS{};
constexpr int S_OK=0;constexpr unsigned DXGI_PRESENT_TEST=1;
HRESULT o_FGSCPresent(IDXGISwapChain*,UINT,UINT flags){
    if(flags&DXGI_PRESENT_TEST)return S_OK;
    ++FakeSdk::presents;
    if(FakeSdk::duringPresent){auto run=std::exchange(FakeSdk::duringPresent,{});run();}
    else if(FakeSdk::result==S_OK)FakeSdk::latest=FakeSdk::nextCount;
    return FakeSdk::result;
}
HRESULT o_FGSCPresent1(IDXGISwapChain1* p,UINT interval,UINT flags,const DXGI_PRESENT_PARAMETERS*){return o_FGSCPresent(p,interval,flags);}
struct FGHooks {
    static HRESULT hkFGPresent(IDXGISwapChain*,UINT,UINT);
    static HRESULT hkFGPresent1(IDXGISwapChain1*,UINT,UINT,const DXGI_PRESENT_PARAMETERS*);
    static HRESULT FGPresent(IDXGISwapChain*,UINT,UINT,const DXGI_PRESENT_PARAMETERS*);
};
constexpr unsigned DXGI_PRESENT_DO_NOT_WAIT=8;constexpr int DXGI_ERROR_WAS_STILL_DRAWING=-14;
struct XeFG_Dx12 : IFGFeature {
    struct PresentSource{bool foreign=false;explicit operator bool()const{std::abort();}}; PresentSource QualifyPresentSource(void*){std::abort();}
    xefg::NativePresentKey NativeKey(PresentSource)const{std::abort();}
    // This DLSSG interval fixture does not register a vendor SDK entry.
    xefg::NativePresentKey SdkPresentKey(void*)const{return {};}
    bool IsSdkPresentEntry(void*,const PresentSource&,const xefg::NativePresentKey&)const{return false;}
    xefg::PresentObservation* Observation(){std::abort();} xefg::GenerationAccess* GenerationAccess(){std::abort();}
    bool PresentSafe(bool)const{std::abort();}
};
// @nested@
// @wrapper@
// @wrapper1@
HRESULT FGHooks::FGPresent(IDXGISwapChain* This,UINT SyncInterval,UINT Flags,const DXGI_PRESENT_PARAMETERS* pPresentParameters){
    // @present_entry@
    // @probe@
    bool willPresent=true;
    IFGFeature* fg=state.currentFG;LmvEvidence::PresentMutexLease<IFGFeature> guideLock, frameLock;
    auto* config=&configObject;
    // @lock@
    const auto finalImageChain=state.currentFGSwapchain;
    const bool finalImageOwned=This==finalImageChain;
    // @interval_begin@
    HRESULT result=pPresentParameters?o_FGSCPresent1(This,SyncInterval,Flags,pPresentParameters):o_FGSCPresent(This,SyncInterval,Flags);
    // This scheduler seam is after the SDK call actually returned; it proves
    // the telemetry gap without requiring concurrent SDK execution.
    if(FakeSdk::afterPresent){auto run=std::exchange(FakeSdk::afterPresent,{});run();}
    // @gate@
    // @interval_end@
    // @unlock@
    return result;
}
void Present(DLSSG_Dx12& fg,double now,unsigned count=2,int hr=0){
    Util::now=now;FakeSdk::nextCount=count;FakeSdk::result=hr;
    Require(FGHooks::hkFGPresent(&fg,0,0)==hr,"original Present return must remain unchanged");
}
void Bind(DLSSG_Dx12& fg){state.currentFG=&fg;state.currentFGSwapchain=&fg;}
void Rate(DLSSG_Dx12& fg,double now,double expected){
    auto v=fg._presentedRate.Fps(now);
    if(!v||*v!=expected){std::fprintf(stderr,"FAIL expected rate %.3f got %.3f\n",expected,v.value_or(-1));std::exit(1);}
}
void Recover(DLSSG_Dx12& fg,double now){
    Present(fg,now,7);Require(!fg._presentedRate.Fps(now),"first result after uncertainty must drain a baseline");
    Present(fg,now+200,2);Rate(fg,now+200,10);
}
struct Stages {
    std::mutex mutex;std::condition_variable cv;unsigned stage=0;
    void Wait(unsigned want){std::unique_lock lock(mutex);cv.wait(lock,[&]{return stage>=want;});}
    void Set(unsigned next){{std::lock_guard lock(mutex);stage=next;}cv.notify_all();}
};
struct LegacyScope {void End()noexcept{}};
template<class Meter>auto Begin(Meter& meter){
    if constexpr(requires{meter.BeginPresent();})return meter.BeginPresent();
    else return LegacyScope{};
}
template<class Meter,class Scope,class Query>bool Observe(Meter& meter,Scope& scope,double now,Query query){
    if constexpr(requires{meter.Observe(now,query,nullptr,&scope);})return meter.Observe(now,query,nullptr,&scope);
    else return meter.Observe(now,query);
}
int main(int argc,char**argv){
    Require(argc==2,"case argument required");std::string name=argv[1];
    // These schedules deliberately overlap two outer Presents; exercise the
    // supported no-swapchain-mutex configuration for those cases.
    if(name.find("overlap")!=std::string::npos || name=="logger-serial-present")
        configObject.FGUseMutexForSwapchain.value=false;
    DLSSG_Dx12 fg;Bind(fg);Present(fg,0,1);
    if(name=="steady-packets"){
        for(int window=0;window<2500;++window){
            for(int i=1;i<=20;++i)Present(fg,window*200+i*10,i%2?2:1);
            Rate(fg,(window+1)*200,150);
        }
        Require(FakeSdk::queries==50001,"one query per serial successful owner Present");
        auto before=FakeSdk::queries.load();for(int i=0;i<100000;++i)fg._presentedRate.Sample(500000);
        Require(FakeSdk::queries==before,"cached readers may not query SDK");
    }else if(name=="late-query-overlap"||name=="triple-overlap"){
        Stages schedule;
        std::thread a([&]{FakeSdk::afterPresent=[&]{schedule.Set(1);schedule.Wait(2);Util::now=200;};Present(fg,10,2);});
        schedule.Wait(1);Present(fg,100,3);
        if(name=="triple-overlap")Present(fg,150,4);
        schedule.Set(2);a.join();
        auto sample=fg._presentedRate.Sample(200);
        std::printf("overlap result known=%d frames=%llu fps=%.3f\n",bool(sample.fps),(unsigned long long)sample.windowFrames,sample.fps.value_or(-1));
        Require(!sample.fps,"overlapping owner Presents cannot publish the latest packet twice");
        Require(FakeSdk::queries==1,"already-invalid interval must not consume an SDK packet");
        Recover(fg,210);
    }else if(name=="overlap-before-first-return"){
        Stages schedule;
        std::thread b;
        FakeSdk::duringPresent=[&]{
            FakeSdk::latest=2;
            b=std::thread([&]{FakeSdk::duringPresent=[&]{schedule.Set(1);schedule.Wait(2);FakeSdk::latest=3;};Present(fg,100,3);});
            schedule.Wait(1);
        };
        Present(fg,200,2);schedule.Set(2);b.join();
        Require(!fg._presentedRate.Fps(200),"first completion is uncertain while another Present is in flight");
        Require(FakeSdk::queries==1,"both overlapping intervals must skip unassignable query");Recover(fg,210);
    }else if(name=="reset-before-query"){
        FakeSdk::duringPresent=[&]{FakeSdk::latest=4;fg._presentedRate.Reset();};
        Present(fg,200,4);
        Require(FakeSdk::queries==1,"old Present epoch must be rejected before SDK query");
        Require(!fg._presentedRate.Fps(200),"reset old epoch must remain unknown");Recover(fg,210);
    }else if(name=="reset-during-query"){
        FakeSdk::duringGet=[&]{fg._presentedRate.Reset();};Present(fg,200,4);
        Require(!fg._presentedRate.Fps(200),"query callback reset must discard in-flight result");Recover(fg,210);
    }else if(name=="overlap-during-query"){
        Stages schedule;
        std::thread a([&]{FakeSdk::duringGet=[&]{schedule.Set(1);schedule.Wait(2);};Present(fg,200,2);});
        schedule.Wait(1);Present(fg,210,3);schedule.Set(2);a.join();
        Require(!fg._presentedRate.Fps(210),"Present begun during SDK query must invalidate in-flight result");
        Require(FakeSdk::queries==2,"overlapping interval must not issue second query");Recover(fg,220);
    }else if(name=="failed-present-cleanup"){
        Present(fg,200,2);Rate(fg,200,10);auto calls=FakeSdk::queries.load();
        Present(fg,210,2,1);Require(FakeSdk::queries==calls,"failed Present cannot query SDK");
        Require(!fg._presentedRate.Fps(210),"failed Present clears old evidence");Recover(fg,220);
    }else if(name=="abandoned-scope"){
        Present(fg,200,2);Rate(fg,200,10);
        try{auto abandoned=Begin(fg._presentedRate);throw 1;}catch(int){}
        Require(!fg._presentedRate.Fps(200),"unobserved interval cleanup must invalidate old evidence");Recover(fg,210);
    }else if(name=="completed-scope-reuse"){
        auto scope=Begin(fg._presentedRate);unsigned queries=0;
        Require(Observe(fg._presentedRate,scope,200,[&]()->std::optional<std::uint32_t>{++queries;return 2;}),"valid first scope observation");
        auto again=Observe(fg._presentedRate,scope,210,[&]()->std::optional<std::uint32_t>{++queries;return 3;});
        Require(!again&&queries==1,"one Present scope cannot consume two SDK packets");scope.End();
    }else if(name=="reset-with-outstanding"){
        auto a=Begin(fg._presentedRate);fg._presentedRate.Reset();unsigned queries=0;
        {auto b=Begin(fg._presentedRate);
         Require(!Observe(fg._presentedRate,b,200,[&]()->std::optional<std::uint32_t>{++queries;return 2;}),"reset must retain outstanding A when B arrives");}
        {auto c=Begin(fg._presentedRate);
         Require(!Observe(fg._presentedRate,c,400,[&]()->std::optional<std::uint32_t>{++queries;return 3;}),"C remains uncertain until outstanding A retires");}
        Require(queries==0&&!fg._presentedRate.Fps(400),"no new baseline while old invalid interval remains active");
        a.End();Recover(fg,410);
    }else if(name=="overlap-clears-at-entry"){
        Present(fg,200,2);Rate(fg,200,10);
        auto a=Begin(fg._presentedRate);auto b=Begin(fg._presentedRate);
        Require(!fg._presentedRate.Fps(200),"second Begin must immediately clear old published FPS");
        b.End();a.End();Recover(fg,210);
    }else if(name=="scope-move-cleanup"){
        auto a=Begin(fg._presentedRate);auto b=std::move(a);a.End();a.End();
        Require(Observe(fg._presentedRate,b,200,[]()->std::optional<std::uint32_t>{return 2;}),"moved scope retains exactly one owner");
        b.End();b.End();Rate(fg,200,10);Present(fg,210,2);Present(fg,400,2);Rate(fg,400,20);
    }else if(name=="ownership-changed-cleanup"){
        Present(fg,200,2);Rate(fg,200,10);DLSSG_Dx12 replacement;
        const auto calls=FakeSdk::queries.load();
        FakeSdk::duringPresent=[&]{Bind(replacement);};Present(fg,210,2);
        Bind(fg);
        Require(FakeSdk::queries==calls,"changed owner cannot query former owner's packet");
        Require(!fg._presentedRate.Fps(210),"skipped post gate must retire and invalidate original scope");Recover(fg,220);
    }else if(name=="probe-and-nested"){
        const auto calls=FakeSdk::queries.load();Util::now=100;
        Require(FGHooks::hkFGPresent(&fg,0,DXGI_PRESENT_TEST)==S_OK,"probe forwarded");
        DXGI_PRESENT_PARAMETERS parameters;
        Require(FGHooks::hkFGPresent1(&fg,0,DXGI_PRESENT_TEST,&parameters)==S_OK,"Present1 probe forwarded");
        Require(FakeSdk::queries==calls,"probes must not open/count intervals");
        FakeSdk::duringPresent=[&]{FGHooks::hkFGPresent1(&fg,0,0,&parameters);};
        Present(fg,200,2);Rate(fg,200,10);
        Require(FakeSdk::queries==calls+1,"nested wrapper forwards without a duplicate SDK query");
    }else if(name=="failure-backoff"){
        for(int kind=0;kind<3;++kind){
            const double start=1000+kind*2000.;
            if(kind==0)FakeSdk::apiOk=false;
            if(kind==1)FakeSdk::statusOk=false;
            if(kind==2)FakeSdk::available=false;
            Present(fg,start);auto calls=FakeSdk::queries.load();
            for(int i=1;i<200;++i)Present(fg,start+i);
            Require(FakeSdk::queries==calls,"failed query backoff remains 200ms");
            FakeSdk::apiOk=FakeSdk::statusOk=FakeSdk::available=true;
            Recover(fg,start+200);
        }
    }else if(name=="failure-backoff-overlap"||name=="failure-backoff-overlap-clock"){
        FakeSdk::apiOk=false;Present(fg,1000,2);const auto calls=FakeSdk::queries.load();
        Stages schedule;
        std::thread a([&]{FakeSdk::afterPresent=[&]{schedule.Set(1);schedule.Wait(2);};Present(fg,1001,2);});
        schedule.Wait(1);Present(fg,1002,3);schedule.Set(2);a.join();
        Present(fg,1010,2);
        Require(FakeSdk::queries==calls,"concurrency invalidation must not erase an existing 200ms failure backoff");
        FakeSdk::apiOk=true;
        if(name=="failure-backoff-overlap-clock"){
            Recover(fg,900);Require(FakeSdk::queries==calls+2,"clock reversal must reset the retained deadline and recover");
        }else Recover(fg,1200);
    }else if(name=="logger-reentry"){
        Util::now=2000;const auto count=logs.load();
        duringLog=[&]{auto sample=fg._presentedRate.Sample(Util::now);fg._presentedRate.Reset();};
        Present(fg,2000,2);Require(logs==count+1,"report callback must finish without holding meter mutex");
        Require(!fg._presentedRate.Fps(2000),"logger reset invalidates published evidence");Recover(fg,2010);
    }else if(name=="logger-serial-present"){
        const auto calls=FakeSdk::queries.load(),reports=logs.load();
        duringLog=[&]{std::thread next([&]{Present(fg,2200,3);});next.join();};
        Present(fg,2000,2);
        Require(FakeSdk::queries==calls+2,"Present begun after prior query completed must query even while prior logger runs");
        Require(logs==reports+1,"logger reentry still shares report reservation");Rate(fg,2200,15);
    }else if(name=="threaded-reset-stress"){
        for(int n=0;n<512;++n){
            Stages schedule;const double at=1000+n*1000.;
            std::thread a([&]{FakeSdk::duringGet=[&]{schedule.Set(1);schedule.Wait(2);};Present(fg,at,2);});
            schedule.Wait(1);fg._presentedRate.Reset();schedule.Set(2);a.join();
            Require(!fg._presentedRate.Fps(at),"threaded reset rejects stale callback");Recover(fg,at+10);
        }
    }else Require(false,"unknown case");
    std::printf("PASS %s sdkQueries=%u originalPresents=%u reports=%u\n",name.c_str(),FakeSdk::queries.load(),FakeSdk::presents.load(),logs.load());
}
'''
if 'const DlssgOptions::IdleShutdown* idleShutdown' not in common:
    code = code.replace(',const DlssgOptions::IdleShutdown* = nullptr', '')
for key, value in fragments.items():
    code = code.replace('// @'+key+'@', value)
unit, binary = out/'present_intervals.cpp', out/'present_intervals'
unit.write_text(code)
command = ['c++','-include',str(root/'tests/host_progress_boundary_stub.h'),'-std=c++20','-O1','-ffast-math','-pthread','-fsanitize=undefined',
           '-fno-sanitize-recover=all','-I'+str(root),'-I'+str(root/'OptiScaler'),'-I'+str(root/'external/streamline'),
           '-I'+str(root/'external/nvngx_dlss_sdk'),str(unit),'-o',str(binary)]
build = subprocess.run(command,capture_output=True,text=True)
(out/'compile.log').write_text(build.stdout+build.stderr)
cases = args.selected or ['steady-packets','late-query-overlap','triple-overlap','overlap-before-first-return',
    'reset-before-query','reset-during-query','overlap-during-query','failed-present-cleanup','abandoned-scope',
    'completed-scope-reuse','reset-with-outstanding','overlap-clears-at-entry','scope-move-cleanup','ownership-changed-cleanup',
    'probe-and-nested','failure-backoff','failure-backoff-overlap','failure-backoff-overlap-clock',
    'logger-reentry','logger-serial-present','threaded-reset-stress']
records=[]
if build.returncode==0:
    for case in cases:
        try:
            run=subprocess.run([str(binary),case],capture_output=True,text=True,timeout=30)
            record={'case':case,'command':[str(binary),case],'exit_code':run.returncode,'output':run.stdout+run.stderr}
        except subprocess.TimeoutExpired as error:
            record={'case':case,'command':[str(binary),case],'exit_code':124,'output':'Timed out after 30 seconds'}
        records.append(record)
        (out/(case+'.log')).write_text(record['output'])
        print(record['output'].strip(),flush=True)
else:
    print(build.stderr)
report={'compile_command':command,'compile_exit_code':build.returncode,'cases':records,
        'case_count':len(records),'passed_count':sum(r['exit_code']==0 for r in records),
        'failed_count':sum(r['exit_code']!=0 for r in records),
        'passed':build.returncode==0 and len(records)==len(cases) and all(r['exit_code']==0 for r in records),
        'source_fragment_sha256':{key:hashlib.sha256(value.encode()).hexdigest() for key,value in fragments.items()},
        'scope':'Compiled production meter, observer, owner/probe/recursion gates and mutex; external SDK/clock simulated; no Windows/GPU or physical display measurement.'}
(out/'results.json').write_text(json.dumps(report,indent=2)+'\n')
raise SystemExit(0 if report['passed'] else 1)
