#!/usr/bin/env python3
"""Exercise Streamline's XeFG presentation report using extracted production code.

The actual SDK query is replaced at the provider boundary. Production publication,
readers, FG activation/pause checks, public SDK structs and state filling
remain real. This is a CPU regression test, not a Windows/GPU presentation test.
"""
import argparse
import hashlib
import json
from pathlib import Path
import shlex
import subprocess


def block(text, signature):
    start = text.index(signature)
    left = text.index('{', start)
    end, depth = left + 1, 1
    while depth:
        depth += (text[end] == '{') - (text[end] == '}')
        end += 1
    return text[start:end]


parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--repo', type=Path, default=Path(__file__).resolve().parents[1])
parser.add_argument('--out', type=Path, required=True)
args = parser.parse_args()
repo, out = args.repo.resolve(), args.out.resolve()
out.mkdir(parents=True, exist_ok=True)
paths = {
    'streamline': 'OptiScaler/hooks/Streamline_Hooks.cpp',
    'present': 'OptiScaler/hooks/FG_Hooks.cpp',
    'fg': 'OptiScaler/framegen/IFGFeature.cpp',
    'xefg': 'OptiScaler/framegen/xefg/XeFG_Dx12.cpp',
    'state': 'OptiScaler/State.h',
    'bridge': 'OptiScaler/with_dx12/dx11_with_dx12_sc.cpp',
}
sources = {name: (repo / path).read_text() for name, path in paths.items()}
fg_bodies = '\n'.join(block(sources['fg'], signature) for signature in [
    'bool IFGFeature::IsActive()', 'bool IFGFeature::IsPaused()',
    'UINT IFGFeature::GetInterpolatedFrameCount() const',
    'int IFGFeature::GetMaxInterpolationCount() const',
])
xefg_bodies = '\n'.join(block(sources['xefg'], signature) for signature in [
    'void XeFG_Dx12::ResetPresentState()', 'void XeFG_Dx12::ClearPublishedContext()', 'void XeFG_Dx12::ResetPublishedState()',
    'XeFG_Dx12::PresentTicket XeFG_Dx12::CapturePresentTicket(const PresentSource& source)',
    'bool XeFG_Dx12::QualifyPresentReceipt(',
    'bool XeFG_Dx12::PublishPresentStatus(',
    'void XeFG_Dx12::PublishTelemetryPresent(',
    'unsigned XeFG_Dx12::LastPresentedFrameCount()',
    'int XeFG_Dx12::InitializedCapacity()',
])
# Replay the SDK status setup as well as the conditional query body.
present = block(sources['present'], '// How many frames XeFG sends to its presenter')
wrappers = '\n'.join(block(sources['present'], signature) for signature in [
    'template<class Forward>\nstatic HRESULT ForwardNestedPresent(', 'HRESULT FGHooks::hkFGPresent(', 'HRESULT FGHooks::hkFGPresent1('])
native_scope = next(line for line in sources['present'].splitlines() if '::Scope xefgObservation(' in line)
entry = sources['present'].index('HRESULT FGHooks::FGPresent(')
start = sources['present'].index('    auto* xefgOwner = ', entry)
fast = sources['present'][start:sources['present'].index('    LmvEvidence::PresentMutexLease<IFGFeature> guideLock, frameLock;', start)]
mutex = (repo / 'OptiScaler/OwnedMutex.h').read_text()
mutex = mutex[mutex.index('class OwnedMutex'):]
fast_fixture = (repo / 'tests/xefg_overlap22.inc').read_text().replace('// @fast@', fast)
finish_trace = block(sources['bridge'], '    const auto finishTrace =') + ';'
current_fg = block(sources['state'], 'IFGFeature* CurrentFG() const')
streamline = '\n'.join(block(sources['streamline'], signature) for signature in [
    'static int OutputMaxInterpolationCount()',
    'static void FillDlssgInputState(',
])

