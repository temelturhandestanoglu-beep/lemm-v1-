#pragma once
#include "../../diagnostics/NrCompletionLedger.h"
#include "../LemmyLutDx12.h"
#include "AmdBridge.h"
#include "F5LegacyFlow.h"
#include "F5CutPrefix.h"
#include "F5AutoFfx.h"
#include <new>
#include "NativeMotionPair.h"
#include "../../legacy_motion/native/diagnostics/MotionViewPass.h"
#include "../../legacy_motion/native/FlowDebugViews.h"
#include <framegen/xefg/XeFGCutContinuity.h>
#include "FlowContinuity.h"
#include "NrFlowContinuity.h"
#include "GuideReadLease.h"
#include <framegen/lifecycle/FrameLifecycleDx12.h>
#include "LegacyFsrStage.h"
#include "PresentContinuity.h"
#include "DanielOutputPolicy.h"
#include "Foveation.h"
#include <telemetry/GpuStageTimer.h>
#include <telemetry/MfgTelemetry.h>
#include <telemetry/NrContinuity.h>
#include <telemetry/FrameProvenance.h>
#include <telemetry/FramePacing.h>
#include <telemetry/LemmylevniMeasure.h>
#include <telemetry/GuideStage.h>
#include <diagnostics/HostProgress.h>
#include <Util.h>
#include <low_latency/LegacyLatency.h>
#include "../backend/LmxxfBackend.h"
#include "../backend/DanielNrBackend.h"
#include "../submission/SubmissionTls.h"
#include <framegen/nvngx/DanielRuntime.h>
#include <framegen/nvngx/DanielRuntimeGpu.h>
#include "../backend/Selector.h"
#include "../backend/LegacyFrameSource.h"
#include <upscalers/legacy_fsr/adapter141.hpp>
#include <gpu_time/GpuTime_Dx12.h>
#include "AmdPreSr.h"
#include "ResidualStabilizer.h"
#include "NrSourceDetailDx12.h"
#include "NrColourGuardDx12.h"
#include "NrLayersDx12.h"
#include "NrLayersCore.h"
#include "StallWatch.h"
#include <Config.h>
#include "../backend/mochizuki_runtime/MochizukiMemoryStatus.h"
#include <State.h>
#include <Logger.h>
#include <wrl/client.h>
#include <d3dcompiler.h>
#include <d3d10.h>
#include <d3d11_4.h>
#include <dxgi1_4.h>
#include <cstring>
#include <algorithm>
#include <atomic>
#include <cmath>
#include <mutex>
#include <memory>
#include <stdexcept>
#include <string_view>
#include <exception>
#include <vector>
#define ffxGetCommandListDX12 OptiFfxGetCommandListDX12
#define ffxGetDeviceDX12 OptiFfxGetDeviceDX12
#define ffxGetResourceDX12 OptiFfxGetResourceDX12
#define ffxOpticalflowContextCreate OptiFfxOpticalflowContextCreate
#define ffxOpticalflowContextDestroy OptiFfxOpticalflowContextDestroy
#define ffxOpticalflowContextDispatch OptiFfxOpticalflowContextDispatch
#define ffxOpticalflowGetSharedResourceDescriptions OptiFfxOpticalflowGetSharedResourceDescriptions
#include "../../../external/FidelityFX-SDK-v2/Kits/FidelityFX/backend/dx12/ffx_dx12.h"
#include "../../../external/FidelityFX-SDK-v2/Kits/FidelityFX/framegeneration/fsr3/include/ffx_opticalflow.h"
#undef ffxGetCommandListDX12
#undef ffxGetDeviceDX12
#undef ffxGetResourceDX12
#undef ffxOpticalflowContextCreate
#undef ffxOpticalflowContextDestroy
#undef ffxOpticalflowContextDispatch
#undef ffxOpticalflowGetSharedResourceDescriptions
#include "DepthGuideLease.h"

namespace AmdPresentExperimental
{
namespace GuideProgress = Lemmylevni::Diagnostics::HostProgress;
using GuideDetail = GuideProgress::CoreGuideDetail;
using Microsoft::WRL::ComPtr;
using Lemmylevni::Telemetry::GuideStage;
inline void SetMotionDebugView(int view){native::motion_debug::Set(view);}
inline bool IsTarget() { return DlssNr::Backend::PresentRuntimeSupported(); }
inline std::string status = "NR without upscaling: waiting for a D3D9, D3D11, D3D12, Vulkan or OpenGL frame";
inline std::mutex mutex;
// CPU-only evidence of the last attempted legacy frame. The displayed copy is protected by shownMutex below.
// FidelityFX has no F5 confidence sample: usingF5=false keeps that unknown distinct from MFG readiness.
using GuideSafetySnapshot=LegacyGuideSafety::Snapshot;
inline GuideSafetySnapshot guideSafetyReport{};
// Each real owner retains at most one facade per engine; selection never destroys it.
struct LayerInput {ComPtr<ID3D12Resource> texture;D3D12_RESOURCE_STATES state=D3D12_RESOURCE_STATE_COMMON;Lemmylevni::NrLayers::Stamp stamp{},expected{};};
// Layer status is published separately from the graphics lock.

inline void Check(HRESULT h)
{
    if (FAILED(h))
        throw std::runtime_error("NR without upscaling: D3D12 failure " + std::to_string((UINT) h));
}
// The backbuffers NR takes: 8-bit, and 10-bit while the game presents it as sRGB. A 10-bit one in HDR10 (ST.2084)
// holds PQ values the runtimes would take for sRGB, so it is left alone.
inline bool SdrBackBuffer(DXGI_FORMAT f)
{
    if (f == DXGI_FORMAT_R8G8B8A8_UNORM || f == DXGI_FORMAT_B8G8R8A8_UNORM)
        return true;
    return f == DXGI_FORMAT_R10G10B10A2_UNORM; // Transfer admission is source-scoped in Frame.
}
inline const char* UnsupportedNote(DXGI_FORMAT f)
{
    return f == DXGI_FORMAT_R10G10B10A2_UNORM ? "10-bit in an HDR colour space" : "not RGBA8, BGRA8 or 10-bit SDR";
}
inline void Transition(ID3D12GraphicsCommandList* c, ID3D12Resource* r, D3D12_RESOURCE_STATES a,
                       D3D12_RESOURCE_STATES b)
{
    D3D12_RESOURCE_BARRIER v {};
    v.Type = D3D12_RESOURCE_BARRIER_TYPE_TRANSITION;
    v.Transition = { r, D3D12_RESOURCE_BARRIER_ALL_SUBRESOURCES, a, b };
    c->ResourceBarrier(1, &v);
}
// CPU observations only. Retain the last export beyond the next Frame's safety
// reset so ContinuityGuard can report it with its own source, identity and time.
enum class GuideExportResult { Unobserved, Ready, MissingTextures, MotionRejected, PostRejected, ResourceMismatch };
inline const char* GuideExportName(GuideExportResult result) {
    switch(result) {
    case GuideExportResult::Ready: return "ready";
    case GuideExportResult::MissingTextures: return "missing-textures";
    case GuideExportResult::MotionRejected: return "motion-rejected";
    case GuideExportResult::PostRejected: return "post-rejected";
    case GuideExportResult::ResourceMismatch: return "resource-mismatch";
    default: return "unobserved";
    }
}
struct GuideExportObservation {
    LegacyGuideSafety::FrameStamp frame{};
    FrameLifecycle::FrameIdentity estimateCurrent{};
    std::uint64_t observedTick=0;
    GuideExportResult result=GuideExportResult::Unobserved;
    FrameLifecycle::Rejection receiptStatus=FrameLifecycle::Rejection::IdentityMissing;
    bool mainChecked=false,postChecked=false;
    std::uint64_t completed=0,required=0,postCompleted=0,postRequired=0;
};
// Captured from the list that actually read/restored the original guides or
// wrote the scaled pair. The SDK-facing offer is validated against this record.
struct PostGuideSubmission {
    LegacyGuideSafety::FrameStamp frame{};
    std::uintptr_t queue=0,list=0,fence=0,motion=0,depth=0;
    std::uint64_t serial=0;
    bool native=false;
};
struct Context;
inline bool ClaimDanielSource(Context* owner);
inline void ReleaseDanielSource(Context* owner);
// Includes actual borrowers from every route, including Bridge11's separately allocated Context.
inline std::vector<Context*> canvasOwners;
struct Context
{
    std::atomic_bool guidesLeased = false;
    // Cross-queue readers tag these objects until Present. Check the SDK input-use ledger
    // before recording any subsequent write on the producer (including after a queue change).
    ComPtr<ID3D12Resource> crossQueueMotion,crossQueueDepth;
    bool guideResizePending = false;
    ComPtr<ID3D12Device> device;
    ComPtr<ID3D12CommandQueue> queue;
    // A device can present independent swapchains. Their preparation epochs,
    // temporal history and outstanding lists must never follow each other.
    DlssNr::LegacyFrame::SourceStamp boundSource{};
    bool sourceRetired=false,sourceReleased=false;
    ComPtr<ID3D12CommandAllocator> allocator;
    ComPtr<ID3D12GraphicsCommandList> cmd;
    ComPtr<ID3D12Fence> fence;
    UINT64 serial = 0;
    // Set before any provider/queue submission. A throw before the final Signal
    // leaves the previous serial complete, but does not prove this frame idle.
    bool frameSubmissionUnconfirmed = false;
    // Signalled just before each frame's list: the stall watch times NR's job from there (StallWatch.h, Start).
    ComPtr<ID3D12Fence> started;
    UINT64 startSerial = 0;
    ComPtr<ID3D12Resource> input, motion, depth, output, heldBack;
    ComPtr<ID3D12Resource> snapshotMotion,snapshotDepth,lastExportedMotion,lastExportedDepth;
    ComPtr<ID3D12Fence> snapshotFence;
    bool snapshotAllocationAttempted=false,snapshotRecorded=false;
    MotionEvidence::Completion guideCompletion{};
    // The bridge owns this canvas and writes it before Render. Its external writer must prove both our main
    // and later post work idle before overwrite/replacement, including pipelined and NR-off frames.
    ComPtr<ID3D12Resource> borrowedCanvas;
    bool registeredCanvasOwner=false;
    void CaptureBorrowedCanvas(ID3D12Resource* canvas)
    {
        borrowedCanvas=canvas;
        if(canvas && !registeredCanvasOwner){
            canvasOwners.push_back(this);
            registeredCanvasOwner=true;
        }
    }
    // Guides frame generation may still hold from before a resize, kept until two frames after it.
    ComPtr<ID3D12Resource> retired[2];
    UINT64 retiredUntil = 0;
    bool formatReported = false;
    // The D3D11 routes let the GPU run a frame's NR while the game prepares the next one; the runtime then skips a
    // frame it has no free slot for. Otherwise every frame waits for its NR before Present.
    bool pipelined = false;
    bool dx12OrderedFrame = false;
    Lemmylevni::FrameProvenance::Token frameToken{};
    const std::uint64_t resourceSession=FrameLifecycle::NewSession();
    bool cutDeadline=false;
    unsigned liveGuideBudget=0;
    std::uint64_t liveGuideStart=0;
    unsigned RemainingGuideBudget() const {
        return MotionEvidence::RemainingMs(liveGuideBudget,liveGuideStart,Lemmylevni::NrContinuity::CpuNowNs(),cutDeadline);
    }
    // The fence and this manual-reset event live with the Context across size changes.
    // After a timeout, keep the registration until both its fence and notification arrive.
    struct SnapshotWaitEvent {
        HANDLE handle=nullptr;
        UINT64 registered=0;
        bool creationAttempted=false;
        ~SnapshotWaitEvent() { if(handle) CloseHandle(handle); }
    } snapshotWait;
    UINT64 ObserveSnapshotCompletion(UINT64 completed,bool& waited) {
        // Win32 accepts only whole milliseconds. Round down the time left before
        // the shared deadline, both before registering and immediately before waiting.
        const auto remainingWaitMs = [this]() -> unsigned {
            constexpr std::uint64_t nsPerMs = 1'000'000;
            const auto nowNs = Lemmylevni::NrContinuity::CpuNowNs();
            if(nowNs < liveGuideStart)return 0;
            const auto elapsedNs = nowNs - liveGuideStart;
            const auto budgetNs = liveGuideBudget * nsPerMs;
            if(elapsedNs >= budgetNs)return 0;
            return static_cast<unsigned>((budgetNs - elapsedNs) / nsPerMs);
        };
        if(completed==UINT64_MAX || completed>=serial || !remainingWaitMs())return completed;
        [[maybe_unused]] GuideProgress::PreserveLastError preserve;
        auto& event=snapshotWait;
        if(!event.creationAttempted){
            event.creationAttempted=true;
            event.handle=GuideProgress::Call(GuideDetail::SnapshotEventCreate, [&] {
                return CreateEventW(nullptr,TRUE,FALSE,nullptr);
            });
        }
        const bool reusable=event.handle && (!event.registered || (completed>=event.registered &&
            GuideProgress::Call(GuideDetail::SnapshotEventWait, [&] { return LmvEvidence::Wait(LmvEvidence::Site::SnapshotWait, LmvEvidence::Target(snapshotFence.Get(),event.registered), [&] { return WaitForSingleObject(event.handle,0); }, [] { return GetLastError(); }); })==WAIT_OBJECT_0));
        if(reusable && GuideProgress::Call(GuideDetail::SnapshotEventReset, [&] { return ResetEvent(event.handle); })){
            event.registered=0;
            if(SUCCEEDED(GuideProgress::Call(GuideDetail::SnapshotFenceArm, [&] {
                    return LmvEvidence::HResult(LmvEvidence::Site::FenceArm, [&] { return snapshotFence->SetEventOnCompletion(serial,event.handle); }, LmvEvidence::Target(snapshotFence.Get(),serial), LmvEvidence::EvidenceClass::GpuFence);
                }))){
                event.registered=serial;
                GuideProgress::Call(GuideDetail::SnapshotEventWait, [&] {
                    const auto remaining=remainingWaitMs();
                    if(!remaining)return;
                    waited=true;
                    const auto result=WaitForSingleObject(event.handle,remaining);
                    const auto error=result==WAIT_FAILED?GetLastError():0;
                    auto d=LmvEvidence::Target(snapshotFence.Get(),serial);
                    if(result==WAIT_FAILED){d.valid|=d.AuxiliaryError;d.auxiliaryError=error;}
                    LmvEvidence::Observe(LmvEvidence::Site::SnapshotWait,result==WAIT_FAILED?
                        LmvEvidence::EventKind::Failure:LmvEvidence::EventKind::Transition,
                        LmvEvidence::Current(),d,LmvEvidence::WaitOutcome(result),LmvEvidence::ResultDomain::Win32Wait,result);
                });
            }
        }
        // A wake, a failure and a timeout racing a real completion are all hints.
        return GuideProgress::Call(GuideDetail::GuideFenceRead, [&] { return LmvEvidence::FenceRead(LmvEvidence::Site::SnapshotFence, LmvEvidence::Target(snapshotFence.Get(),serial), [&] { return snapshotFence->GetCompletedValue(); }); });
    }
    FrameLifecycle::FrameIdentity currentIdentity{};
    FrameLifecycle::FrameIdentity CurrentFrameIdentity() const {return currentIdentity;}
    LegacyGuideSafety::FrameStamp previousGuideInput{};
    FrameLifecycle::FrameIdentity lastSubmittedIdentity{};
    FrameLifecycle::MotionEstimate motionEstimate{};
    GuideExportObservation lastGuideExport{};
    NativeMotionPair heldNative{};
    bool usingNative=false;
    native::motion_debug::Pass debugPass;
    void ResetMotionData() {
        previousGuideInput={};motionEstimate={};
        debugPass.RetireInputs();heldNative={};usingNative=false;
    }
    void CopyGuideSnapshot(ID3D12Resource* source,ID3D12Resource* snapshot) {
        Transition(cmd.Get(),source,D3D12_RESOURCE_STATE_NON_PIXEL_SHADER_RESOURCE,D3D12_RESOURCE_STATE_COPY_SOURCE);
        Transition(cmd.Get(),snapshot,D3D12_RESOURCE_STATE_COMMON,D3D12_RESOURCE_STATE_COPY_DEST);
        cmd->CopyResource(snapshot,source);
        Transition(cmd.Get(),snapshot,D3D12_RESOURCE_STATE_COPY_DEST,D3D12_RESOURCE_STATE_COMMON);
        Transition(cmd.Get(),source,D3D12_RESOURCE_STATE_COPY_SOURCE,D3D12_RESOURCE_STATE_NON_PIXEL_SHADER_RESOURCE);
    }
    bool RecordGuideSnapshots(bool requested) {
        if(!requested || !snapshotMotion || !snapshotDepth)return false;
        GuideProgress::Scope progress(GuideDetail::GuideSnapshotCopy);
        CopyGuideSnapshot(motion.Get(),snapshotMotion.Get());
        CopyGuideSnapshot(depth.Get(),snapshotDepth.Get());
        return true;
    }
    void CopyNativeMotion() {
        const auto state=static_cast<D3D12_RESOURCE_STATES>(heldNative.mvReceipt.trackedState);
        if(state!=D3D12_RESOURCE_STATE_COPY_SOURCE)
            GuideProgress::Call(GuideDetail::NativeMotionToCopySource, [&] {
                Transition(cmd.Get(),heldNative.mv.Get(),state,D3D12_RESOURCE_STATE_COPY_SOURCE);
            });
        GuideProgress::Call(GuideDetail::MotionToCopyDest, [&] {
            Transition(cmd.Get(),motion.Get(),D3D12_RESOURCE_STATE_NON_PIXEL_SHADER_RESOURCE,D3D12_RESOURCE_STATE_COPY_DEST);
        });
        GuideProgress::Call(GuideDetail::NativeMotionCopy, [&] {
            cmd->CopyResource(motion.Get(),heldNative.mv.Get());
        });
        GuideProgress::Call(GuideDetail::MotionCopyToRead, [&] {
            Transition(cmd.Get(),motion.Get(),D3D12_RESOURCE_STATE_COPY_DEST,D3D12_RESOURCE_STATE_NON_PIXEL_SHADER_RESOURCE);
        });
        if(state!=D3D12_RESOURCE_STATE_COPY_SOURCE)
            GuideProgress::Call(GuideDetail::NativeMotionRestore, [&] {
                Transition(cmd.Get(),heldNative.mv.Get(),D3D12_RESOURCE_STATE_COPY_SOURCE,state);
            });
    }
    AmdPreSr::NrLayers::Dx12* layers=nullptr; // retained with Context on uncertain submission
    ComPtr<ID3D12Resource> layerOriginal,layerHeld;
    bool lastLayerInput=false;

