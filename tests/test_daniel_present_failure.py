#!/usr/bin/env python3
"""Run complete Daniel provider and DLSSG presenter option/observation bodies.

Regression: a native Evaluate error followed by successful Present/group=2 must
not leave Daniel interpolation on or publish a successful generated-frame rate.
Only the external Runtime/COM/NGX/Streamline boundaries are replaced. No GPU or
vendor DLL executes. Each case runs in a fresh process, like the pinned host.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess


def strip_includes(text):
    return re.sub(r'^\s*#(?:include|pragma once).*$', '', text, flags=re.M)


def function_body(text, signature):
    start = text.index(signature)
    brace = text.index('{', start)
    depth = 1
    end = brace + 1
    while depth:
        depth += (text[end] == '{') - (text[end] == '}')
        end += 1
    return text[brace:end]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--repo', type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument('--out', type=Path, required=True)
    args = parser.parse_args()
    repo, out = args.repo.resolve(), args.out.resolve()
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
    # The shared runtime prefix now captures provider diagnostics. Presenter and
    # provider calls can run on different threads in this fixture's race cases;
    # retain their logs without introducing a shared unsynchronized vector.
    boundary += '\nstatic thread_local std::vector<std::string> diagnosticEvents;\n'
    runtime = (repo/'tests/daniel_game_flow.cpp.in').read_text().split('// @PRODUCTION@')[0]
    runtime = runtime.replace('enum class FGNvngxReplacement {None=0,Daniel=6};',
                              'enum class FGNvngxReplacement {None=0,Daniel=6,Custom=100};')
    provider = '\n'.join(strip_includes((ngx/name).read_text()) for name in
                         ['IFGNvngx.h','Nvngx_Daniel.h','Nvngx_Daniel.cpp'])
    common = (dlssg/'DLSSG_Common.cpp').read_text()
    common = common[common.index('feature_version DLSSG_Common::Version()'):
                    common.index('void DLSSG_Common::ClearTemporalCamera()')]
    header = (dlssg/'DLSSG_Common.h').read_text()
    if 'DLSSG_Common::BeginPresentObservation()' not in common:
        common += '\nPresentedRate::PresentScope DLSSG_Common::BeginPresentObservation() ' + function_body(
            header, 'PresentedRate::PresentScope BeginPresentObservation()') + '\n'
    common += '\nstd::optional<double> DLSSG_Common::PresentedFps(double now) const ' + function_body(
        header, 'std::optional<double> PresentedFps(double now) const') + '\n'
    common += '\nPresentedRate::Observation DLSSG_Common::PresentedSample(double now) const ' + function_body(
        header, 'PresentedRate::Observation PresentedSample(double now) const') + '\n'
    has_guard = 'DLSSG_Common::DanielPresentSafe()' in common
    fixture = r'''
#include <framegen/dlssg/PresentedRate.h>
#include <framegen/dlssg/GuideFormatState.h>
#include <framegen/dlssg/DLSSGStateQuery103.h>
#if __has_include(<framegen/nvngx/DanielEvaluationHealth.h>)
#include <framegen/nvngx/DanielEvaluationHealth.h>
#endif
#include "external/streamline/sl_dlss_g.h"
#include "external/streamline/sl_reflex.h"
#if __has_include(<framegen/dlssg/DanielOptionsCache.h>)
#include <framegen/dlssg/DanielOptionsCache.h>
#define LMV_OPTIONS_CACHE_S7 1
#endif

#include <cmath>
#include <functional>
#include <future>
#include <thread>
enum class FGOutput {NoFG,DLSSG,XeFG};
struct State {
    FGNvngxReplacement activeFgNvngx=FGNvngxReplacement::Daniel;
    std::string activeFgNvngxCustom;
    FGOutput activeFgOutput=FGOutput::DLSSG;
    bool fgChanged=false;
    int dlssgMfgMax=0;
    int dlssgDetectedInterpolationCount=3;
    static State& Instance(){static State state;return state;}
};
template<class T> struct Setting {
    T value{};
    T value_or_default()const{return value;}
    Setting& operator=(T next){value=next;return *this;}
};
struct Config {
    Setting<int> FGDLSSGInterpolationCount{1};
    Setting<bool> FGDLSSGForceDMFG{false};
    Setting<int> FGDLSSGFramerateTargetDMFG{60};
    static Config* Instance(){static Config config;return &config;}
    int FGInterpolationCount(int count){return count;}
};
namespace Util {static double now=100.;double MillisecondsNow(){return now;}}
namespace ReflexHooks {bool gameIsSendingMarkers(){return false;}}
struct ScopedOptiScalerReflex {};
struct StreamlineProxy {
    static inline std::vector<sl::DLSSGOptions> options;
    static inline bool refuseOff=false;
    static inline unsigned queries=0;
    static inline std::function<void()> duringGet,duringOn,duringOff;
    static inline std::atomic<unsigned> setterCalls{0},setterOverlap{0};
    static bool LoadStreamline(){return true;}
    static feature_version Version(){return {2,14,16};}
    static auto DLSSGSetOptions(){return +[](const sl::ViewportHandle&,const sl::DLSSGOptions& next){
        if(setterCalls.fetch_add(1)!=0)++setterOverlap;
        auto& hook=next.mode==sl::DLSSGMode::eOff?duringOff:duringOn;
        if(hook){auto callback=std::exchange(hook,{});callback();}
        options.push_back(next);
        --setterCalls;
        return refuseOff && next.mode==sl::DLSSGMode::eOff ? sl::Result::eErrorInvalidParameter : sl::Result::eOk;
    };}
    static auto ReflexSetOptions(){return +[](const sl::ReflexOptions&){return sl::Result::eOk;};}
    static auto DLSSGGetState(){return +[](const sl::ViewportHandle&,sl::DLSSGState& state,const sl::DLSSGOptions*){
        ++queries;
        if(duringGet){auto callback=std::exchange(duringGet,{});callback();}
        state.status=sl::DLSSGStatus::eOk;
        state.numFramesActuallyPresented=2;
        state.numFramesToGenerateMax=5;
        state.bIsDynamicMFGSupported=sl::Boolean::eFalse;
        return sl::Result::eOk;
    };}
};
#define LOG_DEBUG(...) ((void)0)
#define LOG_WARN(...) ((void)0)
#define LOG_ERROR(...) ((void)0)
class DLSSG_Common {
public:
    sl::ViewportHandle _viewport{0};
    PresentedRate _presentedRate;
    // Input ownership is an independent boundary in this telemetry fixture;
    // actual tag/Present/fence joins run in test_ifg_copy_consumers103.py.
    void BeginInputPresent103(std::uint64_t) {}
    bool NeedsInputPresent103(std::uint64_t) const { return false; }
    void CaptureInputPresent103(std::uint64_t, const sl::DLSSGState&) {}
    void EndInputPresent103(std::uint64_t, bool) {}

    bool _isActive=true;
    bool _waitingNewFrameData=true;
    bool paused=false;
    int _framesToInterpolate=-1,_maxInterpolationCount=5;
    bool _supportsDMFG=false;
    std::atomic<bool> _danielOffConfirmed{false};
    std::atomic<bool> _optionsBusy{false};
    std::atomic<unsigned> _pendingDisable{0};
#ifdef LMV_OPTIONS_CACHE_S7
    DlssgOptions::DanielCache _danielOptionsCache;
#endif

    GuideFormatState _guideFormat;
    bool ApplyOptions(const sl::DLSSGOptions&,bool,uint64_t=0,const DlssgOptions::IdleShutdown* = nullptr);
    void UpdateTarget(){}
    void ClearTemporalCamera(){}
    bool IsPaused()const{return paused;}
    feature_version Version();
    void Activate();void Deactivate();void PauseAfterError();void QueryState();
    bool DisableInterpolation(bool);bool TrySetOptions(bool,uint64_t=0);void SetOptions(bool);
    bool PrepareDanielPresentation();
    bool DanielInterpolationBlocked()const;
    bool DanielPresentSafe()const;
    bool CanObservePresentedRate()const;
    PresentedRate::PresentScope BeginPresentObservation();
    void ObservePresent(bool,PresentedRate::PresentScope* = nullptr,bool = true);
    std::optional<double> PresentedFps(double now)const;
    PresentedRate::Observation PresentedSample(double now)const;
};
// @COMMON@
static void Present(DLSSG_Common& presenter){
    auto receipt=presenter.BeginPresentObservation();
    Util::now+=10.;
    presenter.ObservePresent(true,&receipt); // External visible Present returned S_OK.
    receipt.End();
}
static void Run(const std::string& name){
    FakeHost host;CallerParameters params;host.expectedCaller=&params;
    firstPresent=true;DanielRuntime::started=true;
    Nvngx_Daniel provider;
    Check(provider.D3D12_Init(host.expectedAppId,host.expectedPath,&host.device,&host.commonInfo,host.expectedVersion)==Success,
          "native Init failed in fixture");
    NVSDK_NGX_Handle* handle=nullptr;
    Check(provider.D3D12_CreateFeature(&host.commandList,NVSDK_NGX_Feature_FrameGeneration,&params,&handle)==Success,
          "native Create failed in fixture");
    DLSSG_Common presenter;
    const auto evaluate=[&]{return provider.D3D12_EvaluateFeature(&host.commandList,handle,&params,nullptr);};
    if(name=="on-off-race" || name=="deactivate-pending" || name=="parallel-on-refused"){
        Check(evaluate()==Success,"warm Evaluate failed");
        std::promise<void> entered,release;
        auto ready=entered.get_future();auto resume=release.get_future();
        StreamlineProxy::duringOn=[&]{entered.set_value();resume.wait();};
        bool firstResult=false;
        std::thread render([&]{firstResult=presenter.TrySetOptions(true);});
        ready.wait();
        bool competingResult=false;
        if(name=="on-off-race"){
            host.evaluateResult=HostFailure;
            Check(evaluate()==HostFailure,"native failure not observed");
            competingResult=presenter.PrepareDanielPresentation();
        }else if(name=="deactivate-pending"){
            presenter.Deactivate();
        }else competingResult=presenter.TrySetOptions(true);
        const bool safeDuring=presenter.DanielPresentSafe();
        release.set_value();render.join();
        Check(!competingResult,"busy SDK setter accepted a competing option operation");
        Check(!safeDuring,"in-flight options allowed visible Present");
        Check(StreamlineProxy::setterOverlap==0,"SDK setters overlapped");
        if(name=="parallel-on-refused"){
            Check(firstResult,"uncontended on lost its success");return;
        }
        Check(!firstResult,"late eOn still reported success after a pending disable/fault");
        Check(!presenter.DanielPresentSafe(),"pending disable was reported safe");
        Check(presenter.PrepareDanielPresentation(),"pending disable did not complete at next Present");
        Check(presenter.DanielPresentSafe(),"completed off was not safe");
        Check(StreamlineProxy::options.back().mode==sl::DLSSGMode::eOff,"late eOn outlived the disable request");
        if(name=="deactivate-pending")
            Check(!(StreamlineProxy::options.back().flags & sl::DLSSGFlags::eRetainResourcesWhenOff),
                  "Deactivate's release request was silently downgraded to retain");
        return;
    }
    if(name=="nested-off-request"){
        bool nestedResult=true;
        StreamlineProxy::duringOn=[&]{
            host.evaluateResult=HostFailure;
            Check(evaluate()==HostFailure,"nested native fault not published");
            nestedResult=presenter.PrepareDanielPresentation();
        };
        const bool on=presenter.TrySetOptions(true);
        Check(!nestedResult && !on,"same-thread nested disable or late on reported success");
        Check(StreamlineProxy::setterOverlap==0,"nested callback re-entered SDK setter");
        Check(!presenter.DanielPresentSafe(),"nested failure had a stale off receipt");
        Check(presenter.PrepareDanielPresentation(),"nested pending off never completed");
        Check(StreamlineProxy::options.back().mode==sl::DLSSGMode::eOff,"nested late on remained enabled");
        return;
    }
    if(name=="repeated-off-reentry"){
        host.evaluateResult=HostFailure;
        Check(evaluate()==HostFailure,"native fault not published");
        int prepared=0,nestedSuccess=0;
        for(int i=0;i<3;++i){
            StreamlineProxy::duringOff=[&]{nestedSuccess+=presenter.PrepareDanielPresentation();};
            prepared+=presenter.PrepareDanielPresentation();
        }
        Check(prepared==3,"successful off never acknowledged equivalent nested requests");
        Check(nestedSuccess==0 && StreamlineProxy::setterOverlap==0,"nested off re-entered SDK or claimed completion");
        Check(StreamlineProxy::options.size()==1 && presenter.DanielPresentSafe(),
              "equivalent nested request kept successful off in a retry loop");
        return;
    }
    if(name=="busy-release-priority"){
        std::promise<void> entered,release;
        auto ready=entered.get_future();auto resume=release.get_future();
        StreamlineProxy::duringOff=[&]{entered.set_value();resume.wait();};
        bool firstResult=false;
        std::thread retain([&]{firstResult=presenter.DisableInterpolation(true);});
        ready.wait();
        const bool releaseResult=presenter.DisableInterpolation(false);
        release.set_value();retain.join();
        Check(!releaseResult && !firstResult,"pending resource release falsely reported completed");
        Check(StreamlineProxy::setterOverlap==0,"retain/release SDK setters overlapped");
        Check(presenter.PrepareDanielPresentation(),"resource release request disappeared");
        Check(StreamlineProxy::options.back().mode==sl::DLSSGMode::eOff &&
              !(StreamlineProxy::options.back().flags & sl::DLSSGFlags::eRetainResourcesWhenOff),
              "deferred release was downgraded to retained off");
        return;
    }
    if(name=="before-evaluation"){
        for(int i=0;i<24;++i)Present(presenter);
        Check(!presenter.PresentedFps(Util::now),"SDK group=2 claimed generated rate before a single accepted Daniel Evaluate");
        return;
    }
    if(name=="healthy"){
        Check(evaluate()==Success,"healthy native Evaluate failed");
        Check(presenter.TrySetOptions(true),"healthy options rejected");
        Check(StreamlineProxy::options.back().mode==sl::DLSSGMode::eOn,"healthy Daniel disabled");
        for(int i=0;i<24;++i)Present(presenter);
        Check(presenter.PresentedFps(Util::now).has_value(),"healthy SDK rate never became available");
        return;
    }
    if(name=="invalid-caller"){
        Check(provider.D3D12_EvaluateFeature(nullptr,handle,&params,nullptr)==Invalid,"invalid input accepted");
        Check(evaluate()==Success,"local argument failure poisoned a valid native session");
        Check(presenter.TrySetOptions(true) && StreamlineProxy::options.back().mode==sl::DLSSGMode::eOn,
              "local guard blocked healthy interpolation");
        return;
    }
    Check(evaluate()==Success,"warm accepted Evaluate failed");
    for(int i=0;i<24;++i)Present(presenter);
    Check(presenter.PresentedFps(Util::now).has_value(),"baseline rate absent");
    if(name=="query-boundary-failure"){
        StreamlineProxy::duringGet=[&]{host.evaluateResult=HostFailure;Check(evaluate()==HostFailure,"query fault not delivered");};
        Present(presenter);
        Check(!presenter._presentedRate.Sample(Util::now).fps,
              "SDK query published a new successful sample after concurrent native Evaluate failure");
        return;
    }
    host.evaluateResult=HostFailure;
    const auto optionsBefore=StreamlineProxy::options.size();
    Check(evaluate()==HostFailure,"native PlatformError hidden");
    Check(StreamlineProxy::options.size()==optionsBefore,"native callback called Streamline under provider lock");
    if(name=="anr-control" || name=="native-control"){
        State::Instance().activeFgNvngx=name=="anr-control"?FGNvngxReplacement::Custom:FGNvngxReplacement::None;
        Check(presenter.TrySetOptions(true),"other provider options rejected");
        Check(StreamlineProxy::options.back().mode==sl::DLSSGMode::eOn,"Daniel fault disabled another provider");
        for(int i=0;i<24;++i)Present(presenter);
        Check(presenter.PresentedFps(Util::now).has_value(),"Daniel fault suppressed another provider's rate");
        return;
    }
    if(name=="off-refused")StreamlineProxy::refuseOff=true;
    Check(!presenter.PresentedFps(Util::now) && !presenter.PresentedSample(Util::now).fps,
          "UI published stale successful FPS after the native failure");
    auto receipt=presenter.BeginPresentObservation();
    Check(!StreamlineProxy::options.empty() && StreamlineProxy::options.back().mode==sl::DLSSGMode::eOff,
          "next public Present left failed Daniel interpolation enabled");
    Check(StreamlineProxy::options.back().flags & sl::DLSSGFlags::eRetainResourcesWhenOff,
          "error path discarded resources before the presenter retired them");
    Check(State::Instance().activeFgNvngx==FGNvngxReplacement::Daniel && State::Instance().activeFgOutput==FGOutput::DLSSG,
          "error path silently selected another FG engine");
    Check(!presenter._isActive && !presenter._waitingNewFrameData && State::Instance().dlssgDetectedInterpolationCount==0,
          "base-only presenter still advertises active generated frames to latency/UI consumers");
    Check(DanielRuntime::status.find("gerçek kare")!=std::string::npos,"Daniel failure status did not explain base-only mode");
#if @HAS_GUARD@
    Check(presenter.DanielPresentSafe()!=StreamlineProxy::refuseOff,"unconfirmed off was reported safe to Present");
#endif
    presenter.ObservePresent(true,&receipt);receipt.End();
    Check(!presenter.PresentedFps(Util::now),"failed native Evaluate left old successful FPS cached");
    if(name=="off-refused"){
        StreamlineProxy::refuseOff=false;
        Present(presenter);
#if @HAS_GUARD@
        Check(presenter.DanielPresentSafe(),"off failure could not recover at a later safe boundary");
#endif
        return;
    }
    const auto nativeCalls=host.Count("Evaluate");
    host.evaluateResult=Success;
    for(int i=0;i<24;++i){
        presenter.TrySetOptions(true);
        Check(StreamlineProxy::options.back().mode==sl::DLSSGMode::eOff,"next dispatch re-enabled failed interpolation");
        Check(evaluate()==HostFailure,"implicit retry cleared sticky native failure");
        Present(presenter);
    }
    Check(host.Count("Evaluate")==nativeCalls,"latched failure kept calling the broken native runtime");
    Check(!presenter.PresentedFps(Util::now),"successful Present/group=2 masked persistent native Evaluate failure");
    presenter.Deactivate();presenter.Activate();presenter.TrySetOptions(true);
    Check(StreamlineProxy::options.back().mode==sl::DLSSGMode::eOff,"toggle cleared restart-only native failure");
    Check(!presenter._isActive,"Activate resurrected a latched failed runtime");
}
int main(int argc,char** argv){try{if(argc!=2)return 2;Run(argv[1]);std::cout<<"PASS "<<argv[1]<<'\n';return 0;}
catch(const std::exception& error){std::cerr<<error.what()<<'\n';return 1;}}
'''
    if 'const DlssgOptions::IdleShutdown* idleShutdown' not in common:
        fixture = fixture.replace(',const DlssgOptions::IdleShutdown* = nullptr', '')
    fixture = fixture.replace('// @COMMON@', common).replace('@HAS_GUARD@',str(int(has_guard)))
    health_include = '#if __has_include(<framegen/nvngx/DanielEvaluationHealth.h>)\n#include <framegen/nvngx/DanielEvaluationHealth.h>\n#endif\n'
    source = out/'daniel_present_failure.cpp'
    source.write_text(boundary+runtime+health_include+provider+fixture)
    binary = out/'daniel_present_failure'
    command = ['c++','-std=c++20','-O1','-g','-Wall','-Wextra','-Wno-unused-parameter',
               '-Wno-unused-variable','-fsanitize=address,undefined','-fno-sanitize-recover=all',
               '-fno-omit-frame-pointer','-fno-pie','-no-pie','-pthread','-I'+str(repo),
               '-I'+str(repo/'OptiScaler'),'-I'+str(repo/'external/streamline'),'-I'+str(repo/'external/nvngx_dlss_sdk'),str(source),'-o',str(binary)]
    build = subprocess.run(command,capture_output=True,text=True)
    (out/'compile.log').write_text(build.stdout+build.stderr)
    records=[]
    cases=['on-off-race','nested-off-request','repeated-off-reentry','deactivate-pending','busy-release-priority','parallel-on-refused','persistent-failure','before-evaluation','off-refused','query-boundary-failure','healthy','invalid-caller','anr-control','native-control']
    if build.returncode:print(build.stderr)
    else:
        for case in cases:
            result=subprocess.run([str(binary),case],capture_output=True,text=True,timeout=20,
                                  env={**os.environ,'ASAN_OPTIONS':'detect_leaks=0'})
            records.append(dict(case=case,exit_code=result.returncode,output=result.stdout+result.stderr))
            (out/(case+'.log')).write_text(records[-1]['output'])
            print(case,result.returncode,records[-1]['output'].strip())
    inspected=[ngx/'Nvngx_Daniel.cpp',ngx/'Nvngx_Daniel.h',dlssg/'DLSSG_Common.cpp',dlssg/'DLSSG_Common.h']
    if (ngx/'DanielEvaluationHealth.h').exists():inspected.append(ngx/'DanielEvaluationHealth.h')
    report=dict(compile_exit_code=build.returncode,compile_command=command,cases=records,
                production_sha256={str(path.relative_to(repo)):hashlib.sha256(path.read_bytes()).hexdigest() for path in inspected},
                scope='Production provider + DLSSG options/present observations, external boundaries faked',
                gpu_executed=False,real_host_executed=False,windows_executed=False)
    (out/'results.json').write_text(json.dumps(report,indent=2)+'\n')
    return int(bool(build.returncode) or len(records)!=len(cases) or any(row['exit_code'] for row in records))


if __name__=='__main__':raise SystemExit(main())