fixture = r'''
#include "tests/host_progress_boundary_stub.h"
#include "tests/fg_lifecycle_boundary103.h"
#include <algorithm>
#include <atomic>
#include <cassert>
#include <cstdint>
#include <functional>
#include <thread>
#include <shared_mutex>
#include <utility>
#define LOG_WARN(...)
// @mutex@
#include <iostream>
#include <string>
#include "hooks/PresentRecursion.h"
#include "telemetry/MfgTelemetry.h"
#include "telemetry/FrameDropTrace.h"
#include "diagnostics/FrameDropReport.h"
#include "framegen/dlssg/PresentedRate.h"
#include "framegen/dlssg/GuideFormatState.h"
#include "framegen/xefg/XeFG_DynamicSamples.h"
#include "framegen/xefg/XeFGPresentObservation.h"
#include "framegen/xefg/XeFGMemoryTelemetry.h"
#include "framegen/xefg/XeFGFrameAdmission.h"
constexpr int S_OK=0;
unsigned processLookups=0;
std::uint32_t GetCurrentProcessId(){++processLookups;return 123;}
namespace Util { double clock=100.; double MillisecondsNow(){return clock;} }
using ULONGLONG=std::uint64_t;
ULONGLONG GetTickCount64(){return static_cast<ULONGLONG>(Util::clock);}
template<class... Args> void LogInfo(Args&&...){}
#define LOG_INFO(...) LogInfo(__VA_ARGS__)
#include "sl_dlss_g.h"
#include "xefg_swapchain.h"
using UINT = unsigned;
struct IDXGISwapChain;
struct IFGFeature {
    virtual ~IFGFeature() = default;
    int _framesToInterpolate = 5, _maxInterpolationCount = 5;
    bool _generationOff = false, _isActive = true, _waitingNewFrameData = false;
    uint64_t _targetFrame = 0, _frameCount = 10;
    bool IsActive();
    bool IsPaused();
    UINT GetInterpolatedFrameCount() const;
    int GetMaxInterpolationCount() const;
    unsigned FrameCount()const{return _frameCount;}
    virtual void* FrameGenerationContext()const{return nullptr;}
};
struct IFGFeature_Dx12 : virtual IFGFeature {};
struct IFGFeature_Vk : virtual IFGFeature {};
struct DLSSG_Dx12 : IFGFeature_Dx12 {
    PresentedRate counter;
    auto PresentedSample(double now)const{return counter.Sample(now);}
    template<class Forward> HRESULT ForwardWithGuideSafety(Forward, bool=true, GuideFormatState::NativeMask* = nullptr){std::abort();}
};
struct XeFG_Dx12 : virtual IFGFeature_Dx12 {
    void* _hwnd = reinterpret_cast<void*>(456);
    xefg_swapchain_handle_t _swapChainContext = reinterpret_cast<xefg_swapchain_handle_t>(1);
    bool _capacityReady = true;
    bool _swapChainContextReady = true;
    std::atomic<int> _publishedCapacity{5}, _requestedInterpolations{5}, _acceptedInterpolations{5};
    std::atomic<unsigned> _lastPresentedFrames{0};
    std::atomic<uint64_t> _presentedInterpolations{0};
    xefg::MemoryTelemetry _memoryTelemetry;
    xefg::DynamicSamples _dynamicSamples;
    std::atomic<uint64_t> _streamlineStatusGeneration{1};
 uint64_t _admissionEpoch=1,_suppressedThrough=0,_successfulPresents=0,_probeCompleteSerial=0;
    xefg::SlotAdmission _admissionSlots[4]{};xefg::FrameKey _preparedFrame{1,1,0,11};
    bool _presentPrepared=true,_admissionSuppressed=false,_admissionFailed=false,_admissionRejected=false,_initializedReversedDepth=false,_slInputFlagsKnown=false;
    uint32_t _slInputFlags=0;uintptr_t _presentOwnerIdentity=42;
    OwnedMutex Mutex; xefg::PresentObservation observation; xefg::GenerationAccess access;
    auto Observation(){return &observation;} auto GenerationAccess(){return &access;}
    bool requirePrepared=false; bool PresentSafe(bool prepared)const{return !requirePrepared || prepared;} void SkipPresentAdmission(){}
    struct PresentSource {uintptr_t owner=0;uint64_t epoch=0;bool foreign=false;explicit operator bool()const{return owner&&epoch;}};
    // The publication boundary owns no SDK swapchain entry/lifecycle record.
    xefg::NativePresentKey SdkPresentKey(IDXGISwapChain*)const{return {};}
    bool IsSdkPresentEntry(IDXGISwapChain*,const PresentSource&,const xefg::NativePresentKey&)const{return false;}
    xefg::NativePresentKey NativeKey(PresentSource source)const{return {this,source.owner,source.epoch,1};}
    PresentSource QualifyPresentSource(IDXGISwapChain*)const;
    struct PresentTicket {xefg::PresentTicket sample{};xefg::FrameKey frame{};uintptr_t sourceOwner=0;bool prepared=false;};
    void ResetPresentState();void ClearPublishedContext();void ResetPublishedState();
    PresentTicket CapturePresentTicket(const PresentSource&);
    bool QualifyPresentReceipt(const PresentTicket&,HRESULT) const;
    // No tagged GPU inputs exist here. Their retirement is covered by the
    // actual provider-consumer suite; publication and telemetry stay real.
    void ObserveInputPresent103(const PresentTicket&,bool) {}
    bool PublishPresentStatus(const PresentTicket&,HRESULT,xefg_swapchain_result_t, const xefg_swapchain_present_status_t&);
    void PublishTelemetryPresent(const PresentTicket&,HRESULT,xefg_swapchain_result_t,const xefg_swapchain_present_status_t&);
    int RequestedInterpolationCount()const{return _requestedInterpolations.load();}
    int AcceptedInterpolationCount()const{return _acceptedInterpolations.load();}
    bool HasInitializedCapacity()const{return _publishedCapacity.load()>0;}
    unsigned LastPresentedFrameCount();
    int InitializedCapacity();
    static int QueryMaxInterpolationCount(void*) { return 5; }
    void* FrameGenerationContext()const override{return _swapChainContext;}
};
enum class FGOutput { XeFG, FSRFG, DLSSG };
enum class FGNvngxReplacement { None, Daniel, Custom };
struct Flag {bool value=false;bool value_or_default()const{return value;}};
struct Config { static constexpr int XeFGMaxInterpolations = 5; Flag DlssNrPresent, FGXeFGDynamicMFG; static Config* Instance(){static Config c;return &c;} };
enum class SwapchainInteropApi { None, Dx9wDx12 };
struct State {
    struct SL {template<class T>void modernSkipPresent(T*){}} slFGInputs;
    bool isShuttingDown=false;
    IFGFeature_Dx12* currentFG = nullptr;
    IDXGISwapChain* currentFGSwapchain = nullptr;
    IFGFeature_Vk* currentVkFG = nullptr;
    FGOutput activeFgOutput = FGOutput::XeFG;
    FGNvngxReplacement activeFgNvngx = FGNvngxReplacement::None;
    void* currentD3D12Device = nullptr;
    SwapchainInteropApi swapchainInteropApi=SwapchainInteropApi::None;
    std::atomic<float> xefgPresentedAvg{0.f};
    std::atomic<double> xefgPresentedStampMs{0.0};
    static State& Instance() { static State state; return state; }
'''
provider = r'''
std::function<void()> insideQuery, insideDisplay;
unsigned latencySamples=0;
unsigned statusQueries = 0;
bool statusApiAvailable = true;
xefg_swapchain_result_t nextResult = XEFG_SWAPCHAIN_RESULT_SUCCESS;
xefg_swapchain_present_status_t nextStatus{};
namespace XeFGProxy {
xefg_swapchain_result_t ReadStatus(xefg_swapchain_handle_t,
                                  xefg_swapchain_present_status_t* status) {
    ++statusQueries;
    if(insideQuery){auto run=std::exchange(insideQuery,{});run();}
    *status = nextStatus;
    return nextResult;
}
auto GetLastPresentStatus() { return statusApiAvailable ? &ReadStatus : nullptr; }
}
namespace InputCommon {
struct XeFGBatchStatusTicket { uint64_t epoch=0; uint32_t sdkId=0; };
XeFGBatchStatusTicket capture_xefg_batch_status(uint32_t sdkId) { return {1,sdkId}; }
bool xefg_present_status(XeFGBatchStatusTicket, unsigned) {++latencySamples;return true;}
}
'''
main = r'''
void Observe(XeFG_Dx12& fg, unsigned frames) {
    nextStatus = {frames, XEFG_SWAPCHAIN_RESULT_SUCCESS, frames > 1 ? 1u : 0u};
    CompletePresent(&fg);
}
int main(int argc, char** argv) {
    if (argc != 3) return 2;
    if (std::string(argv[1]) != "mochi") return 2;
    Lemmylevni::Telemetry::SetEnabled(true);
    const std::string mode = argv[2];
    XeFG_Dx12 fg;
    State::Instance().currentFG = &fg;
    unsigned expected = 1;
    bool requireUnknown = false;
    IFGFeature_Dx12 otherDx12;
    IFGFeature_Vk otherVk;

    if(mode.starts_with("overlap-")) {
        const bool probe=mode.find("-test-")!=std::string::npos;
        const bool foreign=mode.ends_with("-foreign");
        fg._frameCount=fg._preparedFrame.sourceSerial;
        fg.requirePrepared=mode.find("-on-")!=std::string::npos;
        const bool denied=fg.requirePrepared && !foreign;
        const bool valid=denied || foreign || mode.find("-before-")!=std::string::npos || mode.find("-after-")!=std::string::npos;
        const bool present1=mode.find("-p1-")!=std::string::npos;
        IDXGISwapChain chain{!foreign};DXGI_PRESENT_PARAMETERS params;
        fg._dynamicSamples.SetCollecting(true);
        for(unsigned i=0;i<4;++i){Util::clock+=16;Observe(fg,6);}
        assert(fg._dynamicSamples.Take(Util::clock).fresh);
        const auto before=State::Instance().xefgPresentedStampMs.load();
        const auto avg=State::Instance().xefgPresentedAvg.load();
        const auto latency=latencySamples;
        const auto interpolations=fg._presentedInterpolations.load();
        auto ticket=fg.CapturePresentTicket({fg._presentOwnerIdentity,fg._admissionEpoch});
        Lemmylevni::Telemetry::FrameDrop::Published.SetEnabled(true);
        auto normal=[&]{
            nextStatus={3,XEFG_SWAPCHAIN_RESULT_SUCCESS,1};
            CompleteTrace(&fg,S_OK,ticket);
        };
        auto fast=[&]{
            const auto flags=mode.find("-ordinary-")!=std::string::npos?0u:(probe?DXGI_PRESENT_TEST:DXGI_PRESENT_DO_NOT_WAIT);
            if(mode.find("-nested-")!=std::string::npos){
                FGPresentRecursion::Scope outer;
                assert((present1?FGHooks::hkFGPresent1(&chain,2,flags,&params):FGHooks::hkFGPresent(&chain,2,flags))==(denied?DXGI_ERROR_WAS_STILL_DRAWING:S_OK));
            }else assert(Fast(&chain,2,flags,present1?&params:nullptr)==S_OK);
        };
        if(mode.find("-before-")!=std::string::npos){fast();normal();}
        else if(mode.find("-after-")!=std::string::npos){normal();fast();}
        else if(mode.find("-first-")!=std::string::npos){
            insideFast=[&]{std::thread other(normal);other.join();};fast();
        }else{
            auto intervening=[&]{if(mode.find("-nested-")!=std::string::npos)fast();else{std::thread call(fast);call.join();}};
            if(mode.find("-query-")!=std::string::npos)insideQuery=intervening;
            else insideDisplay=intervening;
            normal();
        }
        assert(fast1==(present1 && !denied));
        const auto sample=fg._dynamicSamples.Take(Util::clock);
        const auto trace=Lemmylevni::Telemetry::FrameDrop::Published.Read(Util::clock);
        assert(trace.count==1);
        const auto json=Lemmylevni::Diagnostics::FrameDropJson(trace)["son_kareler"][0];
        assert(json["sdk_sonucu"].is_null()==!valid && json["sdk_kuyruk_kare"].is_null()==!valid);
        assert(sample.fresh==valid && fg._lastPresentedFrames.load()==(valid?3:0));
        assert(fg._presentedInterpolations.load()==interpolations+(valid?2:0));
        assert(latencySamples==latency+unsigned(valid));
        if(valid)assert(State::Instance().xefgPresentedStampMs.load()>before && sample.sdkQueuedFrames==3);
        else assert(State::Instance().xefgPresentedStampMs.load()==before && State::Instance().xefgPresentedAvg.load()==avg);
        std::cout<<"PASS "<<mode<<" status, dynamic count, latency, average/stamp and trace attribution\n";
        return 0;
    }
    if(mode.rfind("trace-",0)==0) {
        namespace Drop=Lemmylevni::Telemetry::FrameDrop;
        fg._frameCount=fg._preparedFrame.sourceSerial;
        nextStatus={6,XEFG_SWAPCHAIN_RESULT_SUCCESS,1};
        const auto error=XEFG_SWAPCHAIN_RESULT_ERROR_UNINITIALIZED;
        nextResult=error;
        auto ticket=fg.CapturePresentTicket({fg._presentOwnerIdentity,fg._admissionEpoch});
        HRESULT outer=S_OK;
        bool known=false,countKnown=false;
        int expectedResult=static_cast<int>(error);
        if(mode=="trace-query-error")known=true;
        else if(mode=="trace-frame-error") {
            nextResult=XEFG_SWAPCHAIN_RESULT_SUCCESS;nextStatus.frameGenResult=error;known=true;
        } else if(mode=="trace-frame-warning") {
            nextResult=XEFG_SWAPCHAIN_RESULT_SUCCESS;
            nextStatus.frameGenResult=XEFG_SWAPCHAIN_RESULT_WARNING_TOO_FEW_FRAMES;
            known=true;expectedResult=static_cast<int>(nextStatus.frameGenResult);
        } else if(mode=="trace-success") {
            nextResult=XEFG_SWAPCHAIN_RESULT_SUCCESS;known=countKnown=true;expectedResult=0;
        } else if(mode=="trace-invalid-count") {
            nextResult=XEFG_SWAPCHAIN_RESULT_SUCCESS;nextStatus.framesPresented=99;known=true;expectedResult=0;
        } else if(mode=="trace-foreign-error")ticket.sourceOwner=99;
        else if(mode=="trace-foreign-frame-error") {
            nextResult=XEFG_SWAPCHAIN_RESULT_SUCCESS;nextStatus.frameGenResult=error;ticket.sourceOwner=99;
        } else if(mode=="trace-stale-frame-error")++fg._preparedFrame.sourceSerial;
        else if(mode=="trace-unprepared-error")fg._presentPrepared=false;
        else if(mode=="trace-recycled-context-error") {
            fg.ResetPublishedState();fg._acceptedInterpolations=5;
            fg._preparedFrame={fg._admissionEpoch,1,0,11};fg._presentPrepared=true;
            fg.CapturePresentTicket({fg._presentOwnerIdentity,fg._admissionEpoch});
        } else if(mode=="trace-old-admission-error")++fg._admissionEpoch;
        else if(mode=="trace-positive-outer-error")outer=1;
        else if(mode=="trace-absent-query")statusApiAvailable=false;
        else return 2;
        CompleteTrace(&fg,outer,ticket);
        const auto sample=Drop::Published.Read(Util::clock);
        assert(sample.count==1);
        const auto json=Lemmylevni::Diagnostics::FrameDropJson(sample);
        const auto& frame=json["son_kareler"][0];
        assert(frame["sdk_sonucu"].is_null()==!known);
        if(known)assert(frame["sdk_sonucu"].get<int>()==expectedResult);
        assert(frame["sdk_kuyruk_kare"].is_null()==!countKnown);
        if(countKnown)assert(frame["sdk_kuyruk_kare"].get<int>()==6);
        assert(fg._presentedInterpolations.load()==(countKnown?5:0));
        assert(statusQueries==(statusApiAvailable?1u:0u));
        if(!countKnown && mode!="trace-invalid-count")assert(fg._lastPresentedFrames.load()==0);
        std::cout<<"PASS "<<mode<<" exact result export="<<frame["sdk_sonucu"]
                 <<" queued="<<frame["sdk_kuyruk_kare"]<<" queries="<<statusQueries<<'\n';
        return 0;
    }

    if (mode == "control-with-panel-off") {
        Lemmylevni::Telemetry::SetEnabled(false);
        fg._dynamicSamples.SetCollecting(true);
        for(unsigned i=0;i<4;++i){Util::clock+=20;Observe(fg,6);}
        const auto control=fg._dynamicSamples.Take(Util::clock);
        const auto snapshot=Lemmylevni::Telemetry::For(Lemmylevni::Telemetry::Route::Native).Read(Util::clock);
        const bool ok=control.fresh&&control.sdkQueuedFrames==6&&!snapshot.enabled&&snapshot.sampleCount==0&&processLookups==0&&statusQueries==4;
        std::cout<<(ok?"PASS":"FAIL")<<" mandatory sample with optional recorder off; process lookups="<<processLookups<<'\n';
        return ok?0:1;
    }
    if (mode == "foreign-owner" || mode == "failed-outer-present") {
        const auto source = XeFG_Dx12::PresentSource{mode=="foreign-owner"?99u:fg._presentOwnerIdentity,fg._admissionEpoch};
        const auto ticket=fg.CapturePresentTicket(source);
        nextStatus={6,XEFG_SWAPCHAIN_RESULT_SUCCESS,1};
        const auto outer=mode=="failed-outer-present"?-1:S_OK;
        const bool observed=fg.PublishPresentStatus(ticket,outer,XEFG_SWAPCHAIN_RESULT_SUCCESS,nextStatus);
        fg.PublishTelemetryPresent(ticket,outer,XEFG_SWAPCHAIN_RESULT_SUCCESS,nextStatus);
        const auto snapshot=Lemmylevni::Telemetry::For(Lemmylevni::Telemetry::Route::Native).Read(Util::clock);
        const bool ok=!observed&&fg._lastPresentedFrames.load()==0&&!snapshot.lastSdkQueued.known;
        std::cout<<(ok?"PASS":"FAIL")<<" rejected foreign or failed Present\n";return ok?0:1;
    }
    if (mode == "old-context-ticket") {
        const auto ticket=fg.CapturePresentTicket({fg._presentOwnerIdentity,fg._admissionEpoch});
        fg.ResetPublishedState();
        // Reusing the exact handle address must not make the old callback current.
        fg._acceptedInterpolations=5;fg.CapturePresentTicket({fg._presentOwnerIdentity,fg._admissionEpoch});
        nextStatus={6,XEFG_SWAPCHAIN_RESULT_SUCCESS,1};
        fg.PublishPresentStatus(ticket,S_OK,XEFG_SWAPCHAIN_RESULT_SUCCESS,nextStatus);
        fg.PublishTelemetryPresent(ticket,S_OK,XEFG_SWAPCHAIN_RESULT_SUCCESS,nextStatus);
        const auto snapshot=Lemmylevni::Telemetry::For(Lemmylevni::Telemetry::Route::Native).Read(Util::clock);
        const bool ok=fg._lastPresentedFrames.load()==0&&!snapshot.lastSdkQueued.known&&processLookups==0;
        std::cout<<(ok?"PASS":"FAIL")<<" old context ticket rejected by production publication\n";
        return ok?0:1;
    }

    if (mode == "no-observation") {
        requireUnknown = true;
    } else if (mode == "observed-real") {
        Observe(fg, 1); expected = 1;
    } else if (mode == "observed-three") {
        Observe(fg, 3); expected = 3;
    } else if (mode == "observed-six") {
        Observe(fg, 6); expected = 6;
    } else if (mode == "setting-cannot-prove-motion") {
        Config::Instance()->DlssNrPresent.value = true;
        Observe(fg, 6); expected = 6;
    } else if (mode == "target-lowered-after-observation") {
        Observe(fg, 6); fg._framesToInterpolate = 1; expected = 6;
    } else if (mode == "generation-off-after-observation") {
        Observe(fg, 3); fg._generationOff = true; expected = 3;
    } else if (mode == "zero-observation") {
        Observe(fg, 0); requireUnknown = true;
    } else if (mode == "failed-status-query") {
        Observe(fg, 6);
        nextResult = XEFG_SWAPCHAIN_RESULT_ERROR_UNINITIALIZED;
        Observe(fg, 6); requireUnknown = true;
    } else if (mode == "unavailable-status-api") {
        Observe(fg, 6); statusApiAvailable = false;
        Observe(fg, 6); requireUnknown = true;
    } else if (mode == "missing-context") {
        fg._swapChainContext = nullptr;
        Observe(fg, 6); requireUnknown = true;
    } else if (mode == "context-reset") {
        Observe(fg, 6); fg.ResetPublishedState(); requireUnknown = true;
    } else if (mode == "inactive") {
        Observe(fg, 6); fg._isActive = false; expected = 1;
    } else if (mode == "paused") {
        Observe(fg, 6); fg._targetFrame = 10; expected = 1;
    } else if (mode == "waiting-new-data") {
        Observe(fg, 3); fg._isActive = false; fg._waitingNewFrameData = true; expected = 3;
    } else if (mode == "no-output") {
        State::Instance().currentFG = nullptr;
    } else if (mode == "other-dx12-output") {
        otherDx12._framesToInterpolate = 1; State::Instance().currentFG = &otherDx12;
        expected = 2;
    } else if (mode == "other-vulkan-output") {
        otherVk._framesToInterpolate = 1; State::Instance().currentFG = nullptr;
        State::Instance().currentVkFG = &otherVk; expected = 2;
    } else if (mode == "v1-capability-untouched" || mode == "v2-capability-independent") {
        Observe(fg, 1);
    } else return 2;

    sl::DLSSGState result;
    result.structVersion = mode == "v1-capability-untouched" ? sl::kStructVersion1 : sl::kStructVersion2;
    result.numFramesActuallyPresented = 99;
    result.numFramesToGenerateMax = 12345;
    const unsigned queriesBeforeRead = statusQueries;
    FillDlssgInputState(result);
    const unsigned firstRead = result.numFramesActuallyPresented;
    FillDlssgInputState(result); // Reading the published status does not query the vendor again.
    const unsigned expectedMaximum = mode == "v1-capability-untouched" ? 12345 :
        5;
    const bool passed = firstRead == expected && result.numFramesActuallyPresented == expected &&
        result.numFramesToGenerateMax == expectedMaximum && statusQueries == queriesBeforeRead &&
        (!requireUnknown || fg._lastPresentedFrames.load() == 0) &&
        Lemmylevni::Telemetry::For(Lemmylevni::Telemetry::Route::Native).Read(100).motion ==
            Lemmylevni::Telemetry::Motion::Unknown;
    std::cout << (passed ? "PASS " : "FAIL ") << argv[1] << ' ' << mode
              << " accepted_generated=" << fg._framesToInterpolate
              << " observed=" << fg._lastPresentedFrames.load()
              << " reported=" << result.numFramesActuallyPresented << " expected=" << expected
              << " maximum=" << result.numFramesToGenerateMax << " expected_maximum=" << expectedMaximum
              << " extra_status_queries=" << statusQueries - queriesBeforeRead << '\n';
    return passed ? 0 : 1;
}
'''
production = fg_bodies + xefg_bodies + native_scope + fast + present + finish_trace + current_fg + streamline
unit, binary = out / 'presented-telemetry.cpp', out / 'presented-telemetry'
unit.write_text(fixture.replace("// @mutex@",mutex) + current_fg + '\n};\n' + provider + fast_fixture + wrappers + fg_bodies + xefg_bodies +
                '\nvoid CompletePresent(XeFG_Dx12* fg, HRESULT result=S_OK, '
                'const XeFG_Dx12::PresentTicket* supplied=nullptr) { void* xefgContext = fg->_swapChainContext; '
                'auto* xefgOwner=fg; ' + native_scope + '\n'
                'if(insideDisplay){auto run=std::exchange(insideDisplay,{});run();} '
                'const auto xefgTicket = supplied?*supplied:fg->CapturePresentTicket({fg->_presentOwnerIdentity,fg->_admissionEpoch});\n'
                'const auto xefgBatchStatusTicket = InputCommon::capture_xefg_batch_status(xefgTicket.frame.sdkId);\n' + present + '\n}\n' +
                'void CompleteTrace(XeFG_Dx12* _fg,HRESULT outer,const XeFG_Dx12::PresentTicket& ticket){\n'
                'namespace Drop=Lemmylevni::Telemetry::FrameDrop; Drop::Frame trace; '
                'const bool traceEnabled=true; trace.owner=42;trace.source=7;trace.generation=1;trace.sequence=1; '
                'trace.provider=Drop::Provider::XeFG;trace.atMs=Util::clock;\n' + finish_trace + '\n'
                'Util::clock+=1.;CompletePresent(_fg,outer,&ticket);finishTrace(outer);\n}\n' + streamline + main)