    ComPtr<ID3D12DescriptorHeap> heap, clearCpu;
    ComPtr<ID3D12RootSignature> root;
    ComPtr<ID3D12PipelineState> pipeline;
    ComPtr<ID3D12RootSignature> graphicsRoot;
    ComPtr<ID3D12PipelineState> graphicsPipeline;
    ComPtr<ID3D12DescriptorHeap> rtvHeap;
    FfxOpticalflowContext flowContext {};
    std::vector<unsigned char> flowScratch;
    ComPtr<ID3D12Resource> flowInput, flowSparse, flowScd;
    ComPtr<ID3D12Resource> flowScdReadback;
    ComPtr<ID3D12DescriptorHeap> flowHeap;
    ComPtr<ID3D12RootSignature> flowRoot;
    ComPtr<ID3D12PipelineState> flowDensify;
    bool flowCreated = false, flowFailed = false;
    // FFX advances internal state while recording. Only a proven submission and
    // its covering Signal make that state reusable after the owner fence.
    bool flowRecordingPending = false;
    bool sceneReadbackPending = false;
    UINT flowFrames = 0;
    std::unique_ptr<F5LegacyFlow> f5Flow;
    F5Preparation f5Preparation;
    F5Preparation::State lastF5Preparation = F5Preparation::State::Idle;
    FlowContinuity flowContinuity;
    NrFlowContinuity nrFlowContinuity; // 1.1.6 F1
    bool nrResetCarry = false;          // 1.1.6 F2: a restart NR has not received yet
    UINT flowSignature = UINT_MAX;
    std::string_view loggedFlowProvider="none";
    DlssNr::LegacyFrame::SourceStamp guideSource{};
    // Separate from NR/timing epochs: a foveation/model change does not change the full-size optical-flow pair.
    std::uint64_t guideEpoch=1;
    LegacyGuideSafety::FrameStamp lastGuideFrame{},submittedGuideFrame{};
    xefg::SceneCutEvidence currentCut{};
    LegacyGuideSafety::Decision lastGuideSafety{};
    LegacyGuideSafety::AdmissionCounters f5AdmissionCounts{};
    F5CutPrefix cutPrefix;
    bool guideResetPending=false,lastMfgEligible=false,lastUsesF5=false;
    Lemmylevni::F5Auto::State f5Auto{};
    DlssNr::LegacyFrame::SourceHistory sourceHistory;
    // mochizuki (NrBackend=mochizuki): its network runs on a Vulkan device between two lists of ours, the producer
    // with the inputs and the consumer with the result (LmxxfBackend's own lists). The second list is made on first
    // use.
    std::unique_ptr<DlssNr::Backend::LmxxfBackend> mochiSession;
    std::unique_ptr<DlssNr::Backend::DanielNrBackend> danielSession;
    DlssNr::Backend::LmxxfBackend* mochizuki=nullptr;
    DlssNr::Backend::DanielNrBackend* daniel=nullptr;
    DlssNr::Backend::Live::Owner nrOwner;
    bool nrRetirementPending=false;
    std::uint64_t nrRetirementEpoch=0;
    bool nrFirstFramePending=false;
    bool danielSourceBlocked=false,danielReleasePending=false;
    unsigned danielPrepareCooldown=0;
    DlssNr::Backend::Live::Request danielFailedRequest{};
    ComPtr<ID3D12CommandQueue> danielQueue;
    std::filesystem::path danielDirectory;
    std::uint64_t danielCookie = 0;
    ComPtr<ID3D12CommandAllocator> allocator2;
    ComPtr<ID3D12GraphicsCommandList> cmd2;
    std::unique_ptr<AmdPreSr::ResidualStabilizer> stabilizer;
    // Kept for process lifetime when an unsubmitted/failed list still owns LUT work.
    LemmyLut::Dx12* postLut = nullptr;
    // The Context and any unconfirmed recording keep their resources for process
    // lifetime. Normal reuse requires both the real fence and native list Reset.
    AmdPreSr::NrSourceDetail::Dx12* sourceDetail = nullptr;
    AmdPreSr::NrColourGuard::Dx12* colourGuard = nullptr;
    std::uint64_t sourceDetailGeneration = 1;
    // GPU time of the model on this queue, as the upscaler path measures it: the record and the composed result.
    std::unique_ptr<GpuTime_Dx12> neuralTimer;
    std::unique_ptr<AmdPreSr::Foveation::Passes> foveation;
    AmdPreSr::Foveation::Grid lastFoveationGrid{};
    Lemmylevni::Telemetry::GpuStageTimer stageTimer;
    DlssNr::LegacyFrame::SourceStamp telemetrySource{}, timingSource{};
    std::uint64_t telemetryEpoch=1, timingEpoch=0;
    Lemmylevni::Telemetry::ModelIdentity timingModel;
    bool timingNeuralSubmitted=false;
    bool timingUsesF5=false;
    double timingLogAt=-1;
    bool stableLast = false;
    bool lastFlowValid = false, lastReset = false, lastNeural = true;
    bool lastBridgeReset = true;
    bool lastDepthReal = false;
    bool lastGuideDepthReversed = false;
    lemmylevni::legacy::FinalImage141 fsrObservation{};
    // FSR 4.1.2 at the game's own resolution on legacy frames; idle unless LegacyFsrNative is on.
    LegacyFsr::Stage legacyFsr;
    std::unique_ptr<GpuTime_Dx12> legacyFsrTimer;
    bool legacyFsrApplied=false;
    // NR before the upscale: this context worked on `frame` (the game's size) as on a backbuffer. FSR 4.1.2, or a
    // plain stretch when FSR does not take the frame, then puts it into the swapchain's buffer; the guides go to the
    // stage's full-size textures. Its own list after the frame's lists on the same queue, so it is ordered after them.
    ComPtr<ID3D12CommandAllocator> postAllocator;
    ComPtr<ID3D12GraphicsCommandList> postCmd;
    ComPtr<ID3D12Fence> postFence;
    UINT64 postSerial=0;
    PostGuideSubmission postGuideSubmission{};
    // Execute may have reached the driver even if Signal/Execute reports failure. Keep every borrowed resource
    // and block all Context/Stage reuse until an actual covering post fence can prove completion.
    bool postSubmissionUnconfirmed=false;
    ComPtr<ID3D12Resource> postFrame,postTarget,postMotion,postDepth;
    bool WaitForPost(DWORD ms = 4000)
    {
        GuideProgress::Scope progress(GuideDetail::PostWait);
        if(postSubmissionUnconfirmed)return false;
        if(!postFence)return true;
        auto completed=GuideProgress::Call(GuideDetail::PostFenceRead, [&] { return LmvEvidence::FenceRead(LmvEvidence::Site::PostFence, LmvEvidence::Target(postFence.Get(),postSerial), [&] { return postFence->GetCompletedValue(); }); });
        if(completed==UINT64_MAX)return false;
        if(completed<postSerial){
            if(!ms)return false;
            HANDLE done=CreateEventW(nullptr,FALSE,FALSE,nullptr);
            if(!done)return false;
            const bool signaled=SUCCEEDED(GuideProgress::Call(GuideDetail::PostFenceArm, [&] { return LmvEvidence::HResult(LmvEvidence::Site::FenceArm, [&] { return postFence->SetEventOnCompletion(postSerial,done); }, LmvEvidence::Target(postFence.Get(),postSerial), LmvEvidence::EvidenceClass::GpuFence); })) &&
                                GuideProgress::Call(GuideDetail::PostFenceWait, [&] { return LmvEvidence::Wait(LmvEvidence::Site::PostWait, LmvEvidence::Target(postFence.Get(),postSerial), [&] { return WaitForSingleObject(done,ms); }, [] { return GetLastError(); }); })==WAIT_OBJECT_0;
            CloseHandle(done);
            completed=GuideProgress::Call(GuideDetail::PostFenceRead, [&] { return LmvEvidence::FenceRead(LmvEvidence::Site::PostFence, LmvEvidence::Target(postFence.Get(),postSerial), [&] { return postFence->GetCompletedValue(); }); });
            if(!signaled || completed==UINT64_MAX || completed<postSerial)return false;
        }
        postFrame.Reset();postTarget.Reset();postMotion.Reset();postDepth.Reset();
        return true;
    }
    bool postGuides=false,postDepthReversed=false,postNativeGuides=false;
    bool guideLayoutKnown=false,lastNativeGuideLayout=false;
    UINT lastGuideWidth=0,lastGuideHeight=0,lastOutputWidth=0,lastOutputHeight=0;
    bool ObserveGuideLayout(bool native,UINT gw,UINT gh,UINT ow,UINT oh)
    {
        const bool changed=guideLayoutKnown && (native!=lastNativeGuideLayout || gw!=lastGuideWidth ||
            gh!=lastGuideHeight || ow!=lastOutputWidth || oh!=lastOutputHeight);
        guideLayoutKnown=true;lastNativeGuideLayout=native;lastGuideWidth=gw;lastGuideHeight=gh;
        lastOutputWidth=ow;lastOutputHeight=oh;
        return changed;
    }
    bool CanUseNativeGuides(ID3D12Resource* frame,ID3D12Resource* target,
                           DlssNr::LegacyFrame::SourceStamp source,bool frameRan,bool requested)
    {
        if(!requested || !frameRan || !lastFlowValid || !frame || !target || !motion || !depth ||
           !LegacyGuideSafety::Valid(submittedGuideFrame) || submittedGuideFrame.source!=source ||
           guideSource!=source || submittedGuideFrame.epoch!=guideEpoch || submittedGuideFrame.serial!=serial ||
           submittedGuideFrame.width!=width || submittedGuideFrame.height!=height ||
           frameToken.source!=source.identity || frameToken.generation!=source.generation)return false;
        const auto td=target->GetDesc();
        if(!width || !height || width>td.Width || height>td.Height || (width==td.Width && height==td.Height))return false;
        for(auto* r:{frame,motion.Get(),depth.Get()}){
            const auto rd=r->GetDesc();ComPtr<ID3D12Device> owner;
            if(FAILED(r->GetDevice(IID_PPV_ARGS(&owner))) || owner.Get()!=device.Get() ||
               rd.Dimension!=D3D12_RESOURCE_DIMENSION_TEXTURE2D || rd.Width!=width || rd.Height!=height ||
               rd.SampleDesc.Count!=1 || rd.DepthOrArraySize!=1 || rd.MipLevels!=1)return false;
        }
        return motion->GetDesc().Format==DXGI_FORMAT_R16G16_FLOAT && depth->GetDesc().Format==DXGI_FORMAT_R32_FLOAT;
    }
    UINT postWidth=0,postHeight=0;
    bool PostUpscale(ID3D12Resource* frame,ID3D12Resource* target,DlssNr::LegacyFrame::SourceStamp source,bool frameRan,
                     bool preferNativeXeFgGuides=false)
    {
        GuideProgress::Scope progress(GuideDetail::PostUpscale);
        postGuides=false;postNativeGuides=false;postGuideSubmission={};
        if(!frame || !target || !motion || !depth || postSerial>=UINT64_MAX-1)return false;
        const auto td=target->GetDesc();
        if(!postFence){
            DlssNr::Submission::SuppressProxyWrap privateList;
            Check(device->CreateFence(0,D3D12_FENCE_FLAG_NONE,IID_PPV_ARGS(&postFence)));
            Check(device->CreateCommandAllocator(D3D12_COMMAND_LIST_TYPE_DIRECT,IID_PPV_ARGS(&postAllocator)));
            Check(device->CreateCommandList(0,D3D12_COMMAND_LIST_TYPE_DIRECT,postAllocator.Get(),nullptr,IID_PPV_ARGS(&postCmd)));
            Check(GuideProgress::Call(GuideDetail::PostListClose, [&] { return postCmd->Close(); }));
        }
        if(!WaitForPost(liveGuideStart?RemainingGuideBudget():250u))return false;
        Check(GuideProgress::Call(GuideDetail::PostAllocatorReset, [&] { return postAllocator->Reset(); }));
        Check(GuideProgress::Call(GuideDetail::PostListReset, [&] { return postCmd->Reset(postAllocator.Get(),nullptr); }));
        LegacyFsr::Inputs fi{};
        fi.cmd=postCmd.Get();fi.device=device.Get();fi.queue=queue.Get();fi.fence=postFence.Get();
        fi.colour=frame;fi.depth=depth.Get();fi.motion=motion.Get();
        fi.format=td.Format;fi.width=static_cast<UINT>(td.Width);fi.height=td.Height;
        fi.renderWidth=width;fi.renderHeight=height;
        fi.target=target;fi.targetState=D3D12_RESOURCE_STATE_PRESENT;
        // Capture once before recording: fallback must produce full guides before submission, never after it.
        fi.keepNativeGuides=CanUseNativeGuides(frame,target,source,frameRan,preferNativeXeFgGuides);
        fi.requested=Config::Instance()->LegacyFsrNative.value_or_default();
        fi.legacyOrigin=State::Instance().swapchainInteropApi==SwapchainInteropApi::Dx11wDx12;
        // A frame this context did not process has no motion or depth of its own: it is only stretched.
        fi.realDepth=frameRan && lastDepthReal;fi.flowValid=frameRan && lastFlowValid;
        fi.depthReversed=lastGuideDepthReversed;
        fi.cut=false;fi.stream=source.identity;fi.generation=source.generation;fi.nowMs=Util::MillisecondsNow();
        const auto read=D3D12_RESOURCE_STATE_NON_PIXEL_SHADER_RESOURCE|D3D12_RESOURCE_STATE_PIXEL_SHADER_RESOURCE;
        fi.colourState=read;
        Transition(postCmd.Get(),frame,D3D12_RESOURCE_STATE_PRESENT,read);
        Transition(postCmd.Get(),motion.Get(),D3D12_RESOURCE_STATE_COMMON,D3D12_RESOURCE_STATE_NON_PIXEL_SHADER_RESOURCE);
        Transition(postCmd.Get(),depth.Get(),D3D12_RESOURCE_STATE_COMMON,D3D12_RESOURCE_STATE_NON_PIXEL_SHADER_RESOURCE);
        const bool applied=GuideProgress::Call(GuideDetail::FsrRecord, [&] { return legacyFsr.Record(fi); });
        bool guidesReady=applied,drawn=applied;
        if(!legacyFsr.DiscardList() && !applied){
            drawn=GuideProgress::Call(GuideDetail::FsrStretch, [&] { return legacyFsr.Stretch(fi); });
            guidesReady=drawn && fi.flowValid && (fi.keepNativeGuides || GuideProgress::Call(GuideDetail::GuideRescale, [&] { return legacyFsr.RescaleGuides(fi); }));
        }
        if(const auto line=legacyFsr.TakeLog();!line.empty())LOG_INFO("{}",line);
        if(legacyFsr.DiscardList() || !drawn){
            // Nothing usable was recorded: the list is dropped, never executed.
            const auto closed=GuideProgress::Call(GuideDetail::PostListClose, [&] { return postCmd->Close(); });
            legacyFsr.Finish(false);
            Check(closed);
            return false;
        }
        Transition(postCmd.Get(),depth.Get(),D3D12_RESOURCE_STATE_NON_PIXEL_SHADER_RESOURCE,D3D12_RESOURCE_STATE_COMMON);
        Transition(postCmd.Get(),motion.Get(),D3D12_RESOURCE_STATE_NON_PIXEL_SHADER_RESOURCE,D3D12_RESOURCE_STATE_COMMON);
        Transition(postCmd.Get(),frame,read,D3D12_RESOURCE_STATE_PRESENT);
        Check(GuideProgress::Call(GuideDetail::PostListClose, [&] { return postCmd->Close(); }));
        ID3D12CommandList* lists[]={postCmd.Get()};
        PostGuideSubmission recorded{};
        if(guidesReady && frameRan && LegacyGuideSafety::Valid(submittedGuideFrame) &&
           submittedGuideFrame.source==source && guideSource==source &&
           submittedGuideFrame.epoch==guideEpoch && submittedGuideFrame.serial==serial) {
            auto* recordedMotion=fi.keepNativeGuides?fi.motion:legacyFsr.FullMotion();
            auto* recordedDepth=fi.keepNativeGuides?fi.depth:legacyFsr.FullDepth();
            recorded={submittedGuideFrame,reinterpret_cast<std::uintptr_t>(fi.queue),
                reinterpret_cast<std::uintptr_t>(fi.cmd),reinterpret_cast<std::uintptr_t>(fi.fence),
                reinterpret_cast<std::uintptr_t>(recordedMotion),reinterpret_cast<std::uintptr_t>(recordedDepth),
                postSerial+1,fi.keepNativeGuides};
        }
        postFrame=frame;postTarget=target;postMotion=motion;postDepth=depth;
        postSubmissionUnconfirmed=true;
        GuideProgress::Call(GuideDetail::QueueExecute, [&] { return queue->ExecuteCommandLists(1,lists); });
        Check(GuideProgress::Call(GuideDetail::PostSignal, [&] { return LmvEvidence::Signal(LmvEvidence::Site::QueueSignal, queue.Get(), postFence.Get(),++postSerial); }));
        postSubmissionUnconfirmed=false;
        postGuideSubmission=recorded;
        legacyFsr.Finish(true);
        postGuides=guidesReady;postNativeGuides=guidesReady && fi.keepNativeGuides;
        postWidth=fi.width;postHeight=fi.height;
        return true;
    }
    AmdPreSr::NrColourGuard::GateInput colourObservation{};
    ResidualContinuity residualHistory;
    AmdPreSr::DanielOutput::Continuity danielResidualHistory;
    UINT width = 0, height = 0;
    DXGI_FORMAT format = DXGI_FORMAT_UNKNOWN;
    bool stopped = false;
    // Stopped by a frame the GPU had not finished in time rather than by a failure: Resume picks NR up again once it
    // has. A screen transition or a capture can hold the game's queue, and NR's frame behind it, for seconds.
    bool timedOut = false;
    ULONGLONG nrOnlyBusySince=0;
    bool WaitForFrame(DWORD ms = 4000)
    {
        // The main fence precedes PostUpscale. It never proves completion of that later submission.
        if(!WaitForPost(0)){
            if(!ms || !WaitForPost(ms))return false;
            ms=0; // The single grant belongs to post; only poll the earlier main submission.
        }
        if (frameSubmissionUnconfirmed)
            return false;
        const auto completed = GuideProgress::Call(GuideDetail::FrameFenceRead, [&] { return LmvEvidence::FenceRead(LmvEvidence::Site::FrameFence, LmvEvidence::Target(fence.Get(),serial), [&] { return fence->GetCompletedValue(); }); });
        Lemmylevni::FrameProvenance::Published.Completed(reinterpret_cast<std::uintptr_t>(this), completed, GetTickCount64());
        if (completed == UINT64_MAX)
            return false;
        if (completed >= serial)
            return true;
        if(ms==0)return false;
        HANDLE done = CreateEventW(nullptr, FALSE, FALSE, nullptr);
        if (!done)
            return false;
        const bool signaled =
            SUCCEEDED(GuideProgress::Call(GuideDetail::FrameFenceArm, [&] { return LmvEvidence::HResult(LmvEvidence::Site::FenceArm, [&] { return fence->SetEventOnCompletion(serial, done); }, LmvEvidence::Target(fence.Get(),serial), LmvEvidence::EvidenceClass::GpuFence); })) && GuideProgress::Call(GuideDetail::FrameFenceWait, [&] { return LmvEvidence::Wait(LmvEvidence::Site::FrameWait, LmvEvidence::Target(fence.Get(),serial), [&] { return WaitForSingleObject(done, ms); }, [] { return GetLastError(); }); }) == WAIT_OBJECT_0;
        CloseHandle(done);
        // An event wake alone is not proof that this frame finished on a live device.
        const auto finished = GuideProgress::Call(GuideDetail::FrameFenceRead, [&] { return LmvEvidence::FenceRead(LmvEvidence::Site::FrameFence, LmvEvidence::Target(fence.Get(),serial), [&] { return fence->GetCompletedValue(); }); });
        Lemmylevni::FrameProvenance::Published.Completed(reinterpret_cast<std::uintptr_t>(this), finished, GetTickCount64());
        return signaled && finished != UINT64_MAX && finished >= serial;
    }
    bool WaitForBorrowedCanvas(DWORD& budget)
    {
        if(WaitForFrame(0))return true;
        if(frameSubmissionUnconfirmed || postSubmissionUnconfirmed)return false;
        const DWORD grant=budget;budget=0; // one grant total, never one each for main and post
        if(!grant)return false;
        if(!WaitForPost(0))return WaitForPost(grant) && WaitForFrame(0);
        return WaitForFrame(grant);
    }
    void TimedOut(const char* what)
    {
        if (frameSubmissionUnconfirmed || postSubmissionUnconfirmed)
        {
            stopped = true;
            timedOut = false;
            status = "NR without upscaling: queue submission was not confirmed; NR is off and resources are retained";
            return;
        }
        // A context a failure stopped stays stopped: a timeout after it must not make it resumable.
        if (stopped && !timedOut)
            return;
        stopped = true;
        timedOut = GuideProgress::Call(GuideDetail::FrameFenceRead, [&] { return fence->GetCompletedValue(); }) != UINT64_MAX &&
                   (!postFence || GuideProgress::Call(GuideDetail::PostFenceRead, [&] { return postFence->GetCompletedValue(); }) != UINT64_MAX);
        status = timedOut ? std::string("NR without upscaling: GPU timeout ") + what +
                                "; NR goes on once that frame finishes"
                          : std::string("NR without upscaling: the D3D12 device was removed; NR is off");
        LOG_WARN("{}", status);
    }
    // After a timeout: true once the frame finished, with the backbuffer handed back.
    bool Resume()
    {
        if (!WaitForPost(0))return false;
        if (frameSubmissionUnconfirmed)
            return false;
        if (!stopped)
            return true;
        const auto completed = GuideProgress::Call(GuideDetail::FrameFenceRead, [&] { return fence->GetCompletedValue(); });
        if (!timedOut || completed == UINT64_MAX || completed < serial)
            return false;
        heldBack.Reset();
        stopped = timedOut = false;
        // A resize that came while the frame was out still has to drop the old size, or every frame after it waits
        // for a swapchain reset that already happened.
        if (resizeMissed)
            ResetSize();
        status = "NR without upscaling: the frame that timed out finished; NR goes on";
        LOG_WARN("{}", status);
        return true;
    }
    // A removed device runs nothing more, so the buffer goes back to the game. After a timeout on a live device the
    // GPU may still read it, so it is kept until Resume sees the frame finish.
    void ReleaseBackBuffer(DWORD ms = 4000)
    {
        GuideProgress::Scope progress(GuideDetail::ReleaseBackBuffer);
        const bool done = WaitForFrame(ms);
        if (!done)
            TimedOut("on NR's frame; the backbuffer is kept until it finishes");
        // A permanent live-queue failure is not completion. On device removal
        // release only the game's buffer; pass/runtime leases stay retained.
        if (done || GuideProgress::Call(GuideDetail::FrameFenceRead, [&] { return fence->GetCompletedValue(); }) == UINT64_MAX)
            heldBack.Reset();
    }
    void BeforeResize()
    {
        GuideProgress::Scope progress(GuideDetail::BeforeResize);
        // A completed GL resource-frame has no game swapchain buffer to release.
        // Its child can still own motion/depth on a private SDK queue.
        if (guidesLeased.load())
        {
            guideResizePending = true;
            return;
        }
        // The game's ResizeBuffers fails while NR holds one of its buffers.
        if (heldBack && GuideProgress::Call(GuideDetail::FrameFenceRead, [&] { return fence->GetCompletedValue(); }) < serial)
            LOG_WARN(
                "NR without upscaling: a resize waits up to 4 s for NR's frame, which holds the game's backbuffer");
        ReleaseBackBuffer();
        if (stopped && !Resume())
        {
            resizeMissed = true;
            return;
        }
        ResetSize();
    }
    LmvEvidence::Correlation nrRequestKey{};
    Lemmylevni::NrDiagnostics::CompletionLedger<16> nrCompletions;
    bool UpdateNr(const AmdPreSr::Frame& frame,const AmdPreSr::Settings& settings,
                  DlssNr::LegacyFrame::SourceStamp source,const std::filesystem::path& directory,
                  bool* preparingMochizuki = nullptr)
    {
        GuideProgress::Scope progress(GuideDetail::NrSelection);
        namespace B=DlssNr::Backend;
        if(!source.identity || !source.generation)return false;
        B::MochizukiFrameOwnerScope mochiOwnerScope(nrOwner,nrRetirementPending);
        if(nrOwner.Follow({source.identity,source.generation})){
            InvalidateNeuralHistory();InvalidateResidualHistory();
            danielPrepareCooldown=0;danielFailedRequest={};
        }
        PollNrRetirement();
        auto request=B::MochizukiFrameRequest(B::RequestedSelection());
        nrRequestKey=LmvEvidence::Request(LmvEvidence::Source(LmvEvidence::LocalFrame(frame.identity,LmvEvidence::Current()),
            source.identity,source.generation),request.generation);
        LmvEvidence::Context selectionEvidence(nrRequestKey);
        const auto target=Config::Instance()->NrProfile(request.kind);
        if(!target.enabled || !target.present)request.kind=B::Kind::Off;
        danielSourceBlocked=false;
        if(request!=danielFailedRequest)danielPrepareCooldown=0;
        if(danielPrepareCooldown)--danielPrepareCooldown;
        if(request.kind==B::Kind::Daniel){
            if(danielPrepareCooldown || danielReleasePending)request.kind=B::Kind::Off;
            else if(!ClaimDanielSource(this)){
                danielSourceBlocked=true;request.kind=B::Kind::Off;
            }
        }
        if(request.kind==B::Kind::Mochizuki && !mochiSession)
            mochiSession=std::make_unique<B::LmxxfBackend>(device.Get(),queue.Get(),directory,L"MochizukiNrRuntime.dll",true);
        if(request.kind==B::Kind::Daniel && !danielSession && DanielRuntime::NrReady()){
            danielSession=std::make_unique<B::DanielNrBackend>(device.Get(),queue.Get(),directory);
            danielDirectory=directory;danielQueue=queue;
        }
        if(mochiSession)mochiSession->SetLiveDemand(nrOwner.Active()==B::Kind::Mochizuki || request.kind==B::Kind::Mochizuki);
        const bool safe=(request.kind==B::Kind::Off || B::MochizukiNativeDrained()) &&
            WaitForFrame(0) && !guidesLeased.load() &&
            (!mochizuki || mochizuki->Quiescent()) && (!daniel || daniel->Quiescent());
        bool failedDaniel=false;
        const bool changed=nrOwner.Advance(request,safe,[&](B::Kind kind){
            using Result=B::Live::Preparation;auto ready=Result::Failed;
            if(kind==B::Kind::Daniel){
                if(!DanielRuntime::SetNrDemand(reinterpret_cast<std::uintptr_t>(this),nrOwner.Epoch(),true))
                    ready=DanielRuntime::NrDemandWriteFailed()?Result::Failed:Result::Deferred;
                else if(!danielSession)ready=Result::Failed;
                // Rebind also returns false while an async prepare/retire owns
                // its mutex. That is pending work, not a failed candidate.
                else if(!danielSession->Rebind(queue.Get()))ready=Result::Deferred;
                else ready=danielSession->PrepareAsync(frame,nrOwner.Epoch());
                failedDaniel=ready==Result::Failed;
            }
            else if(mochiSession)ready=mochiSession->PrepareAsync(frame,settings,nrOwner.Epoch());
            auto latest=B::MochizukiFrameRequest(B::RequestedSelection());const auto profile=Config::Instance()->NrProfile(latest.kind);
            if(!profile.enabled || !profile.present)latest.kind=B::Kind::Off;
            nrOwner.RequestChanged(latest);return ready;
        },[&](B::Kind old){
            // A same-source model handoff keeps the first-source claim. Release
            // only when it actually stops requesting Daniel or is retired.
            return old==B::Kind::Daniel?(!danielSession || danielSession->RetireGeneration()):
                                         (!mochiSession || mochiSession->RetireGeneration());
        });
        if(failedDaniel){
            // A failed candidate has no output to preserve. Drain/retire it and
            // let another source try, without retry/eviction on every Present.
            // Source/model changes retry immediately; unchanged input retries
            // after at most 120 attempts from this source, preserving settings.
            danielFailedRequest=request;danielPrepareCooldown=120;
            danielReleasePending=true;request.kind=B::Kind::Off;
            nrOwner.RequestChanged(request);
        }
        if(changed){
            InvalidateNeuralHistory();InvalidateResidualHistory();danielCookie=0;
            nrFirstFramePending=nrOwner.Active()!=B::Kind::Off;
            AdvanceSourceEpoch();
        }
        const auto active=nrOwner.Active();
        mochizuki=active==B::Kind::Mochizuki?mochiSession.get():nullptr;
        daniel=active==B::Kind::Daniel?danielSession.get():nullptr;
        if(danielSession)danielSession->SetActive(daniel!=nullptr);
        if(daniel)DanielRuntime::SetNrDemand(reinterpret_cast<std::uintptr_t>(this),nrOwner.Epoch(),true);
        if(!daniel && request.kind!=B::Kind::Daniel){
            danielReleasePending=true;PollNrRetirement();
        }
        const auto profile=Config::Instance()->NrProfile(active);
        if(mochiSession)mochiSession->SetLiveDemand((mochizuki&&profile.enabled&&profile.present) || request.kind==B::Kind::Mochizuki);
        const bool retiring=(request.kind!=B::Kind::Daniel && !daniel && danielSession&&!danielSession->Quiescent()) ||
            (request.kind!=B::Kind::Mochizuki && !mochizuki && mochiSession&&!mochiSession->Quiescent());
        B::ObserveSelection(reinterpret_cast<std::uintptr_t>(this),nrOwner.PublishedKind(),
            nrOwner.PublishedKind()!=request.kind || retiring,true);
        if (preparingMochizuki) *preparingMochizuki = request.kind==B::Kind::Mochizuki && nrOwner.Preparing(request);
        return !nrOwner.Draining() && profile.enabled && profile.present && active!=B::Kind::Off;
    }
    bool RetireNrSource(DlssNr::LegacyFrame::SourceStamp source)
    {
        DlssNr::Backend::MochizukiFrameOwnerScope mochiOwnerScope(nrOwner,nrRetirementPending);
        const auto current=nrOwner.CurrentSource();
        // A successful resize may advance the native generation without another
        // Present. Closing that source also retires its last presented owner,
        // while a delayed older close can never retire a newer generation.
        if(!source.identity || current.identity!=source.identity || current.generation>source.generation)return false;
        if(!nrOwner.Cancel(current))return false;
        if(danielSession)danielSession->SetActive(false);
        if(mochiSession)mochiSession->SetLiveDemand(false);
        daniel=nullptr;mochizuki=nullptr;
        DlssNr::Backend::ObserveSelection(reinterpret_cast<std::uintptr_t>(this),DlssNr::Backend::Kind::Off,false,true);
        nrRetirementEpoch=nrOwner.Epoch();nrRetirementPending=true;PollNrRetirement();
        return true;
    }
    void PollNrRetirement()
    {
        GuideProgress::Scope progress(GuideDetail::Retirement);
        DlssNr::Backend::MochizukiFrameOwnerScope mochiOwnerScope(nrOwner,nrRetirementPending);
        if(danielReleasePending && !guidesLeased.load() && WaitForFrame(0) &&
           (!danielSession || (danielSession->Quiescent() && danielSession->RetireGeneration()))){
            DanielRuntime::SetNrDemand(reinterpret_cast<std::uintptr_t>(this),nrOwner.Epoch(),false);
            ReleaseDanielSource(this);danielReleasePending=false;
        }
        if(!nrRetirementPending || nrRetirementEpoch!=nrOwner.Epoch())return;
        if(guidesLeased.load() || !WaitForFrame(0) || (danielSession&&!danielSession->Quiescent()) ||
            (mochiSession&&!mochiSession->Quiescent()))return;
        if((danielSession && !danielSession->RetireGeneration()) || (mochiSession && !mochiSession->RetireGeneration()))return;
        DanielRuntime::SetNrDemand(reinterpret_cast<std::uintptr_t>(this),nrRetirementEpoch,false);
        ReleaseDanielSource(this);danielReleasePending=false;
        nrRetirementPending=false;
    }
    bool RetireSourceBinding(DlssNr::LegacyFrame::SourceStamp source)
    {
        if(!source.identity || boundSource.identity!=source.identity || boundSource.generation>source.generation)
            return false;
        sourceRetired=true;
        RetireNrSource(source);
        PollSourceRetirement();
        return true;
    }
    bool FollowExclusiveSource(DlssNr::LegacyFrame::SourceStamp source)
    {
        // Bridge11 has one D3D11/D3D12 crossing canvas. Keep its first source
        // stable; a second swapchain must not invalidate an async NR candidate.
        PollSourceRetirement();
        if(!source.identity || !source.generation)return false;
        if(boundSource.identity==source.identity){
            if(source.generation<boundSource.generation ||
               (source.generation==boundSource.generation && sourceRetired))return false;
            if(source.generation!=boundSource.generation && !sourceReleased)
                RetireSourceBinding(boundSource);
        }else if(boundSource.identity && !sourceReleased){
            status="D3D11 NR: başka bir canlı kaynak geçiş dokusunu kullanıyor; gerçek kare kullanılıyor";
            return false;
        }
        if(sourceRetired && !sourceReleased)return false;
        boundSource=source;sourceRetired=sourceReleased=false;
        return true;
    }
    void PollSourceRetirement()
    {
        GuideProgress::Scope progress(GuideDetail::Retirement);
        PollNrRetirement();
        if(!sourceRetired || sourceReleased || nrRetirementPending || guidesLeased.load() || !WaitForFrame(0))return;
        if((danielSession && (!danielSession->Quiescent() || !danielSession->RetireGeneration())) ||
           (mochiSession && (!mochiSession->Quiescent() || !mochiSession->RetireGeneration())))return;
        // Context/device/pass addresses stay stable for outstanding external
        // observers. Only a proved-complete source slot becomes reusable.
        BeforeResize();
        if(resizeMissed)return;
        ReleaseDanielSource(this);danielReleasePending=false;
        sourceReleased=true;
    }
    bool resizeMissed = false;
    void AdvanceSourceEpoch()
    {
        // Zero permanently disables new identity publication on impossible wrap.
        if (sourceDetailGeneration) ++sourceDetailGeneration;
        if (colourGuard) colourGuard->InvalidateReference();
    }
    void InvalidateNeuralHistory()
    {
        if (mochizuki) mochizuki->InvalidateHistory();
        if (daniel) daniel->InvalidateHistory();
    }
    void InvalidateResidualHistory()
    {
        residualHistory = {};
        danielResidualHistory = {};
        if (stabilizer) stabilizer->Invalidate();
    }
    // Only called after the owner's fence, or for an unsubmitted recording.
    // Motion/depth stay leased to XeFG; discard must not replace that lease.
    void ResetGuideHistory(bool retainHistoryResources = false)
    {
        GuideProgress::Scope progress(GuideDetail::GuideHistoryReset);
        {
            [[maybe_unused]] GuideProgress::PreserveLastError preserve;
            if (retainHistoryResources) {
                f5Preparation.RetryFailed();
                if (lastF5Preparation == F5Preparation::State::Failed)
                    lastF5Preparation = F5Preparation::State::Idle;
            } else {
                f5Preparation.Invalidate();
                lastF5Preparation = F5Preparation::State::Idle;
            }
        }
        ResetMotionData();
        const bool keepFlow = retainHistoryResources && flowCreated && !flowFailed && !flowRecordingPending;
        if (!keepFlow) {
            if (flowCreated) GuideProgress::Call(GuideDetail::FfxDestroy, [&] { return OptiFfxOpticalflowContextDestroy(&flowContext); });
            flowCreated = false;
            flowRecordingPending = false;
            flowInput.Reset();
            flowSparse.Reset();
            flowScd.Reset();
            flowScdReadback.Reset();
        }
        // The next FFX dispatch resets its luma/SCD histories in place. The SDK
        // still suppresses the first six dispatches; retaining PSOs is not proof
        // that a motion pair survived the missed source frame.
        flowFrames = 0;
        // This path already owns completion (or an unsubmitted recording).
        // Collect a completed first-failure packet before resetting its producer.
        // A same-source temporal gap needs fresh history, not fresh shaders/PSOs.
        // Failed initialization must still be destroyed so the next frame can retry.
        // Unsubmitted recordings advanced resource state tracking without execution;
        // temporal Reset cannot roll those states back, so rebuild after this fence.
        if (f5Flow) {
            GuideProgress::Call(GuideDetail::F5Readback, [&] { return f5Flow->ReadSceneCut(false); });
            if (retainHistoryResources && !f5Flow->Failed() && !f5Flow->HasUnsubmittedRecording()) GuideProgress::Call(GuideDetail::F5Reset, [&] { return f5Flow->Reset(); });
            else GuideProgress::Call(GuideDetail::F5Destroy, [&] { return f5Flow.reset(); });
        }
        flowContinuity.Clear();
        flowSignature = UINT_MAX;
        sceneReadbackPending = false;
        lastDepthReal = false;
        InvalidateResidualHistory();
        guideSource={};++guideEpoch;lastGuideFrame={};lastGuideSafety={};
        guideResetPending=lastMfgEligible=lastUsesF5=lastFlowValid=false;
        if(guideSafetyReport.context==reinterpret_cast<std::uintptr_t>(this))guideSafetyReport={};
    }
    void FollowGuideSource(DlssNr::LegacyFrame::SourceStamp source)
    {
        // Called only after WaitForFrame and acceptance of this source's size/format.
        const bool sourceChanged = !source.identity || !source.generation || guideSource != source;
        if (sourceChanged) AdvanceSourceEpoch();
        if (guideResetPending || sourceChanged) ResetGuideHistory(!sourceChanged);
        guideSource=source;
    }
    struct GuideRecordingGuard
    {
        Context& owner;
        bool mayBeSubmitted=false;
        ~GuideRecordingGuard(){if(!mayBeSubmitted){GuideProgress::Scope progress(GuideDetail::GuideRollback);owner.ResetGuideHistory();}}
    };
    void ResetSize()
    {
        GuideProgress::Scope progress(GuideDetail::ResetSize);
        // Direct reset callers must not retire resources referenced by a later post list.
        if (guidesLeased.load())
        {
            guideResizePending = true;
            return;
        }
        guideResizePending = false;
        if(!WaitForFrame(0)){resizeMissed=true;return;}
        lastExportedMotion.Reset();lastExportedDepth.Reset();postGuideSubmission={};
        // ResetSize is reached after the actual owner fence. Retire only query
        // work whose own fence proves completion; discard any old measurements.
        (void)stageTimer.Poll();
        Lemmylevni::Telemetry::For(Lemmylevni::Telemetry::Route::Neural)
            .ResetContext(reinterpret_cast<std::uintptr_t>(this));
        AmdPreSr::Foveation::PublishedReport.Reset(reinterpret_cast<std::uintptr_t>(this));
        if (foveation) foveation->Idle();
        lastFoveationGrid = {};
        telemetrySource = {};
        timingSource = {};
        ++telemetryEpoch;
        AdvanceSourceEpoch();
        timingEpoch = 0;
        timingModel = {};
        timingNeuralSubmitted = false;
        sourceHistory.Invalidate();
        resizeMissed = false;
        ResetGuideHistory();
        input.Reset();
        output.Reset();
        snapshotMotion.Reset();snapshotDepth.Reset();snapshotAllocationAttempted=false;
        borrowedCanvas.Reset();
        layerOriginal.Reset();layerHeld.Reset();lastLayerInput=false;
        if (motion)
        {
            retired[0] = std::move(motion);
            retired[1] = std::move(depth);
            retiredUntil = serial + 2;
        }
        width = height = 0;
        format = DXGI_FORMAT_UNKNOWN;
        InvalidateNeuralHistory();
        stableLast = false;
        lastFlowValid = false;
    }
    Context(ID3D12Device* d, ID3D12CommandQueue* q) : device(d), queue(q)
    {
        GuideProgress::Scope progress(GuideDetail::Resources);
        {
            // This private NR list is submitted through the physical queue path.
            // Keep game-list wrapping enabled without wrapping our owned list.
            DlssNr::Submission::SuppressProxyWrap privateList;
            Check(d->CreateCommandAllocator(D3D12_COMMAND_LIST_TYPE_DIRECT, IID_PPV_ARGS(&allocator)));
            Check(d->CreateCommandList(0, D3D12_COMMAND_LIST_TYPE_DIRECT, allocator.Get(), nullptr, IID_PPV_ARGS(&cmd)));
            Check(GuideProgress::Call(GuideDetail::ListClose, [&] { return cmd->Close(); }));
        }
        Check(d->CreateFence(0, D3D12_FENCE_FLAG_NONE, IID_PPV_ARGS(&fence)));
        Check(d->CreateFence(0, D3D12_FENCE_FLAG_NONE, IID_PPV_ARGS(&started)));
        D3D12_DESCRIPTOR_HEAP_DESC hd {};
        hd.Type = D3D12_DESCRIPTOR_HEAP_TYPE_CBV_SRV_UAV;
        hd.NumDescriptors = 2;
        hd.Flags = D3D12_DESCRIPTOR_HEAP_FLAG_SHADER_VISIBLE;
        Check(d->CreateDescriptorHeap(&hd, IID_PPV_ARGS(&heap)));
        hd.Flags = D3D12_DESCRIPTOR_HEAP_FLAG_NONE;
        Check(d->CreateDescriptorHeap(&hd, IID_PPV_ARGS(&clearCpu)));
        D3D12_DESCRIPTOR_RANGE ranges[2] {};
        ranges[0] = { D3D12_DESCRIPTOR_RANGE_TYPE_SRV, 1, 0, 0, 0 };
        ranges[1] = { D3D12_DESCRIPTOR_RANGE_TYPE_UAV, 1, 0, 0, 1 };
        D3D12_ROOT_PARAMETER params[2] {};
        params[0].ParameterType = D3D12_ROOT_PARAMETER_TYPE_DESCRIPTOR_TABLE;
        params[0].DescriptorTable = { 2, ranges };
        params[1].ParameterType = D3D12_ROOT_PARAMETER_TYPE_32BIT_CONSTANTS;
        params[1].Constants = { 0, 0, 2 };
        D3D12_ROOT_SIGNATURE_DESC rd {};
        rd.NumParameters = 2;
        rd.pParameters = params;
        ComPtr<ID3DBlob> b, e;
        Check(D3D12SerializeRootSignature(&rd, D3D_ROOT_SIGNATURE_VERSION_1, &b, &e));
        Check(d->CreateRootSignature(0, b->GetBufferPointer(), b->GetBufferSize(), IID_PPV_ARGS(&root)));
        const char* shader = "Texture2D<float4> src:register(t0); RWTexture2D<float4> dst:register(u0); cbuffer "
                             "C:register(b0){uint w,h;} [numthreads(8,8,1)] void main(uint3 "
                             "p:SV_DispatchThreadID){if(p.x<w&&p.y<h)dst[p.xy]=src.Load(int3(p.xy,0));}";
        Check(D3DCompile(shader, strlen(shader), "Final-image compose", nullptr, nullptr, "main", "cs_5_0", 0, 0, &b,
                         &e));
        D3D12_COMPUTE_PIPELINE_STATE_DESC pd {};
        pd.pRootSignature = root.Get();
        pd.CS = { b->GetBufferPointer(), b->GetBufferSize() };
        Check(d->CreateComputePipelineState(&pd, IID_PPV_ARGS(&pipeline)));
    }
    ComPtr<ID3D12Resource> Texture(DXGI_FORMAT f, D3D12_RESOURCE_FLAGS flags, UINT w = 0, UINT h = 0)
    {
        GuideProgress::Scope progress(GuideDetail::Resources);
        D3D12_HEAP_PROPERTIES hp {};
        hp.Type = D3D12_HEAP_TYPE_DEFAULT;
        D3D12_RESOURCE_DESC r {};
        r.Dimension = D3D12_RESOURCE_DIMENSION_TEXTURE2D;
        r.Width = w ? w : width;
        r.Height = h ? h : height;
        r.DepthOrArraySize = 1;
        r.MipLevels = 1;
        r.Format = f;
        r.SampleDesc.Count = 1;
        r.Flags = flags;
        ComPtr<ID3D12Resource> out;
        Check(device->CreateCommittedResource(&hp, D3D12_HEAP_FLAG_NONE, &r, D3D12_RESOURCE_STATE_COMMON, nullptr,
                                              IID_PPV_ARGS(&out)));
        return out;
    }
    bool FlowReady()
    {
        if (flowCreated)
            return true;
        if (flowFailed)
            return false;
        try
        {
            GuideProgress::Scope progress(GuideDetail::Resources);
            flowScratch.resize(ffxGetScratchMemorySizeDX12(FFX_OPTICALFLOW_CONTEXT_COUNT));
            FfxOpticalflowContextDescription desc {};
            desc.resolution = { width, height };
            const auto interfaceResult = ffxGetInterfaceDX12(
                &desc.backendInterface, OptiFfxGetDeviceDX12(device.Get()), flowScratch.data(),
                flowScratch.size(), FFX_OPTICALFLOW_CONTEXT_COUNT);
            if (interfaceResult != FFX_OK)
                throw std::runtime_error("FidelityFX Optical Flow interface failed: " +
                                         std::to_string(static_cast<int>(interfaceResult)));
            const auto createResult = OptiFfxOpticalflowContextCreate(&flowContext, &desc);
            if (createResult != FFX_OK)
                throw std::runtime_error("FidelityFX Optical Flow context create failed: " +
                                         std::to_string(static_cast<int>(createResult)));
            flowCreated = true;
            FfxOpticalflowSharedResourceDescriptions shared {};
            if (OptiFfxOpticalflowGetSharedResourceDescriptions(&flowContext, &shared) != FFX_OK)
                throw std::runtime_error("FidelityFX Optical Flow resources failed");
            auto v = shared.opticalFlowVector.resourceDescription;
            auto s = shared.opticalFlowSCD.resourceDescription;
            flowInput = Texture(DXGI_FORMAT_R8G8B8A8_UNORM, D3D12_RESOURCE_FLAG_ALLOW_UNORDERED_ACCESS);
            flowSparse =
                Texture(DXGI_FORMAT_R16G16_SINT, D3D12_RESOURCE_FLAG_ALLOW_UNORDERED_ACCESS, v.width, v.height);
            flowScd = Texture(DXGI_FORMAT_R32_UINT, D3D12_RESOURCE_FLAG_ALLOW_UNORDERED_ACCESS, s.width,
                              std::max(s.height, 1u));
            D3D12_HEAP_PROPERTIES hp {};
            hp.Type = D3D12_HEAP_TYPE_READBACK;
            D3D12_RESOURCE_DESC readback {};
            readback.Dimension = D3D12_RESOURCE_DIMENSION_BUFFER;
            readback.Width = 256;
            readback.Height = 1;
            readback.DepthOrArraySize = readback.MipLevels = 1;
            readback.SampleDesc.Count = 1;
            readback.Layout = D3D12_TEXTURE_LAYOUT_ROW_MAJOR;
            Check(device->CreateCommittedResource(&hp, D3D12_HEAP_FLAG_NONE, &readback, D3D12_RESOURCE_STATE_COPY_DEST,
                                                  nullptr, IID_PPV_ARGS(&flowScdReadback)));
            D3D12_DESCRIPTOR_HEAP_DESC hd {};
            hd.Type = D3D12_DESCRIPTOR_HEAP_TYPE_CBV_SRV_UAV;
            hd.NumDescriptors = 5;
            hd.Flags = D3D12_DESCRIPTOR_HEAP_FLAG_SHADER_VISIBLE;
            Check(device->CreateDescriptorHeap(&hd, IID_PPV_ARGS(&flowHeap)));
            D3D12_DESCRIPTOR_RANGE ranges[2] {};
            ranges[0] = { D3D12_DESCRIPTOR_RANGE_TYPE_SRV, 2, 0, 0, 0 };
            ranges[1] = { D3D12_DESCRIPTOR_RANGE_TYPE_UAV, 1, 0, 0, 2 };
            D3D12_ROOT_PARAMETER params[2] {};
            params[0].ParameterType = D3D12_ROOT_PARAMETER_TYPE_DESCRIPTOR_TABLE;
            params[0].DescriptorTable = { 2, ranges };
            params[1].ParameterType = D3D12_ROOT_PARAMETER_TYPE_32BIT_CONSTANTS;
            params[1].Constants = { 0, 0, 3 };
            D3D12_ROOT_SIGNATURE_DESC signature {};
            signature.NumParameters = 2;
            signature.pParameters = params;
            ComPtr<ID3DBlob> sig;
            Check(D3D12SerializeRootSignature(&signature, D3D_ROOT_SIGNATURE_VERSION_1, &sig, nullptr));
            Check(
                device->CreateRootSignature(0, sig->GetBufferPointer(), sig->GetBufferSize(), IID_PPV_ARGS(&flowRoot)));
            const char* shader = R"(Texture2D<int2> src:register(t0); Texture2D<float> depth:register(t1);
                RWTexture2D<float2> dst:register(u0); cbuffer C:register(b0){uint w,h,useDepth;}
                [numthreads(8,8,1)] void main(uint3 p:SV_DispatchThreadID){
                if(p.x>=w||p.y>=h)return; float2 q=(float2(p.xy)+0.5)/8.0-0.5;
                int2 a=int2(floor(q)); float2 t=frac(q); uint sw,sh; src.GetDimensions(sw,sh);
                float zp=useDepth!=0?depth.Load(int3(p.xy,0)):0; float2 v=0; float sum=0;
                [unroll] for(int i=0;i<4;i++){int2 o=int2(i&1,i>>1);
                int2 b=clamp(a+o,int2(0,0),int2(sw-1,sh-1));
                float k=(o.x?t.x:1-t.x)*(o.y?t.y:1-t.y);
                if(useDepth!=0){int2 z=clamp(b*8+4,int2(0,0),int2(w-1,h-1));
                float zb=depth.Load(int3(z,0)); float r=abs(zp-zb)/max(max(zp,zb),1e-6)/0.1;
                k*=1.0/(1.0+r*r)+1e-3;}
                v+=k*float2(src.Load(int3(b,0)));sum+=k;}
                dst[p.xy]=v/max(sum,1e-9);})";
            ComPtr<ID3DBlob> b, e;
            Check(D3DCompile(shader, strlen(shader), "Optical Flow densify", nullptr, nullptr, "main", "cs_5_0", 0, 0,
                             &b, &e));
            D3D12_COMPUTE_PIPELINE_STATE_DESC pd {};
            pd.pRootSignature = flowRoot.Get();
            pd.CS = { b->GetBufferPointer(), b->GetBufferSize() };
            Check(device->CreateComputePipelineState(&pd, IID_PPV_ARGS(&flowDensify)));
            return true;
        }
        catch (const std::exception& e)
        {
            flowFailed = true;
            LOG_WARN("Present optical flow initialization failed: {}", e.what());
            return false;
        }
        catch (...)
        {
            flowFailed = true;
            LOG_WARN("Present optical flow initialization failed: unknown exception");
            return false;
        }
    }
    void FlowView(UINT slot, ID3D12Resource* resource, DXGI_FORMAT fmt, bool uav)
    {
        auto handle = flowHeap->GetCPUDescriptorHandleForHeapStart();
        handle.ptr += SIZE_T(slot) * device->GetDescriptorHandleIncrementSize(D3D12_DESCRIPTOR_HEAP_TYPE_CBV_SRV_UAV);
        if (uav)
        {
            D3D12_UNORDERED_ACCESS_VIEW_DESC v {};
            v.ViewDimension = D3D12_UAV_DIMENSION_TEXTURE2D;
            v.Format = fmt;
            device->CreateUnorderedAccessView(resource, nullptr, &v, handle);
        }
        else
        {
            D3D12_SHADER_RESOURCE_VIEW_DESC v {};
            v.ViewDimension = D3D12_SRV_DIMENSION_TEXTURE2D;
            v.Format = fmt;
            v.Shader4ComponentMapping = D3D12_DEFAULT_SHADER_4_COMPONENT_MAPPING;
            v.Texture2D.MipLevels = 1;
            device->CreateShaderResourceView(resource, &v, handle);
        }
    }
    bool RecordFlow(bool realDepth)
    {
        GuideProgress::Scope progress(GuideDetail::FfxRecord);
        if (!FlowReady())
            return false;
        auto table = flowHeap->GetGPUDescriptorHandleForHeapStart();
        const auto inc = device->GetDescriptorHandleIncrementSize(D3D12_DESCRIPTOR_HEAP_TYPE_CBV_SRV_UAV);
        FlowView(0, input.Get(), format, false);
        FlowView(1, flowInput.Get(), DXGI_FORMAT_R8G8B8A8_UNORM, true);
        FlowView(2, flowSparse.Get(), DXGI_FORMAT_R16G16_SINT, false);
        FlowView(3, depth.Get(), DXGI_FORMAT_R32_FLOAT, false);
        FlowView(4, motion.Get(), DXGI_FORMAT_R16G16_FLOAT, true);
        ID3D12DescriptorHeap* heaps[] = { flowHeap.Get() };
        cmd->SetDescriptorHeaps(1, heaps);
        cmd->SetComputeRootSignature(root.Get());
        const UINT size[] = { width, height };
        cmd->SetComputeRoot32BitConstants(1, 2, size, 0);
        cmd->SetComputeRootDescriptorTable(0, table);
        cmd->SetPipelineState(pipeline.Get());
        Transition(cmd.Get(), flowInput.Get(), D3D12_RESOURCE_STATE_COMMON, D3D12_RESOURCE_STATE_UNORDERED_ACCESS);
        cmd->Dispatch((width + 7) / 8, (height + 7) / 8, 1);
        Transition(cmd.Get(), flowInput.Get(), D3D12_RESOURCE_STATE_UNORDERED_ACCESS,
                   D3D12_RESOURCE_STATE_NON_PIXEL_SHADER_RESOURCE);
        FfxOpticalflowDispatchDescription dispatch {};
        dispatch.commandList = OptiFfxGetCommandListDX12(cmd.Get());
        dispatch.color = OptiFfxGetResourceDX12(flowInput.Get(), ffxGetResourceDescriptionDX12(flowInput.Get()),
                                                L"OptiScaler flow input", FFX_API_RESOURCE_STATE_COMPUTE_READ);
        // Optical Flow returns its outputs in the state given here, where they rest between frames.
        dispatch.opticalFlowVector = OptiFfxGetResourceDX12(
            flowSparse.Get(), ffxGetResourceDescriptionDX12(flowSparse.Get(), FFX_API_RESOURCE_USAGE_UAV),
            L"OptiScaler flow vectors", FFX_API_RESOURCE_STATE_COMMON);
        dispatch.opticalFlowSCD = OptiFfxGetResourceDX12(
            flowScd.Get(), ffxGetResourceDescriptionDX12(flowScd.Get(), FFX_API_RESOURCE_USAGE_UAV),
            L"OptiScaler scene change", FFX_API_RESOURCE_STATE_COMMON);
        dispatch.reset = flowFrames == 0;
        dispatch.backbufferTransferFunction = FFX_API_BACKBUFFER_TRANSFER_FUNCTION_SRGB;
        dispatch.minMaxLuminance = { 0.f, 1.f };
        flowRecordingPending = true;
        const auto flowResult = GuideProgress::Call(GuideDetail::FfxDispatch, [&] { return OptiFfxOpticalflowContextDispatch(&flowContext, &dispatch); });
        if (flowResult != FFX_OK)
        {
            if (!flowFailed)
                LOG_WARN("Present optical flow dispatch failed: result={}, recordedFrames={}",
                         static_cast<int>(flowResult), flowFrames);
            flowFailed = true;
            return false;
        }
        const bool valid = flowFrames++ >= 6;
        Transition(cmd.Get(), flowSparse.Get(), D3D12_RESOURCE_STATE_COMMON,
                   D3D12_RESOURCE_STATE_NON_PIXEL_SHADER_RESOURCE);
        if (valid)
        {
            cmd->SetDescriptorHeaps(1, heaps);
            cmd->SetComputeRootSignature(flowRoot.Get());
            cmd->SetPipelineState(flowDensify.Get());
            const UINT constants[] = { width, height, realDepth ? 1u : 0u };
            cmd->SetComputeRoot32BitConstants(1, 3, constants, 0);
            table.ptr += UINT64(2) * inc;
            cmd->SetComputeRootDescriptorTable(0, table);
            Transition(cmd.Get(), motion.Get(), D3D12_RESOURCE_STATE_NON_PIXEL_SHADER_RESOURCE,
                       D3D12_RESOURCE_STATE_UNORDERED_ACCESS);
            cmd->Dispatch((width + 7) / 8, (height + 7) / 8, 1);
            Transition(cmd.Get(), motion.Get(), D3D12_RESOURCE_STATE_UNORDERED_ACCESS,
                       D3D12_RESOURCE_STATE_NON_PIXEL_SHADER_RESOURCE);
        }
        Transition(cmd.Get(), flowSparse.Get(), D3D12_RESOURCE_STATE_NON_PIXEL_SHADER_RESOURCE,
                   D3D12_RESOURCE_STATE_COMMON);
        Transition(cmd.Get(), flowInput.Get(), D3D12_RESOURCE_STATE_NON_PIXEL_SHADER_RESOURCE,
                   D3D12_RESOURCE_STATE_COMMON);
        return valid;
    }
    bool ReadSceneCut(bool consume = true)
    {
        GuideProgress::Scope progress(GuideDetail::FfxReadback);
        if (!sceneReadbackPending)
            return false;
        if (consume)
            sceneReadbackPending = false;
        void* mapped = nullptr;
        const D3D12_RANGE range { 0, 2 * sizeof(UINT) };
        Check(GuideProgress::Call(GuideDetail::FfxMap, [&] { return flowScdReadback->Map(0, &range, &mapped); }));
        UINT scd[2] {};
        std::memcpy(scd, mapped, sizeof(scd));
        const D3D12_RANGE written { 0, 0 };
        flowScdReadback->Unmap(0, &written);
        // FidelityFX IsSceneChanged suppresses motion for the low four history bits
        // in slot 1, including the three frames after the score in slot 0 falls.
        return xefg::CurrentFfxCut(scd[1]);
    }
    void QueueSceneCut()
    {
        GuideProgress::Scope progress(GuideDetail::FfxCopyReadback);
        if (!flowCreated || flowFailed || flowFrames <= 6)
            return;
        Transition(cmd.Get(), flowScd.Get(), D3D12_RESOURCE_STATE_COMMON, D3D12_RESOURCE_STATE_COPY_SOURCE);
        D3D12_TEXTURE_COPY_LOCATION src {};
        src.pResource = flowScd.Get();
        src.Type = D3D12_TEXTURE_COPY_TYPE_SUBRESOURCE_INDEX;
        D3D12_TEXTURE_COPY_LOCATION dst {};
        dst.pResource = flowScdReadback.Get();
        dst.Type = D3D12_TEXTURE_COPY_TYPE_PLACED_FOOTPRINT;
        dst.PlacedFootprint.Footprint.Format = DXGI_FORMAT_R32_UINT;
        dst.PlacedFootprint.Footprint.Width = 3;
        dst.PlacedFootprint.Footprint.Height = dst.PlacedFootprint.Footprint.Depth = 1;
        dst.PlacedFootprint.Footprint.RowPitch = 256;
        cmd->CopyTextureRegion(&dst, 0, 0, 0, &src, nullptr);
        Transition(cmd.Get(), flowScd.Get(), D3D12_RESOURCE_STATE_COPY_SOURCE, D3D12_RESOURCE_STATE_COMMON);
        sceneReadbackPending = true;
    }
    struct GuideFrame { bool valid=false, reset=true, sceneCut=false, useF5=false, depthReversed=false; };
    // Input is COMPUTE_READ; the owned motion/depth textures enter in COMMON and
    // leave in COMPUTE_READ. They remain alive through this Context's fence.
    GuideFrame PrepareGuides(ID3D12Resource* realDepth,DlssNr::LegacyFrame::SourceStamp source,bool neural,
                             UINT renderWidth=0,UINT renderHeight=0,Dx12SceneDepth::GuideLease* lease=nullptr,
                             ID3D12GraphicsCommandList* cutList=nullptr)
    {
        GuideProgress::Scope progress(GuideDetail::GuidePrepare);
        // Upscaling layout: the depth has the game's size and goes to the top-left of the full-size texture.
        const bool cornerDepth=realDepth && renderWidth && renderHeight;
        if (cornerDepth)
        {
            const auto desc = GuideProgress::Call(GuideDetail::InputDepthDesc, [&] { return realDepth->GetDesc(); });
            ComPtr<ID3D12Device> depthDevice;
            if (realDepth == depth.Get() || desc.Dimension != D3D12_RESOURCE_DIMENSION_TEXTURE2D ||
                desc.Width != renderWidth || desc.Height != renderHeight || desc.Format != DXGI_FORMAT_R32_FLOAT ||
                desc.SampleDesc.Count != 1 || desc.SampleDesc.Quality != 0 || desc.MipLevels != 1 ||
                desc.DepthOrArraySize != 1 || FAILED(GuideProgress::Call(GuideDetail::InputDepthDevice, [&] {
                    return realDepth->GetDevice(IID_PPV_ARGS(&depthDevice));
                })) ||
                depthDevice.Get() != device.Get())
                realDepth = nullptr;
        }
        else if (realDepth)
        {
            const auto desc = GuideProgress::Call(GuideDetail::InputDepthDesc, [&] { return realDepth->GetDesc(); });
            ComPtr<ID3D12Device> depthDevice;
            if (realDepth == depth.Get() || desc.Dimension != D3D12_RESOURCE_DIMENSION_TEXTURE2D ||
                desc.Width != width || desc.Height != height || desc.Format != DXGI_FORMAT_R32_FLOAT ||
                desc.SampleDesc.Count != 1 || desc.SampleDesc.Quality != 0 || desc.MipLevels != 1 ||
                desc.DepthOrArraySize != 1 || FAILED(GuideProgress::Call(GuideDetail::InputDepthDevice, [&] {
                    return realDepth->GetDevice(IID_PPV_ARGS(&depthDevice));
                })) ||
                depthDevice.Get() != device.Get())
                realDepth = nullptr;
        }
        ID3D12DescriptorHeap* heaps[] = { heap.Get() };
        const auto inputDepthState=usingNative ? static_cast<D3D12_RESOURCE_STATES>(heldNative.depthReceipt.trackedState)
                                              : D3D12_RESOURCE_STATE_COMMON;
        GuideProgress::Call(GuideDetail::GuideHeapBind, [&] {
            cmd->SetDescriptorHeaps(1, heaps);
        });
        auto cpu = GuideProgress::Call(GuideDetail::GuideCpuHandle, [&] { return heap->GetCPUDescriptorHandleForHeapStart(); });
        auto gpu = GuideProgress::Call(GuideDetail::GuideGpuHandle, [&] { return heap->GetGPUDescriptorHandleForHeapStart(); });
        auto clear = GuideProgress::Call(GuideDetail::GuideClearHandle, [&] { return clearCpu->GetCPUDescriptorHandleForHeapStart(); });
        for (auto r : { motion.Get(), depth.Get() })
        {
            if (r == depth.Get() && realDepth)
            {
                if(!usingNative && lease) lease->Recorded(realDepth);
                GuideProgress::Call(GuideDetail::DepthToCopyDest, [&] {
                    Transition(cmd.Get(), depth.Get(), D3D12_RESOURCE_STATE_COMMON, D3D12_RESOURCE_STATE_COPY_DEST);
                });
                if(inputDepthState!=D3D12_RESOURCE_STATE_COPY_SOURCE)
                    GuideProgress::Call(GuideDetail::InputDepthToCopySource, [&] {
                        Transition(cmd.Get(), realDepth,inputDepthState,D3D12_RESOURCE_STATE_COPY_SOURCE);
                    });
                if (cornerDepth)
                {
                    D3D12_TEXTURE_COPY_LOCATION to {}, from {};
                    to.pResource = depth.Get();
                    from.pResource = realDepth;
                    GuideProgress::Call(GuideDetail::DepthRegionCopy, [&] {
                        cmd->CopyTextureRegion(&to, 0, 0, 0, &from, nullptr);
                    });
                }
                else
                    GuideProgress::Call(GuideDetail::DepthResourceCopy, [&] {
                        cmd->CopyResource(depth.Get(), realDepth);
                    });
                if(inputDepthState!=D3D12_RESOURCE_STATE_COPY_SOURCE)
                    GuideProgress::Call(GuideDetail::InputDepthRestore, [&] {
                        Transition(cmd.Get(), realDepth,D3D12_RESOURCE_STATE_COPY_SOURCE,inputDepthState);
                    });
                GuideProgress::Call(GuideDetail::DepthCopyToRead, [&] {
                    Transition(cmd.Get(), depth.Get(), D3D12_RESOURCE_STATE_COPY_DEST, D3D12_RESOURCE_STATE_NON_PIXEL_SHADER_RESOURCE);
                });
                continue;
            }
            D3D12_UNORDERED_ACCESS_VIEW_DESC u {};
            const bool isMotion = r == motion.Get();
            u.Format = GuideProgress::Call(isMotion ? GuideDetail::MotionDesc : GuideDetail::DepthDesc,
                [&] { return r->GetDesc().Format; });
            u.ViewDimension = D3D12_UAV_DIMENSION_TEXTURE2D;
            // Distinct descriptors for the two clears, never overwritten while executing.
            GuideProgress::Call(isMotion ? GuideDetail::MotionShaderUav : GuideDetail::DepthShaderUav, [&] {
                device->CreateUnorderedAccessView(r, nullptr, &u, cpu);
            });
            GuideProgress::Call(isMotion ? GuideDetail::MotionClearUav : GuideDetail::DepthClearUav, [&] {
                device->CreateUnorderedAccessView(r, nullptr, &u, clear);
            });
            GuideProgress::Call(isMotion ? GuideDetail::MotionToUav : GuideDetail::DepthToUav, [&] {
                Transition(cmd.Get(), r, D3D12_RESOURCE_STATE_COMMON, D3D12_RESOURCE_STATE_UNORDERED_ACCESS);
            });
            float values[4] = { r == depth.Get() ? 0.5f : 0.f, 0, 0, 0 };
            GuideProgress::Call(isMotion ? GuideDetail::MotionClear : GuideDetail::DepthClear, [&] {
                cmd->ClearUnorderedAccessViewFloat(gpu, clear, r, values, 0, nullptr);
            });
            GuideProgress::Call(isMotion ? GuideDetail::MotionUavToRead : GuideDetail::DepthUavToRead, [&] {
                Transition(cmd.Get(), r, D3D12_RESOURCE_STATE_UNORDERED_ACCESS, D3D12_RESOURCE_STATE_NON_PIXEL_SHADER_RESOURCE);
            });
            const auto descriptorStride = [&] {
                return GuideProgress::Call(isMotion ? GuideDetail::MotionDescriptorStride : GuideDetail::DepthDescriptorStride,
                    [&] { return device->GetDescriptorHandleIncrementSize(D3D12_DESCRIPTOR_HEAP_TYPE_CBV_SRV_UAV); });
            };
            clear.ptr += descriptorStride();
            cpu.ptr += descriptorStride();
            gpu.ptr += descriptorStride();
        }
        const auto config = Config::Instance();
        using Preparation = F5Preparation::State;
        const bool requestF5 = !usingNative && F5Requested();
        {
            [[maybe_unused]] GuideProgress::PreserveLastError preserve;
            const auto previous = lastF5Preparation;
            if (requestF5)
                lastF5Preparation = f5Preparation.PollOrStart(device.Get(), f5Flow,
                    LmvEvidence::Source(LmvEvidence::LocalFrame(CurrentFrameIdentity(),LmvEvidence::Current()),source.identity,source.generation));
            else {
                f5Preparation.Invalidate();
                lastF5Preparation = Preparation::Idle;
            }
            if (lastF5Preparation != previous) {
                if (lastF5Preparation == Preparation::Failed) {
                    try {
                        LOG_WARN("F5 motion preparation: {}", f5Preparation.Error());
                    } catch (const std::bad_alloc&) {
                        // Optional reporting must not interrupt the effective provider.
                    }
                } else if (lastF5Preparation == Preparation::Ready)
                    LOG_INFO("NR-TRANSIENT-3 spatial cut guard available={}", f5Flow->TransientGuardAvailable());
                else if (lastF5Preparation == Preparation::Pending)
                    LOG_INFO("F5 motion preparation pending");
            }
        }
        const bool useF5 = lastF5Preparation == Preparation::Ready;
        const bool useFfx = !usingNative && !useF5 && (!requestF5 || (flowCreated && !flowFailed));
        const bool noProvider = !usingNative && !useF5 && !useFfx;
        const F5LegacyFlow::Settings flowSettings {
            config->LegacyFlowCamera.value_or_default(), config->LegacyFlowEdges.value_or_default(),
            config->LegacyFlowStillHud.value_or_default(), config->LegacyFlowBackground.value_or_default(), neural, config->NrExposureGuard.value_or_default() };
        // The existing no-upscaler route has no automatic depth-convention detection.
        // Respect its explicit FG setting. Synthetic depth is never passed to F5.
        const bool depthReversed = usingNative ? heldNative.depthReversed : config->FGXeFGDepthInverted.value_or_default();
        lastDepthReal = realDepth != nullptr;
        constexpr UINT noProviderBit=512u, nativeBit=256u, f5Bit=1u;
        constexpr UINT providerBits=noProviderBit | nativeBit | f5Bit;
        const UINT signature = (noProvider?noProviderBit:0u) | (usingNative?nativeBit:0u) | (useF5?f5Bit:0u) | (lastDepthReal ? 32u : 0u) | (depthReversed ? 64u : 0u) |
            (useF5 ? (flowSettings.camera ? 2u : 0u) | (flowSettings.edges ? 4u : 0u) |
                     (flowSettings.stillHud ? 8u : 0u) | (flowSettings.background ? 16u : 0u) | (flowSettings.exposureGuard ? 128u : 0u) : 0u);
        using Reset=FrameLifecycle::ResetReason;
        const auto identity=CurrentFrameIdentity();
        const std::string_view provider=usingNative ? "native" : useF5 ? "F5" : useFfx ? "FFX" : "none";
        if(loggedFlowProvider!=provider){
            GuideProgress::Scope transition(GuideDetail::FlowProviderTransition);
            [[maybe_unused]] GuideProgress::PreserveLastError preserve;
            LOG_INFO("GUIDE-PROVIDER old={} new={} source={}/{} session={} render={} present={} swapchain={} viewport={}",
                     loggedFlowProvider,provider,source.identity,source.generation,identity.sessionGeneration,
                     identity.renderFrameId,identity.presentId,identity.swapchainGeneration,identity.viewportId);
            loggedFlowProvider=provider;
        }
        Reset boundary=Reset::None;
        if(lastSubmittedIdentity.Valid() && identity.Valid()) {
            if(lastSubmittedIdentity.sessionGeneration!=identity.sessionGeneration ||
               lastSubmittedIdentity.viewportId!=identity.viewportId ||
               lastSubmittedIdentity.renderFrameId>=identity.renderFrameId)boundary=Reset::FrameIdentityDiscontinuity;
            else if(lastSubmittedIdentity.swapchainGeneration!=identity.swapchainGeneration)boundary=Reset::SwapchainGenerationChanged;
        }
        if (signature != flowSignature) {
            if(boundary==Reset::None && flowSignature!=UINT_MAX) {
                const auto changed=flowSignature ^ signature;
                if(changed & providerBits) boundary=Reset::ProviderReinit;
                else if(changed & (2u|4u|8u|16u|64u|128u))boundary=Reset::UserRequest;
            }
            // WaitForFrame above has completed before any histories or descriptors are reused.
            // FFX matches color alone. Arrival, loss or inversion of depth changes
            // this frame's densification and downstream history, but not the
            // consecutive color pair or its pending scene-cut measurement.
            if (!useFfx || (flowSignature & providerBits) != 0) {
                if (f5Flow) GuideProgress::Call(GuideDetail::F5Reset, [&] { return f5Flow->Reset(); });
                flowFrames = 0;
                sceneReadbackPending = false;
            }
            flowSignature = signature;
            ++guideEpoch;
        }
        if (boundary == Reset::ProviderReinit) {
            Lemmylevni::F5Auto::Follow(f5Auto,
                static_cast<std::uint32_t>(config->F5AutoFfxPercent.value_or_default()),
                config->LegacyFlowEngine.value_or_default());
            Lemmylevni::F5Auto::NoteReset(f5Auto);
        }
        lastGuideFrame={source,guideEpoch,serial+1,width,height,identity,boundary};
        bool flowValid = false, sceneCut = false;
        if(usingNative) {
            CopyNativeMotion();
            flowValid=true;
        } else if (useF5) {
            sceneCut = GuideProgress::Call(GuideDetail::F5Readback, [&] { return f5Flow->ReadSceneCut(); });
            flowValid = GuideProgress::Call(GuideDetail::F5Record, [&] { return f5Flow->Record(cmd.Get(), input.Get(), format, lastDepthReal ? depth.Get() : nullptr,
                                        depthReversed, motion.Get(), width, height, flowSettings,lastGuideFrame,cutList); });
        } else if (useFfx) {
            flowValid = RecordFlow(lastDepthReal);
            sceneCut = ReadSceneCut();
            QueueSceneCut();
        }
        const bool guideReset = flowContinuity.Update(signature, flowValid, false);
        return {flowValid, guideReset, sceneCut, useF5, depthReversed};
    }
    std::string GuideMotionStatus(bool useF5, bool valid) const
    {
        if (usingNative) return "native game motion";
        if (useF5) {
            if (valid) return "F5 motion";
            if (f5Flow->Failed()) return "F5 unavailable: " + f5Flow->Error();
            return "F5 warming up";
        }
        std::string text;
        if (loggedFlowProvider == "none") text = "no motion guide";
        else if (valid) text = "FidelityFX Optical Flow";
        else if (flowFailed) text = "synthetic guides; Optical Flow unavailable";
        else text = "Optical Flow warming up";
        if (lastF5Preparation == F5Preparation::State::Pending)
            text += ", F5 preparation pending";
        else if (lastF5Preparation == F5Preparation::State::Failed)
            text.append(", F5 preparation failed: ").append(f5Preparation.Error());
        return text;
    }
    bool F5Requested() {
        const auto* config=Config::Instance();
        const auto engine=config->LegacyFlowEngine.value_or_default();
        return engine==1 && !Lemmylevni::F5Auto::UseFfx(f5Auto,
            static_cast<std::uint32_t>(config->F5AutoFfxPercent.value_or_default()),engine);
    }
    void UpdateGuideSafety(bool useF5,bool sceneCut,bool submissionProven=true,bool currentReadbackReady=true,
                           const LegacyGuideSafety::FrameStamp* previous=nullptr,
                           LegacyGuideSafety::Submission submitted=LegacyGuideSafety::Submission(),std::uint64_t completed=0,
                           const LegacyGuideSafety::Completion* observed=nullptr)
    {
        GuideProgress::Scope progress(GuideDetail::GuideSafety);
        lastUsesF5=useF5;
        lastGuideSafety=submissionProven && useF5 && f5Flow ? f5Flow->Safety(lastGuideFrame,observed) : LegacyGuideSafety::Decision{};
        if(lastGuideSafety.currentFrame && !currentReadbackReady) {
            lastGuideSafety.eligible=lastGuideSafety.fgUsable=false;
            lastGuideSafety.resetHistory=lastGuideSafety.continuityReset=false;
            lastGuideSafety.reason=LegacyGuideSafety::Reason::Pending;
        }
        lastGuideSafety.delayedUsable=submissionProven && useF5 && pipelined && !stopped && lastFlowValid && !sceneCut &&
            previous && LegacyGuideSafety::AcceptPrevious(lastGuideSafety,lastGuideFrame,*previous,submitted,completed);
        lastMfgEligible=submissionProven && !stopped && lastFlowValid &&
            (!useF5 || lastGuideSafety.delayedUsable ||
             (lastGuideSafety.currentFrame && lastGuideSafety.eligible && lastGuideSafety.fgUsable));
        if(!submissionProven || !lastFlowValid || stopped)
        {
            lastGuideSafety.eligible=lastGuideSafety.fgUsable=false;lastGuideSafety.resetHistory=lastGuideSafety.continuityReset=true;
            lastGuideSafety.reason=!submissionProven || stopped ? LegacyGuideSafety::Reason::Unknown : LegacyGuideSafety::Reason::WarmingUp;
        }
        if(sceneCut)
        {
            lastMfgEligible=false;lastGuideSafety.eligible=lastGuideSafety.fgUsable=false;
            lastGuideSafety.resetHistory=lastGuideSafety.continuityReset=true;
            lastGuideSafety.reason=LegacyGuideSafety::Reason::SceneCut;
        }
        using GS = LegacyGuideSafety::Reason;
        const bool f5Decision = lastGuideSafety.reason == GS::Ready || lastGuideSafety.reason == GS::LowConfidence;
        if(Lemmylevni::F5Auto::Observe(f5Auto,
               static_cast<std::uint32_t>(Config::Instance()->F5AutoFfxPercent.value_or_default()),
               Config::Instance()->LegacyFlowEngine.value_or_default(),
               useF5 && submissionProven && !stopped && lastFlowValid && !sceneCut && lastDepthReal &&
                   lastGuideFrame.boundaryReason==FrameLifecycle::ResetReason::None && f5Decision,
               lastGuideSafety.reason == GS::LowConfidence || lastGuideSafety.confidenceDegraded)) {
            Lemmylevni::Measure::Count(Lemmylevni::Measure::Counter::F5AutoFfx);
            [[maybe_unused]] GuideProgress::PreserveLastError preserve;
            LOG_WARN("F5-AUTO-FFX: >= {}% of the last {} F5 decisions gave no MFG guides; FidelityFX optical flow is used until the option or the motion engine changes",
                     Config::Instance()->F5AutoFfxPercent.value_or_default(),Lemmylevni::F5Auto::Window);
        }
        using R=FrameLifecycle::ResetReason;
        using S=LegacyGuideSafety::Reason;
        auto& temporalReason=lastGuideSafety.temporalReason;
        if(lastGuideFrame.boundaryReason==R::DeviceRemoved)temporalReason=R::DeviceRemoved;
        else if(sceneCut || (useF5 && lastGuideSafety.reason==S::SceneCut))temporalReason=R::SceneCut;
        else if(lastGuideFrame.boundaryReason!=R::None)temporalReason=lastGuideFrame.boundaryReason;
        else if(!submissionProven || stopped || !lastFlowValid)temporalReason=R::ResourceInvalid;
        else if(useF5 && lastGuideSafety.reason==S::Pending && !lastBridgeReset)temporalReason=R::None;
        else if(lastBridgeReset || (useF5 && (lastGuideSafety.timelineChanged ||
                    (lastGuideSafety.reason!=S::LowConfidence && lastGuideSafety.continuityReset))))
            temporalReason=R::FrameIdentityDiscontinuity;
        else if(useF5 && (lastGuideSafety.reason==S::LowConfidence || lastGuideSafety.confidenceDegraded))
            temporalReason=R::LowMotionConfidence;
        else temporalReason=R::None;
        lastReset=lastBridgeReset=FrameLifecycle::TemporalController::ResetHistory(temporalReason);
        if (lastReset) Lemmylevni::F5Auto::NoteReset(f5Auto);
        guideSafetyReport={reinterpret_cast<std::uintptr_t>(this),lastGuideFrame,lastGuideSafety,useF5,lastMfgEligible,
                           GetTickCount64()};
    }
    ID3D12Resource* CurrentRejectionMask(bool useF5,bool flowValid) const
    {
        if(!useF5 || !flowValid || !f5Flow || !LegacyGuideSafety::Valid(lastGuideFrame))return nullptr;
        const auto view=f5Flow->RejectionMask();
        if(!view.resource || !view.width || !view.height ||
           !LegacyGuideSafety::SameFrame(view.frame,lastGuideFrame) ||
           view.frame.width!=width || view.frame.height!=height)return nullptr;
        const auto desc=view.resource->GetDesc();
        if(desc.Width!=view.width || desc.Height!=view.height || desc.Format!=DXGI_FORMAT_R8_UNORM)return nullptr;
        const auto combined=D3D12_RESOURCE_STATE_NON_PIXEL_SHADER_RESOURCE | D3D12_RESOURCE_STATE_PIXEL_SHADER_RESOURCE;
        if(view.state!=D3D12_RESOURCE_STATE_NON_PIXEL_SHADER_RESOURCE && view.state!=combined)return nullptr;
        // Recorded on the current producer; the residual consumer follows it on the same owned submission.
        // No state transition: TrustMask retains its combined read-state bookkeeping.
        return view.resource;
    }
    ID3D12Resource* RecordMotionDebug(bool useF5,bool valid) {
        namespace D=native::motion_debug;
        const int selected=D::Selected();
        // Exact SL diagnostics are drawn by their own native Present owner.
        // Do not replace that owner's colour with a legacy missing-data preview first.
        if(selected<0 || State::Instance().slFGInputs.modernRoute())return nullptr;
        D::Inputs in{};in.view=static_cast<D::View>(selected);in.width=width;in.height=height;in.identity=currentIdentity;
        if(in.view==D::View::Identity){in.picture=input.Get();in.pictureFormat=AmdPreSr::ReadFormat(format);}
        if(valid && ((in.view==D::View::NativeMotion && usingNative) ||
                     (in.view==D::View::EstimatedMotion && !usingNative))) {
            in.field=motion.Get();in.fieldFormat=DXGI_FORMAT_R16G16_FLOAT;
        }else if(in.view==D::View::Confidence && useF5 && valid) {
            in.field=f5Flow->ConfidenceTexture();in.fieldFormat=DXGI_FORMAT_R16G16B16A16_FLOAT;
        }else if(in.view==D::View::Rejection) {
            in.field=CurrentRejectionMask(useF5,valid);in.fieldFormat=DXGI_FORMAT_R8_UNORM;
        }else if(in.view==D::View::Depth && lastDepthReal) {
            in.field=depth.Get();in.fieldFormat=DXGI_FORMAT_R32_FLOAT;
        }else if(in.view==D::View::SceneCut && !usingNative) {
            if(useF5)in.cut=f5Flow->CutTexture();
            else if(!flowFailed && sceneReadbackPending){in.cut=flowScd.Get();in.cutTexel=1;}
        }
        if(in.cut && !useF5)Transition(cmd.Get(),in.cut,D3D12_RESOURCE_STATE_COMMON,D3D12_RESOURCE_STATE_NON_PIXEL_SHADER_RESOURCE);
        auto* preview=debugPass.Record(device.Get(),cmd.Get(),in);
        if(in.cut && !useF5)Transition(cmd.Get(),in.cut,D3D12_RESOURCE_STATE_NON_PIXEL_SHADER_RESOURCE,D3D12_RESOURCE_STATE_COMMON);
        return preview;
    }
    // 1.1.7.3 DX12 ordered guides: UpdateGuideSafety has not run yet. Preview the same prior
    // F5 sample against the exact submitted frame, queue, list and fence before deciding whether
    // this Present can avoid the full completion wait. Kept out of Frame()'s completion region.
    bool PreviewDx12OrderedFrame(ID3D12Fence* guideFence,ID3D12GraphicsCommandList* guideList,bool submitCut,
                                 bool& currentCutReady,bool& currentSceneCut,LegacyGuideSafety::DecisionFences& f5Observed) {
        if(!f5Flow || !lastFlowValid || stopped)return false;
        const LegacyGuideSafety::Completion producerRead{
            reinterpret_cast<std::uintptr_t>(guideFence),guideFence->GetCompletedValue()};
        if(producerRead.Reached(serial) || !producerRead.Reached(previousGuideInput.serial))return false;
        const auto candidate=f5Flow->Safety(lastGuideFrame,&producerRead);
        if(!candidate.counters.pixels || !LegacyGuideSafety::AcceptPrevious(candidate,lastGuideFrame,
                previousGuideInput,{producerRead.fence,serial,reinterpret_cast<std::uintptr_t>(queue.Get()),
                    reinterpret_cast<std::uintptr_t>(guideList)},producerRead.value))return false;
        f5Observed.cut=submitCut ? cutPrefix.Observe(queue.Get(),lastGuideFrame,[&]{return RemainingGuideBudget();}) :
            producerRead;
        if(f5Observed.cut.Reached(serial))
            currentCutReady=f5Flow->ReadCurrentCut(lastGuideFrame,currentSceneCut);
        return currentCutReady && !currentSceneCut;
    }
    void PublishGuideEstimate(bool proven,ID3D12GraphicsCommandList* list,bool useF5,bool currentCutFlag) {
        GuideProgress::Scope progress(GuideDetail::GuideProof);
        using namespace FrameLifecycle;
        if(proven)lastSubmittedIdentity=lastGuideFrame.identity;
        const auto previous=previousGuideInput;
        previousGuideInput=proven?lastGuideFrame:LegacyGuideSafety::FrameStamp{};
        if(!proven || !lastFlowValid || !LegacyGuideSafety::SameSource(previous,lastGuideFrame) ||
           previous.serial+1!=lastGuideFrame.serial){
            lastMfgEligible=guideSafetyReport.mfgEligible=false;
            guideSafetyReport.producerStatus=proven?Rejection::FrameMismatch:Rejection::ProducerUnsubmitted;
            const auto key=LmvEvidence::Owner(LmvEvidence::Source(LmvEvidence::LocalFrame(lastGuideFrame.identity,LmvEvidence::Current()),
                lastGuideFrame.source.identity,lastGuideFrame.source.generation),lastGuideFrame.epoch);
            LmvEvidence::Details d{};d.valid=d.Detail;
            d.detail=static_cast<unsigned>(guideSafetyReport.producerStatus);
            if(previous.serial){d.valid|=d.Expected;d.expected=previous.serial+1;}
            if(lastGuideFrame.serial){d.valid|=d.Observed;d.observed=lastGuideFrame.serial;}
            const bool warming=proven && (!previous.serial || (LegacyGuideSafety::SameSource(previous,lastGuideFrame) && !lastFlowValid));
            LmvEvidence::Decision(LmvEvidence::Site::GuideProofDecision,key,d,
                warming?LmvEvidence::Outcome::Deferred:LmvEvidence::Outcome::Failed);
            return;
        }
        auto& e=motionEstimate;
        e.previous=previous.identity;e.current=lastGuideFrame.identity;
        e.source=usingNative?MotionSource::Native:useF5?MotionSource::F5:MotionSource::Ffx;
        e.sceneCut=currentCutFlag;
        auto& r=e.motion;
        r.identity=e.current;r.resource=reinterpret_cast<std::uintptr_t>(snapshotRecorded?snapshotMotion.Get():motion.Get());
        r.producerQueue=reinterpret_cast<std::uintptr_t>(queue.Get());r.completionFence=reinterpret_cast<std::uintptr_t>(snapshotRecorded?snapshotFence.Get():fence.Get());
        r.commandList=reinterpret_cast<std::uintptr_t>(list);r.completionValue=serial;r.resourceGeneration=guideEpoch;
        r.recordingGeneration=r.descriptorGeneration=serial;r.trackedState=r.expectedState=D3D12_RESOURCE_STATE_COMMON;
        r.lifetime=ResourceLifetime::Owned;r.stateKnown=r.submitted=true;r.nativeGameSource=usingNative;
        if(useF5 && (lastGuideSafety.currentFrame || lastGuideSafety.delayedUsable) && lastGuideSafety.counters.pixels) {
            const auto& s=lastGuideSafety;
            e.confidence={s.confidenceFrame,s.observedCompletion,
                static_cast<float>(s.counters.rejected)/s.counters.pixels,
                s.reason==LegacyGuideSafety::Reason::Ready || s.reason==LegacyGuideSafety::Reason::LowConfidence ||
                    s.reason==LegacyGuideSafety::Reason::Recovering,true};
            if(s.delayedUsable) {
                const auto& measured=s.sampleSubmission;
                e.confidence.sampleSerial=measured.value;e.confidence.producerQueue=measured.queue;
                e.confidence.completionFence=measured.fence;e.confidence.commandList=measured.list;
            }
        }
        guideSafetyReport.estimate=e;
        guideSafetyReport.producerStatus=MotionEvidence::Validate(e,lastGuideFrame.identity,r.producerQueue,
            guideCompletion.value,guideEpoch,serial,lastGuideSafety.delayedUsable);
        if(guideSafetyReport.producerStatus!=Rejection::None)lastMfgEligible=guideSafetyReport.mfgEligible=false;
    }
    void BypassSource(DlssNr::LegacyFrame::SourceStamp source,bool invalidateGuides=true)
    {
        const bool ownsGuides = source.identity && source.generation && source == guideSource;
        const bool ownsNeural = sourceHistory.Invalidate(source);
        if (ownsNeural) InvalidateNeuralHistory();
        if (ownsNeural || ownsGuides) InvalidateResidualHistory();
        if (invalidateGuides && ownsGuides)
        {
            if (!guideResetPending) AdvanceSourceEpoch();
            lastDepthReal = false;
            // This can run without a completed owner fence. Defer resource/history destruction until FollowGuideSource.
            guideResetPending=true;lastFlowValid=lastMfgEligible=false;lastGuideSafety={};
            if(guideSafetyReport.context==reinterpret_cast<std::uintptr_t>(this))
            {
                guideSafetyReport.safety={};guideSafetyReport.mfgEligible=false;guideSafetyReport.observedTick=0;
            }
        }
    }


    // With neural off only the optical-flow guides are made and the frame is left as it is. Without guides a
    // frame the runtime cannot take ends early.
    bool Frame(ID3D12Resource* back, D3D12_RESOURCE_STATES backState, const std::filesystem::path& directory,
               AmdPreSr::Settings settings, ID3D12Resource* realDepth = nullptr, bool neural = true,
               bool guides = false, DlssNr::LegacyFrame::Transport transport = DlssNr::LegacyFrame::Transport::Unknown, bool knownSdr = false,
               DlssNr::LegacyFrame::SourceStamp source = {},
               DlssNr::LegacyFrame::FrameUse frameUse = DlssNr::LegacyFrame::FrameUse::Automatic, const LayerInput* layer = nullptr,
               Dx12SceneDepth::GuideLease* lease=nullptr, GuideStage* stage=nullptr,
               std::uintptr_t nativeChain=0,FrameLifecycle::FrameIdentity callerFrame={},const NativeMotionPair* nativePair=nullptr,
               bool orderedFg=false, bool dx9HostFg=false, bool dx12OrderedGuides=false)
    {
        GuideProgress::Scope progress(GuideDetail::FrameBody);
        dx12OrderedFrame=false;
        if(crossQueueMotion) {
            auto& uses=FrameLifecycle::Dx12::Uses();
            if(guidesLeased.load() || !uses.CanReuse(crossQueueMotion.Get()) || !uses.CanReuse(crossQueueDepth.Get()))return false;
            crossQueueMotion.Reset();crossQueueDepth.Reset();
        }
        // Busy/stopped frames can return before Stage::Record sees the user's off interval.
        // This only marks CPU state. The next admitted recording retires the old FSR context.
        if (!Config::Instance()->LegacyFsrNative.value_or_default())
            legacyFsr.ObserveDisabled();
        PollNrRetirement();
        const auto wanted=Config::Instance()->NrProfile(DlssNr::Backend::RequestedKind());
        if(nrOwner.Active()==DlssNr::Backend::Kind::Off && (!wanted.enabled || !wanted.present) &&
            !guides && native::motion_debug::Selected()<0 && !Config::Instance()->LegacyFsrNative.value_or_default()){
            // A cancelled candidate can own demand without ever becoming the
            // active engine. Retire it before stopping these source callbacks.
            UpdateNr({},settings,source,directory);return false;
        }
        namespace NC = Lemmylevni::NrContinuity;
        NC::Observation observation{};
        observation.cpuStartNs=NC::CpuNowNs();
        observation.context = reinterpret_cast<std::uintptr_t>(this);
        observation.source = source.identity;
        observation.generation = source.generation;
        observation.at = GetTickCount64();
        frameToken = Lemmylevni::FrameProvenance::Published.Begin(observation.context, source.identity, source.generation, observation.at);
        const auto boundFrame=FrameLifecycle::Owners().Frame(nativeChain,
            callerFrame.Valid()?callerFrame.renderFrameId:frameToken.sequence,callerFrame.presentId,callerFrame.viewportId);
        if(const auto imported=FrameLifecycle::ImportedFrame())
            currentIdentity=(!callerFrame.Valid() || callerFrame==*imported)?*imported:FrameLifecycle::FrameIdentity{};
        else if(callerFrame.Valid())
            currentIdentity=boundFrame && *boundFrame==callerFrame?callerFrame:FrameLifecycle::FrameIdentity{};
        else currentIdentity=boundFrame.value_or(FrameLifecycle::FrameIdentity{resourceSession,frameToken.sequence,0,source.generation,0});
        motionEstimate={};snapshotRecorded=false;guideCompletion={};
        observation.frameSequence=frameToken.sequence;
        const auto observedDesc = back->GetDesc();
        observation.width = static_cast<unsigned>(observedDesc.Width);
        observation.height = observedDesc.Height;
        observation.format = static_cast<unsigned>(observedDesc.Format);
        // Observation only. No inferred scene size, camera jitter or native ownership.
        fsrObservation={};
        fsrObservation.source=source;
        fsrObservation.transport=transport;
        fsrObservation.output={observation.width,observation.height};
        fsrObservation.frameId=frameToken.sequence; // observation sequence, not engine frame ID
        fsrObservation.deviceId=reinterpret_cast<std::uintptr_t>(device.Get());
        fsrObservation.queueId=reinterpret_cast<std::uintptr_t>(queue.Get());
        colourObservation={};
        colourObservation.neural=neural;
        colourObservation.requested=Config::Instance()->NrColourGuard.value_or_default();
        std::string observationDetail;
        struct ContinuityGuard {
            NC::Observation& value; std::string& detail; Context& owner;
            GuideStage* stage;
            GuideStage submitStage=GuideStage::Submission;
            int exceptions = std::uncaught_exceptions();
            ~ContinuityGuard() noexcept {
                GuideProgress::Scope progress(GuideDetail::ContinuityPublish);
                try {
                    if (stage) {
                        *stage = Lemmylevni::Telemetry::FrameGuideStage(value.outcome,
                            std::uncaught_exceptions() > exceptions, owner.frameSubmissionUnconfirmed,
                            submitStage);
                    }
                    if (std::uncaught_exceptions() > exceptions) value.outcome = NC::Outcome::Exception;
                    value.cpuTotalUs=NC::ElapsedUs(value.cpuStartNs);
                    value.detail = detail.c_str();
                    NC::Published.Observe(value);
                    const auto colourGate=AmdPreSr::NrColourGuard::Classify(owner.colourObservation);
                    AmdPreSr::NrColourGuard::PublishedGate.store(colourGate);
                    AmdPreSr::NrColourGuard::PublishedGateAt.store(value.at);
                    static std::uint64_t lastLog = 0;
                    if (!lastLog || value.at - lastLog >= 2000) {
                        lastLog = value.at;
                        const auto v = NC::Published.Read(GetTickCount64());
                        LOG_INFO("NR-CONTINUITY ctx={} source={}/{} size={}x{} format={} calls={} real={} zeroPass={} unknown={} off={} skipped={} maxSkip={} reason={} guideReset={} sourceReset={} foveationReset={} nrOnReset={} sceneCut={} flow={} lastProblemAt={} lastProblem={}",
                            v.context,v.source,v.generation,v.width,v.height,v.format,v.frames,v.real,v.bypass,v.unknown,v.off,v.skipped,v.maxSkipStreak,
                            static_cast<unsigned>(v.outcome),v.guideResets,v.sourceResets,v.foveationResets,v.nrOnResets,v.sceneCuts,v.flowValid,v.lastProblemAt,v.lastProblem.data());
                        LOG_INFO("NR-TIMING-135 ctx={} cpuUs={} waitUs={} guideUs={} recordUs={} submitUs={} intervalN={} intervalP50Ms={:.3f} intervalP95Ms={:.3f} intervalMaxMs={:.3f} inputAgeKnown={} inputAgeMs={} runtimeFrame={} lastReset={} resetAt={} logDropped={} stageSamples={} cpuMaxUs={} waitMaxUs={} guideMaxUs={} recordMaxUs={} submitMaxUs={} completionWaitUs={} completionWaitMaxUs={} completionWaited={} provider={} guideBudgetMs={} cutDeadline={} evidence=CPU-and-fence-wait-not-GPU-duration ordered={}",
                            v.context,v.cpuTotalUs,v.waitUs,v.guideUs,v.recordUs,v.submitUs,v.intervalCount,
                            v.intervalP50Ms,v.intervalP95Ms,v.intervalMaxMs,v.resultAgeKnown,v.resultAgeMs,v.resultFrame,
                            v.lastResetFlags,v.lastResetAt,DroppedLogMessages(),v.stageSamples,v.cpuMaxUs,v.waitMaxUs,v.guideMaxUs,v.recordMaxUs,v.submitMaxUs,v.completionWaitUs,v.completionWaitMaxUs,v.completionWaited,
                            owner.usingNative?"native":owner.lastUsesF5?"f5":owner.lastFlowValid?"ffx":"none",
                            owner.liveGuideBudget,owner.cutDeadline,static_cast<unsigned>(owner.dx12OrderedFrame));
                        {
                            // 1.1.7.2: why frame generation lost frames in the last two seconds. Counters only,
                            // written at most every 2 s and only when something happened.
                            using M=Lemmylevni::Measure::Counter;
                            static std::uint64_t previous[static_cast<std::size_t>(M::Count)]{};
                            const auto delta=[&](M c){
                                const auto i=static_cast<std::size_t>(c);
                                const auto now=Lemmylevni::Measure::Totals[i].load(std::memory_order_relaxed);
                                const auto d=now-previous[i];previous[i]=now;return d;};
                            const auto busy=delta(M::NrQueueBusy),cap=delta(M::NrCapSkip),stopped=delta(M::NrTimedOut),
                                late=delta(M::F5CutLate),withheld=delta(M::F5Withheld),xeFail=delta(M::XefgAdmissionFailed),
                                xeRecovered=delta(M::XefgAdmissionRecovered),anrPause=delta(M::AnrGuidePause),gapReset=delta(M::GuideGapReset);
                            if(busy||cap||stopped||late||withheld||xeFail||xeRecovered||anrPause||gapReset)
                                LOG_WARN("GUIDE-HEALTH-1172 ctx={} son 2 sn: kare atlandı (kuyruk)={} kare atlandı (bekleme sınırı {} ms)={} NR durdu={} "
                                         "F5 kesme geç={} kılavuz verilmedi={} XeMFG SetEnabled hatası={} XeMFG kurtarıldı={} ANR kılavuz duraklaması={} "
                                         "kısa kılavuz boşluğu FG açık={} sağlayıcı={} completionWaitMaxUs={} (atlanan kare NR/F5 geçmişini sıfırlar; FG birkaç kare üretmez) ordered={}",
                                         value.context,busy,owner.liveGuideBudget,cap,stopped,late,withheld,xeFail,xeRecovered,anrPause,gapReset,
                                         owner.usingNative?"native":owner.lastUsesF5?"f5":owner.lastFlowValid?"ffx":"none",v.completionWaitMaxUs,static_cast<unsigned>(owner.dx12OrderedFrame));
                        }
                        // FinishExport runs after this guard, so the retained export can
                        // be from an earlier input. Its own identity/time stay explicit.
                        const auto& producer=guideSafetyReport;
                        const bool producerObserved=producer.context==value.context && producer.observedTick &&
                            LegacyGuideSafety::Valid(producer.frame) &&
                            LegacyGuideSafety::SameFrame(producer.frame,owner.lastGuideFrame);
                        const auto& exported=owner.lastGuideExport;
                        const auto exportNow=GetTickCount64();
                        const bool exportAgeKnown=exported.observedTick && exported.observedTick<=exportNow;
                        const auto& identity=exported.frame.identity;
                        const auto& estimate=exported.estimateCurrent;
                        LOG_INFO("NR-GUIDE-EXPORT ctx={} producerObserved={} producerStatus={} producerSource={}/{} producerEpoch={} producerSerial={} producerAt={} "
                                 "exportStatus={} exportReceipt={} exportSource={}/{} exportEpoch={} exportSerial={} exportAt={} exportAgeKnown={} exportAgeMs={} "
                                 "exportIdentity={}/{}/{}/{}/{} estimateIdentity={}/{}/{}/{}/{} mainChecked={} completed={} required={} postChecked={} postCompleted={} postRequired={} evidence=CPU-fence-observation-not-GPU-duration",
                            value.context,producerObserved,producerObserved?FrameLifecycle::Name(producer.producerStatus):"unobserved",
                            producer.frame.source.identity,producer.frame.source.generation,producer.frame.epoch,producer.frame.serial,producer.observedTick,
                            GuideExportName(exported.result),FrameLifecycle::Name(exported.receiptStatus),
                            exported.frame.source.identity,exported.frame.source.generation,exported.frame.epoch,exported.frame.serial,
                            exported.observedTick,exportAgeKnown,exportAgeKnown?exportNow-exported.observedTick:0,
                            identity.sessionGeneration,identity.renderFrameId,identity.presentId,identity.swapchainGeneration,identity.viewportId,
                            estimate.sessionGeneration,estimate.renderFrameId,estimate.presentId,estimate.swapchainGeneration,estimate.viewportId,
                            exported.mainChecked,exported.completed,exported.required,exported.postChecked,exported.postCompleted,exported.postRequired);
                        const auto p=Lemmylevni::FrameProvenance::Published.Read(GetTickCount64());
                        LOG_INFO("NR-PROVENANCE-136 source={}/{} input={} completed={} runtime={} observedAt={} ageKnown={} ageMs={} fgDelivery={} presentAccepted={} evidence=consumer-fence-observed-not-scanout",
                            p.current.token.source,p.current.token.generation,p.current.token.sequence,p.completed.token.sequence,
                            p.completed.runtimeFrame,p.completed.observedAt,p.ageKnown,p.ageMs,p.current.sdkId,p.current.presentSucceeded);
                        const auto fsr=lemmylevni::legacy::InspectFinalImage141(owner.fsrObservation);
                        LOG_INFO("FSR-141 kaynak={}/{} cikis={}x{} yakalananDerinlik={} tahminiHareket={} asama={} gpuMs={:.2f} yukseltmeDuzeni={} render={}x{}; jitter yok, hareket goruntuden tahmin, HUD goruntunun icinde",
                            fsr.frame.streamId,fsr.frame.epoch,fsr.frame.display.width,fsr.frame.display.height,
                            fsr.capturedDepth,fsr.estimatedFlow,LegacyFsr::PublishedPhase.load(),
                            LegacyFsr::PublishedPhase.load()==static_cast<unsigned>(LegacyFsr::Phase::Active)?LegacyFsr::PublishedGpuMs.load():0.f,
                            LegacyFsr::PublishedLayout.load(),LegacyFsr::PublishedRenderWidth.load(),LegacyFsr::PublishedRenderHeight.load());
                        const auto& c=owner.colourObservation;
                        const auto& cc=*Config::Instance();
                        LOG_INFO("NR-COLOUR-141 ctx={} requested={} gate={} modelRecorded={} modelAdmitted={} applyModel={} identityValid={} colourKnown={} colourActive={} referenceStatus={} manualLock={} limit={:.2f}; reference-ready-is-not-proof-of-pixel-correction",
                            value.context,c.requested,AmdPreSr::NrColourGuard::GateName(colourGate),
                            c.modelRecorded,c.modelAdmitted,c.applyModel,c.identityValid,c.colourKnown,c.colourActive,
                            static_cast<unsigned>(AmdPreSr::NrColourGuard::PublishedStatus.load()),
                            cc.NrColourGuardManualLock.value_or_default(),
                            cc.NrColourGuardManualLock.value_or_default()?cc.NrColourGuardManualLimit.value_or_default():cc.NrColourGuardLimit.value_or_default());
                        if (owner.f5Flow)
                            LOG_INFO("NR-TRANSIENT-3 ctx={} available={} suppressed={} nrLocalMaskAvailable={}",
                                value.context, owner.f5Flow->TransientGuardAvailable(), owner.f5Flow->TransientSuppressed(), owner.f5Flow->LocalConfidenceAvailable());
                    }
                } catch (...) {} // Observability must not alter the present path.
            }
        } continuityGuard{observation, observationDetail, *this, stage};
        struct HistoryGuard { Context& owner; DlssNr::LegacyFrame::SourceStamp source; bool kept=false,guideSubmitted=false;
            ~HistoryGuard(){GuideProgress::Scope progress(GuideDetail::FrameFinalization);if(!kept)owner.BypassSource(source,!guideSubmitted || owner.stopped);} } historyGuard{*this,source};
        lastMfgEligible=lastUsesF5=false;lastGuideSafety={};lastGuideFrame={};
        currentCut={};submittedGuideFrame={};
        guideSafetyReport={reinterpret_cast<std::uintptr_t>(this),{},{},false,false,0};
        if (stopped && !Resume()) {
            observation.outcome = NC::Outcome::Stopped;
            return false;
        }
        lastFlowValid = false;
        stableLast = false;
        // One job the GPU held for seconds switches NR off, as on the upscaler path: Enable NR turns it on again.
        // Frame generation's guides are still made from this frame.
        if (neural && DlssNr::AmdBridge::StandDownIfTripped())
        {
            observation.outcome = NC::Outcome::Stopped;
            observationDetail = DlssNr::AmdBridge::StandDownNote();
            status = "NR without upscaling: " + DlssNr::AmdBridge::StandDownNote();
            if (!guides && native::motion_debug::Selected()<0)
                return false;
            neural = false;
        }
        // The previous frame ran on the GPU while the game prepared this one; its list and descriptors are reused now.
        cutDeadline=orderedFg && F5Requested();
        namespace Pacing=Lemmylevni::FramePacing;
        const int chosenBudget=Config::Instance()->NrQueueBudgetMs.value_or_default();
        // 1.1.7.2: -1 ("do not limit the wait", the menu default) is the established wait for guide frames too.
        // Until 1.1.7.1 a guide frame silently used 16 ms here. A previous frame that finished later skipped this
        // frame's NR and guides: NR and F5 history were reset and XeFG (Off/probe/On) or ANR (guide pause) stopped
        // generating for several frames. Heavier GPU work (F5, NR) crossed 16 ms more often. 0..16 stays opt-in.
        const int waitBudget=guides && chosenBudget>=0 ? std::clamp(chosenBudget,0,16) : chosenBudget;
        // 1.1.4 C1: shared Present deadline (default 100 ms); 4000 restores the established unbounded wait path.
        const unsigned nrOnlyCap=static_cast<unsigned>(std::clamp(
            Config::Instance()->NrPresentWaitCapMs.value_or_default(),16,4000));
        const bool capNrOnly=chosenBudget<0 && nrOnlyCap<4000u;
        liveGuideBudget=guides?(waitBudget>=0?static_cast<unsigned>(waitBudget):capNrOnly?nrOnlyCap:4000u):0u;
        liveGuideStart=guides?observation.cpuStartNs:0;
        const auto frameGrant=[&] {
            if(guides && waitBudget>=0)return MotionEvidence::RemainingMs(static_cast<unsigned>(waitBudget),observation.cpuStartNs,NC::CpuNowNs(),cutDeadline);
            if(capNrOnly)return MotionEvidence::RemainingMs(nrOnlyCap,observation.cpuStartNs,NC::CpuNowNs(),true);
            return Pacing::WaitBudget(waitBudget);
        };
        // Classification budget: capped NR-only frames are Busy (skip NR this frame), not Timeout.
        const int classifyBudget=capNrOnly?0:waitBudget;
        bool previousFrameReady=false;
        {NC::CpuSpan wait(observation.waitUs);
         previousFrameReady=Lemmylevni::Diagnostics::HostProgress::Call(
             Lemmylevni::Diagnostics::HostProgress::Phase::NrFrameWait, GuideDetail::FramePriorWait,
             [&] { return WaitForFrame(frameGrant()); });}
        auto admission=Pacing::State::Ready;
        if (!previousFrameReady)
        {
            const auto postAdmission=postFence?Pacing::Classify(GuideProgress::Call(GuideDetail::PostFenceRead, [&] { return postFence->GetCompletedValue(); }),postSerial,
                postSubmissionUnconfirmed,classifyBudget):Pacing::State::Ready;
            admission=postAdmission!=Pacing::State::Ready?postAdmission:
                Pacing::Classify(GuideProgress::Call(GuideDetail::FrameFenceRead, [&] { return fence->GetCompletedValue(); }),serial,frameSubmissionUnconfirmed,classifyBudget);
            // A fence can complete between the budgeted wait and the classification above.
            // Finalize the same ownership checks without waiting again, including post resources.
            if (admission==Pacing::State::Ready && !WaitForFrame(0))
                admission=Pacing::State::Unsafe;
        }
        Pacing::Published.Observe(observation.context,GetTickCount64(),admission,waitBudget);
        if (admission!=Pacing::State::Ready)
        {
            if(admission==Pacing::State::Busy){
                if(capNrOnly){
                    const ULONGLONG nowTick=GetTickCount64();
                    if(!nrOnlyBusySince)nrOnlyBusySince=nowTick;
                    else if(nowTick-nrOnlyBusySince>=4000){
                        // Same outcome as the old 4 s wait: a real hang still stops NR.
                        nrOnlyBusySince=0;
                        Lemmylevni::Measure::Count(Lemmylevni::Measure::Counter::NrTimedOut);
                        observation.outcome=NC::Outcome::Timeout;
                        TimedOut("on the previous frame (wait cap held 4 s)");
                        return false;
                    }
                    Lemmylevni::Measure::Count(Lemmylevni::Measure::Counter::NrCapSkip);
                } else {
                    Lemmylevni::Measure::Count(Lemmylevni::Measure::Counter::NrQueueBusy);
                }
                observation.outcome=NC::Outcome::QueueBusy;
                status="Önceki NR işi sürüyor; bu kare bekleme bütçesi nedeniyle atlandı";
                return false;
            }
            observation.outcome = admission==Pacing::State::Unsafe ? NC::Outcome::Stopped : NC::Outcome::Timeout;
            Lemmylevni::Measure::Count(Lemmylevni::Measure::Counter::NrTimedOut);
            TimedOut("on the previous frame");
            return false;
        }
        nrOnlyBusySince=0;
        const bool useLayers=neural && layer && layer->texture && Lemmylevni::NrLayers::Matches(layer->stamp,layer->expected);
        Lemmylevni::NrLayers::StatusAt=GetTickCount64();Lemmylevni::NrLayers::Status=Config::Instance()->NrHudLayers.value_or_default()?(useLayers?2:1):0;
        layerHeld.Reset();
        if(useLayers)layerHeld=layer->texture;
        if(useLayers!=lastLayerInput){
            guideResetPending=true;sourceHistory.Invalidate();
            InvalidateNeuralHistory();
            InvalidateResidualHistory();
            AdvanceSourceEpoch();
            lastLayerInput=useLayers;
        }
        namespace Telemetry = Lemmylevni::Telemetry;
        auto& telemetry = Telemetry::For(Telemetry::Route::Neural);
        const auto telemetryId = reinterpret_cast<std::uintptr_t>(this);
        const bool measure = telemetry.Enabled();
        const bool sameSource = telemetrySource == source;
        if (!sameSource) ++telemetryEpoch;
        if (measure)
        {
            GuideProgress::Scope progress(GuideDetail::Telemetry);
            if (!sameSource) telemetry.ResetContext(telemetryId);
            telemetry.SetContext(telemetryId);
            telemetry.SetSourceEpoch(telemetryId,telemetryEpoch);
            const auto samples = stageTimer.Poll();
            if (timingSource == source && timingEpoch == telemetryEpoch)
            {
                if (samples[0] && timingNeuralSubmitted)
                    telemetry.GpuSample(telemetryId, Telemetry::Stage::Neural, *samples[0], stageTimer.SampleTime(), timingModel);
                if (samples[1]) telemetry.GpuSample(telemetryId, Telemetry::Stage::Flow, *samples[1], stageTimer.SampleTime());
                // Poll only returns completed query intervals. Keep log evidence
                // on the same source/epoch and never manufacture a zero for an
                // unmeasured stage; this adds no waits or query submissions.
                const auto now = Util::MillisecondsNow();
                const bool nrKnown = samples[0].has_value() && timingNeuralSubmitted;
                const bool fresh = now >= stageTimer.SampleTime() && now - stageTimer.SampleTime() <= 2000.0;
                if (dx9HostFg && fresh && nrKnown)
                    Lemmylevni::Measure::RecordFgGpuNeural(stageTimer.SampleTime(), *samples[0]);
                if (fresh && (nrKnown || samples[1]) && (timingLogAt < 0 || now - timingLogAt >= 2000.0))
                {
                    LOG_INFO("FG-GPU-20261115 kaynak={} epoch={} f5={} kilavuzVar={} kilavuzMs={:.3f} nrVar={} nrMs={:.3f} sdkFgMs=olculmedi kanit=tamamlanan-GPU-araligi",
                             timingSource.identity, timingEpoch, timingUsesF5,
                             samples[1].has_value(), samples[1].value_or(-1.0), nrKnown,
                             nrKnown ? *samples[0] : -1.0);
                    timingLogAt = now;
                }
            }
            (void)stageTimer.Init(device.Get());
        }
        telemetrySource = source;
        if (guides) GuideProgress::Call(GuideDetail::Telemetry, [&] { return LegacyLatency::Prepare(device.Get()); });
        heldBack.Reset();
        if (serial >= retiredUntil)
        {
            retired[0].Reset();
            retired[1].Reset();
        }
        auto desc = back->GetDesc();
        // Every frame: a game can switch the same backbuffer to HDR10 in its settings.
        const bool sourceSdr=DlssNr::LegacyFrame::SourceSdr(source,knownSdr,
            desc.Format==DXGI_FORMAT_R8G8B8A8_UNORM || desc.Format==DXGI_FORMAT_B8G8R8A8_UNORM);
        if (!SdrBackBuffer(desc.Format) || !sourceSdr)
        {
            colourObservation.supported=false;
            // Encoding can change without replacing this surface/context. Keep
            // leases intact, invalidate the palette epoch before the early exit.
            if(colourGuard)colourGuard->Observe(false);
            AmdPreSr::NrColourGuard::PublishedStatus.store(AmdPreSr::NrColourGuard::Status::Unsupported);
            if (!formatReported)
                LOG_WARN("NR without upscaling: backbuffer format {} is {}; no NR and no XeFG guides",
                         (UINT) desc.Format, UnsupportedNote(desc.Format));
            formatReported = true;
            observation.outcome = NC::Outcome::UnsupportedFormat;
            status = "NR without upscaling: unsupported backbuffer format";
            return false;
        }
        if (!input)
        {
            if (desc.Format == DXGI_FORMAT_B8G8R8A8_UNORM && !(desc.Flags & D3D12_RESOURCE_FLAG_ALLOW_RENDER_TARGET))
            {
                observation.outcome = NC::Outcome::UnsupportedFormat;
                status = "NR without upscaling: BGRA backbuffer cannot be a render target";
                return false;
            }
            width = (UINT) desc.Width;
            height = desc.Height;
            format = desc.Format;
            input = Texture(format, D3D12_RESOURCE_FLAG_NONE);
            // BGRA is drawn back (ComposeBgra); RGBA8 and R10G10B10A2 are written by the compose shader and copied.
            if (format != DXGI_FORMAT_B8G8R8A8_UNORM)
                output = Texture(format, D3D12_RESOURCE_FLAG_ALLOW_UNORDERED_ACCESS);
            motion = Texture(DXGI_FORMAT_R16G16_FLOAT, D3D12_RESOURCE_FLAG_ALLOW_UNORDERED_ACCESS);
            depth = Texture(DXGI_FORMAT_R32_FLOAT, D3D12_RESOURCE_FLAG_ALLOW_UNORDERED_ACCESS);
        }
        if (desc.Width != width || desc.Height != height || desc.Format != format)
        {
            observation.outcome = NC::Outcome::Resize;
            status = "NR without upscaling: output size changed; waiting for swapchain reset";
            return false;
        }
        // Prepare once per size as soon as the split route is requested, including
        // a later enable on an existing Context; model readiness is not required.
        if(guides && pipelined && neural && !snapshotAllocationAttempted &&
           DlssNr::Backend::MochizukiFrameRequest(DlssNr::Backend::RequestedSelection()).kind==DlssNr::Backend::Kind::Mochizuki) {
            snapshotAllocationAttempted=true;
            try {
                if(!snapshotFence)Check(device->CreateFence(0,D3D12_FENCE_FLAG_NONE,IID_PPV_ARGS(&snapshotFence)));
                snapshotMotion=Texture(DXGI_FORMAT_R16G16_FLOAT,D3D12_RESOURCE_FLAG_NONE);
                snapshotDepth=Texture(DXGI_FORMAT_R32_FLOAT,D3D12_RESOURCE_FLAG_NONE);
            } catch(const std::exception&) {
                // The ordinary guide resources still follow the general frame fence.
                snapshotMotion.Reset();snapshotDepth.Reset();
            }
        }
        FollowGuideSource(source);
        debugPass.RetireInputs();heldBack.Reset();heldNative={};
        usingNative=nativePair && nativePair->mv.Get()!=motion.Get() && nativePair->depth.Get()!=depth.Get() &&
            nativePair->Accept(currentIdentity,device.Get(),queue.Get(),width,height);
        if(usingNative){heldNative=*nativePair;realDepth=heldNative.depth.Get();}
        bool record=false; // Set only after this real source accepts a prepared target.
        Check(GuideProgress::Call(GuideDetail::AllocatorReset, [&] { return allocator->Reset(); }));
        Check(GuideProgress::Call(GuideDetail::ListReset, [&] { return cmd->Reset(allocator.Get(), nullptr); }));
        GuideRecordingGuard guideWork{*this};
        if (postLut) postLut->Reset(cmd.Get(),true);
        if (sourceDetail) sourceDetail->Reset(cmd.Get(),true);
        if (colourGuard) colourGuard->Reset(cmd.Get(),true);
        if (layers) layers->Reset(cmd.Get(),true);
        if (foveation) foveation->Reset(cmd.Get(),true);
        stageTimer.Discarded(cmd.Get(),true);
        ID3D12Resource* nrInput=useLayers?layer->texture.Get():back;
        const auto nrInputState=useLayers?layer->state:backState;
        if(useLayers){
            if(!layerOriginal){
                auto d=back->GetDesc();d.Flags=D3D12_RESOURCE_FLAG_NONE;
                D3D12_HEAP_PROPERTIES heap{};heap.Type=D3D12_HEAP_TYPE_DEFAULT;
                Check(device->CreateCommittedResource(&heap,D3D12_HEAP_FLAG_NONE,&d,D3D12_RESOURCE_STATE_NON_PIXEL_SHADER_RESOURCE,nullptr,IID_PPV_ARGS(&layerOriginal)));
            }
            Transition(cmd.Get(),back,backState,D3D12_RESOURCE_STATE_COPY_SOURCE);
            Transition(cmd.Get(),layerOriginal.Get(),D3D12_RESOURCE_STATE_NON_PIXEL_SHADER_RESOURCE,D3D12_RESOURCE_STATE_COPY_DEST);
            cmd->CopyResource(layerOriginal.Get(),back);
            Transition(cmd.Get(),layerOriginal.Get(),D3D12_RESOURCE_STATE_COPY_DEST,D3D12_RESOURCE_STATE_NON_PIXEL_SHADER_RESOURCE);
            Transition(cmd.Get(),back,D3D12_RESOURCE_STATE_COPY_SOURCE,backState);
        }
        Transition(cmd.Get(), nrInput, nrInputState, D3D12_RESOURCE_STATE_COPY_SOURCE);
        Transition(cmd.Get(), input.Get(), D3D12_RESOURCE_STATE_COMMON, D3D12_RESOURCE_STATE_COPY_DEST);
        // Upscaling layout: the working copy is the canvas (game image in its top-left), not the stretched backbuffer.
        const auto upscaleSource=LegacyFsr::PendingSource;
        bool upscaleLayout=false;
        if(upscaleSource.canvas && !upscaleSource.nrFirst && !useLayers && Config::Instance()->LegacyFsrNative.value_or_default()){
            const auto cd=upscaleSource.canvas->GetDesc();ComPtr<ID3D12Device> canvasDevice;
            upscaleLayout=SUCCEEDED(upscaleSource.canvas->GetDevice(IID_PPV_ARGS(&canvasDevice))) && canvasDevice.Get()==device.Get() && cd.Width==desc.Width && cd.Height==desc.Height && cd.Format==desc.Format &&
                upscaleSource.renderWidth && upscaleSource.renderHeight &&
                upscaleSource.renderWidth<=width && upscaleSource.renderHeight<=height;
        }
        LegacyFsr::PublishedLayout.store(upscaleLayout);
        CaptureBorrowedCanvas(upscaleLayout?upscaleSource.canvas:
            (upscaleSource.nrFirst && upscaleSource.canvas==back?back:nullptr));
        GuideProgress::Call(GuideDetail::InputCopy, [&] { return cmd->CopyResource(input.Get(), upscaleLayout?upscaleSource.canvas:nrInput); });
        Transition(cmd.Get(), nrInput, D3D12_RESOURCE_STATE_COPY_SOURCE, nrInputState);
        Transition(cmd.Get(), input.Get(), D3D12_RESOURCE_STATE_COPY_DEST,
                   D3D12_RESOURCE_STATE_NON_PIXEL_SHADER_RESOURCE);
        // Copy the very same image selected above. This prefix restores its source and input
        // to their entry states, and executes before the ordinary frame recording.
        ID3D12GraphicsCommandList* cutList=nullptr;
        if(orderedFg && !usingNative && F5Requested()) {
            auto* colour=upscaleLayout?upscaleSource.canvas:nrInput;
            const auto state=colour==nrInput?nrInputState:D3D12_RESOURCE_STATE_COPY_SOURCE;
            cutList=cutPrefix.Begin(device.Get());
            if(cutList) {
                if(state!=D3D12_RESOURCE_STATE_COPY_SOURCE)Transition(cutList,colour,state,D3D12_RESOURCE_STATE_COPY_SOURCE);
                Transition(cutList,input.Get(),D3D12_RESOURCE_STATE_COMMON,D3D12_RESOURCE_STATE_COPY_DEST);
                cutList->CopyResource(input.Get(),colour);
                if(state!=D3D12_RESOURCE_STATE_COPY_SOURCE)Transition(cutList,colour,D3D12_RESOURCE_STATE_COPY_SOURCE,state);
                Transition(cutList,input.Get(),D3D12_RESOURCE_STATE_COPY_DEST,D3D12_RESOURCE_STATE_NON_PIXEL_SHADER_RESOURCE);
            }
        }
        if (measure) stageTimer.Begin(1,cmd.Get());
        const auto guideStart=NC::CpuNowNs();
        const auto preparedGuides = PrepareGuides(realDepth,source,neural,
            upscaleLayout?upscaleSource.renderWidth:0,upscaleLayout?upscaleSource.renderHeight:0,lease,cutList);
        if(cutList) {
            Transition(cutList,input.Get(),D3D12_RESOURCE_STATE_NON_PIXEL_SHADER_RESOURCE,D3D12_RESOURCE_STATE_COMMON);
            Check(cutPrefix.Close());
        }
        const bool submitCut=cutList && preparedGuides.useF5;
        observation.guideUs=NC::ElapsedUs(guideStart);
        if (measure && preparedGuides.valid) stageTimer.End(1,cmd.Get());
        bool flowValid=preparedGuides.valid;const bool guideReset=preparedGuides.reset;
        // 1.1.6 F1: a single present without a flow keeps NR's history; FG still follows guideReset.
        const bool nrFlowReset=nrFlowContinuity.Update(flowSignature,flowValid,GetTickCount64());
        const bool sceneCut=preparedGuides.sceneCut, useF5=preparedGuides.useF5;
        if(dx12OrderedGuides && !useF5) {
            orderedFg=false;
            pipelined=false;
        }
        const bool depthReversed=preparedGuides.depthReversed;
        lastGuideDepthReversed = preparedGuides.depthReversed;
        observation.sceneCut = sceneCut;
        observation.flowValid = flowValid;
        fsrObservation.capturedDepth=lastDepthReal;
        fsrObservation.estimatedFlow=flowValid;
        // FSR 4.1.2, render size = output size, on the copy every later stage reads. Only frames that came through
        // the D3D11-with-D3D12 interop (32-bit bridge, 64-bit D3D11) qualify; native D3D12 games are left alone.
        struct FsrFinish{LegacyFsr::Stage& s;bool done=false;~FsrFinish(){if(!done)s.Finish(false);}} fsrFinish{legacyFsr};
        bool fsrApplied=false;
        LegacyFsr::Inputs fi{};
        {
            fi.cmd=cmd.Get();fi.device=device.Get();fi.queue=queue.Get();fi.fence=fence.Get();
            fi.colour=input.Get();fi.depth=depth.Get();fi.motion=motion.Get();
            fi.format=format;fi.width=width;fi.height=height;
            if(upscaleLayout){fi.renderWidth=upscaleSource.renderWidth;fi.renderHeight=upscaleSource.renderHeight;}
            // NR before the upscale: FSR runs after this frame, in PostUpscale.
            fi.requested=Config::Instance()->LegacyFsrNative.value_or_default() && !upscaleSource.nrFirst;
            fi.legacyOrigin=State::Instance().swapchainInteropApi==SwapchainInteropApi::Dx11wDx12;
            fi.layers=useLayers;fi.realDepth=lastDepthReal;fi.flowValid=flowValid;fi.depthReversed=depthReversed;
            // F5's image-estimated cut is not passed as a camera cut: in the first GPU session it fired every 3-4 s in
            // play (gun flashes), and each one would restart FSR's history. A new source still restarts it (epoch).
            fi.cut=false;fi.stream=source.identity;fi.generation=source.generation;fi.nowMs=Util::MillisecondsNow();
            if(fi.requested){
                if(!legacyFsrTimer)legacyFsrTimer=std::make_unique<GpuTime_Dx12>(device.Get());
                if(legacyFsrApplied)
                    if(auto ms=legacyFsrTimer->ReadGpuTime(queue.Get());ms.has_value() && ms.value()>0)
                        LegacyFsr::PublishedGpuMs.store(static_cast<float>(ms.value()));
                legacyFsrTimer->Start(cmd.Get());
            }
            fsrApplied=upscaleSource.nrFirst?false:GuideProgress::Call(GuideDetail::FsrRecord, [&] { return legacyFsr.Record(fi); });
            if(fi.requested)legacyFsrTimer->End(cmd.Get());
            if(const auto line=legacyFsr.TakeLog();!line.empty())LOG_INFO("{}",line);
            // A failed SDK dispatch may have recorded part of its work: this list is dropped, never submitted.
            if(!upscaleSource.nrFirst && legacyFsr.DiscardList()){
                // No Execute has been reached. Retire the whole recording, including the
                // input copies and optical flow. GuideRecordingGuard rolls back their history.
                const auto closed=GuideProgress::Call(GuideDetail::ListClose, [&] { return cmd->Close(); });
                legacyFsr.Finish(false);
                if(lease)lease->DiscardUnsubmitted();
                Check(closed);
                observation.outcome=NC::Outcome::ConsumerFailed;
                observationDetail="FSR: incomplete recording discarded; current original retained";
                status=observationDetail;
                return false;
            }
            if(fsrApplied!=legacyFsrApplied){
                // NR's input changes character with FSR on or off: its histories restart.
                InvalidateNeuralHistory();
                InvalidateResidualHistory();
                legacyFsrApplied=fsrApplied;
            }
        }
        if(upscaleLayout && !fsrApplied){
            // No FSR this frame (no depth yet, motion warming up, refused): the plainly stretched backbuffer is the
            // frame.
            Transition(cmd.Get(), nrInput, nrInputState, D3D12_RESOURCE_STATE_COPY_SOURCE);
            Transition(cmd.Get(), input.Get(), D3D12_RESOURCE_STATE_NON_PIXEL_SHADER_RESOURCE, D3D12_RESOURCE_STATE_COPY_DEST);
            cmd->CopyResource(input.Get(), nrInput);
            Transition(cmd.Get(), nrInput, D3D12_RESOURCE_STATE_COPY_SOURCE, nrInputState);
            Transition(cmd.Get(), input.Get(), D3D12_RESOURCE_STATE_COPY_DEST, D3D12_RESOURCE_STATE_NON_PIXEL_SHADER_RESOURCE);
            // NR and XeFG keep their guides: resampled to the stretched frame. Without that this frame has none.
            if(!flowValid || !GuideProgress::Call(GuideDetail::GuideRescale, [&] { return legacyFsr.RescaleGuides(fi); })){
                flowValid=false;lastDepthReal=false;
                observation.flowValid=false;fsrObservation.estimatedFlow=false;fsrObservation.capturedDepth=false;
            }
            if(const auto line=legacyFsr.TakeLog();!line.empty())LOG_INFO("{}",line);
        }
        const bool upscaled=upscaleLayout;
        if (neural && guideReset) observation.resetFlags |= NC::GuideReset;
        if (neural && source.identity && sourceHistory.ResetRequired(source)) observation.resetFlags |= NC::SourceReset;
        if (measure)
        {
            const bool failed = lastF5Preparation == F5Preparation::State::Failed ||
                                (useF5 ? f5Flow->Failed() : flowFailed);
            telemetry.SetMotion(telemetryId, flowValid ? (usingNative?Telemetry::Motion::Native:Telemetry::Motion::Estimated) : Telemetry::Motion::Invalid,
                                Util::MillisecondsNow());
            telemetry.SetIssue(telemetryId, flowValid ? Telemetry::Issue::None : failed ? Telemetry::Issue::FlowFailed
                                                                                   : Telemetry::Issue::FlowWarming);
        }
        // Lemmylevni 1.2: an estimated-flow scene cut is not a history reset for NR either;
        // false cuts restarted the temporal history every second (colour pumping).
        // Size, model and NR on/off changes still reset through their own paths.
        if ((mochizuki || daniel) && neural && !lastNeural)
        {
            observation.resetFlags |= NC::NrEnabledReset;
            InvalidateNeuralHistory();
            InvalidateResidualHistory();
            const auto* config = Config::Instance();
            Lemmylevni::F5Auto::Follow(f5Auto,
                static_cast<std::uint32_t>(config->F5AutoFfxPercent.value_or_default()),
                config->LegacyFlowEngine.value_or_default());
            Lemmylevni::F5Auto::NoteReset(f5Auto);
        }
        lastNeural = neural;
        if(!neural||!Config::Instance()->NrColourGuard.value_or_default())
        {
            if(colourGuard)colourGuard->Observe(false);
            AmdPreSr::NrColourGuard::PublishedStatus.store(AmdPreSr::NrColourGuard::Status::Off);
        }
        AmdPreSr::Frame f {};
        f.identity=CurrentFrameIdentity();
        f.colour = input.Get();
        // An allocated/cleared placeholder is not a valid temporal NR guide.
        // Set this before foveation so a refused warp keeps the same validity.
        f.motion = flowValid ? motion.Get() : nullptr;
        // FG keeps its placeholder texture; NR's disocclusion input must be
        // current captured depth, never the constant synthetic fallback.
        f.depth = lastDepthReal ? depth.Get() : nullptr;
        f.depthInverted = lastDepthReal && depthReversed;
        f.width = width;
        f.height = height;
        f.reset = nrResetCarry || nrFlowReset || sceneCut || (source.identity && sourceHistory.ResetRequired(source));
        lastFlowValid = flowValid;
        // Runtime readiness alone must not cause a perpetual FG reset.
        lastReset = guideReset;
        lastBridgeReset = guideReset;
        settings.passes = std::clamp(settings.passes, 1u, 3u);
        f.danielEncodedSdr = DlssNr::LegacyFrame::DanielPresentSdr(transport, source, knownSdr);
        settings.modelScale = std::clamp(settings.modelScale, 0.5f, 1.f);
        settings.fixedSeed = true;
        bool preparingMochizuki = false;
        const bool selectedNr=UpdateNr(f,settings,source,directory,&preparingMochizuki);
        const bool waitingMochizuki = neural && preparingMochizuki;
        LmvEvidence::Context frameEvidence(selectedNr?LmvEvidence::Owner(nrRequestKey,nrOwner.Epoch()):LmvEvidence::Current());
        neural = neural && selectedNr;
        record = neural && (mochizuki || daniel);
        // 1.1.6 F2: a scene cut or queue change on a present NR does not record stays pending until one it does.
        nrResetCarry = f.reset && !record;
        settings.rawGuidesForActivation=nrFirstFramePending;
        // No RenoDX composition here, so Effect strength stays the runtime's own strength.
        if (record && mochizuki && !neuralTimer)
            neuralTimer = std::make_unique<GpuTime_Dx12>(device.Get());
        if (record && mochizuki)
            neuralTimer->Start(cmd.Get());
        if (measure && record && mochizuki) stageTimer.Begin(0,cmd.Get());
        namespace Fov = AmdPreSr::Foveation;
        const int foveationMode = Config::Instance()->NrFoveation.value_or_default();
        const bool foveationSupported = Fov::Supported(transport,
            daniel ? "exact" : Config::Instance()->MochizukiDynamicResolution.value_or_default(), true);
        const auto requestedGrid = Fov::MakeGrid(f.width,f.height,Fov::Preset(foveationMode));
        // Accept a prepared engine on its normal input geometry first. Optional
        // foveation begins only after that engine produces an admitted frame.
        const bool wantFoveation = record && !nrFirstFramePending && foveationSupported && requestedGrid.Active();
        if (wantFoveation && !foveation) foveation.reset(new (std::nothrow) Fov::Passes(device.Get()));
        const bool useFoveation = wantFoveation && foveation;
        Fov::RecordScope foveationScope{useFoveation ? foveation.get() : nullptr, [&]{return cmd.Get();}};
        AmdPreSr::Frame neuralInput = f;
        if (useFoveation)
        {
            AmdPreSr::Frame source = f;
            // Daniel consumes the current real depth. Warp validates and
            // resamples it; the synthetic FG placeholder was excluded above.
            if (!daniel) source.depth = nullptr;
            // Warming/failed optical flow is not passed off as a valid temporal
            // guide merely because the cleared motion texture exists.
            if (!flowValid) source.motion = nullptr;
            neuralInput = foveation->Warp(cmd.Get(),source,requestedGrid);
            if (neuralInput.colour == f.colour) neuralInput = f;
        }
        else if (foveation)
            foveation->Idle();
        const bool foveated = neuralInput.colour != f.colour;
        const auto actualGrid = foveated ? requestedGrid : Fov::MakeGrid(f.width,f.height,Fov::Preset(0));
        if (lastFoveationGrid.Valid() && lastFoveationGrid != actualGrid &&
            (lastFoveationGrid.Active() || actualGrid.Active()))
        {
            InvalidateNeuralHistory();
            InvalidateResidualHistory();
            AdvanceSourceEpoch();
            observation.resetFlags |= NC::FoveationReset;
            f.reset = neuralInput.reset = true;
            ++telemetryEpoch;
            if (measure) telemetry.SetSourceEpoch(telemetryId,telemetryEpoch);
        }
        lastFoveationGrid = actualGrid;
        ID3D12Resource* result = nullptr;
        Telemetry::ModelIdentity frameModel;
        bool networkRecorded = false;
        std::uint64_t previousRuntimeFrame = 0;
        // mochizuki: the inputs close this list, which becomes the producer, and everything after the network goes
        // into the other one, which becomes `cmd` (Compose and the stabilizer record into `cmd`).
        ComPtr<ID3D12GraphicsCommandList> producer;
        observation.outcome = !neural ? (observation.outcome == NC::Outcome::Stopped ? NC::Outcome::Stopped : NC::Outcome::Off) : !(mochizuki || daniel) ? NC::Outcome::RuntimeUnavailable : NC::Outcome::NoOutput;
        if (record && mochizuki)
        {
            MochizukiNrInfo previousAdmission{};
            if (mochizuki->ReadMochizukiInfo(previousAdmission)) previousRuntimeFrame = previousAdmission.fast_frame_id;
            {NC::CpuSpan recordSpan(observation.recordUs);
             result = mochizuki->Record(cmd.Get(), neuralInput, settings);}
            if (result)
            {
                if (!cmd2)
                {
                    DlssNr::Submission::SuppressProxyWrap privateList;
                    Check(device->CreateCommandAllocator(D3D12_COMMAND_LIST_TYPE_DIRECT, IID_PPV_ARGS(&allocator2)));
                    Check(device->CreateCommandList(0, D3D12_COMMAND_LIST_TYPE_DIRECT, allocator2.Get(), nullptr,
                                                    IID_PPV_ARGS(&cmd2)));
                    Check(GuideProgress::Call(GuideDetail::ListClose, [&] { return cmd2->Close(); }));
                }
                snapshotRecorded=RecordGuideSnapshots(guides && pipelined && flowValid && (!dx12OrderedGuides || useF5));
                Check(GuideProgress::Call(GuideDetail::ListClose, [&] { return cmd->Close(); }));
                std::swap(cmd, cmd2);
                std::swap(allocator, allocator2);
                Check(GuideProgress::Call(GuideDetail::AllocatorReset, [&] { return allocator->Reset(); }));
                Check(GuideProgress::Call(GuideDetail::ListReset, [&] { return cmd->Reset(allocator.Get(), nullptr); }));
                if (postLut) postLut->Reset(cmd.Get(),true);
                if (sourceDetail) sourceDetail->Reset(cmd.Get(),true);
        if (colourGuard) colourGuard->Reset(cmd.Get(),true);
        if (layers) layers->Reset(cmd.Get(),true);
                if (foveation) foveation->Reset(cmd.Get(),true);
                stageTimer.Discarded(cmd.Get(),true);
                producer = cmd2;
                if (!mochizuki->RecordConsumer(cmd.Get())) {
                    observation.outcome = NC::Outcome::ConsumerFailed;
                    result = nullptr;
                }
                networkRecorded = result != nullptr;
            }
        }
        DlssNr::Backend::NrFrameReceipt publicReceipt{};
        std::uintptr_t recordedDanielImage=0;
        FrameIdentity publicIdentity{};
        bool publicOutputRecorded = false;
        AmdPreSr::DanielOutput::UnsubmittedRecording<DlssNr::Backend::DanielNrBackend,ID3D12GraphicsCommandList>
            danielRecording{record ? daniel : nullptr,cmd.Get()};
        if (record && daniel)
        {
            neuralInput.identity=CurrentFrameIdentity();
            neuralInput.nrEpoch=nrOwner.Epoch();
            if(daniel->PrepareAsync(neuralInput,neuralInput.nrEpoch)==DlssNr::Backend::Live::Preparation::Ready){
                NC::CpuSpan recordSpan(observation.recordUs);
                result=daniel->RecordOwned(cmd.Get(),neuralInput,settings);
                publicReceipt=daniel->LastReceipt();
            }
            const bool discard = daniel->MustDiscard(cmd.Get());
            if (publicReceipt.failed || discard)
            {
                static std::uint64_t lastFailureLog = 0; // serialized Present
                if (!lastFailureLog || observation.at - lastFailureLog >= 2000) {
                    lastFailureLog = observation.at;
                    LOG_WARN("Daniel NR Present kayıt hatası: girişSırası={} kaynakNesli={} listeAtılmalı={} {}",
                             observation.frameSequence, observation.generation, discard, publicReceipt.DiagnosticText().text);
                }
            }
            if (discard)
            {
                // This is our unsubmitted list. Retire the entire recording,
                // including input/guide writes; never execute a vendor fragment.
                const auto closed=GuideProgress::Call(GuideDetail::ListClose, [&] { return cmd->Close(); });
                daniel->DiscardRecorded(cmd.Get());
                Check(closed);
                observation.outcome=NC::Outcome::ConsumerFailed;
                observationDetail="Daniel NR: eksik komut kaydı atıldı, güncel kaynak görüntüsü korundu";
                status=observationDetail;
                // All guide/input writes were in this unsubmitted list. Scope
                // guards roll their histories back; the next current frame can
                // still produce F5/FG guides while this NR context recovers.
                return false;
            }
            publicIdentity = AmdPreSr::DanielOutput::Identity(publicReceipt, telemetryId, sourceDetailGeneration,
                danielCookie, reinterpret_cast<std::uintptr_t>(cmd.Get()), reinterpret_cast<std::uintptr_t>(danielQueue.Get()));
            if (publicReceipt.cookie > danielCookie) danielCookie = publicReceipt.cookie;
            recordedDanielImage=reinterpret_cast<std::uintptr_t>(result);
            publicOutputRecorded = result && LmvEvidence::Eligible(LmvEvidence::Site::DanielPresentReceipt,LmvEvidence::ReceiptCheck::Identity,
                publicIdentity.Valid(telemetryId)) && LmvEvidence::Eligible(LmvEvidence::Site::DanielPresentReceipt,LmvEvidence::ReceiptCheck::Recorded,
                    publicReceipt.RecordedOutput(neuralInput.identity,neuralInput.nrEpoch,recordedDanielImage,
                        reinterpret_cast<std::uintptr_t>(cmd.Get()),reinterpret_cast<std::uintptr_t>(danielQueue.Get())));
            if (!publicOutputRecorded) result = nullptr;
        }
        MochizukiNrInfo preparedInfo{};
        const bool preparedInfoValid = networkRecorded && mochizuki && mochizuki->ReadMochizukiInfo(preparedInfo);
        const auto preparedIdentity = daniel ? publicIdentity : preparedInfoValid
            ? PreparedIdentity(preparedInfo, telemetryId, sourceDetailGeneration, previousRuntimeFrame) : FrameIdentity{};
        if(preparedInfoValid){
            if(preparedIdentity.Valid(telemetryId) && preparedInfo.struct_size>=MOCHIZUKI_NR_INFO_COMPLETION_BYTES &&
               preparedInfo.prepared_frame==preparedIdentity.frame &&
               nrCompletions.Remember(preparedInfo,0,0,{},LmvEvidence::Current())){
                LmvEvidence::Milestone(LmvEvidence::Site::MochiFrameProof,LmvEvidence::EventKind::Prepared,LmvEvidence::Value(preparedIdentity.frame));
            }
            (void)nrCompletions.Observe(preparedInfo,0,0);
        }
        const bool applyModel = daniel || Config::Instance()->MochizukiApplyModel.value_or_default();
        bool residualRecorded = false;
        bool modified = false;
        MochizukiNrInfo submissionInfo{};
        bool submissionInfoValid=false;
        bool modelAdmitted=false;
        bool publicOutputAdmitted=false;
        bool consumerClosed=false;
        // Runtime output-copy is already recorded. Defer every image consumer
        // until this job's successful enqueue and observed-work capability proof.
        // A fallback still closes/executes the copy and guide state restoration.
        const auto finishConsumer = [&](const MochizukiNrInfo* proof) {
            if (proof) { submissionInfo=*proof;submissionInfoValid=true;(void)nrCompletions.Observe(*proof,0,0); }
            modelAdmitted=applyModel && AdmittedModel(preparedIdentity,proof,observation.at);
            if(modelAdmitted)
                LmvEvidence::Milestone(LmvEvidence::Site::MochiFrameProof,LmvEvidence::EventKind::Submitted,LmvEvidence::Value(preparedIdentity.frame));
            publicOutputAdmitted=daniel && publicOutputRecorded && publicIdentity.Valid(telemetryId);
            colourObservation={neural,Config::Instance()->NrColourGuard.value_or_default(),sourceSdr,networkRecorded,
                preparedIdentity.Valid(telemetryId),
                preparedInfo.struct_size >= offsetof(MochizukiNrInfo, prepared_colour_flags) + sizeof(preparedInfo.prepared_colour_flags),
                (preparedInfo.prepared_colour_flags & 1u)!=0,applyModel,modelAdmitted};
            colourObservation.publicOutput=daniel!=nullptr;
            colourObservation.publicOutputAdmitted=publicOutputAdmitted;
            if (!modelAdmitted && !publicOutputAdmitted) result=nullptr;
            if (foveated && result)
                result = foveation->Unwarp(cmd.Get(),f,result);
            foveationScope.Finish();
            if (measure && result && mochizuki) stageTimer.End(0,cmd.Get());
            Fov::Report foveationReport;
            foveationReport.context = telemetryId;
            foveationReport.selectedProfile = foveationMode;
            foveationReport.pathSupported = foveationSupported;
            foveationReport.networkRecorded = networkRecorded;
            foveationReport.publicOutputRecorded = publicOutputAdmitted;
            foveationReport.imageRecorded = result != nullptr;
            foveationReport.atMs = Util::MillisecondsNow();
            if (useFoveation) foveationReport.pass = foveation->Status();
            else
            {
                foveationReport.pass.requestedGrid = requestedGrid;
                foveationReport.pass.grid = actualGrid;
                foveationReport.pass.reason = foveationMode && !foveationSupported ? Fov::Reason::Unsupported :
                    wantFoveation && !foveation ? Fov::Reason::Failed : Fov::Reason::Off;
            }
            Fov::PublishedReport.Publish(foveationReport);
            modified = result != nullptr;
            if (neural && !modified && mochizuki) observationDetail = mochizuki->Status();
            if (neural && !modified && daniel) observationDetail = daniel->Status();
            // Flow advances even when a busy runtime rejects NR. Its next motion then
            // references this source, while NR history still refers to an older source.
            // Invalidate only NR; frame generation can keep its valid current guides.
            if (neural && !modified)
            {
                InvalidateNeuralHistory();
            }
            if (modified && applyModel && preparedIdentity.Valid(telemetryId))
            {
                const auto& cfg = *Config::Instance();
                const float strength = cfg.MochizukiStabilizerStrength.value_or_default();
                const float threshold = cfg.MochizukiStabilizerThreshold.value_or_default();
                if (strength > 0)
                {
                    // The guides-only path has no residual owner. Create it on first actual use.
                    if (!stabilizer)
                        stabilizer = std::make_unique<AmdPreSr::ResidualStabilizer>(device.Get());
                    ID3D12Resource* historyRejection = CurrentRejectionMask(useF5,flowValid && !upscaled); // F5's mask is in the unscaled layout
                    const bool safeHistory = flowValid && (lastDepthReal || historyRejection);
                    auto stabilized = GuideProgress::Call(GuideDetail::StabilizerRecord, [&] { return stabilizer->Record(cmd.Get(), f, result,
                        daniel ? danielResidualHistory.CanBlend(preparedIdentity,observation.at,safeHistory,f.reset) :
                            (proof && residualHistory.passes == proof->fast_real_passes &&
                             residualHistory.CanBlend(preparedIdentity, observation.at, safeHistory, f.reset)),
                        std::clamp(strength, 0.f, 1.f), std::clamp(threshold, .5f, 8.f), historyRejection); });
                    residualRecorded = stabilized != result;
                    result = stabilized;
                }
                else if (stabilizer)
                {
                    InvalidateResidualHistory();
                    stabilizer->Idle();
                }
            }
            else
                InvalidateResidualHistory();
            if (modified)
            {
                const auto& cfg=*Config::Instance();
                const bool colourRequested=cfg.NrColourGuard.value_or_default();
                const bool manualColour=cfg.NrColourGuardManualLock.value_or_default();
                const float colourLimit=manualColour?cfg.NrColourGuardManualLimit.value_or_default():cfg.NrColourGuardLimit.value_or_default();
                const bool colourSupported=AmdPreSr::NrSourceDetail::Eligible(colourRequested,1.f,
                    transport==DlssNr::LegacyFrame::Transport::Dx12||transport==DlssNr::LegacyFrame::Transport::Dx11||
                    transport==DlssNr::LegacyFrame::Transport::Dx9Host||transport==DlssNr::LegacyFrame::Transport::Dx9,
                    sourceSdr);
                colourObservation.supported=colourSupported;
                const auto colourGate=AmdPreSr::NrColourGuard::Classify(colourObservation);
                if (colourGate==AmdPreSr::NrColourGuard::Gate::Eligible ||
                    colourGate==AmdPreSr::NrColourGuard::Gate::PublicOutputEligible)
                {
                    if (!colourGuard) colourGuard = new AmdPreSr::NrColourGuard::Dx12(device.Get(), fence.Get(), telemetryId);
                    colourGuard->Observe(true);
                    result = GuideProgress::Call(GuideDetail::ColourRecord, [&] { return colourGuard->Record(cmd.Get(), input.Get(), result, width, height, colourLimit, preparedIdentity,manualColour,std::clamp(cfg.NrChromaFidelity.value_or_default(),0.f,1.f)); });
                }
                else if (colourRequested && !colourSupported)
                {
                    if (colourGuard) colourGuard->Observe(false);
                    AmdPreSr::NrColourGuard::PublishedStatus.store(AmdPreSr::NrColourGuard::Status::Unsupported);
                }
                else if ((networkRecorded || publicOutputRecorded) && colourSupported && colourGuard)
                    colourGuard->Observe(false);
                const float detailStrength=cfg.NrSourceDetailStrength.value_or_default();
                if ((networkRecorded || publicOutputRecorded) && preparedIdentity.Valid(telemetryId) && AmdPreSr::NrSourceDetail::Eligible(
                        cfg.NrSourceDetail.value_or_default(), detailStrength,
                        transport==DlssNr::LegacyFrame::Transport::Dx12 ||
                            transport==DlssNr::LegacyFrame::Transport::Dx11 ||
                            transport==DlssNr::LegacyFrame::Transport::Dx9Host ||
                            transport==DlssNr::LegacyFrame::Transport::Dx9, sourceSdr))
                {
                    if (!sourceDetail) sourceDetail = new AmdPreSr::NrSourceDetail::Dx12(device.Get(), fence.Get(), telemetryId);
                    result = GuideProgress::Call(GuideDetail::SourceDetailRecord, [&] { return sourceDetail->Record(cmd.Get(), input.Get(), result, width, height, detailStrength, preparedIdentity); });
                }
                if (!postLut) postLut = new LemmyLut::Dx12(device.Get());
                const bool lutSdr=sourceSdr;
                result = GuideProgress::Call(GuideDetail::PostLutRecord, [&] { return postLut->Record(cmd.Get(),result,width,height,lutSdr); });
            }
            if(modified && useLayers){
                if(!layers)layers=new AmdPreSr::NrLayers::Dx12(device.Get(),fence.Get(),reinterpret_cast<std::uintptr_t>(this));
                const AmdPreSr::NrSourceDetail::FrameIdentity identity{reinterpret_cast<std::uintptr_t>(this),sourceDetailGeneration,1,1,frameToken.sequence};
                auto composed=layers->Record(cmd.Get(),layerOriginal.Get(),input.Get(),result,width,height,1.f,identity);
                if(composed!=result){result=composed;Lemmylevni::NrLayers::Status=3;}
                else {modified=false;Lemmylevni::NrLayers::Status=2;} // Keep the untouched game frame if layer composition is unavailable.
            }
            // Composition uses a separate heap: guide descriptors must remain unchanged.
            // A skipped record is allowed; never reuse an old neural frame.
            if (!modified && fsrApplied && !useLayers)
            {
                // No NR result took the frame: FSR's image (same format as the backbuffer) is presented itself.
                Transition(cmd.Get(), input.Get(), D3D12_RESOURCE_STATE_NON_PIXEL_SHADER_RESOURCE, D3D12_RESOURCE_STATE_COPY_SOURCE);
                Transition(cmd.Get(), back, backState, D3D12_RESOURCE_STATE_COPY_DEST);
                cmd->CopyResource(back, input.Get());
                Transition(cmd.Get(), back, D3D12_RESOURCE_STATE_COPY_DEST, backState);
                Transition(cmd.Get(), input.Get(), D3D12_RESOURCE_STATE_COPY_SOURCE, D3D12_RESOURCE_STATE_NON_PIXEL_SHADER_RESOURCE);
            }
            // Diagnostics sample each real texture in its own dimensions, including the original F5 mask.
            auto* preview=RecordMotionDebug(useF5,flowValid);
            Transition(cmd.Get(), input.Get(), D3D12_RESOURCE_STATE_NON_PIXEL_SHADER_RESOURCE, D3D12_RESOURCE_STATE_COMMON);
            Transition(cmd.Get(), motion.Get(), D3D12_RESOURCE_STATE_NON_PIXEL_SHADER_RESOURCE,
                       D3D12_RESOURCE_STATE_COMMON);
            Transition(cmd.Get(), depth.Get(), D3D12_RESOURCE_STATE_NON_PIXEL_SHADER_RESOURCE, D3D12_RESOURCE_STATE_COMMON);
            if (preview || modified)
                Compose(back, backState, preview?preview:result);
            if (record && mochizuki)
            {
                neuralTimer->End(cmd.Get());
                // A refused record puts nothing between the timestamps: that frame ran no model.
                if (auto ms = neuralTimer->ReadGpuTime(queue.Get()); ms.has_value() && ms.value() > .1)
                    DlssNr::AmdBridge::ReportNeuralMs(static_cast<float>(ms.value()));
            }
            Check(GuideProgress::Call(GuideDetail::ListClose, [&] { return cmd->Close(); }));
            consumerClosed=true;
            stableLast = modified;
            if (colourGuard && colourGuard->WantsAdmission(cmd.Get())) {
                if (daniel) colourGuard->AdmissionTransport(cmd.Get(),publicIdentity,publicOutputAdmitted);
                else colourGuard->Admission(cmd.Get(),modelAdmitted?proof:nullptr);
            }
            if (sourceDetail && !sourceDetail->SubmissionPossible(queue.Get(),cmd.Get())) Check(E_FAIL);
            if (layers && !layers->SubmissionPossible(queue.Get(),cmd.Get())) Check(E_FAIL);
            if (colourGuard && !colourGuard->SubmissionPossible(queue.Get(),cmd.Get())) Check(E_FAIL);
            return modelAdmitted; // Exact current model proof also controls owned diagnostic capture.
        };
        // This inline consumer cannot submit work. Keep every guide/lease in
        // the unsubmitted state until all image composition has closed cleanly.
        if (!producer) {
            try { finishConsumer(nullptr); }
            catch (const std::exception& e) {
                if (!daniel) throw;
                // No native Execute has been reached. Preserve the original
                // frame and release only this unsubmitted recording's claims.
                // A genuinely invalid native list still follows the hard D3D
                // failure path: it cannot safely be reused on the next frame.
                if (!consumerClosed) Check(GuideProgress::Call(GuideDetail::ListClose, [&] { return cmd->Close(); }));
                if(sourceDetail)sourceDetail->DiscardUnsubmitted(cmd.Get());
                if(colourGuard)colourGuard->DiscardUnsubmitted(cmd.Get());
                if(layers)layers->DiscardUnsubmitted(cmd.Get());
                InvalidateNeuralHistory();
                InvalidateResidualHistory();
                stableLast=false;
                observation.outcome=NC::Outcome::SubmissionFailed;
                observationDetail=e.what();
                return false;
            }
        }
        ID3D12CommandList* lists[] = { cmd.Get() };
        Check(GuideProgress::Call(GuideDetail::StartSignal, [&] { return LmvEvidence::Signal(LmvEvidence::Site::QueueSignal, queue.Get(), started.Get(), ++startSerial); }));
        // Held only once GPU work reads it: a failure before this point leaves the game's buffer alone.
        if (!pipelined || submitCut || dx12OrderedGuides)
            heldBack = back;
        // The provider can throw after partial submission. Retain guide resources once work may have reached a queue.
        guideWork.mayBeSubmitted=true;
        // Refuse serial wrap before work can escape. Pending is set before the
        // provider call because it can throw after executing only its producer.
        if (frameSubmissionUnconfirmed || serial>=UINT64_MAX-1) Check(E_FAIL);
        frameSubmissionUnconfirmed=true;
        if(lease) lease->BeforeSubmit();
        bool neuralEnqueued=false,guideSubmissionProven=false,guideSignalSucceeded=false;
        const auto submitStart=NC::CpuNowNs();
        if(submitCut)Check(cutPrefix.Submit(queue.Get(),lastGuideFrame));
        if (producer)
        {
            DlssNr::Backend::LmxxfBackend::OwnSubmission submitted;
            neuralEnqueued=mochizuki->SubmitOwnLists(queue.Get(), producer.Get(), cmd.Get(),
                nullptr,nullptr,finishConsumer,&submitted,snapshotRecorded?snapshotFence.Get():nullptr,serial+1);
            guideSignalSucceeded=submitted.producerSignaled;
            guideSubmissionProven=submitted.producerExecuted && submitted.consumerExecuted;
        }
        else
        {
            if (daniel) daniel->Submitting(queue.Get(),1,lists);
            danielRecording.escaped=true; // Exceptions may follow a partial native submission.
            bool executed=true;
            if (daniel && publicReceipt.cookie) executed=GuideProgress::Call(GuideDetail::QueueExecute, [&] { return LmvEvidence::Boolean(LmvEvidence::Site::DanielPresentExecute,[&]{return DanielRuntime::Gpu::ExecuteOwned(queue.Get(),1,lists);},LmvEvidence::EvidenceClass::QueueSubmission); });
            else GuideProgress::Call(GuideDetail::QueueExecute, [&] { return queue->ExecuteCommandLists(1,lists); });
            if (!executed) {
                if(daniel)daniel->SubmissionDeclined(cmd.Get());
                danielRecording.escaped=false; // ExecuteOwned guarantees no forwarding on false.
                // The native tail may decline after our cut prefix reached the queue.
                // Cover that read before permitting any reset, allocator reuse or source replacement.
                if(submitCut) {
                    Check(queue->Signal(fence.Get(),++serial));
                    guideResetPending=true;
                }
                frameSubmissionUnconfirmed=false;
                guideWork.mayBeSubmitted=submitCut;
                if(!submitCut)heldBack.Reset();
                if(lease)lease->DiscardUnsubmitted();
                if(sourceDetail)sourceDetail->DiscardUnsubmitted(cmd.Get());
                if(colourGuard)colourGuard->DiscardUnsubmitted(cmd.Get());
                if(layers)layers->DiscardUnsubmitted(cmd.Get());
                InvalidateResidualHistory();
                observation.outcome=NC::Outcome::SubmissionFailed;
                observationDetail="Daniel NR: native submission declined; current original retained";
                return false;
            }
            if (daniel) {
                daniel->Submitted(queue.Get(),1,lists);
                publicOutputAdmitted=publicOutputAdmitted && LmvEvidence::Eligible(LmvEvidence::Site::DanielPresentReceipt,LmvEvidence::ReceiptCheck::Submitted,
                    daniel->LastReceipt().SubmittedOutput(neuralInput.identity,neuralInput.nrEpoch,recordedDanielImage,
                        reinterpret_cast<std::uintptr_t>(cmd.Get()),reinterpret_cast<std::uintptr_t>(danielQueue.Get())));
            }
            guideSubmissionProven=true;
        }
        observation.submitUs=NC::ElapsedUs(submitStart);
        if (neural && daniel) {
            observation.outcome=publicOutputAdmitted&&modified ? NC::Outcome::SubmittedUnknown : NC::Outcome::SubmittedBypass;
            observationDetail=daniel->Status(); // Public output is not proof of model execution.
        }
        if (neural && producer) {
            if (!neuralEnqueued) {
                observation.outcome = NC::Outcome::SubmissionFailed;
                observationDetail = mochizuki->Status();
            } else {
                observation.outcome = NC::Outcome::SubmittedUnknown;
                if (submissionInfoValid && AdmittedModel(preparedIdentity,&submissionInfo,observation.at) && modified) {
                    observation.outcome=NC::Outcome::SubmittedReal;
                    observation.resultKnown=true;
                    observation.resultInputAt=observation.at;
                    observation.resultFrame=submissionInfo.fast_frame_id;
                } else if (submissionInfoValid && !submissionInfo.fast_real_passes)
                    observation.outcome=NC::Outcome::SubmittedBypass;
                if (!modified) observationDetail="original frame retained; model composition not admitted";
            }
        }
        bool neuralTimingAccepted=false;
        if (measure && result && neuralEnqueued && mochizuki)
        {
            // Enqueue publishes this job's actual pass count. Reading after Record would see the prepared
            // state (zero real passes). The owning Context mutex keeps Record -> Submit -> Read together.
            const auto& info=submissionInfo;
            if (submissionInfoValid &&
                info.struct_size>=offsetof(MochizukiNrInfo,failed)+sizeof(info.failed) && !info.failed)
            {
                neuralTimingAccepted=modelAdmitted;
                if (neuralTimingAccepted) frameModel=Telemetry::ModelIdentity::FromInfo(info);
            }
        }
        legacyFsr.Finish(guideSubmissionProven);fsrFinish.done=true;
        if (!guideSubmissionProven)
        {
            // Keep possibly used resources until the normal owner fence; discard their histories next frame.
            guideResetPending=true;lastFlowValid=lastMfgEligible=stableLast=false;lastGuideSafety={};
            InvalidateNeuralHistory();
            InvalidateResidualHistory();
        }
        if (postLut && guideSubmissionProven) postLut->Submitted(queue.Get(),1,lists);
        // Both timestamp endpoints and both warp resource owners are tied to the
        // actual ordered lists. Signal only after SubmitOwnLists/Execute returned.
        ID3D12CommandList* submittedLists[] = {producer ? producer.Get() : cmd.Get(),cmd.Get()};
        const UINT submittedCount = producer ? 2u : 1u;
        if (foveation && guideSubmissionProven) foveation->Submitted(queue.Get(),submittedCount,submittedLists);
        if (measure && guideSubmissionProven && stageTimer.Submitted(queue.Get(),submittedCount,submittedLists,Util::MillisecondsNow()))
        {
            timingSource = source;
            timingEpoch = telemetryEpoch;
            timingUsesF5 = useF5;
            timingModel = frameModel;
            timingNeuralSubmitted = neuralTimingAccepted;
        }

        const auto frameSignal=Lemmylevni::Diagnostics::HostProgress::Call(
            Lemmylevni::Diagnostics::HostProgress::Phase::NrSignal, GuideDetail::FrameSignal,
            [&] { return LmvEvidence::Signal(LmvEvidence::Site::QueueSignal, queue.Get(), fence.Get(), ++serial); });
        continuityGuard.submitStage=FAILED(frameSignal) ? GuideStage::Signal : GuideStage::OwnershipHandoff;
        if(lease) lease->FrameSignal(fence.Get(),serial,frameSignal);
        // Admission=false can still execute the consumer. Its resources follow
        // the covering queue Signal regardless of the neural admission result.
        const bool detailSignaled=!sourceDetail || sourceDetail->Submitted(
            queue.Get(),cmd.Get(),serial,SUCCEEDED(frameSignal));
        const bool layersSignaled=!layers || layers->Submitted(queue.Get(),cmd.Get(),serial,SUCCEEDED(frameSignal));
        const bool colourSignaled=!colourGuard || colourGuard->Submitted(queue.Get(),cmd.Get(),serial,SUCCEEDED(frameSignal));
        if (FAILED(frameSignal)) observation.outcome = NC::Outcome::SubmissionFailed;
        Check(frameSignal);
        if (!detailSignaled || !layersSignaled || !colourSignaled) Check(E_FAIL);
        frameSubmissionUnconfirmed=false;
        Lemmylevni::FrameProvenance::Published.Submitted(frameToken,serial,
            observation.outcome==NC::Outcome::SubmittedReal,observation.resultFrame);
        auto* guideList=producer?producer.Get():cmd.Get();
        auto* guideFence=snapshotRecorded?snapshotFence.Get():fence.Get();
        bool motionSubmissionProven=guideSubmissionProven && (!snapshotRecorded || guideSignalSucceeded);
        if(guideSubmissionProven && useF5 && f5Flow) {
            // A failed early signal still leaves the F5 readbacks owned by the
            // real frame signal. Register that lifetime, but withhold this export.
            auto* readbackFence=motionSubmissionProven?guideFence:fence.Get();
            const bool registered=f5Flow->Submitted(queue.Get(),guideList,readbackFence,serial);
            motionSubmissionProven=motionSubmissionProven && registered;
        }
        if(guideSubmissionProven)flowRecordingPending=false;
        historyGuard.guideSubmitted=guideSubmissionProven;
        if(guideSubmissionProven && lastGuideFrame.serial==serial)submittedGuideFrame=lastGuideFrame;
        bool currentSceneCut=false;
        LegacyGuideSafety::DecisionFences f5Observed{};
        bool currentCutReady=false;
        const bool delayedDx12Ready=dx12OrderedGuides && orderedFg && useF5 && motionSubmissionProven &&
            PreviewDx12OrderedFrame(guideFence,guideList,submitCut,currentCutReady,currentSceneCut,f5Observed);
        const bool skipGuideCompletion=orderedFg && useF5 && (!dx12OrderedGuides || delayedDx12Ready);
        dx12OrderedFrame=dx12OrderedGuides && delayedDx12Ready;
        if (!pipelined || guides)
        {
            const auto completionWaitStart=NC::CpuNowNs();
            if(guides && !snapshotRecorded && !skipGuideCompletion) {
                if(Lemmylevni::Diagnostics::HostProgress::Call(
                    Lemmylevni::Diagnostics::HostProgress::Phase::NrFrameWait, GuideDetail::FrameCompletionWait,
                    [&] { return WaitForFrame(frameGrant()); }))heldBack.Reset();
            } else if(!pipelined)ReleaseBackBuffer();
            observation.completionWaited=!snapshotRecorded && !skipGuideCompletion;
            if(!snapshotRecorded)observation.completionWaitUs=NC::ElapsedUs(completionWaitStart);
            // Read current cut evidence only from the completion used by export.
            // Leave it available for the next NR history decision.
            auto completed=GuideProgress::Call(GuideDetail::GuideFenceRead, [&] { return guideFence->GetCompletedValue(); });
            if(snapshotRecorded){
                if(motionSubmissionProven && !skipGuideCompletion)
                    completed=ObserveSnapshotCompletion(completed,observation.completionWaited);
                observation.completionWaitUs=NC::ElapsedUs(completionWaitStart);
            }
            guideCompletion={lastGuideFrame.identity,reinterpret_cast<std::uintptr_t>(queue.Get()),
                reinterpret_cast<std::uintptr_t>(guideFence),reinterpret_cast<std::uintptr_t>(guideList),
                serial,guideEpoch,completed,reinterpret_cast<std::uintptr_t>(snapshotRecorded?snapshotDepth.Get():depth.Get())};
            f5Observed.producer={guideCompletion.fence,guideCompletion.value};
            if (motionSubmissionProven && !stopped && f5Observed.producer.Reached(serial))
            {
                const bool freshCut = !usingNative && (useF5 ? GuideProgress::Call(GuideDetail::F5Readback, [&] { return f5Flow->CurrentSceneCut(lastGuideFrame,&f5Observed.producer); }) : ReadSceneCut(false));
                currentSceneCut=freshCut;
                if(freshCut && LegacyGuideSafety::Valid(submittedGuideFrame) && submittedGuideFrame.serial==serial)
                    currentCut={submittedGuideFrame.source,submittedGuideFrame.epoch,submittedGuideFrame.serial};
            }
        }
        // An older completed sample retains its own identity and can authorize only an ordered FG read.
        if(orderedFg && useF5 && motionSubmissionProven && !dx12OrderedGuides) {
            f5Observed.cut=submitCut ? cutPrefix.Observe(queue.Get(),lastGuideFrame,[&]{return RemainingGuideBudget();}) :
                f5Observed.producer;
            if(f5Observed.cut.Reached(serial))currentCutReady=f5Flow->ReadCurrentCut(lastGuideFrame,currentSceneCut);
            if(currentCutReady && currentSceneCut && LegacyGuideSafety::SameFrame(submittedGuideFrame,lastGuideFrame))
                currentCut={lastGuideFrame.source,lastGuideFrame.epoch,lastGuideFrame.serial};
            Lemmylevni::Measure::Count(currentCutReady?Lemmylevni::Measure::Counter::F5CutReady:Lemmylevni::Measure::Counter::F5CutLate);
            if(cutPrefix.Count(currentCutReady))
                LOG_INFO("F5 cut fence: ready={} late={} (late → kılavuz ihraç edilmedi)",
                         cutPrefix.ReadyCount(),cutPrefix.LateCount());
        }
        if(dx12OrderedGuides && currentCutReady && currentSceneCut &&
           LegacyGuideSafety::SameFrame(submittedGuideFrame,lastGuideFrame))
            currentCut={lastGuideFrame.source,lastGuideFrame.epoch,lastGuideFrame.serial};
        if(f5Observed.producer.value==UINT64_MAX || f5Observed.cut.value==UINT64_MAX)lastGuideFrame.boundaryReason=FrameLifecycle::ResetReason::DeviceRemoved;
        UpdateGuideSafety(useF5,currentSceneCut,motionSubmissionProven,
            !guides || (guideCompletion.value!=UINT64_MAX && guideCompletion.value>=serial),orderedFg && currentCutReady && (!dx12OrderedGuides || delayedDx12Ready) ? &previousGuideInput : nullptr,
            {guideCompletion.fence,guideCompletion.serial,guideCompletion.queue,guideCompletion.list},f5Observed.producer.value,&f5Observed.producer);
        if(orderedFg && useF5 && !currentCutReady && !dx12OrderedGuides) {
            lastMfgEligible=guideSafetyReport.mfgEligible=false;
            lastGuideSafety.eligible=lastGuideSafety.fgUsable=lastGuideSafety.delayedUsable=false;
            if(lastGuideSafety.temporalReason==FrameLifecycle::ResetReason::None) {
                lastGuideSafety.reason=LegacyGuideSafety::Reason::Pending;
                lastGuideSafety.resetHistory=lastGuideSafety.continuityReset=false;
            }
            guideSafetyReport.safety=lastGuideSafety;
        }
        PublishGuideEstimate(motionSubmissionProven,guideList,useF5,currentSceneCut);
        if (!stopped) {
            try {
                if(useF5 && f5AdmissionCounts.Observe(serial,lastGuideSafety,lastMfgEligible))
                    LOG_INFO("F5 güveni kaynak={}/{} kare={} bekleyen={} gecikmeliKabul={} kılavuzVerilmeyen={}",
                        lastGuideFrame.source.identity,lastGuideFrame.source.generation,serial,f5AdmissionCounts.pending.total,
                        f5AdmissionCounts.delayed.total,f5AdmissionCounts.fallback.total);
                const auto memoryWarning = waitingMochizuki
                    ? Lemmylevni::MochizukiMemoryStatus::Warning(mochiSession->RuntimeStatus()) : std::string();
                status = std::string("NR without upscaling (") +
                         GuideMotionStatus(useF5,flowValid) +
                         (lastDepthReal ? ", real depth" : ", synthetic depth") + (sceneCut ? ", scene reset" : "") +
                         ", stabilized): " +
                         (danielSourceBlocked ? std::string("Daniel NR: süreçte başka bir canlı kaynak etkin; gerçek kare kullanılıyor")
                          : danielPrepareCooldown ? std::string("Daniel NR: başarısız hazırlık emekli ediliyor; yeniden deneme bekleniyor")
                          : !memoryWarning.empty() ? memoryWarning
                          : !neural     ? std::string("NR off, guides only")
                          : mochizuki ? Lemmylevni::MochizukiMemoryStatus::Display(mochizuki->Status())
                          : daniel ? daniel->Status()
                                      : std::string("NR target is awaiting source preparation"));
            } catch (const std::bad_alloc&) {
                if (lastF5Preparation != F5Preparation::State::Failed) throw;
                // Keep the last published status when the failure report cannot be formatted.
            }
        }
        if (stopped) observation.outcome = NC::Outcome::Stopped;
        historyGuard.kept = modified && !stopped && guideSubmissionProven;
        const bool admittedModel = historyGuard.kept && applyModel && observation.outcome == NC::Outcome::SubmittedReal;
        const bool admittedPublicOutput=historyGuard.kept && publicOutputAdmitted;
        if(admittedModel || admittedPublicOutput){
            nrOwner.SubmittedOutput(nrOwner.Epoch(),DlssNr::Backend::RequestedSelection());
            nrFirstFramePending=false;
        }
        if ((admittedModel || admittedPublicOutput) && source.identity && source.generation)
            sourceHistory.Recorded(source);
        else if (historyGuard.kept)
            BypassSource(source, false); // Real guide work can advance without a real neural result.
        residualHistory.Commit(preparedIdentity,
            admittedModel && residualRecorded && submissionInfoValid ? &submissionInfo : nullptr, observation.at);
        danielResidualHistory.Commit(publicIdentity,observation.at,admittedPublicOutput&&residualRecorded);
        return historyGuard.kept;
    }
    ComPtr<ID3D12DescriptorHeap> composeHeap;
    void ComposeBgra(ID3D12Resource* back, D3D12_RESOURCE_STATES backState)
    {
        if (!graphicsPipeline)
        {
            D3D12_DESCRIPTOR_RANGE range { D3D12_DESCRIPTOR_RANGE_TYPE_SRV, 1, 0, 0, 0 };
            D3D12_ROOT_PARAMETER param {};
            param.ParameterType = D3D12_ROOT_PARAMETER_TYPE_DESCRIPTOR_TABLE;
            param.DescriptorTable = { 1, &range };
            param.ShaderVisibility = D3D12_SHADER_VISIBILITY_PIXEL;
            D3D12_ROOT_SIGNATURE_DESC desc {};
            desc.NumParameters = 1;
            desc.pParameters = &param;
            ComPtr<ID3DBlob> blob, errors;
            Check(D3D12SerializeRootSignature(&desc, D3D_ROOT_SIGNATURE_VERSION_1, &blob, &errors));
            Check(device->CreateRootSignature(0, blob->GetBufferPointer(), blob->GetBufferSize(),
                                              IID_PPV_ARGS(&graphicsRoot)));
            const char* vs = "float4 main(uint id:SV_VertexID):SV_Position {"
                             "float2 p=float2((id<<1)&2,id&2);return float4(p*float2(2,-2)+float2(-1,1),0,1);}";
            const char* ps = "Texture2D<float4> src:register(t0);"
                             "float4 main(float4 p:SV_Position):SV_Target {return src.Load(int3(p.xy,0));}";
            ComPtr<ID3DBlob> vertex, pixel;
            Check(D3DCompile(vs, strlen(vs), "Final-image VS", nullptr, nullptr, "main", "vs_5_0", 0, 0, &vertex,
                             &errors));
            Check(D3DCompile(ps, strlen(ps), "Final-image PS", nullptr, nullptr, "main", "ps_5_0", 0, 0, &pixel,
                             &errors));
            D3D12_GRAPHICS_PIPELINE_STATE_DESC pso {};
            pso.pRootSignature = graphicsRoot.Get();
            pso.VS = { vertex->GetBufferPointer(), vertex->GetBufferSize() };
            pso.PS = { pixel->GetBufferPointer(), pixel->GetBufferSize() };
            pso.BlendState.RenderTarget[0].RenderTargetWriteMask = D3D12_COLOR_WRITE_ENABLE_ALL;
            pso.RasterizerState.FillMode = D3D12_FILL_MODE_SOLID;
            pso.RasterizerState.CullMode = D3D12_CULL_MODE_NONE;
            pso.RasterizerState.DepthClipEnable = TRUE;
            pso.SampleMask = UINT_MAX;
            pso.PrimitiveTopologyType = D3D12_PRIMITIVE_TOPOLOGY_TYPE_TRIANGLE;
            pso.NumRenderTargets = 1;
            pso.RTVFormats[0] = DXGI_FORMAT_B8G8R8A8_UNORM;
            pso.SampleDesc.Count = 1;
            Check(device->CreateGraphicsPipelineState(&pso, IID_PPV_ARGS(&graphicsPipeline)));
            D3D12_DESCRIPTOR_HEAP_DESC heapDesc {};
            heapDesc.Type = D3D12_DESCRIPTOR_HEAP_TYPE_RTV;
            heapDesc.NumDescriptors = 1;
            Check(device->CreateDescriptorHeap(&heapDesc, IID_PPV_ARGS(&rtvHeap)));
        }
        const auto rtv = rtvHeap->GetCPUDescriptorHandleForHeapStart();
        device->CreateRenderTargetView(back, nullptr, rtv);
        Transition(cmd.Get(), back, backState, D3D12_RESOURCE_STATE_RENDER_TARGET);
        auto srvHeap = composeHeap.Get();
        cmd->SetDescriptorHeaps(1, &srvHeap);
        cmd->SetGraphicsRootSignature(graphicsRoot.Get());
        cmd->SetPipelineState(graphicsPipeline.Get());
        cmd->SetGraphicsRootDescriptorTable(0, composeHeap->GetGPUDescriptorHandleForHeapStart());
        D3D12_VIEWPORT vp { 0.f, 0.f, static_cast<float>(width), static_cast<float>(height), 0.f, 1.f };
        D3D12_RECT rect { 0, 0, static_cast<LONG>(width), static_cast<LONG>(height) };
        cmd->RSSetViewports(1, &vp);
        cmd->RSSetScissorRects(1, &rect);
        cmd->OMSetRenderTargets(1, &rtv, FALSE, nullptr);
        cmd->IASetPrimitiveTopology(D3D_PRIMITIVE_TOPOLOGY_TRIANGLELIST);
        cmd->DrawInstanced(3, 1, 0, 0);
        Transition(cmd.Get(), back, D3D12_RESOURCE_STATE_RENDER_TARGET, backState);
    }
    void Compose(ID3D12Resource* back, D3D12_RESOURCE_STATES backState, ID3D12Resource* result)
    {
        if (!composeHeap)
        {
            D3D12_DESCRIPTOR_HEAP_DESC d {};
            d.Type = D3D12_DESCRIPTOR_HEAP_TYPE_CBV_SRV_UAV;
            d.NumDescriptors = 2;
            d.Flags = D3D12_DESCRIPTOR_HEAP_FLAG_SHADER_VISIBLE;
            Check(device->CreateDescriptorHeap(&d, IID_PPV_ARGS(&composeHeap)));
        }
        auto cpu = composeHeap->GetCPUDescriptorHandleForHeapStart();
        D3D12_SHADER_RESOURCE_VIEW_DESC srv {};
        // The stabilizer's output is R16G16B16A16_FLOAT; without it mochizuki's answer comes in the frame's format.
        srv.Format = AmdPreSr::ReadFormat(result->GetDesc().Format);
        srv.ViewDimension = D3D12_SRV_DIMENSION_TEXTURE2D;
        srv.Shader4ComponentMapping = D3D12_DEFAULT_SHADER_4_COMPONENT_MAPPING;
        srv.Texture2D.MipLevels = 1;
        device->CreateShaderResourceView(result, &srv, cpu);
        if (format == DXGI_FORMAT_B8G8R8A8_UNORM)
        {
            ComposeBgra(back, backState);
            return;
        }
        cpu.ptr += device->GetDescriptorHandleIncrementSize(D3D12_DESCRIPTOR_HEAP_TYPE_CBV_SRV_UAV);
        D3D12_UNORDERED_ACCESS_VIEW_DESC u {};
        u.Format = format;
        u.ViewDimension = D3D12_UAV_DIMENSION_TEXTURE2D;
        device->CreateUnorderedAccessView(output.Get(), nullptr, &u, cpu);
        Transition(cmd.Get(), output.Get(), D3D12_RESOURCE_STATE_COMMON, D3D12_RESOURCE_STATE_UNORDERED_ACCESS);
        auto h = composeHeap.Get();
        cmd->SetDescriptorHeaps(1, &h);
        cmd->SetComputeRootSignature(root.Get());
        cmd->SetPipelineState(pipeline.Get());
        cmd->SetComputeRootDescriptorTable(0, composeHeap->GetGPUDescriptorHandleForHeapStart());
        UINT dims[] = { width, height };
        cmd->SetComputeRoot32BitConstants(1, 2, dims, 0);
        cmd->Dispatch((width + 7) / 8, (height + 7) / 8, 1);
        Transition(cmd.Get(), output.Get(), D3D12_RESOURCE_STATE_UNORDERED_ACCESS, D3D12_RESOURCE_STATE_COPY_SOURCE);
        Transition(cmd.Get(), back, backState, D3D12_RESOURCE_STATE_COPY_DEST);
        cmd->CopyResource(back, output.Get());
        Transition(cmd.Get(), back, D3D12_RESOURCE_STATE_COPY_DEST, backState);
        Transition(cmd.Get(), output.Get(), D3D12_RESOURCE_STATE_COPY_SOURCE, D3D12_RESOURCE_STATE_COMMON);
    }
};
inline Context* context = nullptr;
inline constexpr std::size_t MaxSourceContexts=16;
// Bounded process-retained slots. Each Context holds its device COM identity;
// a drained source can reuse a slot on that same device without address reuse.
inline std::vector<Context*> contexts;
// The closed carrier exposes one process-wide context, including preparation.
// Its first source owns this claim until real retirement; Context retains the
// COM device identity for the full claim lifetime, even across device changes.
inline Context* danielSourceOwner=nullptr;
inline bool ClaimDanielSource(Context* owner)
{
    // Bridge11 owns a separate retained Context outside `contexts`; a closed
    // source must still progress retirement when only another route Presents.
    if(danielSourceOwner && danielSourceOwner!=owner)danielSourceOwner->PollNrRetirement();
    if(!danielSourceOwner)danielSourceOwner=owner;
    return danielSourceOwner==owner;
}
inline void ReleaseDanielSource(Context* owner)
{
    if(danielSourceOwner==owner)danielSourceOwner=nullptr;
}
// A game can present from another queue or device than before, as Red Dead Redemption does when its frame
// generation swapchain replaces the first one. Poll the outgoing queue before switching ownership.
// An unsignaled queue can depend on this Present returning.
inline bool Follow(ID3D12Device* device, ID3D12CommandQueue* queue)
{
    for(auto* owner:contexts)owner->PollNrRetirement();
    static UINT moves = 0;
    if (context && context->device.Get() != device)
    {
        if(context->guidesLeased.load() || !context->WaitForFrame(0))return false;
        context->BeforeResize();
        context = nullptr;
        for (auto c : contexts)
            if (c->device.Get() == device)
                context = c;
        if (++moves <= 3 || moves % 300 == 0)
            LOG_INFO("NR without upscaling: the game presents from another D3D12 device ({})", moves);
    }
    if (!context)
        context = contexts.emplace_back(new Context(device, queue));
    if (context->guidesLeased.load())
        return false; // Includes the current queue and other queues on the same device.
    if (context->guideResizePending){
        if(!context->WaitForFrame(0))return false;
        context->BeforeResize();
    }
    if (context->queue.Get() == queue)
        return true;
    if (!context->Resume())
        return false;
    if (!context->WaitForFrame(0))return false; // Old queue can be waiting behind this Present.
    if (context->daniel && !context->daniel->Rebind(queue)) return false;
    context->danielQueue=queue;
    context->danielCookie=0;
    context->InvalidateNeuralHistory();context->InvalidateResidualHistory();
    context->AdvanceSourceEpoch();context->sourceHistory.Invalidate();
    context->guideResetPending=true;
    context->queue = queue;
    if (++moves <= 3 || moves % 300 == 0)
        LOG_INFO("NR without upscaling: the game presents from another D3D12 queue ({})", moves);
    return true;
}
inline bool FollowSource(ID3D12Device* device,ID3D12CommandQueue* queue,DlssNr::LegacyFrame::SourceStamp source)
{
    for(auto* owner:contexts)owner->PollSourceRetirement();
    context=nullptr;
    if(!device || !queue || !source.identity || !source.generation)return false;
    for(auto* owner:contexts){
        if(owner->device.Get()!=device || owner->boundSource.identity!=source.identity)continue;
        context=owner;
        if(source.generation<owner->boundSource.generation ||
           (source.generation==owner->boundSource.generation && owner->sourceRetired))return false;
        if(source.generation!=owner->boundSource.generation){
            owner->RetireSourceBinding(owner->boundSource);
            if(!owner->sourceReleased)return false;
            owner->boundSource=source;owner->sourceRetired=owner->sourceReleased=false;
        }
        return Follow(device,queue);
    }
    for(auto* owner:contexts){
        if(owner->device.Get()==device && (!owner->boundSource.identity || owner->sourceReleased)){
            context=owner;break;
        }
    }
    if(!context){
        if(contexts.size()>=MaxSourceContexts){
            status="NR: 16 kaynak yuvası dolu; GPU işi/rehber emekliliği bekleniyor, gerçek kare kullanılıyor";
            return false;
        }
        context=contexts.emplace_back(new Context(device,queue));
    }
    context->boundSource=source;context->sourceRetired=context->sourceReleased=false;
    return Follow(device,queue);
}
// Called before the bridge writes or replaces its canvas, not after that write in Render. A previous device or
// queue can still own it: inspect every process-retained Context, rather than only the current global Context.
inline bool CanvasReadyForWrite(ID3D12Resource* canvas,DWORD& budget)
{
    if(!canvas)return true;
    std::unique_lock lock(mutex,std::try_to_lock);
    if(!lock.owns_lock())return false;
    for(auto* owner:canvasOwners)
        if(owner && (owner->borrowedCanvas.Get()==canvas || owner->postFrame.Get()==canvas) &&
           !owner->WaitForBorrowedCanvas(budget))return false;
    return true;
}
// Unsynchronized GL/Vulkan writers cannot overwrite a shared image retained by
// a timed-out D3D12 copy-back. Poll the specific object across device/queue moves.
inline bool SharedImageWritable(ID3D12Resource* resource) {
    if(!resource)return false;
    std::unique_lock lock(mutex,std::try_to_lock);
    if(!lock.owns_lock())return false;
    for(auto* owner:contexts)if(owner->heldBack.Get()==resource) {
        if(!owner->WaitForFrame(0))return false;
        owner->heldBack.Reset();
    }
    return true;
}
struct Guides
{
    GuideStage stage = GuideStage::NotRequested;
    bool preparedMotion=false,preparedDepth=false;
    DlssNr::LegacyFrame::SourceStamp attemptedSource{};
    Lemmylevni::FrameProvenance::Token provenance{};
    LegacyGuideSafety::FrameStamp submittedFrame{};
    FrameLifecycle::MotionEstimate estimate{};
    FrameLifecycle::ResourceReceipt deliveredMotion{};
    FrameLifecycle::ResetReason resetReason=FrameLifecycle::ResetReason::None;
    xefg::SceneCutEvidence cut{};
    ComPtr<ID3D12Resource> motion, depth;
    // 1.1.7.3: this frame's own textures when F5 withheld them above (late
    // decision or cut). A presenter may tag them only with an interpolation
    // reset, so FG keeps running for a short gap without interpolating them.
    ComPtr<ID3D12Resource> resetOnlyMotion, resetOnlyDepth;
    UINT width = 0, height = 0; // actual motion/depth extent
    UINT outputWidth = 0, outputHeight = 0; // colour/camera/interpolation extent
    bool nativeGuideLayout = false;
    bool reset = false;
    // Source/flow/layout continuity, independent of the quality gate recovering.
    bool bridgeReset = true;
    // Convention of these prepared textures, including neutral .5 fallback.
    bool depthReversed = false;
    // The strict quality gate may warn before FG's bounded-confidence policy
    // rejects the sample. Consumers may use only the resources retained below;
    // cuts, invalid/stale samples and sustained poor confidence export no guides.
    bool lowConfidence = false;
    bool f5QualityResume = false;
    bool f5CleanRecovery = false;
    bool f5LocalConfidence = false;