cases = [
    'no-observation', 'observed-real', 'observed-three', 'observed-six', 'setting-cannot-prove-motion',
    'target-lowered-after-observation', 'generation-off-after-observation', 'zero-observation',
    'failed-status-query', 'unavailable-status-api', 'missing-context', 'context-reset',
    'inactive', 'paused', 'waiting-new-data', 'no-output', 'other-dx12-output',
    'other-vulkan-output', 'v1-capability-untouched', 'v2-capability-independent',
    'control-with-panel-off', 'old-context-ticket', 'foreign-owner', 'failed-outer-present',
    'trace-query-error', 'trace-frame-error', 'trace-frame-warning', 'trace-success', 'trace-invalid-count',
    'trace-foreign-error', 'trace-foreign-frame-error', 'trace-stale-frame-error', 'trace-unprepared-error',
    'trace-recycled-context-error', 'trace-old-admission-error', 'trace-positive-outer-error', 'trace-absent-query',
]
cases += [f'overlap-{kind}-{entry}-{order}-{owner}'
          for kind in ['test','nonblocking'] for entry in ['p','p1']
          for order in ['before','first','display','query','after'] for owner in ['owner','foreign']]
cases += [f'overlap-{kind}-{entry}-nested-{owner}' for kind in ['test','nonblocking']
          for entry in ['p','p1'] for owner in ['owner','foreign']]