    void ApplyF5Confidence(bool useF5,const LegacyGuideSafety::Decision& safety,
                           const LegacyGuideSafety::FrameStamp& frame,bool pipelined)
    {
        f5LocalConfidence=false;
        if(!useF5)return;
        const bool matched=LegacyGuideSafety::Valid(submittedFrame) && LegacyGuideSafety::Valid(frame) &&
            LegacyGuideSafety::SameFrame(frame,submittedFrame) &&
            ((safety.currentFrame && safety.ageFrames==0 && safety.sampleSerial==submittedFrame.serial) ||
             (pipelined && safety.delayedUsable && safety.ageFrames==1 &&
              safety.sampleSerial+1==submittedFrame.serial && LegacyGuideSafety::SameSource(safety.sampleFrame,frame)));
        if(!matched || !safety.fgUsable){
            // The Context still owns all GPU resources. Withhold only this
            // export, so existing presenters keep the real frame and never tag
            // unknown/stale motion or reuse a previous guide as a fallback.
            motion.Reset();depth.Reset();preparedMotion=preparedDepth=false;
            return;
        }
        // The current local rejection mask remains on the ordered NR/residual
        // path. XeFG has no generic confidence-mask input; do not invent one.
        f5LocalConfidence=safety.currentFrame && !bridgeReset && !safety.continuityReset;
    }

    bool ResetForNativeFg() const
    {
        return reset || bridgeReset;
    }
    template<class Owner> bool FinishExport(Owner& owner,bool postScaled,
                                           GuideExportObservation* observation=nullptr,
                                           MotionEvidence::FgConsumer consumer=MotionEvidence::FgConsumer()) {
        Lemmylevni::Diagnostics::HostProgress::Scope progress(
            Lemmylevni::Diagnostics::HostProgress::Phase::NrGuideExport, GuideDetail::Export);
        estimate=owner.motionEstimate;resetReason=owner.lastGuideSafety.temporalReason;
        deliveredMotion=estimate.motion;
        auto& receipt=deliveredMotion;
        const auto queue=reinterpret_cast<std::uintptr_t>(owner.queue.Get());
        GuideExportObservation exported{};
        exported.frame=submittedFrame;exported.estimateCurrent=estimate.current;
        exported.observedTick=observation?GetTickCount64():0;
        exported.result=GuideExportResult::MissingTextures;
        exported.receiptStatus=FrameLifecycle::Rejection::ResourceMissing;
        const bool orderedFg=consumer.queue && estimate.source==FrameLifecycle::MotionSource::F5 && estimate.confidence.sampleSerial;
        bool ready=false;
        if(motion && depth) {
            exported.mainChecked=true;
            exported.completed=owner.guideCompletion.value;
            exported.required=estimate.motion.completionValue;
            exported.receiptStatus=owner.guideCompletion.ValidateExport(estimate,submittedFrame.identity,queue,
                owner.guideEpoch,owner.serial,orderedFg);
            ready=exported.receiptStatus==FrameLifecycle::Rejection::None;
            exported.result=ready?GuideExportResult::Ready:GuideExportResult::MotionRejected;
        }
        std::uintptr_t expectedDepth=owner.guideCompletion.depthResource;
        if(ready && (postScaled || nativeGuideLayout)) {
            const auto& recorded=owner.postGuideSubmission;
            const bool independent=nativeGuideLayout && owner.snapshotRecorded;
            const auto expectedFence=reinterpret_cast<std::uintptr_t>(owner.postFence.Get());
            const auto expectedList=reinterpret_cast<std::uintptr_t>(owner.postCmd.Get());
            const bool matches=owner.postGuides && !owner.postSubmissionUnconfirmed && !(nativeGuideLayout && postScaled) &&
                LegacyGuideSafety::Valid(recorded.frame) && LegacyGuideSafety::SameFrame(recorded.frame,submittedFrame) &&
                recorded.native==nativeGuideLayout && recorded.serial && recorded.serial==owner.postSerial &&
                recorded.queue==queue && recorded.list && recorded.list==expectedList &&
                recorded.fence && recorded.fence==expectedFence && recorded.motion && recorded.depth &&
                recorded.motion!=recorded.depth &&
                (!nativeGuideLayout || independent || (recorded.motion==receipt.resource && recorded.depth==expectedDepth));
            if(!matches) {
                ready=false;
                exported.receiptStatus=owner.postSubmissionUnconfirmed?FrameLifecycle::Rejection::ProducerUnsubmitted:
                    FrameLifecycle::Rejection::OwnerConflict;
            } else {
                exported.postChecked=true;
                exported.postCompleted=GuideProgress::Call(GuideDetail::PostFenceRead, [&] { return owner.postFence->GetCompletedValue(); });
                if(independent) {
                    // Post only read the original pair. These separate COMMON
                    // snapshots remain valid while a healthy post list is pending.
                    ready=exported.postCompleted!=UINT64_MAX &&
                        recorded.motion!=receipt.resource && recorded.depth!=receipt.resource &&
                        recorded.motion!=expectedDepth && recorded.depth!=expectedDepth;
                    if(!ready)exported.receiptStatus=exported.postCompleted==UINT64_MAX?
                        FrameLifecycle::Rejection::DeviceRemoved:FrameLifecycle::Rejection::OwnerConflict;
                } else {
                    // The post list is the final writer/state-restoring producer.
                    receipt.resource=recorded.motion;expectedDepth=recorded.depth;
                    receipt.commandList=recorded.list;receipt.completionFence=recorded.fence;
                    receipt.recordingGeneration=receipt.descriptorGeneration=receipt.completionValue=recorded.serial;
                    exported.postRequired=recorded.serial;
                    exported.receiptStatus=FrameLifecycle::Validate(submittedFrame.identity,receipt,
                        {queue,exported.postCompleted,owner.guideEpoch,owner.postSerial,!orderedFg});
                    ready=exported.receiptStatus==FrameLifecycle::Rejection::None;
                }
            }
            exported.result=ready?GuideExportResult::Ready:GuideExportResult::PostRejected;
        }
        if(ready && orderedFg && receipt.resource==reinterpret_cast<std::uintptr_t>(motion.Get()) &&
           expectedDepth==reinterpret_cast<std::uintptr_t>(depth.Get()) &&
           !consumer.Order(receipt,exported.postRequired ? exported.postCompleted : exported.completed)) {
            ready=false;
            exported.receiptStatus=FrameLifecycle::Rejection::ProducerPending;
            exported.result=exported.postRequired ? GuideExportResult::PostRejected : GuideExportResult::MotionRejected;
        }
        if(!ready || receipt.resource!=reinterpret_cast<std::uintptr_t>(motion.Get()) ||
           expectedDepth!=reinterpret_cast<std::uintptr_t>(depth.Get())) {
            if(ready)exported.result=GuideExportResult::ResourceMismatch;
            const auto key=LmvEvidence::Owner(LmvEvidence::Source(LmvEvidence::LocalFrame(submittedFrame.identity,LmvEvidence::Current()),
                submittedFrame.source.identity,submittedFrame.source.generation),submittedFrame.epoch);
            using Rejection=FrameLifecycle::Rejection;
            LmvEvidence::Details d{};d.valid=d.Detail|d.Phase;
            d.detail=static_cast<unsigned>(exported.receiptStatus);d.phase=static_cast<unsigned>(exported.result);
            if(exported.postChecked || exported.mainChecked){
                d.valid|=d.Observed;
                d.observed=exported.postChecked?exported.postCompleted:exported.completed;
                const auto required=exported.postChecked?exported.postRequired:exported.required;
                if(required){d.valid|=d.Expected;d.expected=required;}
            }
            if(exported.receiptStatus==Rejection::FrameMismatch){
                // The validator can also report FrameMismatch for confidence/previous-frame failures.
                // Report the compared current and submitted frames without inventing a subtype.
                d.valid|=d.Expected|d.Observed|d.Role;
                d.expected=submittedFrame.identity.renderFrameId;d.observed=exported.estimateCurrent.renderFrameId;
                d.role=receipt.identity.renderFrameId;
            }else if(exported.receiptStatus==Rejection::GenerationMismatch){
                d.valid|=d.Expected|d.Observed;
                const bool session=submittedFrame.identity.sessionGeneration!=receipt.identity.sessionGeneration;
                d.expected=session?submittedFrame.identity.sessionGeneration:submittedFrame.identity.swapchainGeneration;
                d.observed=session?receipt.identity.sessionGeneration:receipt.identity.swapchainGeneration;
            }else if(exported.receiptStatus==Rejection::ResourceStale || exported.receiptStatus==Rejection::DescriptorStale){
                d.valid|=d.Expected|d.Observed;
                const bool resource=exported.receiptStatus==Rejection::ResourceStale;
                d.expected=resource?owner.guideEpoch:(exported.postChecked?owner.postSerial:owner.serial);
                d.observed=resource?receipt.resourceGeneration:receipt.descriptorGeneration;
            }
            const bool pending=exported.receiptStatus==Rejection::ProducerPending ||
                (exported.result==GuideExportResult::MissingTextures && !submittedFrame.serial);
            LmvEvidence::Decision(LmvEvidence::Site::GuideExportDecision,key,d,pending?LmvEvidence::Outcome::Deferred:LmvEvidence::Outcome::Failed);
            if(observation)*observation=exported;
            // 1.1.7.3: a timing rejection (the GPU behind, e.g. 4K) keeps this frame's own pair for a reset-only
            // short gap; stale, foreign or missing resources never do.
            if(motion && depth && (exported.receiptStatus==Rejection::FrameMismatch ||
                                   exported.receiptStatus==Rejection::ProducerPending)){resetOnlyMotion=motion;resetOnlyDepth=depth;}
            motion.Reset();depth.Reset();preparedMotion=preparedDepth=false;
            return false;
        }
        owner.lastExportedMotion=motion;owner.lastExportedDepth=depth;
        if(observation)*observation=exported;
        return true;
    }
};
inline std::mutex shownMutex;
inline std::string shown = status;
inline GuideSafetySnapshot shownGuideSafety{};
// Holds the NR work and, on release, shows the status it left. The menu and the FPS overlay read it from the present
// thread, so they never wait for a frame's NR work.
struct Lock
{
    std::lock_guard<std::mutex> work { mutex };
    ~Lock()
    {
        GuideProgress::Scope progress(GuideDetail::StatusPublish);
        // A preempted status reader must not delay the presenting thread.
        std::unique_lock g(shownMutex, std::try_to_lock);
        if (!g.owns_lock()) return;
        shown = status;
        shownGuideSafety = guideSafetyReport;
    }
};
inline std::string Status()
{
    std::lock_guard g(shownMutex);
    return shown;
}
inline GuideSafetySnapshot GuideSafetyStatus()
{
    // The menu reads a CPU copy; it never takes the recording lock or waits for GPU work.
    std::lock_guard g(shownMutex);
    return shownGuideSafety;
}
inline void Report(std::string message)
{
    Lock g;
    status = std::move(message);
}
// Caller holds mutex. Only existing owners of this logical source are invalidated;
// no context allocation, GPU wait or resource lifetime change occurs on a bypass.
inline void BypassSourceUnlocked(DlssNr::LegacyFrame::SourceStamp source);
struct SourceAttempt {
    DlssNr::LegacyFrame::SourceStamp source;
    bool entered = false;
    ~SourceAttempt() { GuideProgress::Scope progress(GuideDetail::RenderFinalization); if (!entered) BypassSourceUnlocked(source); }
};
// realDepth: the frame's depth on the queue's device (COMMON, ready for the queue), the D3D11 frame generation route's
// in the bridge host (with_dx12/dx11_depth_crossing.h); null for the estimated depth.
// dx9HostFg identifies the bridge host's FG timing route independently of the rendering transport.
inline bool Render(IDXGISwapChain* sc, ID3D12CommandQueue* queue, const std::filesystem::path& directory,
                   AmdPreSr::Settings s, Guides* guides = nullptr, bool neural = true, bool pipelined = false,
                   DlssNr::LegacyFrame::FrameUse frameUse = DlssNr::LegacyFrame::FrameUse::Automatic,
                   ID3D12Resource* realDepth = nullptr, const LayerInput* layer = nullptr,
                   bool preferNativeXeFgGuides = false,Dx12SceneDepth::GuideLease* lease=nullptr,
                   FrameLifecycle::FrameIdentity callerFrame={},const NativeMotionPair* nativePair=nullptr,
                   ID3D12CommandQueue* fgReadQueue=nullptr,GuideReadLease* fgLease=nullptr, bool dx9HostFg=false,
                   bool dx12OrderedGuides=false)
{
    GuideProgress::Scope progress(GuideDetail::RenderBody);
    const auto g=Lemmylevni::Diagnostics::HostProgress::Call(
        Lemmylevni::Diagnostics::HostProgress::Phase::NrRenderLock,
        [] { return Lock{}; });
    if(lease) realDepth=lease->Source(queue);
    SourceAttempt attempt{GuideProgress::Call(GuideDetail::SourceLookup, [&] { return DlssNr::LegacyFrame::SwapchainSource(sc); })};
    GuideStage unusedStage{};
    if (guides) { *guides = {}; guides->attemptedSource = attempt.source; }
    auto& stage = guides ? guides->stage : unusedStage;
    stage = GuideStage::MissingQueue;
    if (!queue)
        return false;
    try
    {
        stage = GuideStage::Swapchain;
        if (!sc) return false;
        ComPtr<IDXGISwapChain3> swap;
        Check(GuideProgress::Call(GuideDetail::SwapchainQuery, [&] { return sc->QueryInterface(IID_PPV_ARGS(&swap)); }));
        stage = GuideStage::Device;
        ComPtr<ID3D12Device> d;
        Check(GuideProgress::Call(GuideDetail::DeviceQuery, [&] { return queue->GetDevice(IID_PPV_ARGS(&d)); }));
        stage = GuideStage::Follow;
        if (!GuideProgress::Call(GuideDetail::FollowSource, [&] { return FollowSource(d.Get(), queue, attempt.source); }))
            return false;
        // Without the runtime on this device only frame generation's guides are left to make.
        stage = GuideStage::BackBuffer;
        ComPtr<ID3D12Resource> b;
        const auto backIndex = GuideProgress::Call(GuideDetail::BackBufferIndex, [&] { return swap->GetCurrentBackBufferIndex(); });
        Check(GuideProgress::Call(GuideDetail::BackBufferGet, [&] { return swap->GetBuffer(backIndex, IID_PPV_ARGS(&b)); }));
        stage = GuideStage::FrameSetup;
        const LayerInput* acceptedLayer=nullptr;
        if(layer && layer->texture && Config::Instance()->NrHudLayers.value_or_default()){
            const auto ld=layer->texture->GetDesc(),bd=b->GetDesc();ComPtr<ID3D12Device> layerDevice;
            if(SUCCEEDED(layer->texture->GetDevice(IID_PPV_ARGS(&layerDevice))) && layerDevice.Get()==d.Get() &&
               ld.Dimension==D3D12_RESOURCE_DIMENSION_TEXTURE2D && ld.Width==bd.Width && ld.Height==bd.Height &&
               ld.Format==bd.Format && ld.SampleDesc.Count==1 && ld.MipLevels==bd.MipLevels && ld.DepthOrArraySize==1 &&
               layer->texture.Get()!=b.Get() && Lemmylevni::NrLayers::Matches(layer->stamp,layer->expected))acceptedLayer=layer;
        }
        // DX12 ordered guides pipeline only an F5 engine selection; Frame() drops back to the waited
        // path once PrepareGuides shows the frame did not use F5 (automatic FFX, native motion).
        const bool f5EngineSelected=Config::Instance()->LegacyFlowEngine.value_or_default()==1;
        context->pipelined = !acceptedLayer && pipelined && (!dx12OrderedGuides || f5EngineSelected); // borrowed layer is valid only through this Present.
        attempt.entered = true;
        // NR before the upscale: the frame NR works on is the swapchain owner's render-size texture, not the buffer.
        const auto pending=LegacyFsr::PendingSource;
        bool nrFirst=false;
        if(pending.nrFirst && pending.canvas && !acceptedLayer && Config::Instance()->LegacyFsrNative.value_or_default()){
            const auto cd=pending.canvas->GetDesc(),bd=b->GetDesc();ComPtr<ID3D12Device> canvasDevice;
            nrFirst=SUCCEEDED(pending.canvas->GetDevice(IID_PPV_ARGS(&canvasDevice))) && canvasDevice.Get()==d.Get() &&
                cd.Width==pending.renderWidth && cd.Height==pending.renderHeight && cd.Format==bd.Format &&
                (cd.Flags & D3D12_RESOURCE_FLAG_ALLOW_RENDER_TARGET) && cd.Width<=bd.Width && cd.Height<=bd.Height;
        }
        ID3D12Resource* frame=nrFirst?pending.canvas:b.Get();
        {
            // Between the two layouts the context's size changes without a swapchain reset.
            const auto fd=frame->GetDesc();
            if(context->width && (nrFirst || context->postWidth) && (fd.Width!=context->width || fd.Height!=context->height)){
                context->BeforeResize();
                context->postWidth=context->postHeight=0;
            }
        }
        const auto fgReader=MotionEvidence::FgConsumer::On<ID3D12Fence>(
            context->pipelined && guides && fgLease && !fgLease->Held() ? fgReadQueue : nullptr);
        const UINT64 serialBefore=context->serial;
        context->Frame(frame, D3D12_RESOURCE_STATE_PRESENT, directory, s, realDepth, neural, guides != nullptr,
                       DlssNr::LegacyFrame::Transport::Dx12, GuideProgress::Call(GuideDetail::FrameSetup, [&] { return DlssNr::LegacyFrame::SwapchainSrgb(sc); }),
                       attempt.source, frameUse, acceptedLayer,lease,guides ? &stage : nullptr,
                       reinterpret_cast<std::uintptr_t>(sc),callerFrame,nativePair,fgReader.queue!=0,dx9HostFg,dx12OrderedGuides && fgReader.queue!=0);
        if(nrFirst){
            const bool ran=!context->stopped && context->serial!=serialBefore &&
                context->width==pending.renderWidth && context->height==pending.renderHeight;
            if(ran) stage=GuideStage::PostUpscale;
            const bool shown=ran && context->PostUpscale(frame,b.Get(),attempt.source,true,preferNativeXeFgGuides);
            LegacyFsr::PublishedLayout.store(true);
            if(!shown || !context->postGuides)return false; // the plainly stretched frame stays; no guides for it
            if(guides && !(fgReader.queue && context->lastGuideSafety.delayedUsable) &&
               !(context->postNativeGuides && context->snapshotRecorded) &&
               !context->WaitForPost(context->RemainingGuideBudget()))return false;
        }
        if (guides && !context->stopped && context->lastFlowValid)
        {
            if(LegacyGuideSafety::Valid(context->submittedGuideFrame) &&
               context->submittedGuideFrame.source==attempt.source && context->guideSource==attempt.source &&
               context->submittedGuideFrame.epoch==context->guideEpoch &&
               context->submittedGuideFrame.serial==context->serial && context->serial-serialBefore==1 &&
               context->submittedGuideFrame.width==context->width && context->submittedGuideFrame.height==context->height &&
               context->frameToken.owner==reinterpret_cast<std::uintptr_t>(context) &&
               context->frameToken.source==attempt.source.identity &&
               context->frameToken.generation==attempt.source.generation){
                guides->provenance=context->frameToken;
                guides->submittedFrame=context->submittedGuideFrame;
                guides->cut=context->currentCut;
                const auto& safety=context->lastGuideSafety;
                guides->f5QualityResume=context->lastUsesF5 && context->lastMfgEligible &&
                    safety.currentFrame && safety.eligible && safety.resetHistory &&
                    safety.reason==LegacyGuideSafety::Reason::Ready &&
                    safety.sampleSerial==guides->submittedFrame.serial &&
                    LegacyGuideSafety::SameFrame(context->lastGuideFrame,guides->submittedFrame);
            } else {
                guides->stage=GuideStage::StampMismatch;
                return false;
            }
            guides->motion = context->motion;
            guides->depth = context->depth;
            if(context->snapshotRecorded){
                guides->motion=context->snapshotMotion;
                guides->depth=context->snapshotDepth;
            }
            guides->width = context->width;
            guides->height = context->height;
            guides->outputWidth = context->width;
            guides->outputHeight = context->height;
            if(nrFirst){
                guides->outputWidth = context->postWidth;
                guides->outputHeight = context->postHeight;
                guides->nativeGuideLayout = context->postNativeGuides;
                if(!guides->nativeGuideLayout){
                    guides->motion = context->legacyFsr.FullMotion();
                    guides->depth = context->legacyFsr.FullDepth();
                    guides->width = context->postWidth;
                    guides->height = context->postHeight;
                }
            }
            guides->preparedMotion=guides->motion.Get()!=nullptr;
            guides->preparedDepth=guides->depth.Get()!=nullptr;
            if (!guides->preparedMotion || !guides->preparedDepth) {
                guides->stage=GuideStage::MissingTextures;
                guides->motion.Reset();
                guides->depth.Reset();
                return false;
            }
            guides->stage = context->lastMfgEligible ? GuideStage::Ready :
                context->lastGuideSafety.reason == LegacyGuideSafety::Reason::SceneCut ?
                    GuideStage::SceneCut : GuideStage::LowConfidence;
            guides->reset = context->lastReset;
            const bool layoutChanged=context->ObserveGuideLayout(guides->nativeGuideLayout,
                guides->width,guides->height,guides->outputWidth,guides->outputHeight);
            guides->bridgeReset = context->lastBridgeReset || layoutChanged;
            guides->reset = guides->reset || layoutChanged;
            guides->depthReversed = context->lastGuideDepthReversed;
            guides->lowConfidence = !context->lastMfgEligible;
            const auto& safety=context->lastGuideSafety;
            guides->f5CleanRecovery=context->lastUsesF5 && guides->lowConfidence && !guides->bridgeReset &&
                safety.reason==LegacyGuideSafety::Reason::Recovering && safety.currentFrame && !safety.continuityReset &&
                safety.sampleSerial==guides->submittedFrame.serial &&
                LegacyGuideSafety::SameFrame(context->lastGuideFrame,guides->submittedFrame);
            {
                auto ownMotion=guides->motion;auto ownDepth=guides->depth;
                guides->ApplyF5Confidence(context->lastUsesF5,safety,context->lastGuideFrame,context->pipelined);
                if(!guides->motion && ownMotion && ownDepth){guides->resetOnlyMotion=ownMotion;guides->resetOnlyDepth=ownDepth;}
            }
            if (context->lastMfgEligible) {
                const bool ready=guides->FinishExport(*context,nrFirst && !guides->nativeGuideLayout,&context->lastGuideExport,fgReader);
                if(ready && fgReader.queue && guides->estimate.confidence.sampleSerial) {
                    fgLease->Acquire(context->guidesLeased);
                    if(fgReader.queue!=guides->deliveredMotion.producerQueue) {
                        context->crossQueueMotion=guides->motion;context->crossQueueDepth=guides->depth;
                    }
                }
                return ready;
            }
            guides->FinishExport(*context,nrFirst && !guides->nativeGuideLayout,&context->lastGuideExport);
        }
    }
    catch (const std::exception& e)
    {
        static std::atomic_bool nullContextReported{false};
        const bool newlyStopped=context?!context->stopped:
            !nullContextReported.exchange(true,std::memory_order_relaxed);
        status = e.what();
        if (context)
            context->stopped = true;
        // std::exception has no reliable HRESULT; E_FAIL identifies this catch, not a driver error.
        Lemmylevni::Diagnostics::HostProgress::MarkFailure(
            Lemmylevni::Diagnostics::HostProgress::Phase::NrException,static_cast<std::uint32_t>(E_FAIL));
        if(newlyStopped)try {
            LOG_ERROR("NR Render exception: source={}/{} frame={} stage={} serial={} error={}",
                attempt.source.identity,attempt.source.generation,context?context->frameToken.sequence:0,
                static_cast<unsigned>(stage),context?context->serial:0,e.what());
        } catch (...) {} // Diagnostics cannot change the existing failure/retention path.
    }
    return false;
}
// With `neural` off only XeFG's guides are made. A `pipelined` caller orders the queue's work around this frame on
// the GPU and returns at once; otherwise this waits for the frame, since Vulkan copies the image back next.
// A pipelined lease protects guide reuse, not GPU completion. Its caller must
// order the consumer after this queue's work and retain the lease through its
// matching SDK Present or acknowledged destruction.
inline bool RenderResource(ID3D12Resource* resource, ID3D12Device* device, ID3D12CommandQueue* queue,
                           const std::filesystem::path& directory, AmdPreSr::Settings settings,
                           Guides* guides = nullptr, bool neural = true, bool pipelined = false,
                           DlssNr::LegacyFrame::Transport transport = DlssNr::LegacyFrame::Transport::Unknown,
                           bool knownSdr = false, DlssNr::LegacyFrame::SourceStamp source = {},
                           DlssNr::LegacyFrame::FrameUse frameUse = DlssNr::LegacyFrame::FrameUse::Automatic,
                           GuideReadLease* lease = nullptr,bool* copyBackPending=nullptr)
{
    const auto g=Lemmylevni::Diagnostics::HostProgress::Call(
        Lemmylevni::Diagnostics::HostProgress::Phase::NrRenderLock,
        [] { return Lock{}; });
    if(copyBackPending)*copyBackPending=false;
    SourceAttempt attempt{source};
    if (guides)
        *guides = {};
    try
    {
        if(!resource || !device || !queue)return false;
        if(lease && lease->Held()){
            if(copyBackPending)*copyBackPending=true;
            return false;
        }
        if(!FollowSource(device,queue,source)){
            // The outgoing queue or its SDK reader may be waiting for this Present to return.
            if(copyBackPending && context && !context->stopped && !context->frameSubmissionUnconfirmed &&
               GuideProgress::Call(GuideDetail::FrameFenceRead, [&] { return context->fence->GetCompletedValue(); })!=UINT64_MAX &&
               (context->guidesLeased.load() || !context->WaitForFrame(0)))*copyBackPending=true;
            return false;
        }
        context->pipelined = pipelined;
        attempt.entered = true;
        const auto serialBefore=context->serial;
        context->Frame(resource, D3D12_RESOURCE_STATE_COMMON, directory, settings, nullptr, neural, guides != nullptr,
                       transport, knownSdr, source, frameUse);
        if(!pipelined && !context->stopped && !Lemmylevni::Diagnostics::HostProgress::Call(
            Lemmylevni::Diagnostics::HostProgress::Phase::NrFrameWait,
            [&] { return context->WaitForFrame(guides?0u:4000u); })) {
            // An unsynchronized GL/Vulkan copy-back must never read an unfinished frame.
            // The GPU still owns its resources, even after the live Present budget expires.
            if(guides){
                if(copyBackPending && !context->frameSubmissionUnconfirmed &&
                   GuideProgress::Call(GuideDetail::FrameFenceRead, [&] { return context->fence->GetCompletedValue(); })!=UINT64_MAX)*copyBackPending=true;
                return false;
            }
            context->TimedOut("on NR's frame");
        }
        // Preserve reset evidence for resource-based presenters too. Valid current
        // guide textures can seed FG history without interpolating an unsafe pair.
        if (guides && !context->stopped && context->lastFlowValid)
        {
            if(context->serial!=serialBefore+1 || context->submittedGuideFrame.serial!=context->serial ||
               context->submittedGuideFrame.source!=source ||
               context->submittedGuideFrame.identity!=context->CurrentFrameIdentity())return true;
            guides->provenance = context->frameToken;
            guides->submittedFrame = context->submittedGuideFrame;
            guides->motion = context->motion;
            guides->depth = context->depth;
            if(context->snapshotRecorded){
                guides->motion=context->snapshotMotion;
                guides->depth=context->snapshotDepth;
            }
            guides->width = context->width;
            guides->height = context->height;
            guides->outputWidth = context->width;
            guides->outputHeight = context->height;
            guides->lowConfidence = !context->lastMfgEligible;
            guides->reset = context->lastReset;
            const bool layoutChanged=context->ObserveGuideLayout(false,guides->width,guides->height,
                guides->outputWidth,guides->outputHeight);
            guides->bridgeReset = context->lastBridgeReset || layoutChanged;
            guides->reset = guides->reset || layoutChanged;
            guides->depthReversed = context->lastGuideDepthReversed;
            {
                auto ownMotion=guides->motion;auto ownDepth=guides->depth;
                guides->ApplyF5Confidence(context->lastUsesF5,context->lastGuideSafety,context->lastGuideFrame,false);
                if(!guides->motion && ownMotion && ownDepth){guides->resetOnlyMotion=ownMotion;guides->resetOnlyDepth=ownDepth;}
            }
            guides->FinishExport(*context,false,&context->lastGuideExport);
            if (lease && guides->motion && guides->depth)
                lease->Acquire(context->guidesLeased);
        }
        return !context->stopped;
    }
    catch (const std::exception& e)
    {
        static std::atomic_bool nullContextReported{false};
        const bool newlyStopped=context?!context->stopped:
            !nullContextReported.exchange(true,std::memory_order_relaxed);
        status = e.what();
        if (context)
            context->stopped = true;
        // std::exception has no reliable HRESULT; E_FAIL identifies this catch, not a driver error.
        Lemmylevni::Diagnostics::HostProgress::MarkFailure(
            Lemmylevni::Diagnostics::HostProgress::Phase::NrException,static_cast<std::uint32_t>(E_FAIL));
        if(newlyStopped)try {
            LOG_ERROR("NR RenderResource exception: source={}/{} frame={} stage={} serial={} error={}",
                source.identity,source.generation,context?context->frameToken.sequence:0,
                static_cast<unsigned>(guides?guides->stage:GuideStage::NotRequested),context?context->serial:0,e.what());
        } catch (...) {} // Diagnostics cannot change the existing failure/retention path.
        return false;
    }
}