cases += [f'overlap-ordinary-{entry}-nested-query-{state}-{owner}' for entry in ['p','p1']
          for state in ['off','on'] for owner in ['owner','foreign']]
commands = [('compile', ['c++', '-std=c++20', '-O0', '-g', '-fsanitize=undefined',
                         '-fno-sanitize-recover=all', '-I' + str(repo), '-I' + str(repo / 'OptiScaler'),
                         '-I' + str(repo / 'external/streamline'),
                         '-I' + str(repo / 'external/xess/inc/xess_fg'),
                         str(unit), '-o', str(binary)])]
commands += [(engine + '-' + case, [str(binary), engine, case])
             for engine in ['mochi'] for case in cases]
records = []
for name, command in commands:
    result = subprocess.run(command, capture_output=True, text=True)
    (out / (name + '.log')).write_text('$ ' + shlex.join(command) + '\n' + result.stdout + result.stderr)
    records.append({'name': name, 'command': command, 'exit_code': result.returncode,
                    'stdout': result.stdout, 'stderr': result.stderr})
    print(name, result.returncode, flush=True)
    if name == 'compile' and result.returncode:
        break
headers = ['OptiScaler/telemetry/MfgTelemetry.h', 'external/streamline/sl_dlss_g.h',
           'OptiScaler/telemetry/FrameDropTrace.h', 'OptiScaler/diagnostics/FrameDropReport.h',
           'OptiScaler/framegen/xefg/XeFG_DynamicSamples.h',
           'external/xess/inc/xess_fg/xefg_swapchain.h']
(out / 'results.json').write_text(json.dumps({
    'commands': records,
    'executed_source_sha256': hashlib.sha256(production.encode()).hexdigest(),
    'source_hashes': {path: hashlib.sha256((repo / path).read_bytes()).hexdigest()
                      for path in [*paths.values(), *headers]},
    'windows_gpu_execution': False,
    'fallback_semantics': 'Unknown/failed observation retains zero internally; Streamline receives the existing '
                          'conservative one-real-frame fallback, not an observed-success claim.',
}, indent=2) + '\n')
raise SystemExit(1 if any(record['exit_code'] for record in records) else 0)