// The D3D11 colour crossing follows the ReShade add-on's shared-texture route. A shared fence
// orders it on the GPU: D3D12 starts after D3D11's copy and D3D11 goes on after NR, so neither
// API waits on the CPU and only D3D11 touches the backbuffer.
struct Bridge11
{
    ComPtr<ID3D11Device> game;
    ComPtr<ID3D11DeviceContext> immediate;
    ComPtr<ID3D11DeviceContext4> immediate4;
    ComPtr<ID3D11Fence> fence11;
    ComPtr<ID3D12Fence> fence12;
    UINT64 fenceValue = 0;
    ComPtr<ID3D12Device> work;
    ComPtr<ID3D12CommandQueue> queue;
    ComPtr<ID3D11Texture2D> shared11;
    ComPtr<ID3D12Resource> shared12;
    ComPtr<ID3D11Texture2D> sharedDepth11;
    ComPtr<ID3D12Resource> sharedDepth12;
    ComPtr<ID3D11RenderTargetView> depthTarget;
    ComPtr<ID3D11DeviceContext> depthDeferred;
    ComPtr<ID3D11VertexShader> depthVs;
    ComPtr<ID3D11PixelShader> depthPs;
    HANDLE handle = nullptr;
    HANDLE depthHandle = nullptr;
    bool depthDisabled = false;
    Context* engine = nullptr;
    UINT width = 0, height = 0;
    DXGI_FORMAT format = DXGI_FORMAT_UNKNOWN;
    bool stopped = false;
    bool formatReported = false;
    // Frames another D3D11 device presented since this one last did.
    UINT foreignFrames = 0;
    ULONGLONG gameFrameTick = 0;

    bool Wait11()
    {
        D3D11_QUERY_DESC desc {};
        desc.Query = D3D11_QUERY_EVENT;
        ComPtr<ID3D11Query> done;
        if (FAILED(game->CreateQuery(&desc, &done)))
            return false;
        immediate->End(done.Get());
        immediate->Flush();
        const auto start = GetTickCount64();
        for (;;)
        {
            const HRESULT hr = immediate->GetData(done.Get(), nullptr, 0, 0);
            if (hr == S_OK)
                return SUCCEEDED(game->GetDeviceRemovedReason());
            if (hr != S_FALSE || GetTickCount64() - start > 2000 || FAILED(game->GetDeviceRemovedReason()))
                return false;
            Sleep(1);
        }
    }
    void ReleaseShared()
    {
        depthTarget.Reset();
        sharedDepth12.Reset();
        sharedDepth11.Reset();
        if (depthHandle)
            CloseHandle(depthHandle);
        depthHandle = nullptr;
        shared12.Reset();
        shared11.Reset();
        if (handle)
            CloseHandle(handle);
        handle = nullptr;
        width = height = 0;
        format = DXGI_FORMAT_UNKNOWN;
    }
    void BeforeResize()
    {
        GuideProgress::Scope progress(GuideDetail::BeforeResize);
        if (engine)
            engine->BeforeResize();
        if (!stopped && (!engine || !engine->stopped))
            ReleaseShared();
        // A timed-out frame may still read the shared textures; they go at the first resize after it finished.
        else if (!engine || !engine->timedOut)
            stopped = true;
    }
    void Start(ID3D11Device* device)
    {
        game = device;
        game->GetImmediateContext(&immediate);
        ComPtr<IDXGIDevice> dxgi;
        ComPtr<IDXGIAdapter> adapter;
        Check(game.As(&dxgi));
        Check(dxgi->GetAdapter(&adapter));
        // A rebind (Rebind) keeps the D3D12 side: the runtime stays on the device it was built on.
        if (!work)
        {
            Check(D3D12CreateDevice(adapter.Get(), D3D_FEATURE_LEVEL_11_0, IID_PPV_ARGS(&work)));
            D3D12_COMMAND_QUEUE_DESC queueDesc {};
            queueDesc.Type = D3D12_COMMAND_LIST_TYPE_DIRECT;
            Check(work->CreateCommandQueue(&queueDesc, IID_PPV_ARGS(&queue)));
        }
        // Without D3D11.4 fences (an overlay's device wrapper, an old runtime) the CPU waits for each side instead.
        ComPtr<ID3D11Device5> device5;
        HANDLE shared = nullptr;
        if (FAILED(game.As(&device5)) || FAILED(immediate.As(&immediate4)) ||
            FAILED(device5->CreateFence(0, D3D11_FENCE_FLAG_SHARED, IID_PPV_ARGS(&fence11))) ||
            FAILED(fence11->CreateSharedHandle(nullptr, GENERIC_ALL, nullptr, &shared)) ||
            FAILED(work->OpenSharedHandle(shared, IID_PPV_ARGS(&fence12))))
        {
            LOG_WARN("NR without upscaling: no shared D3D11 fence, waiting on the CPU");
            fence11.Reset();
            fence12.Reset();
        }
        if (shared)
            CloseHandle(shared);
        if (!engine)
        {
            engine = new Context(work.Get(), queue.Get());
            engine->pipelined = true;
        }
    }
    // The game made a new D3D11 device (some games do on a mode change) and the old one stopped presenting: the
    // D3D11 side moves to it once NR's last frame finished; the D3D12 device, queue and runtime stay. Only on the
    // same adapter, which the D3D12 device was made on.
    bool Rebind(ID3D11Device* device)
    {
        ComPtr<IDXGIDevice> dxgi;
        ComPtr<IDXGIAdapter> adapter;
        DXGI_ADAPTER_DESC desc {};
        if (FAILED(device->QueryInterface(IID_PPV_ARGS(&dxgi))) || FAILED(dxgi->GetAdapter(&adapter)) ||
            FAILED(adapter->GetDesc(&desc)))
            return false;
        const LUID luid = work->GetAdapterLuid();
        if (desc.AdapterLuid.LowPart != luid.LowPart || desc.AdapterLuid.HighPart != luid.HighPart)
            return false;
        if (engine)
        {
            engine->BeforeResize();
            if (engine->stopped)
                return false;
        }
        ReleaseShared();
        // D3D11 may still wait on the old shared fence; the CPU releases it before the fence goes.
        if (fence12 && fence12->GetCompletedValue() < fenceValue)
            fence12->Signal(fenceValue);
        fenceValue = 0;
        fence11.Reset();
        fence12.Reset();
        depthDeferred.Reset();
        depthVs.Reset();
        depthPs.Reset();
        depthDisabled = false;
        immediate4.Reset();
        immediate.Reset();
        game.Reset();
        Start(device);
        return true;
    }
    void EnsureShared(UINT w, UINT h, DXGI_FORMAT f)
    {
        if (shared12 && width == w && height == h && format == f)
            return;
        BeforeResize();
        if (stopped || engine->stopped)
            return;
        D3D11_TEXTURE2D_DESC desc {};
        desc.Width = w;
        desc.Height = h;
        desc.MipLevels = desc.ArraySize = desc.SampleDesc.Count = 1;
        desc.Format = f;
        desc.Usage = D3D11_USAGE_DEFAULT;
        desc.BindFlags = D3D11_BIND_SHADER_RESOURCE | (f == DXGI_FORMAT_B8G8R8A8_UNORM ? D3D11_BIND_RENDER_TARGET : 0u);
        desc.MiscFlags = D3D11_RESOURCE_MISC_SHARED_NTHANDLE | D3D11_RESOURCE_MISC_SHARED;
        Check(game->CreateTexture2D(&desc, nullptr, &shared11));
        ComPtr<IDXGIResource1> resource;
        Check(shared11.As(&resource));
        Check(resource->CreateSharedHandle(nullptr, DXGI_SHARED_RESOURCE_READ | DXGI_SHARED_RESOURCE_WRITE, nullptr,
                                           &handle));
        Check(work->OpenSharedHandle(handle, IID_PPV_ARGS(&shared12)));
        width = w;
        height = h;
        format = f;
    }
    bool CaptureDepth(UINT w, UINT h)
    {
        if (depthDisabled)
            return false;
        ComPtr<ID3D11DepthStencilView> dsv;
        immediate->OMGetRenderTargets(0, nullptr, &dsv);
        if (!dsv)
            return false;
        ComPtr<ID3D11Resource> resource;
        dsv->GetResource(&resource);
        ComPtr<ID3D11Texture2D> source;
        if (FAILED(resource.As(&source)))
            return false;
        D3D11_TEXTURE2D_DESC desc {};
        source->GetDesc(&desc);
        if (desc.Width != w || desc.Height != h || desc.SampleDesc.Count != 1 ||
            !(desc.BindFlags & D3D11_BIND_SHADER_RESOURCE) ||
            AmdPreSr::DepthReadFormat(desc.Format) == DXGI_FORMAT_UNKNOWN)
            return false;
        D3D11_SHADER_RESOURCE_VIEW_DESC srvDesc {};
        srvDesc.Format = AmdPreSr::DepthReadFormat(desc.Format);
        srvDesc.ViewDimension = D3D11_SRV_DIMENSION_TEXTURE2D;
        srvDesc.Texture2D.MipLevels = 1;
        ComPtr<ID3D11ShaderResourceView> srv;
        if (FAILED(game->CreateShaderResourceView(source.Get(), &srvDesc, &srv)))
            return false;
        try
        {
            if (!sharedDepth11)
            {
                D3D11_TEXTURE2D_DESC out {};
                out.Width = w;
                out.Height = h;
                out.MipLevels = out.ArraySize = out.SampleDesc.Count = 1;
                out.Format = DXGI_FORMAT_R32_FLOAT;
                out.Usage = D3D11_USAGE_DEFAULT;
                out.BindFlags = D3D11_BIND_RENDER_TARGET | D3D11_BIND_SHADER_RESOURCE;
                out.MiscFlags = D3D11_RESOURCE_MISC_SHARED_NTHANDLE | D3D11_RESOURCE_MISC_SHARED;
                Check(game->CreateTexture2D(&out, nullptr, &sharedDepth11));
                Check(game->CreateRenderTargetView(sharedDepth11.Get(), nullptr, &depthTarget));
                ComPtr<IDXGIResource1> share;
                Check(sharedDepth11.As(&share));
                Check(share->CreateSharedHandle(nullptr, DXGI_SHARED_RESOURCE_READ | DXGI_SHARED_RESOURCE_WRITE,
                                                nullptr, &depthHandle));
                Check(work->OpenSharedHandle(depthHandle, IID_PPV_ARGS(&sharedDepth12)));
            }
            if (!depthDeferred)
            {
                Check(game->CreateDeferredContext(0, &depthDeferred));
                static constexpr char vs[] =
                    "float4 main(uint id:SV_VertexID):SV_Position {"
                    "float2 p=float2((id<<1)&2,id&2);return float4(p*float2(2,-2)+float2(-1,1),0,1);}";
                static constexpr char ps[] = "Texture2D<float> z:register(t0);"
                                             "float main(float4 p:SV_Position):SV_Target{return z.Load(int3(p.xy,0));}";
                ComPtr<ID3DBlob> blob, errors;
                Check(D3DCompile(vs, sizeof(vs), "Depth capture VS", nullptr, nullptr, "main", "vs_5_0", 0, 0, &blob,
                                 &errors));
                Check(game->CreateVertexShader(blob->GetBufferPointer(), blob->GetBufferSize(), nullptr, &depthVs));
                Check(D3DCompile(ps, sizeof(ps), "Depth capture PS", nullptr, nullptr, "main", "ps_5_0", 0, 0, &blob,
                                 &errors));
                Check(game->CreatePixelShader(blob->GetBufferPointer(), blob->GetBufferSize(), nullptr, &depthPs));
            }
            D3D11_VIEWPORT viewport {};
            viewport.Width = float(w);
            viewport.Height = float(h);
            viewport.MaxDepth = 1;
            ID3D11RenderTargetView* target = depthTarget.Get();
            ID3D11ShaderResourceView* view = srv.Get();
            depthDeferred->RSSetViewports(1, &viewport);
            depthDeferred->OMSetRenderTargets(1, &target, nullptr);
            depthDeferred->IASetPrimitiveTopology(D3D11_PRIMITIVE_TOPOLOGY_TRIANGLELIST);
            depthDeferred->VSSetShader(depthVs.Get(), nullptr, 0);
            depthDeferred->PSSetShader(depthPs.Get(), nullptr, 0);
            depthDeferred->PSSetShaderResources(0, 1, &view);
            depthDeferred->Draw(3, 0);
            ComPtr<ID3D11CommandList> commands;
            Check(depthDeferred->FinishCommandList(FALSE, &commands));
            immediate->ExecuteCommandList(commands.Get(), TRUE);
            return true;
        }
        catch (...)
        {
            depthDisabled = true;
            return false;
        }
    }
    void FrameTexture(ID3D11Texture2D* back, ID3D11Device* device, const std::filesystem::path& directory,
                      AmdPreSr::Settings settings, bool captureDepth, bool knownSdr = false,
                      DlssNr::LegacyFrame::SourceStamp source = {},
                      DlssNr::LegacyFrame::Transport transport = DlssNr::LegacyFrame::Transport::Dx11)
    {
        SourceAttempt attempt{source};
        // After a timeout NR goes on once both its frame and the D3D11 side's wait on it are done.
        if (stopped || (engine && engine->stopped && fence12 && fence12->GetCompletedValue() < fenceValue) ||
            (engine && !engine->Resume()))
        {
            // D3D11 may still wait on the shared fence for NR work that stopped; the CPU releases it.
            if (fence12 && fence12->GetCompletedValue() < fenceValue)
                fence12->Signal(fenceValue);
            return;
        }
        if (!game)
            Start(device);
        // Another D3D11 device presenting through OptiScaler (an overlay's or a capture's swapchain, as with AMD ReLive
        // recording) is left alone while the game's own device keeps presenting. One that presents alone for 120
        // frames, with nothing from the game's device for 2 s, is the game's new device, and NR moves to it. A
        // hitch on the game's side (a load, a mode change) is not taken for the game leaving its device.
        if (game.Get() != device)
        {
            ++foreignFrames;
            if (foreignFrames < 120 || GetTickCount64() - gameFrameTick < 2000)
            {
                if (foreignFrames == 1)
                    LOG_INFO("NR without upscaling: a swapchain on another D3D11 device ({:p}) presented; NR stays on "
                             "{:p}",
                             static_cast<void*>(device), static_cast<void*>(game.Get()));
                return;
            }
            // A proved new device also ends the old crossing source. Preserve
            // its NR claim/resources until retirement really finishes.
            if(engine && engine->boundSource.identity){
                engine->RetireSourceBinding(engine->boundSource);
                if(!engine->sourceReleased)return;
            }
            if (!Rebind(device))
            {
                status = "NR without upscaling: the game presents from another D3D11 device; restart the game for NR";
                LOG_WARN("{}", status);
                stopped = true;
                return;
            }
            LOG_WARN("NR without upscaling: the game presents from another D3D11 device ({:p}) alone; NR moved to it",
                     static_cast<void*>(device));
        }
        if(!engine->FollowExclusiveSource(source))return;
        foreignFrames = 0;
        gameFrameTick = GetTickCount64();
        D3D11_TEXTURE2D_DESC desc {};
        back->GetDesc(&desc);
        // An sRGB backbuffer (Unity in linear colour space, Virt-A-Mate) holds the same encoded bytes as its UNORM
        // twin, and CopyResource copies within a typeless group, so the shared texture takes the UNORM format and
        // the runtime gets what it gets from a UNORM backbuffer.
        const DXGI_FORMAT sharedFormat = desc.Format == DXGI_FORMAT_R8G8B8A8_UNORM_SRGB   ? DXGI_FORMAT_R8G8B8A8_UNORM
                                         : desc.Format == DXGI_FORMAT_B8G8R8A8_UNORM_SRGB ? DXGI_FORMAT_B8G8R8A8_UNORM
                                                                                          : desc.Format;
        if (desc.SampleDesc.Count != 1 || !SdrBackBuffer(sharedFormat))
        {
            status = "NR without upscaling: D3D11 backbuffer format or MSAA unsupported";
            if (!formatReported)
                LOG_WARN("{} (format {}, samples {}{})", status, static_cast<UINT>(desc.Format), desc.SampleDesc.Count,
                         SdrBackBuffer(sharedFormat) ? "" : std::string(", ") + UnsupportedNote(sharedFormat));
            formatReported = true;
            return;
        }
        EnsureShared(desc.Width, desc.Height, sharedFormat);
        if (stopped || engine->stopped)
            return;
        const bool realDepth = captureDepth && CaptureDepth(desc.Width, desc.Height);
        immediate->CopyResource(shared11.Get(), back);
        if (!fence11)
        {
            if (!Wait11())
                throw std::runtime_error("NR without upscaling: D3D11 input copy timed out");
            attempt.entered = true;
            const bool modified = engine->Frame(shared12.Get(), D3D12_RESOURCE_STATE_COMMON, directory, settings,
                                                realDepth ? sharedDepth12.Get() : nullptr, true, false,
                                                transport, knownSdr, source, DlssNr::LegacyFrame::FrameUse::WithoutFG);
            if (!engine->WaitForFrame())
            {
                engine->TimedOut("on NR's frame");
                immediate->Flush();
                return;
            }
            if (modified)
                immediate->CopyResource(back, shared11.Get());
            immediate->Flush();
            return;
        }
        Check(immediate4->Signal(fence11.Get(), ++fenceValue));
        immediate->Flush();
        Check(queue->Wait(fence12.Get(), fenceValue));
        attempt.entered = true;
        const bool modified = engine->Frame(shared12.Get(), D3D12_RESOURCE_STATE_COMMON, directory, settings,
                                            realDepth ? sharedDepth12.Get() : nullptr, true, false,
                                                transport, knownSdr, source, DlssNr::LegacyFrame::FrameUse::WithoutFG);
        Check(queue->Signal(fence12.Get(), ++fenceValue));
        Check(immediate4->Wait(fence11.Get(), fenceValue));
        if (modified)
            immediate->CopyResource(back, shared11.Get());
    }
    void Frame(IDXGISwapChain* sc, ID3D11Device* device, const std::filesystem::path& directory,
               AmdPreSr::Settings settings)
    {
        SourceAttempt attempt{DlssNr::LegacyFrame::SwapchainSource(sc)};
        ComPtr<IDXGISwapChain3> swap3;
        const UINT index = SUCCEEDED(sc->QueryInterface(IID_PPV_ARGS(&swap3))) ? swap3->GetCurrentBackBufferIndex() : 0;
        ComPtr<ID3D11Texture2D> back;
        Check(sc->GetBuffer(index, IID_PPV_ARGS(&back)));
        attempt.entered = true;
        FrameTexture(back.Get(), device, directory, settings, true, DlssNr::LegacyFrame::SwapchainSrgb(sc),
                     DlssNr::LegacyFrame::SwapchainSource(sc));
    }
};
inline Bridge11* bridge11 = nullptr;
inline void BypassSourceUnlocked(DlssNr::LegacyFrame::SourceStamp source)
{
    // With FSR, NR and FG all off, the bridge bypasses Frame entirely. Remember the
    // off interval without touching the SDK or any queued resources on this thread.
    const bool fsrOff=!Config::Instance()->LegacyFsrNative.value_or_default();
    const auto bypass=[&](Context* owner){
        if (fsrOff) owner->legacyFsr.ObserveDisabled();
        owner->BypassSource(source);
    };
    for (auto owner : contexts)
        bypass(owner);
    if (bridge11 && bridge11->engine)
        bypass(bridge11->engine);
}
inline void BypassSource(DlssNr::LegacyFrame::SourceStamp source)
{
    Lock g;
    BypassSourceUnlocked(source);
}
// Call only after the source owner acknowledged close/replacement. Unknown SDK
// lifetimes retain the backend graph and demand until a real covering fence.
inline void RetireSource(DlssNr::LegacyFrame::SourceStamp source)
{
    Lock g;
    for(auto* owner:contexts)owner->RetireSourceBinding(source);
    if(bridge11 && bridge11->engine)bridge11->engine->RetireSourceBinding(source);
}
// For cross-API owners outside the NR lock: a failed/skipped crossing must not
// revive temporal history when the same logical source returns later.
struct BridgeSourceAttempt {
    const DlssNr::LegacyFrame::SourceStamp& source;
    bool delivered = false;
    ~BridgeSourceAttempt() { if (!delivered) BypassSource(source); }
};
inline void Bypass(IDXGISwapChain* sc)
{
    Lock g;
    BypassSourceUnlocked(DlssNr::LegacyFrame::SwapchainSource(sc));
}
inline void Render11(IDXGISwapChain* sc, ID3D11Device* device, const std::filesystem::path& directory,
                     AmdPreSr::Settings settings)
{
    Lock g;
    SourceAttempt attempt{DlssNr::LegacyFrame::SwapchainSource(sc)};
    try
    {
        if (!bridge11)
            bridge11 = new Bridge11;
        attempt.entered = true;
        bridge11->Frame(sc, device, directory, settings);
    }
    catch (const std::exception& e)
    {
        status = e.what();
        LOG_ERROR("{}", status);
        if (bridge11)
            bridge11->stopped = true;
    }
}
inline bool RenderTexture11(ID3D11Texture2D* texture, ID3D11Device* device, const std::filesystem::path& directory,
                            AmdPreSr::Settings settings, bool knownSdr = false,
                            DlssNr::LegacyFrame::SourceStamp source = {},
                            DlssNr::LegacyFrame::Transport transport = DlssNr::LegacyFrame::Transport::Dx11)
{
    Lock g;
    SourceAttempt attempt{source};
    try
    {
        if (!bridge11)
            bridge11 = new Bridge11;
        attempt.entered = true;
        bridge11->FrameTexture(texture, device, directory, settings, false, knownSdr, source, transport);
        return !bridge11->stopped && !(bridge11->engine && bridge11->engine->stopped);
    }
    catch (const std::exception& e)
    {
        status = e.what();
        LOG_ERROR("{}", status);
        if (bridge11)
            bridge11->stopped = true;
        return false;
    }
}
// A D3D10 game's frame on a D3D11 device of OptiScaler's own on the same adapter, so the D3D11 bridge runs NR on it
// and the menu draws over it: the back buffer goes to a texture the two devices share and comes back after. Begin
// returns the D3D11 side of that texture, End puts it back in the back buffer. D3D10 has neither fences nor keyed
// mutexes on a shared texture (measured: E_INVALIDARG for every format), so the CPU waits for each side's copy.
struct Bridge10
{
    ComPtr<ID3D10Device> game;
    ComPtr<ID3D11Device> device;
    ComPtr<ID3D11DeviceContext> context;
    ComPtr<ID3D10Texture2D> shared10, back;
    ComPtr<ID3D11Texture2D> shared11;
    ComPtr<ID3D10Query> done10;
    ComPtr<ID3D11Query> done11;
    UINT width = 0, height = 0;
    DXGI_FORMAT format = DXGI_FORMAT_UNKNOWN;
    LUID luid {};
    bool stopped = false, reported = false;
    static constexpr ULONGLONG Timeout = 4000;

    void Wait10()
    {
        done10->End();
        const ULONGLONG deadline = GetTickCount64() + Timeout;
        HRESULT hr = S_FALSE;
        while ((hr = done10->GetData(nullptr, 0, 0)) == S_FALSE && GetTickCount64() < deadline)
            YieldProcessor();
        if (hr != S_OK)
            throw std::runtime_error("NR without upscaling: the D3D10 copy of the frame timed out");
    }
    void Wait11()
    {
        context->End(done11.Get());
        const ULONGLONG deadline = GetTickCount64() + Timeout;
        HRESULT hr = S_FALSE;
        while ((hr = context->GetData(done11.Get(), nullptr, 0, 0)) == S_FALSE && GetTickCount64() < deadline)
            YieldProcessor();
        if (hr != S_OK)
            throw std::runtime_error("NR without upscaling: NR's D3D11 work on the D3D10 frame timed out");
    }
    void ReleaseShared()
    {
        shared11.Reset();
        shared10.Reset();
        width = height = 0;
        format = DXGI_FORMAT_UNKNOWN;
    }
    // A new game device keeps the D3D11 device when it is on the same adapter: the D3D11 bridge stays bound to it.
    void Start(ID3D10Device* d)
    {
        ReleaseShared();
        game = d;
        done10.Reset();
        D3D10_QUERY_DESC query10 { D3D10_QUERY_EVENT, 0 };
        Check(game->CreateQuery(&query10, &done10));
        ComPtr<IDXGIDevice> dxgi;
        ComPtr<IDXGIAdapter> adapter;
        DXGI_ADAPTER_DESC desc {};
        Check(game.As(&dxgi));
        Check(dxgi->GetAdapter(&adapter));
        Check(adapter->GetDesc(&desc));
        if (device && desc.AdapterLuid.LowPart == luid.LowPart && desc.AdapterLuid.HighPart == luid.HighPart)
            return;
        context.Reset();
        device.Reset();
        const D3D_FEATURE_LEVEL levels[] { D3D_FEATURE_LEVEL_11_1, D3D_FEATURE_LEVEL_11_0 };
        Check(D3D11CreateDevice(adapter.Get(), D3D_DRIVER_TYPE_UNKNOWN, nullptr, D3D11_CREATE_DEVICE_BGRA_SUPPORT,
                                levels, 2, D3D11_SDK_VERSION, &device, nullptr, &context));
        D3D11_QUERY_DESC query11 { D3D11_QUERY_EVENT, 0 };
        Check(device->CreateQuery(&query11, &done11));
        luid = desc.AdapterLuid;
        LOG_INFO("NR without upscaling: D3D10 frames cross to a D3D11 device of OptiScaler's own");
    }
    ID3D11Texture2D* Begin(IDXGISwapChain* sc, ID3D10Device* d)
    {
        if (stopped)
            return nullptr;
        if (game.Get() != d)
            Start(d);
        Check(sc->GetBuffer(0, IID_PPV_ARGS(&back)));
        D3D10_TEXTURE2D_DESC desc {};
        back->GetDesc(&desc);
        // The shared copy takes the UNORM twin of an sRGB back buffer, as the D3D11 bridge does.
        const DXGI_FORMAT twin = desc.Format == DXGI_FORMAT_R8G8B8A8_UNORM_SRGB   ? DXGI_FORMAT_R8G8B8A8_UNORM
                                 : desc.Format == DXGI_FORMAT_B8G8R8A8_UNORM_SRGB ? DXGI_FORMAT_B8G8R8A8_UNORM
                                                                                  : desc.Format;
        if (desc.SampleDesc.Count != 1 || !SdrBackBuffer(twin))
        {
            status = "NR without upscaling: D3D10 backbuffer format or MSAA unsupported";
            if (!reported)
                LOG_WARN("{} (format {}, samples {}{})", status, static_cast<UINT>(desc.Format), desc.SampleDesc.Count,
                         SdrBackBuffer(twin) ? "" : std::string(", ") + UnsupportedNote(twin));
            reported = true;
            back.Reset();
            return nullptr;
        }
        if (!shared10 || width != desc.Width || height != desc.Height || format != twin)
        {
            ReleaseShared();
            D3D10_TEXTURE2D_DESC copy {};
            copy.Width = desc.Width;
            copy.Height = desc.Height;
            copy.MipLevels = copy.ArraySize = copy.SampleDesc.Count = 1;
            copy.Format = twin;
            copy.Usage = D3D10_USAGE_DEFAULT;
            copy.BindFlags = D3D10_BIND_RENDER_TARGET | D3D10_BIND_SHADER_RESOURCE;
            copy.MiscFlags = D3D10_RESOURCE_MISC_SHARED;
            Check(game->CreateTexture2D(&copy, nullptr, &shared10));
            ComPtr<IDXGIResource> resource;
            HANDLE handle = nullptr;
            Check(shared10.As(&resource));
            Check(resource->GetSharedHandle(&handle));
            Check(device->OpenSharedResource(handle, IID_PPV_ARGS(&shared11)));
            width = desc.Width;
            height = desc.Height;
            format = twin;
        }
        game->CopyResource(shared10.Get(), back.Get());
        Wait10();
        return shared11.Get();
    }
    void End()
    {
        if (!back)
            return;
        Wait11();
        game->CopyResource(back.Get(), shared10.Get());
        back.Reset();
    }
};
inline Bridge10* bridge10 = nullptr;
// The frame of a D3D10 swapchain on OptiScaler's D3D11 device, or null when it cannot cross (then End is not called).
inline ID3D11Texture2D* Begin10(IDXGISwapChain* sc, ID3D10Device* device, ID3D11Device** device11)
{
    try
    {
        if (!bridge10)
            bridge10 = new Bridge10;
        auto texture = bridge10->Begin(sc, device);
        *device11 = texture ? bridge10->device.Get() : nullptr;
        return texture;
    }
    catch (const std::exception& e)
    {
        {
            std::lock_guard g(mutex);
            status = e.what();
        }
        LOG_ERROR("{}", e.what());
        bridge10->stopped = true;
        bridge10->back.Reset();
        return nullptr;
    }
}
inline void End10()
{
    try
    {
        bridge10->End();
    }
    catch (const std::exception& e)
    {
        {
            std::lock_guard g(mutex);
            status = e.what();
        }
        LOG_ERROR("{}", e.what());
        bridge10->stopped = true;
        bridge10->back.Reset();
    }
}
// Whether the last frame came out of the network, so a caller copying it elsewhere can skip unchanged frames.
inline bool LastFrameModified()
{
    std::lock_guard g(mutex);
    return context && !context->stopped && context->stableLast;
}
inline void BeforeResize()
{
    Lock g;
    if (context)
        context->BeforeResize();
    if (bridge11)
        bridge11->BeforeResize();
}
inline void BeforeResize(DlssNr::LegacyFrame::SourceStamp source)
{
    Lock g;
    if(!source.identity || !source.generation)return;
    const auto matches=[&](Context* owner){return owner &&
        (owner->guideSource==source || owner->nrOwner.CurrentSource()==
            DlssNr::Backend::Live::Source{source.identity,source.generation});};
    for(auto* owner:contexts)if(matches(owner))owner->BeforeResize();
    if(bridge11 && matches(bridge11->engine))bridge11->BeforeResize();
}
// The motion and depth last handed to XeFG, which keeps plain pointers to them and may still read them on its own
// queue: a resize of XeFG's swapchain holds them until it returns.
inline Guides LastGuides()
{
    Lock g;
    Guides guides;
    if (context)
    {
        guides.provenance = context->frameToken;
        guides.motion = context->lastExportedMotion;
        guides.depth = context->lastExportedDepth;
    }
    return guides;
}
} // namespace AmdPresentExperimental
