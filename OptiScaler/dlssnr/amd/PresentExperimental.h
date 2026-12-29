#pragma once
#include "AmdBridge.h"
#include <dlssnr/Performance212.h>
#include <dlssnr/FrameEvents213.h>
#include <dlssnr/FrameBeat219.h>
#ifndef LEMMY_GUARD_DXBC
#include "PresentShaders212.h"
#endif
#include <upscalers/Dx12Retirement.h>
#include <misc/DeferredRelease.h>
#include "../backend/MochizukiBackend.h"
#include "../backend/Continuity.h"
#include "../backend/Selector.h"
#include <gpu_time/GpuTime_Dx12.h>
#include "AmdPreSr.h"
#include "Foveation.h"
#include "F5Flow.h"
#include "GuideRepair.h"
#include "ResidualStabilizer.h"
#include "BoilPass.h"
#include "StallWatch.h"
#include <framegen/openfg/OpenFG_Bridge.h>
#include <Config.h>
#include <Util.h>
#include <State.h>
#include <Logger.h>
#include "GoruntuKoruma.h"
#include "PassiveSdr.h"
#include "SceneSdr.h"
#include "FrameReferences216.h"
#include "FrameCapture216.h"
#include "DividerCopy222.h"
#include <misc/Benchmark222.h>
#include "CaptureCopy11.h"
#include "Trace220.h"
#include "../Status222.h"
#include <wrl/client.h>
#include <d3dcompiler.h>
#include <d3d10.h>
#include <d3d11_4.h>
#include <dxgi1_4.h>
#include <cstring>
#include <tuple>
#include <utility>
#include <filesystem>
#include <format>
#include <fstream>
#include <algorithm>
#include <atomic>
#include <cmath>
#include <mutex>
#include <memory>
#include <stdexcept>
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
namespace AmdPresentExperimental
{
using Microsoft::WRL::ComPtr;
inline bool IsTarget() { return Config::Instance()->DlssNrPresent.value_or_default(); }
inline std::string status = "NR without upscaling: waiting for a D3D9, D3D11, D3D12, Vulkan or OpenGL frame";
inline std::mutex mutex;
// Only set by the 32-bit game's local host on a confirmed same-size surface generation.
inline std::atomic<bool> resetHistoryDx9 { false };
// The runtime loads once per process and stays on the device it was built on, until the upscaler path takes NR over
// from a mochizuki network (ReleaseForUpscaler); the next frame without an upscaler builds it again.
inline bool runtimeLoaded = false;
// A context holds a mochizuki network: read by the upscaler path every frame without taking `mutex`.
inline std::atomic<bool> holdsNetwork { false };
// A takeover which already tried its single wait may only poll. A new Present claim cancels that retirement.
inline std::atomic<bool> takeoverPending { false };
// A delayed result without a verified reference cannot use the current game's pixels.
inline std::atomic<uint64_t> guardDelayedAt { 0 };
inline bool GuardDelayedNow()
{
    const uint64_t at = guardDelayedAt.load(std::memory_order_relaxed);
    return at && GetTickCount64() - at < 1500;
}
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
    const auto& output = PresentOutput::current;
    return f == DXGI_FORMAT_R10G10B10A2_UNORM && output.format == f && (output.space.valid || output.initialSdr) &&
           output.space.dxgiColorSpace == DXGI_COLOR_SPACE_RGB_FULL_G22_NONE_P709;
}
// A resize notification is not guaranteed for resource-based interop. Ignore temporary targets.
// Wait for three matching observations, a completed frame and free guide retirement slots.
struct ResizeWatch
{
    UINT width = 0, height = 0, observations = 0;
    DXGI_FORMAT format {};
    bool Confirm(UINT w, UINT h, DXGI_FORMAT f)
    {
        if (width != w || height != h || format != f)
        {
            width = w;
            height = h;
            format = f;
            observations = 0;
        }
        return ++observations == 3;
    }
};
inline const char* UnsupportedNote(DXGI_FORMAT f, DXGI_FORMAT previous)
{
    if (f != DXGI_FORMAT_R10G10B10A2_UNORM)
        return "not RGBA8, BGRA8 or 10-bit SDR";
    // Missing private data cannot distinguish an unknown HDR output from a missing game notification.
    const auto& report = PresentOutput::current;
    if (report.format != f || (!report.space.valid && !report.initialSdr))
    {
        if (previous == DXGI_FORMAT_R8G8B8A8_UNORM || previous == DXGI_FORMAT_B8G8R8A8_UNORM)
            return "10-bit without confirmed full-range SDR (reason=8_to_10_unconfirmed)";
        return "10-bit without confirmed full-range SDR (reason=unknown_output)";
    }
    if (report.space.transfer == ColorTransfer::PQ || report.space.transfer == ColorTransfer::HLG)
        return "10-bit without confirmed full-range SDR (reason=hdr)";
    return "10-bit without confirmed full-range SDR (reason=other_colour_space)";
}
inline void Transition(ID3D12GraphicsCommandList* c, ID3D12Resource* r, D3D12_RESOURCE_STATES a,
                       D3D12_RESOURCE_STATES b)
{
    D3D12_RESOURCE_BARRIER v {};
    v.Type = D3D12_RESOURCE_BARRIER_TYPE_TRANSITION;
    v.Transition = { r, D3D12_RESOURCE_BARRIER_ALL_SUBRESOURCES, a, b };
    c->ResourceBarrier(1, &v);
}
// A raw DX11 capture has no Z-convention metadata. Only accept an explicit,
// directional depth-writing state on this capture's DSV. Never infer Z from
// the SRV type, the synthetic plane, an earlier frame, or the F5 preference.
struct DepthGuide11
{
    enum class Direction { Unknown, Forward, Reverse } direction = Direction::Unknown;
    UINT sourceFormat = 0;
    bool Known() const { return direction != Direction::Unknown; }
    bool Inverted() const { return direction == Direction::Reverse; }

    static DepthGuide11 From(const D3D11_DEPTH_STENCIL_VIEW_DESC& view,
                             const D3D11_DEPTH_STENCIL_DESC& state)
    {
        if ((view.Flags & D3D11_DSV_READ_ONLY_DEPTH) || !state.DepthEnable ||
            state.DepthWriteMask != D3D11_DEPTH_WRITE_MASK_ALL || view.Format == DXGI_FORMAT_UNKNOWN)
            return {};
        switch (state.DepthFunc)
        {
        case D3D11_COMPARISON_LESS:
        case D3D11_COMPARISON_LESS_EQUAL:
            return { Direction::Forward, UINT(view.Format) };
        case D3D11_COMPARISON_GREATER:
        case D3D11_COMPARISON_GREATER_EQUAL:
            return { Direction::Reverse, UINT(view.Format) };
        default:
            return {};
        }
    }
};

// Count calls from the first requested change, including ones served on the previous grid.
// "selected" is a CPU choice. "active" also requires a confirmed current-frame NR submission.
struct GridWatch220
{
    using Grid = AmdPreSr::Foveation::Grid;
    Grid target {}, effective {};
    uint64_t id = 0, since = 0, calls = 0;
    bool pending = false, held = false, selected = false;

    void Event(const char* event, const char* reason) const noexcept
    {
        try
        {
            LOG_INFO("LemmyGrid220 id={} event={} target={}x{} effective={}x{} calls={} ms={} reason={}",
                     id, event, target.workWidth, target.workHeight, effective.workWidth, effective.workHeight,
                     calls, GetTickCount64() - since, reason);
        }
        catch (...) {}
    }
    void Cancel(const char* reason) noexcept
    {
        if (pending)
            Event("cancel", reason);
        pending = false;
    }
    void Request(bool record, const Grid& prior, const Grid& want) noexcept
    {
        if (!record || !prior.width || prior.width != want.width || prior.height != want.height)
        {
            Cancel(record ? "resize" : "nr_off");
            return;
        }
        if (pending && !(want == target))
            Cancel(want == prior ? "reverted" : "superseded");
        if (pending || want == prior)
            return;
        static std::atomic<uint64_t> next { 1 };
        id = next.fetch_add(1, std::memory_order_relaxed);
        since = GetTickCount64();
        target = want;
        effective = prior;
        calls = 0;
        pending = true;
        held = selected = false;
        Event("request", "setting");
    }
    void Choice(const Grid& grid) noexcept
    {
        if (!pending)
            return;
        ++calls;
        if (grid == target)
        {
            if (!selected)
                Event("selected", held ? "released" : "direct");
            selected = true;
        }
        else if (!held)
        {
            held = true;
            Event("held", "keep_previous");
        }
    }
    void Acknowledge(bool current) noexcept
    {
        if (pending && selected && current)
        {
            effective = target;
            Event("active", "current_submission");
            pending = false;
        }
    }
};

struct Context
{
    ComPtr<ID3D12Device> device;
    ComPtr<ID3D12CommandQueue> queue;
    ComPtr<ID3D12CommandAllocator> allocator;
    ComPtr<ID3D12GraphicsCommandList> cmd;
    ComPtr<ID3D12Fence> fence;
    UINT64 serial = 0;
    const uint64_t statusStream = DlssNr::Status222::NewStream();
    uint64_t observedSubmission = 0;
    // Signalled just before each frame's list: the stall watch times NR's job from there (StallWatch.h, Start).
    ComPtr<ID3D12Fence> started;
    UINT64 startSerial = 0;
    ComPtr<ID3D12Resource> input, motion, depth, output, heldBack;
    LemmySdr::FrameReferences<ComPtr<ID3D12Resource>> references;
    // 2.1.14: the synthetic depth guide holds 0.5 in every pixel from its last clear until a real depth copy or a new
    // texture. Only Frame writes `depth` (this clear or the real depth copy); frame generation, the runtime, F5 and the
    // foveated warp only read it, and XeFG's flip and invert passes write their own copies.
    bool depthHalf = false;
    // Guides frame generation may still hold from before a resize, kept until two frames after it.
    ComPtr<ID3D12Resource> retired[2];
    UINT64 retiredUntil = 0;
    // A second resize after just one submitted frame overlaps both two-frame lifetimes.
    // These slots retain existing references only. No new textures or GPU waits.
    ComPtr<ID3D12Resource> olderGuides[2];
    UINT64 olderUntil = 0;
    struct
    {
        bool seen = false;
        UINT64 missing = 0, since = 0;
    } presentGaps;
    UINT64 reportedGap = 0;
    bool announcedGap = false;
    ResizeWatch resizeWatch {};
    bool formatReported = false;
    // The D3D11 routes let the GPU run a frame's NR while the game prepares the next one; the runtime then skips a
    // frame it has no free slot for. Otherwise every frame waits for its NR before Present.
    bool pipelined = false;
    ComPtr<ID3D12DescriptorHeap> heap, clearCpu;
    ComPtr<ID3D12RootSignature> root;
    ComPtr<ID3D12PipelineState> pipeline;
    ComPtr<ID3D12RootSignature> graphicsRoot;
    ComPtr<ID3D12PipelineState> graphicsPipeline;
    ComPtr<ID3D12DescriptorHeap> rtvHeap;
    FfxOpticalflowContext flowContext {};
    std::vector<unsigned char> flowScratch;
    // flowHeld: the last motion made, given again on a frame Optical Flow calls a scene change (it zeroes its vectors
    // then). flowScdClear: CPU copy of flowScd's UAV, for its clear before each dispatch.
    ComPtr<ID3D12Resource> flowInput, flowSparse, flowScd, flowHeld;
    ComPtr<ID3D12Resource> flowScdReadback;
    ComPtr<ID3D12DescriptorHeap> flowHeap, flowScdClear;
    ComPtr<ID3D12RootSignature> flowRoot;
    ComPtr<ID3D12PipelineState> flowDensify;
    bool flowCreated = false, flowFailed = false;
    bool sceneReadbackPending = false;
    UINT flowFrames = 0;
    // Lemmylevni 2.0: F5's optical flow, the other motion engine ([DlssNr] LegacyFlowEngine=1). Made on first use;
    // a failed one stays failed and FidelityFX Optical Flow makes the guides from then on (F5Flow.h).
    std::unique_ptr<F5Flow> f5;
    bool f5Reported = false, f5WasValid = false, lastUsedF5 = false;
    // [DlssNr] LegacyFlowRepair: frame generation reads a repaired copy of `motion`. Everything else reads `motion`.
    RepairedGuide fgMotion;
    // mochizuki (NrBackend=mochizuki): its network runs on a Vulkan device between two lists of ours, the producer
    // with the inputs and the consumer with the result (MochizukiBackend's own lists). The second list is made on first
    // use.
    std::unique_ptr<DlssNr::Backend::MochizukiBackend> mochizuki;
    ComPtr<ID3D12CommandAllocator> allocator2;
    ComPtr<ID3D12GraphicsCommandList> cmd2;
    Divider222::Copy divider;
    std::unique_ptr<AmdPreSr::ResidualStabilizer> stabilizer;
    AmdPreSr::BoilPass boil { device.Get(), false };
    // Lemmylevni 2.1 image guard (GoruntuKoruma.h), after the stabilizer.
    std::unique_ptr<AmdPreSr::GoruntuKoruma> koruma;
    // Lemmylevni 2.1.4 passive colour measurement (PassiveSdr.h): always on, read-only, one sample every 30 s.
    std::unique_ptr<LemmySdr::SdrMeter> meter;
    bool meterFailed = false, meterSkipReported = false;
    LemmyCapture216::Capture comparison;

    void CollectComparison() { comparison.Collect(fence.Get()); }

    // The previous frame's list has finished (WaitForFrame): log its sample. No wait, signal or copy here.
    void MeterBegin()
    {
        CollectComparison();
        if (!meter || meterFailed || !meter->timer.pending)
            return;
        if (!meter->ticket) // Command list never submitted.
        {
            meter->timer.pending = false;
            return;
        }
        try
        {
            LemmySdr::SdrMeter::Sample values {};
            if (meter->Collect(fence.Get(), meter->ticket, values))
                LOG_INFO("{}", meter->Line(values));
        }
        catch (const std::domain_error& e)
        {
            LOG_WARN("LemmySDR dropped sample: {}", e.what());
        }
        catch (const std::exception& e)
        {
            meterFailed = true;
            LOG_WARN("LemmySDR disabled: {}", e.what());
        }
    }
    // Foveated NR ([DlssNr] Foveation): the runtime gets a warped copy of the frame and its answer is put back on the
    // full one. The grid is made every frame from the settings; a new one restarts the history.
    std::unique_ptr<AmdPreSr::Foveation::Passes> foveation;
    AmdPreSr::Foveation::Grid foveationGrid;
    bool gridHeld = false;
    DlssNr::Continuity::TransitionTrace gridTrace;
    GridWatch220 gridWatch;
    uint64_t gridSerial = 0;
    DlssNr::Trace220::Window observations {};
    uint64_t tracedPresents = 0;
    uint64_t traceStream221 = 0;
    // No new query or wait. Use the very same previous-frame wait reported to the 32-bit game.
    void TracePresent(unsigned flags, DlssNr::Trace220::Result answer) noexcept
    {
        static const auto frequency = [] {
            LARGE_INTEGER hz {};
            QueryPerformanceFrequency(&hz);
            return hz.QuadPart;
        }();
        if (frequency <= 0)
            return;
        const auto ticks = DlssNr::Beat219::lay.load(std::memory_order_relaxed);
        const auto us = static_cast<uint64_t>(ticks > 0 ? ticks * (1000000.0 / frequency) : 0.0);
        // Never label older samples with the new dimensions, or imply adjacency across a skipped call.
        if (observations.Boundary(gridSerial, width, height))
            PrintTraceWindow();
        observations.Stamp(gridSerial, DlssNr::Events213::Ticket(), width, height);
        ++tracedPresents;
        const bool full = observations.Add(flags, answer, us);
        if (full || tracedPresents == 1 || tracedPresents == 8)
            PrintTraceWindow();
    }
    void PrintTraceWindow() noexcept
    {
        if (!observations.count)
            return;
        try
        {
            static std::atomic<uint64_t> nextStream { 0 };
            if (!traceStream221)
                traceStream221 = nextStream.fetch_add(1, std::memory_order_relaxed) + 1;
            LOG_INFO("LemmyTrace220 end={} ticket={} size={}x{} n={} current={} missing={} unconfirmed={} "
                     "ready_lt300={} ready_min_us={} ready_avg_us={} ready_max_us={} frames={} stream={}",
                     observations.lastFrame, observations.lastTicket, observations.width, observations.height,
                     observations.count, observations.current,
                     observations.missing, observations.unconfirmed, observations.lowRoom, observations.low,
                     observations.us / observations.count, observations.high, observations.line, traceStream221);
        }
        catch (...) {}
        observations.Clear();
    }
    // GPU time of the model on this queue, as the upscaler path measures it: the record and the composed result.
    std::unique_ptr<GpuTime_Dx12> neuralTimer;
    bool stableLast = false;
    bool lastFlowValid = false, lastReset = false, lastNeural = true;
    ULONGLONG lastModifiedTick = 0;
    UINT width = 0, height = 0;
    DXGI_FORMAT format = DXGI_FORMAT_UNKNOWN;
    DXGI_FORMAT previousColour = DXGI_FORMAT_UNKNOWN; // diagnostic only, survives ResizeBuffers
    bool stopped = false;
    // Stopped by a frame the GPU had not finished in time rather than by a failure: Resume picks NR up again once it
    // has. A screen transition or a capture can hold the game's queue, and NR's frame behind it, for seconds.
    bool timedOut = false;
    bool WaitForFrame(DWORD ms = 4000)
    {
        const auto completed = fence->GetCompletedValue();
        if (completed == UINT64_MAX)
            return false;
        if (completed >= serial)
            return true;
        DlssNr::Perf212::Scope wait212(DlssNr::Perf212::Stage::Wait);
        // The context is serialized by the existing Present lock. Only an unarmed or
        // successfully consumed auto-reset event can be checked out by the next call.
        HANDLE done = std::exchange(idleCompletion, nullptr);
        if (!done)
            done = CreateEventW(nullptr, FALSE, FALSE, nullptr);
        if (!done)
            return false;
        // The GPU can finish while we obtain the handle. Never arm or sleep in that case.
        const auto now = fence->GetCompletedValue();
        if (now != UINT64_MAX && (now >= serial || (SUCCEEDED(fence->SetEventOnCompletion(serial, done)) &&
                                                    WaitForSingleObject(done, ms) == WAIT_OBJECT_0 &&
                                                    Dx12Retirement::FrameComplete(fence->GetCompletedValue(), serial))))
        {
            idleCompletion = done;
            return true;
        }
        // A timeout, device removal or an early wake must never signal another frame.
        CloseHandle(done);
        return false;
    }
    HANDLE idleCompletion = nullptr;
    void ClearCompletion()
    {
        if (idleCompletion)
            CloseHandle(std::exchange(idleCompletion, nullptr));
    }
    ~Context()
    {
        gridWatch.Cancel("destroy");
        ClearCompletion();
    }
    void TimedOut(const char* what)
    {
        // A context a failure stopped stays stopped: a timeout after it must not make it resumable.
        if (stopped && !timedOut)
            return;
        stopped = true;
        timedOut = fence->GetCompletedValue() != UINT64_MAX;
        if (!timedOut)
            comparison.Removed();
        status = timedOut ? std::string("NR without upscaling: GPU timeout ") + what +
                                "; NR goes on once that frame finishes"
                          : std::string("NR without upscaling: the D3D12 device was removed; NR is off");
        LOG_WARN("{}", status);
    }
    // After a timeout: true once the frame finished, with the backbuffer handed back.
    bool Resume()
    {
        if (!stopped)
            return true;
        const auto completed = fence->GetCompletedValue();
        if (completed == UINT64_MAX)
            comparison.Removed();
        if (!timedOut || completed == UINT64_MAX || completed < serial)
            return false;
        heldBack.Reset();
        stopped = timedOut = false;
        // A resize that came while the frame was out still has to drop the old size, or every frame after it waits
        // for a swapchain reset that already happened.
        if (resizeMissed)
            ResetSize();
        else
            InvalidateNrHistory(); // The same textures may now contain a different scene. Keep FG's flow warm.
        status = "NR without upscaling: the frame that timed out finished; NR goes on";
        LOG_WARN("{}", status);
        return true;
    }
    // A removed device runs nothing more, so the buffer goes back to the game. After a timeout on a live device the
    // GPU may still read it, so it is kept until Resume sees the frame finish.
    void ReleaseBackBuffer(DWORD ms = 4000)
    {
        const bool done = WaitForFrame(ms);
        if (done)
            CollectComparison();
        if (!done)
            TimedOut("on NR's frame; the backbuffer is kept until it finishes");
        if (done || !timedOut)
            heldBack.Reset();
    }
    void BeforeResize()
    {
        gridWatch.Cancel("resize");
        // The game's ResizeBuffers fails while NR holds one of its buffers.
        if (heldBack && fence->GetCompletedValue() < serial)
            LOG_WARN(
                "NR without upscaling: a resize waits up to 4 s for NR's frame, which holds the game's backbuffer");
        ReleaseBackBuffer();
        if (stopped)
        {
            // Resume handles this resize once, whether the fence finished already or finishes later.
            resizeMissed = true;
            Resume();
            return;
        }
        ResetSize();
    }
    bool resizeMissed = false;
    void ResetSize()
    {
        DlssNr::Status222::monitor.Clear();
        ClearCompletion();
        resizeMissed = false;
        if (flowCreated)
            OptiFfxOpticalflowContextDestroy(&flowContext);
        flowCreated = false;
        flowFrames = 0;
        sceneReadbackPending = false;
        if (f5)
            f5->Reset();
        f5WasValid = false;
        flowInput.Reset();
        flowSparse.Reset();
        flowScd.Reset();
        flowHeld.Reset();
        flowScdReadback.Reset();
        references.Reset();
        input.Reset();
        output.Reset();
        if (motion)
        {
            if (serial < retiredUntil && retiredUntil - serial == 1)
            {
                // Exactly one new submission. The older pair, if any, has completed its two frames.
                olderGuides[0] = std::move(retired[0]);
                olderGuides[1] = std::move(retired[1]);
                olderUntil = retiredUntil;
            }
            retired[0] = std::move(motion);
            retired[1] = std::move(depth);
            retiredUntil = serial + 2;
        }
        depthHalf = false;
        width = height = 0;
        format = DXGI_FORMAT_UNKNOWN;
        InvalidateNrHistory();
    }
    void InvalidateNrHistory()
    {
        references.Invalidate();
        if (mochizuki)
            mochizuki->InvalidateHistory();
        if (stabilizer)
            stabilizer->Invalidate();
        boil.Invalidate();
        if (koruma)
            koruma->Invalidate();
        stableLast = false;
        lastFlowValid = false;
    }
    // The mochizuki network and what NR keeps with it, once the GPU finished this context's last frame. Kept when it
    // has not (a timeout, a removed device): the GPU may still read it.
    bool ReleaseNetwork() { return ReleaseNetwork(true); }
    bool ReleaseNetwork(bool wait)
    {
        if (!mochizuki || !(wait ? WaitForFrame() : Dx12Retirement::FrameComplete(fence->GetCompletedValue(), serial)))
            return false;
        heldBack.Reset();
        CollectComparison();
        gridWatch.Cancel("release");
        ResetSize();
        mochizuki.reset();
        stabilizer.reset();
        boil.Release();
        koruma.reset();
        meter.reset();
        foveation.reset();
        neuralTimer.reset();
        return true;
    }
    Context(ID3D12Device* d, ID3D12CommandQueue* q) : device(d), queue(q)
    {
        Check(d->CreateCommandAllocator(D3D12_COMMAND_LIST_TYPE_DIRECT, IID_PPV_ARGS(&allocator)));
        Check(d->CreateCommandList(0, D3D12_COMMAND_LIST_TYPE_DIRECT, allocator.Get(), nullptr, IID_PPV_ARGS(&cmd)));
        Check(cmd->Close());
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
        D3D12_COMPUTE_PIPELINE_STATE_DESC pd {};
        pd.pRootSignature = root.Get();
#ifdef LEMMY_GUARD_DXBC
        pd.CS = { LemmyGuardDxbc::PresentCompose, sizeof(LemmyGuardDxbc::PresentCompose) };
#else
        const auto& shader = LemmyPresentSource::PresentCompose;
        Check(D3DCompile(shader, strlen(shader), "Final-image compose", nullptr, nullptr, "main", "cs_5_0", 0, 0, &b,
                         &e));
        pd.CS = { b->GetBufferPointer(), b->GetBufferSize() };
#endif
        Check(d->CreateComputePipelineState(&pd, IID_PPV_ARGS(&pipeline)));
    }
    ComPtr<ID3D12Resource> Texture(DXGI_FORMAT f, D3D12_RESOURCE_FLAGS flags, UINT w = 0, UINT h = 0)
    {
        DlssNr::Perf212::Scope allocate212(DlssNr::Perf212::Stage::Allocate);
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
    // Bind these views once per resource set. ResetSize retires both guides together,
    // and composition and flow each use their own heaps.
    void CreateGuideViews()
    {
        auto cpu = heap->GetCPUDescriptorHandleForHeapStart();
        auto clear = clearCpu->GetCPUDescriptorHandleForHeapStart();
        const auto stride = device->GetDescriptorHandleIncrementSize(D3D12_DESCRIPTOR_HEAP_TYPE_CBV_SRV_UAV);
        for (auto r : { motion.Get(), depth.Get() })
        {
            D3D12_UNORDERED_ACCESS_VIEW_DESC u {};
            u.Format = r->GetDesc().Format;
            u.ViewDimension = D3D12_UAV_DIMENSION_TEXTURE2D;
            // Distinct descriptors for the two clears, never overwritten while executing.
            device->CreateUnorderedAccessView(r, nullptr, &u, cpu);
            device->CreateUnorderedAccessView(r, nullptr, &u, clear);
            cpu.ptr += stride;
            clear.ptr += stride;
        }
    }
    // The guide clear every frame recorded before 2.1.14, now only where the guide needs it: `slot` 0 is motion (to
    // 0), 1 the synthetic depth (to 0.5), from `from` to NON_PIXEL_SHADER_RESOURCE through its own clear descriptors.
    // `heap` must be the list's descriptor heap.
    void ClearGuide(UINT slot, D3D12_RESOURCE_STATES from)
    {
        ID3D12Resource* r = slot ? depth.Get() : motion.Get();
        const auto stride = device->GetDescriptorHandleIncrementSize(D3D12_DESCRIPTOR_HEAP_TYPE_CBV_SRV_UAV);
        auto gpu = heap->GetGPUDescriptorHandleForHeapStart();
        auto cpu = clearCpu->GetCPUDescriptorHandleForHeapStart();
        gpu.ptr += UINT64(slot) * stride;
        cpu.ptr += SIZE_T(slot) * stride;
        Transition(cmd.Get(), r, from, D3D12_RESOURCE_STATE_UNORDERED_ACCESS);
        const float values[4] = { slot ? 0.5f : 0.f, 0, 0, 0 };
        cmd->ClearUnorderedAccessViewFloat(gpu, cpu, r, values, 0, nullptr);
        Transition(cmd.Get(), r, D3D12_RESOURCE_STATE_UNORDERED_ACCESS, D3D12_RESOURCE_STATE_NON_PIXEL_SHADER_RESOURCE);
    }
    // 2.1.14: Optical Flow reads an 8-bit frame itself. The compose shader that filled flowInput (R8G8B8A8_UNORM) stored
    // every channel's code as it loaded it (tests/present214_warp.cpp checks every code), and FidelityFX's D3D12 backend
    // (SDK v2, RegisterResourceDX12) views a colour in its own format: an R8G8B8A8_UNORM or B8G8R8A8_UNORM view of
    // `input` decodes the same channel codes into the same rgb its prepare-luma pass reads. RGB10A2 frames are still
    // converted: the 8-bit copy rounds their 10-bit codes, which Optical Flow would otherwise see.
    bool FlowReadsInput() const
    {
        return format == DXGI_FORMAT_R8G8B8A8_UNORM || format == DXGI_FORMAT_B8G8R8A8_UNORM;
    }
    void CreateFlowViews()
    {
        FlowView(0, input.Get(), format, false);
        FlowView(1, flowInput.Get(), DXGI_FORMAT_R8G8B8A8_UNORM, true);
        FlowView(2, flowSparse.Get(), DXGI_FORMAT_R16G16_SINT, false);
        FlowView(3, depth.Get(), DXGI_FORMAT_R32_FLOAT, false);
        FlowView(4, motion.Get(), DXGI_FORMAT_R16G16_FLOAT, true);
        FlowView(5, flowScd.Get(), DXGI_FORMAT_R32_UINT, false);
        FlowView(6, flowHeld.Get(), DXGI_FORMAT_R32_UINT, true);
        FlowView(7, flowScd.Get(), DXGI_FORMAT_R32_UINT, true);
        D3D12_UNORDERED_ACCESS_VIEW_DESC scdView {};
        scdView.ViewDimension = D3D12_UAV_DIMENSION_TEXTURE2D;
        scdView.Format = DXGI_FORMAT_R32_UINT;
        device->CreateUnorderedAccessView(flowScd.Get(), nullptr, &scdView,
                                          flowScdClear->GetCPUDescriptorHandleForHeapStart());
    }
    void ReferenceBarriers(D3D12_RESOURCE_STATES from, D3D12_RESOURCE_STATES to)
    {
        // All possible t0 choices must be readable. The runtime identifies just one after the list is closed.
        for (unsigned i = 0; i < 2; ++i)
            if (references.ids[i])
                Transition(cmd.Get(), references.previous[i].Get(), from, to);
    }
    static void BindReference(void* opaque, const DlssNr::Backend::MochizukiBackend::FrameOrigin& origin) noexcept
    {
        auto& context = *static_cast<Context*>(opaque);
        auto* source = context.references.Resolve(context.input, origin);
        context.koruma->RebindFrame(source);
        guardDelayedAt.store(source ? 0 : GetTickCount64(), std::memory_order_relaxed);
    }
    bool FlowReady()
    {
        // A context made before a later step failed stays unused.
        if (flowFailed)
            return false;
        if (flowCreated)
            return true;
        try
        {
            flowScratch.resize(ffxGetScratchMemorySizeDX12(FFX_OPTICALFLOW_CONTEXT_COUNT));
            FfxOpticalflowContextDescription desc {};
            desc.resolution = { width, height };
            if (ffxGetInterfaceDX12(&desc.backendInterface, OptiFfxGetDeviceDX12(device.Get()), flowScratch.data(),
                                    flowScratch.size(), FFX_OPTICALFLOW_CONTEXT_COUNT) != FFX_OK ||
                OptiFfxOpticalflowContextCreate(&flowContext, &desc) != FFX_OK)
                throw std::runtime_error("FidelityFX Optical Flow initialization failed");
            flowCreated = true;
            FfxOpticalflowSharedResourceDescriptions shared {};
            if (OptiFfxOpticalflowGetSharedResourceDescriptions(&flowContext, &shared) != FFX_OK)
                throw std::runtime_error("FidelityFX Optical Flow resources failed");
            auto v = shared.opticalFlowVector.resourceDescription;
            auto s = shared.opticalFlowSCD.resourceDescription;
            // Not made for an 8-bit frame (FlowReadsInput); its slot then holds a null view. A new format
            // remakes the flow resources (ResetSize).
            if (!FlowReadsInput())
                flowInput = Texture(DXGI_FORMAT_R8G8B8A8_UNORM, D3D12_RESOURCE_FLAG_ALLOW_UNORDERED_ACCESS);
            flowSparse =
                Texture(DXGI_FORMAT_R16G16_SINT, D3D12_RESOURCE_FLAG_ALLOW_UNORDERED_ACCESS, v.width, v.height);
            flowScd = Texture(DXGI_FORMAT_R32_UINT, D3D12_RESOURCE_FLAG_ALLOW_UNORDERED_ACCESS, s.width,
                              std::max(s.height, 1u));
            flowHeld = Texture(DXGI_FORMAT_R32_UINT, D3D12_RESOURCE_FLAG_ALLOW_UNORDERED_ACCESS);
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
            hd.NumDescriptors = 8;
            hd.Flags = D3D12_DESCRIPTOR_HEAP_FLAG_SHADER_VISIBLE;
            Check(device->CreateDescriptorHeap(&hd, IID_PPV_ARGS(&flowHeap)));
            hd.NumDescriptors = 1;
            hd.Flags = D3D12_DESCRIPTOR_HEAP_FLAG_NONE;
            Check(device->CreateDescriptorHeap(&hd, IID_PPV_ARGS(&flowScdClear)));
            // Densify's table, from slot 2: t0 vectors, t1 depth, u0 motion, t2 scene change, u1 held motion
            D3D12_DESCRIPTOR_RANGE ranges[4] {};
            ranges[0] = { D3D12_DESCRIPTOR_RANGE_TYPE_SRV, 2, 0, 0, 0 };
            ranges[1] = { D3D12_DESCRIPTOR_RANGE_TYPE_UAV, 1, 0, 0, 2 };
            ranges[2] = { D3D12_DESCRIPTOR_RANGE_TYPE_SRV, 1, 2, 0, 3 };
            ranges[3] = { D3D12_DESCRIPTOR_RANGE_TYPE_UAV, 1, 1, 0, 4 };
            D3D12_ROOT_PARAMETER params[2] {};
            params[0].ParameterType = D3D12_ROOT_PARAMETER_TYPE_DESCRIPTOR_TABLE;
            params[0].DescriptorTable = { 4, ranges };
            params[1].ParameterType = D3D12_ROOT_PARAMETER_TYPE_32BIT_CONSTANTS;
            params[1].Constants = { 0, 0, 4 };
            D3D12_ROOT_SIGNATURE_DESC signature {};
            signature.NumParameters = 2;
            signature.pParameters = params;
            ComPtr<ID3DBlob> sig;
            Check(D3D12SerializeRootSignature(&signature, D3D_ROOT_SIGNATURE_VERSION_1, &sig, nullptr));
            Check(
                device->CreateRootSignature(0, sig->GetBufferPointer(), sig->GetBufferSize(), IID_PPV_ARGS(&flowRoot)));
            // On a frame Optical Flow calls a scene change its vectors are zero (a flash in the game is one): the
            // motion made last is given again, else frame generation cross-fades two positions of every edge.
            // held is packed half2 in R32_UINT: the d3dcompiler_47 some games ship (Rise of the Tomb Raider) refuses
            // a typed UAV load of anything else.
            D3D12_COMPUTE_PIPELINE_STATE_DESC pd {};
            pd.pRootSignature = flowRoot.Get();
#ifdef LEMMY_GUARD_DXBC
            pd.CS = { LemmyGuardDxbc::PresentDensify, sizeof(LemmyGuardDxbc::PresentDensify) };
#else
            const auto& shader = LemmyPresentSource::PresentDensify;
            ComPtr<ID3DBlob> b, e;
            const auto compiled = D3DCompile(shader, strlen(shader), "Optical Flow densify", nullptr, nullptr, "main",
                                             "cs_5_0", 0, 0, &b, &e);
            if (FAILED(compiled) && e)
                LOG_WARN("NR without upscaling: {}", (const char*) e->GetBufferPointer());
            Check(compiled);
            pd.CS = { b->GetBufferPointer(), b->GetBufferSize() };
#endif
            Check(device->CreateComputePipelineState(&pd, IID_PPV_ARGS(&flowDensify)));
            CreateFlowViews();
            return true;
        }
        catch (...)
        {
            LOG_WARN("NR without upscaling: FidelityFX Optical Flow unavailable, frame generation gets no guides");
            flowFailed = true;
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
    // openfg-dump (OpenFG::DumpFolder): this frame's image, guides and Optical Flow buffers as raw rows beside OpenFG's
    // name, readback, "name width height format rowpitch"
    std::vector<std::tuple<const char*, ComPtr<ID3D12Resource>, std::string>> dumpReadbacks;
    void DumpRecord(ID3D12Resource* back, D3D12_RESOURCE_STATES backState)
    {
        dumpReadbacks.clear();
        const std::pair<const char*, ID3D12Resource*> items[] = { { "fi_input", input.Get() },
                                                                  { "fi_back", back },
                                                                  { "fi_motion", motion.Get() },
                                                                  { "fi_depth", depth.Get() },
                                                                  { "fi_flow_sparse", flowSparse.Get() },
                                                                  { "fi_flow_input", FlowReadsInput() && flowCreated
                                                                                         ? input.Get()
                                                                                         : flowInput.Get() },
                                                                  { "fi_flow_scd", flowScd.Get() },
                                                                  { "fi_flow_held", flowHeld.Get() } };
        for (auto [name, r] : items)
        {
            if (!r)
                continue;
            auto desc = r->GetDesc();
            D3D12_PLACED_SUBRESOURCE_FOOTPRINT fp {};
            UINT64 total = 0;
            device->GetCopyableFootprints(&desc, 0, 1, 0, &fp, nullptr, nullptr, &total);
            D3D12_HEAP_PROPERTIES hp { D3D12_HEAP_TYPE_READBACK };
            D3D12_RESOURCE_DESC bd {};
            bd.Dimension = D3D12_RESOURCE_DIMENSION_BUFFER;
            bd.Width = total;
            bd.Height = bd.DepthOrArraySize = bd.MipLevels = 1;
            bd.SampleDesc.Count = 1;
            bd.Layout = D3D12_TEXTURE_LAYOUT_ROW_MAJOR;
            ComPtr<ID3D12Resource> rb;
            if (FAILED(device->CreateCommittedResource(&hp, D3D12_HEAP_FLAG_NONE, &bd, D3D12_RESOURCE_STATE_COPY_DEST,
                                                       nullptr, IID_PPV_ARGS(&rb))))
                continue;
            const auto state = r == back ? backState : D3D12_RESOURCE_STATE_COMMON;
            Transition(cmd.Get(), r, state, D3D12_RESOURCE_STATE_COPY_SOURCE);
            D3D12_TEXTURE_COPY_LOCATION src {}, dst {};
            src.pResource = r;
            src.Type = D3D12_TEXTURE_COPY_TYPE_SUBRESOURCE_INDEX;
            dst.pResource = rb.Get();
            dst.Type = D3D12_TEXTURE_COPY_TYPE_PLACED_FOOTPRINT;
            dst.PlacedFootprint = fp;
            cmd->CopyTextureRegion(&dst, 0, 0, 0, &src, nullptr);
            Transition(cmd.Get(), r, D3D12_RESOURCE_STATE_COPY_SOURCE, state);
            dumpReadbacks.emplace_back(name, rb,
                                       std::format("{} {} {} {} {}\n", name, desc.Width, desc.Height, (int) desc.Format,
                                                   fp.Footprint.RowPitch));
        }
    }
    void DumpWrite(const std::filesystem::path& dir)
    {
        if (dumpReadbacks.empty() || !WaitForFrame())
            return;
        std::error_code ec;
        std::filesystem::create_directories(dir, ec);
        std::ofstream meta(dir / "fi_meta.txt");
        for (auto& [name, rb, line] : dumpReadbacks)
        {
            void* p = nullptr;
            meta << line;
            if (FAILED(rb->Map(0, nullptr, &p)))
                continue;
            std::ofstream(dir / (std::string(name) + ".bin"), std::ios::binary)
                .write((const char*) p, (std::streamsize) rb->GetDesc().Width);
            rb->Unmap(0, nullptr);
        }
        meta << std::format("flowFrames {} flowValid {} reset {}\n", flowFrames, lastFlowValid, lastReset);
        dumpReadbacks.clear();
        LOG_INFO("NR without upscaling: guides dumped in {}", wstring_to_string(dir.wstring()));
    }
    bool RecordFlow(bool realDepth)
    {
        if (!FlowReady())
            return false;
        auto table = flowHeap->GetGPUDescriptorHandleForHeapStart();
        const auto inc = device->GetDescriptorHandleIncrementSize(D3D12_DESCRIPTOR_HEAP_TYPE_CBV_SRV_UAV);
        ID3D12DescriptorHeap* heaps[] = { flowHeap.Get() };
        cmd->SetDescriptorHeaps(1, heaps);
        // Optical Flow zeroes its vectors for four frames after a scene change it detects, from history bits it keeps
        // in flowScd. Without them only the frame it detects one on has none (and densify gives the held motion there).
        // The score it writes, read by ReadSceneCut, is this frame's own.
        Transition(cmd.Get(), flowScd.Get(), D3D12_RESOURCE_STATE_COMMON, D3D12_RESOURCE_STATE_UNORDERED_ACCESS);
        const UINT zero[4] = {};
        cmd->ClearUnorderedAccessViewUint({ table.ptr + UINT64(7) * inc },
                                          flowScdClear->GetCPUDescriptorHandleForHeapStart(), flowScd.Get(), zero, 0,
                                          nullptr);
        Transition(cmd.Get(), flowScd.Get(), D3D12_RESOURCE_STATE_UNORDERED_ACCESS, D3D12_RESOURCE_STATE_COMMON);
        // An 8-bit frame goes in as it is (FlowReadsInput): `input`, read-only and already in NON_PIXEL_SHADER_RESOURCE
        // since Frame copied the backbuffer into it. RGB10A2 is converted into flowInput as before.
        const bool direct = FlowReadsInput();
        ID3D12Resource* colour = direct ? input.Get() : flowInput.Get();
        if (!direct)
        {
            cmd->SetComputeRootSignature(root.Get());
            const UINT size[] = { width, height };
            cmd->SetComputeRoot32BitConstants(1, 2, size, 0);
            cmd->SetComputeRootDescriptorTable(0, table);
            cmd->SetPipelineState(pipeline.Get());
            Transition(cmd.Get(), flowInput.Get(), D3D12_RESOURCE_STATE_COMMON, D3D12_RESOURCE_STATE_UNORDERED_ACCESS);
            cmd->Dispatch((width + 7) / 8, (height + 7) / 8, 1);
            Transition(cmd.Get(), flowInput.Get(), D3D12_RESOURCE_STATE_UNORDERED_ACCESS,
                       D3D12_RESOURCE_STATE_NON_PIXEL_SHADER_RESOURCE);
        }
        FfxOpticalflowDispatchDescription dispatch {};
        dispatch.commandList = OptiFfxGetCommandListDX12(cmd.Get());
        dispatch.color = OptiFfxGetResourceDX12(colour, ffxGetResourceDescriptionDX12(colour), L"OptiScaler flow input",
                                                FFX_API_RESOURCE_STATE_COMPUTE_READ);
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
        if (OptiFfxOpticalflowContextDispatch(&flowContext, &dispatch) != FFX_OK)
        {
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
            // hold: the held motion exists from the second valid frame on
            const UINT constants[] = { width, height, realDepth ? 1u : 0u, flowFrames > 7 ? 1u : 0u };
            cmd->SetComputeRoot32BitConstants(1, 4, constants, 0);
            table.ptr += UINT64(2) * inc;
            cmd->SetComputeRootDescriptorTable(0, table);
            Transition(cmd.Get(), motion.Get(), D3D12_RESOURCE_STATE_NON_PIXEL_SHADER_RESOURCE,
                       D3D12_RESOURCE_STATE_UNORDERED_ACCESS);
            Transition(cmd.Get(), flowHeld.Get(), D3D12_RESOURCE_STATE_COMMON, D3D12_RESOURCE_STATE_UNORDERED_ACCESS);
            Transition(cmd.Get(), flowScd.Get(), D3D12_RESOURCE_STATE_COMMON,
                       D3D12_RESOURCE_STATE_NON_PIXEL_SHADER_RESOURCE);
            cmd->Dispatch((width + 7) / 8, (height + 7) / 8, 1);
            Transition(cmd.Get(), motion.Get(), D3D12_RESOURCE_STATE_UNORDERED_ACCESS,
                       D3D12_RESOURCE_STATE_NON_PIXEL_SHADER_RESOURCE);
            Transition(cmd.Get(), flowHeld.Get(), D3D12_RESOURCE_STATE_UNORDERED_ACCESS, D3D12_RESOURCE_STATE_COMMON);
            Transition(cmd.Get(), flowScd.Get(), D3D12_RESOURCE_STATE_NON_PIXEL_SHADER_RESOURCE,
                       D3D12_RESOURCE_STATE_COMMON);
        }
        Transition(cmd.Get(), flowSparse.Get(), D3D12_RESOURCE_STATE_NON_PIXEL_SHADER_RESOURCE,
                   D3D12_RESOURCE_STATE_COMMON);
        // `input` stays in NON_PIXEL_SHADER_RESOURCE for the rest of the frame, as before.
        if (!direct)
            Transition(cmd.Get(), flowInput.Get(), D3D12_RESOURCE_STATE_NON_PIXEL_SHADER_RESOURCE,
                       D3D12_RESOURCE_STATE_COMMON);
        return valid;
    }
    bool ReadSceneCut()
    {
        if (!sceneReadbackPending)
            return false;
        sceneReadbackPending = false;
        void* mapped = nullptr;
        const D3D12_RANGE range { 0, sizeof(UINT) };
        Check(flowScdReadback->Map(0, &range, &mapped));
        float score = 0;
        std::memcpy(&score, mapped, sizeof(score));
        flowScdReadback->Unmap(0, nullptr);
        return std::isfinite(score) && score > .45f;
    }
    void QueueSceneCut()
    {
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
    // Lemmylevni 2.0: the motion engine asked for. 1 is F5, anything else FidelityFX Optical Flow (OpenNR's).
    static bool F5Requested() { return Config::Instance()->LegacyFlowEngine.value_or_default() == 1; }
    static F5Flow::Settings F5Settings()
    {
        const auto& cfg = *Config::Instance();
        F5Flow::Settings s;
        s.camera = cfg.LegacyFlowCamera.value_or_default();
        s.edges = cfg.LegacyFlowEdges.value_or_default();
        s.stillHud = cfg.LegacyFlowStillHud.value_or_default();
        s.background = cfg.LegacyFlowBackground.value_or_default();
        return s;
    }
    // F5 made ready on first use. false: FidelityFX makes this frame's guides (F5 not asked for, or it failed).
    bool F5Ready()
    {
        if (!F5Requested())
            return false;
        if (!f5)
        {
            f5 = std::make_unique<F5Flow>();
            if (f5->Init(device.Get()))
                LOG_INFO("NR without upscaling: F5 motion engine ready");
        }
        if (f5->Failed())
        {
            if (!f5Reported)
                LOG_WARN("NR without upscaling: F5 motion unavailable ({}); FidelityFX Optical Flow makes the guides",
                         f5->Error());
            f5Reported = true;
            return false;
        }
        return f5->Ready();
    }
    // One frame's guide motion from the engine asked for. A change of engine starts the new one's history over.
    void RecordMotion(ID3D12Resource* realDepth, bool& flowValid, bool& sceneCut, bool& justValid, bool& usedF5)
    {
        usedF5 = F5Ready();
        if (usedF5 != lastUsedF5)
        {
            if (flowCreated)
                flowFrames = 0;
            sceneReadbackPending = false;
            if (f5)
                f5->Reset();
            f5WasValid = false;
            lastUsedF5 = usedF5;
        }
        // 2.1.14: motion arrives in COMMON, uncleared. F5 gets a cleared buffer as before; FidelityFX Optical Flow's
        // densify writes every pixel of it once the flow is valid (tests/present214_warp.cpp), and any other frame
        // clears it afterwards, so frame generation receives the same guide.
        bool motionCleared = false;
        if (usedF5)
        {
            ClearGuide(0, D3D12_RESOURCE_STATE_COMMON);
            motionCleared = true;
            // The cut F5 found on the previous frame, which WaitForFrame saw finish.
            sceneCut = f5->ReadSceneCut();
            flowValid = f5->Record(cmd.Get(), input.Get(), format, realDepth ? depth.Get() : nullptr,
                                   Config::Instance()->FGXeFGDepthInverted.value_or_default(), motion.Get(), width,
                                   height, F5Settings());
            if (!f5->Failed())
            {
                justValid = flowValid && !f5WasValid;
                f5WasValid = flowValid;
                return;
            }
            // Failed mid-frame: the guides still come from FidelityFX, from this frame on.
            F5Ready();
            usedF5 = lastUsedF5 = false;
            flowFrames = 0;
            sceneCut = false;
        }
        else
            Transition(cmd.Get(), motion.Get(), D3D12_RESOURCE_STATE_COMMON,
                       D3D12_RESOURCE_STATE_NON_PIXEL_SHADER_RESOURCE);
        flowValid = RecordFlow(realDepth != nullptr);
        if (!flowValid && !motionCleared)
        {
            // Warming up, unavailable or failed: no densify ran, and the guide is zero as before 2.1.14.
            ID3D12DescriptorHeap* heaps[] = { heap.Get() };
            cmd->SetDescriptorHeaps(1, heaps);
            ClearGuide(0, D3D12_RESOURCE_STATE_NON_PIXEL_SHADER_RESOURCE);
        }
        sceneCut = ReadSceneCut();
        QueueSceneCut();
        justValid = flowValid && flowFrames == 7;
    }
    // With neural off only the optical-flow guides are made and the frame is left as it is. Without guides a
    // frame the runtime cannot take ends early.
    bool Frame(ID3D12Resource* back, D3D12_RESOURCE_STATES backState, const std::filesystem::path& directory,
               AmdPreSr::Settings settings, ID3D12Resource* realDepth = nullptr, bool neural = true,
               bool guides = false, bool terminal = false, DepthGuide11 depthGuide = {})
    {
        DlssNr::Perf212::Scope frame212(neural ? DlssNr::Perf212::Stage::Present : DlssNr::Perf212::Stage::Count);
        const auto bench = LemmyBench222::meter.Token();
        const auto split = Divider222::control.Read();
        if (split)
            Divider222::control.Publish(split, Divider222::Status::Waiting);
        if (stopped && !Resume())
            return false;
        lastFlowValid = false;
        // RenderResource can succeed without a write. Do not report the preceding frame as modified,
        // and restart NR history once when the next usable frame arrives. Leave FG motion alone.
        const auto skipped = [this]()
        {
            stableLast = false;
            lastNeural = false;
            return false;
        };
        // One job the GPU held for seconds switches NR off, as on the upscaler path: Enable NR turns it on again.
        // Frame generation's guides are still made from this frame.
        if (neural && DlssNr::AmdBridge::StandDownIfTripped())
        {
            resizeWatch = {};
            status = "NR without upscaling: " + DlssNr::AmdBridge::StandDownNote();
            if (!guides)
            {
                if (koruma)
                    koruma->Invalidate();
                return skipped();
            }
            neural = false;
        }
        // The previous frame ran on the GPU while the game prepared this one; its list and descriptors are reused now.
        const auto ready219 = DlssNr::Beat219::Now();
        if (!WaitForFrame())
        {
            TimedOut("on the previous frame");
            return false;
        }
        DlssNr::Beat219::Tell(ready219);
        if (observedSubmission)
        {
            DlssNr::Status222::monitor.Cover(observedSubmission, true, serial, statusStream);
            observedSubmission = 0;
        }
        heldBack.Reset();
        if (!koruma)
            koruma = std::make_unique<AmdPreSr::GoruntuKoruma>(device.Get());
        MeterBegin();
        if (olderUntil && serial >= olderUntil)
        {
            olderGuides[0].Reset();
            olderGuides[1].Reset();
            olderUntil = 0;
        }
        if (retiredUntil && serial >= retiredUntil)
        {
            retired[0].Reset();
            retired[1].Reset();
            retiredUntil = 0;
        }
        auto desc = back->GetDesc();
        // Every frame: a game can switch the same backbuffer to HDR10 in its settings.
        if (!SdrBackBuffer(desc.Format))
        {
            if (split)
                Divider222::control.Publish(split, Divider222::Status::Colour);
            resizeWatch = {};
            if (!formatReported)
                LOG_WARN("NR without upscaling: backbuffer format {} is {}; no NR and no XeFG guides",
                         (UINT) desc.Format, UnsupportedNote(desc.Format, previousColour));
            koruma->Idle();
            formatReported = true;
            status = "NR without upscaling: unsupported backbuffer format";
            return skipped();
        }
        const bool different = input && (desc.Width != width || desc.Height != height || desc.Format != format);
        const bool drawable =
            desc.Width && desc.Height && desc.Width <= 16384 && desc.Height <= 16384 && desc.SampleDesc.Count == 1 &&
            desc.MipLevels == 1 && desc.DepthOrArraySize == 1 &&
            (desc.Format != DXGI_FORMAT_B8G8R8A8_UNORM || (desc.Flags & D3D12_RESOURCE_FLAG_ALLOW_RENDER_TARGET));
        // A skipped frame cannot advance serial. Allow the older pair to finish in its own slot.
        const bool canRetire = serial >= retiredUntil || (!olderUntil && retiredUntil - serial == 1);
        if (!drawable || !different || !canRetire)
            resizeWatch = {};
        if (!drawable)
        {
            if (split)
                Divider222::control.Publish(split, Divider222::Status::Geometry);
            koruma->Idle();
            status = "NR without upscaling: incompatible output surface";
            return skipped();
        }
        if (different && canRetire && resizeWatch.Confirm(UINT(desc.Width), desc.Height, desc.Format))
        {
            LOG_INFO("NR Present: stable output changed from {}x{} to {}x{} without resize notification", width, height,
                     desc.Width, desc.Height);
            ResetSize();
            resizeWatch = {};
        }
        if (!input)
        {
            width = (UINT) desc.Width;
            height = desc.Height;
            format = desc.Format;
            foveationGrid = {};
            input = Texture(format, D3D12_RESOURCE_FLAG_NONE);
            // Only the RGBA8 and RGB10A2 shader fallbacks need an intermediate UAV. BGRA8 can draw directly.
            if (format != DXGI_FORMAT_B8G8R8A8_UNORM)
                output = Texture(format, D3D12_RESOURCE_FLAG_ALLOW_UNORDERED_ACCESS);
            motion = Texture(DXGI_FORMAT_R16G16_FLOAT, D3D12_RESOURCE_FLAG_ALLOW_UNORDERED_ACCESS);
            depth = Texture(DXGI_FORMAT_R32_FLOAT, D3D12_RESOURCE_FLAG_ALLOW_UNORDERED_ACCESS);
            depthHalf = false;
            CreateGuideViews();
            if (!stabilizer)
                stabilizer = std::make_unique<AmdPreSr::ResidualStabilizer>(device.Get());
        }
        if (desc.Width != width || desc.Height != height || desc.Format != format)
        {
            koruma->Idle();
            if (split)
                Divider222::control.Publish(split, Divider222::Status::Geometry);
            status = "NR without upscaling: output size changed; waiting for swapchain reset";
            return skipped();
        }
        // The existing WaitForFrame has retired the previous use. Consume a reset only on a
        // drawable, matching surface. A new generation is not a size change or a new model.
        if (resetHistoryDx9.load(std::memory_order_acquire) && resetHistoryDx9.exchange(false))
        {
            flowFrames = 0;
            sceneReadbackPending = false;
            f5WasValid = false;
            if (f5)
                f5->Reset();
            InvalidateNrHistory();
        }
        if (neural && !mochizuki && !runtimeLoaded &&
            DlssNr::Backend::ActiveKindFromConfig() == DlssNr::Backend::Kind::Mochizuki)
        {
#ifdef LEMMY_GUARD_DXBC
            if (!Util::IsWine())
                koruma->PreparePresent(*Config::Instance(), format);
#endif
            mochizuki = std::make_unique<DlssNr::Backend::MochizukiBackend>(device.Get(), queue.Get(), directory, true);
            runtimeLoaded = true;
        }
        previousColour = format;
        formatReported = false;
        const bool record = neural && mochizuki;
        // WaitForFrame has already covered both lists and the guard's previous t0. Repoint the persistent
        // Optical Flow input view as well, in particular for RGB10's conversion to 8 bits.
        if (references.Rotate(input) && flowCreated && !flowFailed && flowHeap)
            FlowView(0, input.Get(), format, false);
        Check(allocator->Reset());
        Check(cmd->Reset(allocator.Get(), nullptr));
        Transition(cmd.Get(), back, backState, D3D12_RESOURCE_STATE_COPY_SOURCE);
        Transition(cmd.Get(), input.Get(), D3D12_RESOURCE_STATE_COMMON, D3D12_RESOURCE_STATE_COPY_DEST);
        cmd->CopyResource(input.Get(), back);
        Transition(cmd.Get(), back, D3D12_RESOURCE_STATE_COPY_SOURCE, backState);
        Transition(cmd.Get(), input.Get(), D3D12_RESOURCE_STATE_COPY_DEST,
                   D3D12_RESOURCE_STATE_NON_PIXEL_SHADER_RESOURCE);
        ID3D12DescriptorHeap* heaps[] = { heap.Get() };
        cmd->SetDescriptorHeaps(1, heaps);
        // 2.1.14: the synthetic depth is cleared to 0.5 once per texture, not every frame (depthHalf). The flag is
        // set only once the list with the clear is submitted below, so a frame that throws before it clears again.
        bool depthCleared = false;
        if (realDepth)
        {
            Transition(cmd.Get(), depth.Get(), D3D12_RESOURCE_STATE_COMMON, D3D12_RESOURCE_STATE_COPY_DEST);
            Transition(cmd.Get(), realDepth, D3D12_RESOURCE_STATE_COMMON, D3D12_RESOURCE_STATE_COPY_SOURCE);
            cmd->CopyResource(depth.Get(), realDepth);
            Transition(cmd.Get(), realDepth, D3D12_RESOURCE_STATE_COPY_SOURCE, D3D12_RESOURCE_STATE_COMMON);
            Transition(cmd.Get(), depth.Get(), D3D12_RESOURCE_STATE_COPY_DEST,
                       D3D12_RESOURCE_STATE_NON_PIXEL_SHADER_RESOURCE);
            depthHalf = false;
        }
        else if (!depthHalf)
        {
            ClearGuide(1, D3D12_RESOURCE_STATE_COMMON);
            depthCleared = true;
        }
        else
            Transition(cmd.Get(), depth.Get(), D3D12_RESOURCE_STATE_COMMON,
                       D3D12_RESOURCE_STATE_NON_PIXEL_SHADER_RESOURCE);
        // Motion is cleared in RecordMotion where no engine writes all of it.
        bool flowValid = false, sceneCut = false, flowJustValid = false, usedF5 = false;
        RecordMotion(realDepth, flowValid, sceneCut, flowJustValid, usedF5);
        if (!fgMotion.Frame(device.Get(), cmd.Get(), input.Get(), format, motion.Get(), width, height, serial,
                            guides && flowValid && Config::Instance()->LegacyFlowRepair.value_or_default(),
                            sceneCut || flowJustValid))
            LOG_WARN("NR without upscaling: no motion repair for frame generation; it reads the guide as it is");
        auto grid = FoveationGrid();
        gridWatch.Request(record, foveationGrid, grid);
        // Keep processing each fresh frame on the old grid until its replacement is ready.
        // The swap, history reset and new warp happen together.
        AmdPreSr::Frame::GridSettings gridSettings;
        const bool sameSurface = foveationGrid.width == width && foveationGrid.height == height;
        // Off/alt-tab frames do not get a vote on an existing network's grid.
        if (!record && mochizuki && sameSurface)
            grid = foveationGrid;
        const bool changingGrid = record && sameSurface &&
                                    (format == DXGI_FORMAT_R8G8B8A8_UNORM || format == DXGI_FORMAT_B8G8R8A8_UNORM) &&
                                    (grid.workWidth != foveationGrid.workWidth ||
                                     grid.workHeight != foveationGrid.workHeight);
        // Reverting the request cancels the target, not the already running
        // builder. Keep the old guide layout until the worker is retired.
        if (changingGrid || (gridHeld && record && sameSurface))
        {
            const auto target = grid.Active() ? DXGI_FORMAT_R8G8B8A8_UNORM : format;
            const bool hold = mochizuki->HoldPresentGrid(
                foveationGrid.workWidth, foveationGrid.workHeight, grid.workWidth, grid.workHeight,
                grid.Active() && !foveationGrid.Active() ? UINT64(width) * height * 8 : 0,
                target, input.Get(), settings.firstPass, gridSettings);
            if (hold)
                grid = foveationGrid;
            else if (changingGrid && grid.Active() && gridSettings.passes)
            {
                try
                {
                    if (!foveation)
                    {
                        auto fresh = std::make_unique<AmdPreSr::Foveation::Passes>(device.Get());
                        fresh->PrepareGrid(grid, format);
                        foveation = std::move(fresh);
                    }
                    else
                        foveation->PrepareGrid(grid, format);
                }
                catch (const std::exception& e)
                {
                    grid = foveationGrid;
                    LOG_WARN("NR Present: grid deferred, warp unavailable: {}", e.what());
                }
            }
            // Includes a late warp allocation failure after a positive vote.
            gridSettings.retained = hold || (changingGrid && grid.workWidth == foveationGrid.workWidth &&
                                              grid.workHeight == foveationGrid.workHeight);
        }
        if (record || !sameSurface)
            gridHeld = gridSettings.retained;
        const bool gridTransition = changingGrid || gridSettings.retained;
        gridWatch.Choice(grid);
        const bool gridChanged = !(grid == foveationGrid);
        gridTrace.Begin(record, gridChanged && foveationGrid.width && foveationGrid.height, ++gridSerial);
        if (gridChanged)
        {
            if (grid.Active())
                LOG_INFO("NR without upscaling: foveated NR, the network at {}x{} for {}x{} ({:.0f}% of the pixels; "
                         "edge density {:.2f} x {:.2f})",
                         grid.workWidth, grid.workHeight, width, height, 100 * grid.Share(), grid.x.e, grid.y.e);
            else if (foveationGrid.Active() || Config::Instance()->NrFoveation.value_or_default() > 0)
                LOG_INFO("NR without upscaling: foveated NR off at {}x{}", width, height);
            foveationGrid = grid;
        }
        const bool restarted220 = neural && !lastNeural;
        const auto trace220 = DlssNr::Trace220::Level();
        // History that missed frames (scene cut, flow just valid, NR back on, a new foveated grid) starts over.
        if (mochizuki && (sceneCut || flowJustValid || (neural && !lastNeural) || gridChanged))
        {
            references.Invalidate();
            mochizuki->InvalidateHistory();
            stabilizer->Invalidate();
            koruma->Invalidate();
        }
        lastNeural = neural;
        AmdPreSr::Frame f {};
        f.colour = input.Get();
        f.motion = motion.Get();
        f.depth = depth.Get();
        f.width = width;
        f.height = height;
        f.reset = sceneCut;
        f.fastMotionAvailable = flowValid;
        lastFlowValid = flowValid;
        // Frame generation resets on scene cuts only: a runtime that never records a frame must not reset it.
        lastReset = sceneCut;
        if (record && !neuralTimer)
        {
            neuralTimer = std::make_unique<GpuTime_Dx12>(device.Get());
            neuralTimer->CoversEverySubmission();
        }
        if (record)
            neuralTimer->StartTagged(cmd.Get(), DlssNr::Events213::Ticket());
        ID3D12Resource* result = nullptr;
        // mochizuki: the inputs close this list, which becomes the producer, and everything after the network goes
        // into the other one, which becomes `cmd` (Compose and the stabilizer record into `cmd`).
        ComPtr<ID3D12GraphicsCommandList> producer;
        if (f.reset || gridChanged)
            DlssNr::Status222::monitor.Clear();
        const auto statusTicket = DlssNr::Status222::monitor.Ticket();
        const bool foveated = record && grid.Active();
        AmdPreSr::Frame in = f;
        if (foveated)
        {
            if (!foveation)
                foveation = std::make_unique<AmdPreSr::Foveation::Passes>(device.Get());
            in = foveation->Warp(cmd.Get(), f, grid);
        }
        else if (foveation)
            foveation->Idle();
        in.grid = gridSettings;
        // A live setting change must not enable the stabilizer on an already delayed answer.
        const float strength = record ? Config::Instance()->MochizukiStabilizerStrength.value_or_default() : 0.f;
        // Freeze the choice before Record. A temporal filter needs this input and this answer together.
        const bool depthDirectionKnown = depthGuide.Known();
        const float boilStrength = record && flowValid && Config::Instance()->MochizukiApplyModel.value_or_default()
                                       ? boil.Strength(Config::Instance()->MochizukiBoilFilter.value_or_default())
                                       : 0.f;
        // depth.Get() can contain the synthetic 0.5 clear. Only this frame's successful real
        // depth copy may opt in. Freeze the request before admitting delayed Frame Reuse.
        bool ghost503Ready = false;
        const bool ghost503Enabled = Config::Instance()->MochizukiGhost503.value_or_default();
        const bool ghost503Requested = record && !boil.GhostFailed() && realDepth && depthDirectionKnown && flowValid &&
                                       !f.reset && stableLast &&
                                       !flowJustValid && !gridChanged && !restarted220 && !foveated &&
                                       ghost503Enabled &&
                                       Config::Instance()->MochizukiInt4.value_or_default() &&
                                       Config::Instance()->MochizukiUseDepth.value_or_default() &&
                                       Config::Instance()->MochizukiApplyModel.value_or_default() &&
                                       Config::Instance()->MochizukiTemporal.value_or_default();
        bool refusedConsumer = false;
        bool dualHaloApplied = false;
        if (record && mochizuki)
        {
            in.dualHaloApplied = &dualHaloApplied;
            // A delayed picture is not a handoff. Even a long admission
            // refusal must keep taking the current game input on the old grid.
            in.frameReuseEligible = flowValid && !foveated && !gridTransition;
            in.fastMotionAvailable = flowValid;
            in.terminalImage = terminal && in.frameReuseEligible && strength <= 0.f && boilStrength <= 0.f &&
                               !ghost503Requested;
            if (ghost503Requested)
            {
                in.terminalFallback503 = terminal && strength <= 0.f && boilStrength <= 0.f;
                in.ghost503Ready = &ghost503Ready;
            }
            DlssNr::Perf212::Scope record212(DlssNr::Perf212::Stage::Record);
            if (takeoverPending.load(std::memory_order_relaxed))
                takeoverPending = false;
            holdsNetwork = true;
            result = mochizuki->Record(cmd.Get(), in, settings);
            if (in.terminalFallback503 && !ghost503Ready)
                in.terminalImage = true; // A rejected job may have a delayed reference.
            record212.Stop();
            if (result)
            {
                if (!cmd2)
                {
                    Check(device->CreateCommandAllocator(D3D12_COMMAND_LIST_TYPE_DIRECT, IID_PPV_ARGS(&allocator2)));
                    Check(device->CreateCommandList(0, D3D12_COMMAND_LIST_TYPE_DIRECT, allocator2.Get(), nullptr,
                                                    IID_PPV_ARGS(&cmd2)));
                    Check(cmd2->Close());
                }
                Check(cmd->Close());
                std::swap(cmd, cmd2);
                std::swap(allocator, allocator2);
                Check(allocator->Reset());
                Check(cmd->Reset(allocator.Get(), nullptr));
                producer = cmd2;
                if (!mochizuki->RecordConsumer(cmd.Get()))
                {
                    refusedConsumer = true;
                    result = nullptr;
                }
            }
        }
        const bool modified = result != nullptr;
        // The runtime's own answer (MochizukiNrRuntime RecordOutputs leaves it in NON_PIXEL_SHADER_RESOURCE), before a
        // warp, the stabilizer or the image guard may replace it with a texture of their own.
        ID3D12Resource* const runtimeAnswer = result;
        // A cold start is not an outage. Never use this observation to bypass a GPU or backend veto.
        if (!record)
        {
            presentGaps = {};
            announcedGap = false;
        }
        else
        {
            const auto now = GetTickCount64();
            if (modified)
            {
                if (announcedGap)
                    LOG_INFO("NR Present: output resumed after {} missing calls, {} ms", presentGaps.missing,
                             now - presentGaps.since);
                presentGaps = { true, 0, 0 };
                announcedGap = false;
            }
            else if (presentGaps.seen)
            {
                if (++presentGaps.missing == 1)
                    presentGaps.since = now;
                if (presentGaps.missing >= 3 && !announcedGap && (!reportedGap || now - reportedGap >= 5000))
                {
                    announcedGap = true;
                    reportedGap = now;
                    LOG_INFO("NR Present: no output for {} calls, {}x{}, {}", presentGaps.missing, width, height,
                             mochizuki->Status());
                }
            }
        }
        uint64_t missedCalls = 0;
        if (modified && gridTrace.Result(gridSerial, missedCalls))
            LOG_INFO("NR Present: grid change, calls without result={}", missedCalls);
        if (modified && foveated)
            result = foveation->Unwarp(cmd.Get(), f, result);
        if (modified)
        {
            const auto now = GetTickCount64();
            if (!stableLast || now - lastModifiedTick >= 250)
            {
                koruma->Invalidate();
                references.Invalidate();
            }
            const auto& cfg = *Config::Instance();
            // This is the only consumer of the DX11 convention. The shared f,
            // its raw pixels, the stabilizer and all FG/NR inputs stay unchanged.
            AmdPreSr::Frame filterFrame = f;
            if (ghost503Ready)
            {
                filterFrame.depthInverted = depthGuide.Inverted();
                filterFrame.depthSourceFormat = depthGuide.sourceFormat;
            }
            const bool continuous = stableLast && now - lastModifiedTick < 250 && !flowJustValid &&
                                    !gridChanged && !restarted220;
            result = boil.Record(cmd.Get(), filterFrame, result, continuous, boilStrength, ghost503Ready && continuous);
            if (boil.Changed())
                stabilizer->Invalidate();
            // 0.8 here smeared its edit along the optical flow's misses (foliage).
            const float threshold = cfg.MochizukiStabilizerThreshold.value_or_default();
            if (strength > 0)
                result =
                    stabilizer->Record(cmd.Get(), f, result, stableLast && now - lastModifiedTick < 250 && !f.reset,
                                       std::clamp(strength, 0.f, 1.f), std::clamp(threshold, .5f, 8.f));
            else
            {
                stabilizer->Invalidate();
                stabilizer->Idle();
            }
            lastModifiedTick = now;
        }
        else
        {
            boil.Idle();
            stabilizer->Invalidate();
        }
        boil.Observe503(ghost503Enabled, ghost503Requested, ghost503Ready, realDepth != nullptr, f.reset);
        stableLast = modified;
        bool sampling = false;
        bool bindLate = false;
        LemmySdr::ScenePath pair {};
        // 2.1.14: the state Compose finds the result in. The image guard's output rests in both shader-read states;
        // what comes before it (the runtime's answer, the stabilizer's, the foveated unwarp) in NON_PIXEL_SHADER_RESOURCE.
        D3D12_RESOURCE_STATES resultState = D3D12_RESOURCE_STATE_NON_PIXEL_SHADER_RESOURCE;
        if (modified)
        {
            const auto& cfg = *Config::Instance();
            AmdPreSr::GoruntuKoruma::Settings guard;
            const auto prepareReference = [&]()
            {
                return !koruma->MatchUnavailable() &&
                       references.Prepare(
                           [&]()
                           {
                               const auto inputDesc = input->GetDesc();
                               return device->GetResourceAllocationInfo(0, 1, &inputDesc).SizeInBytes;
                           },
                           [&]() { return Texture(format, D3D12_RESOURCE_FLAG_NONE); });
            };
            // A rejected controls update leaves the last accepted settings in effect. Never assume
            // the answer is current solely because the profile now requests a different mode.
            const bool backendMayLag = in.terminalImage && mochizuki->MayShowDelayed();
            guard.hud = cfg.LemmyHudGuard.value_or_default();
            guard.dither = cfg.LemmyDither.value_or_default();
            // SdrBackBuffer already rejects HDR10. A new RGB10 match also requires a confirmed colour
            // space (the default before a report is G22 too). Temporal history remains 8-bit only.
            const bool sdr8 = format == DXGI_FORMAT_R8G8B8A8_UNORM || format == DXGI_FORMAT_B8G8R8A8_UNORM;
            const bool sdr = cfg.MochizukiRenoSourceEncoding.value_or_default() <= 1u;
            const bool rgb10 = sdr && format == DXGI_FORMAT_R10G10B10A2_UNORM;
            const bool legacy = cfg.LemmyMatchMigrated;
            const bool match10 = rgb10 && PresentOutput::current.space.valid && SdrBackBuffer(format) && !legacy;
            guard.temporal = sdr8 && cfg.LemmyGuardTemporal.value_or_default();
            guard.halo = sdr && cfg.LemmyGuardHalo.value_or_default() && !(mochizuki && dualHaloApplied);
            guard.sade = guard.halo && mochizuki && AmdPreSr::GoruntuKoruma::SadeRuns(cfg);
            // Profiles without an explicit level match keep all four independent 2.1.15 settings.
            const float match = legacy ? 0.f : std::clamp(cfg.LemmyLevelMatch.value_or_default(), 0.f, 1.f);
            using namespace DlssNr::Backend;
            const LemmySdr::ScenePath path { IsTarget(),
                                             State::Instance().currentFeature != nullptr,
                                             MochizukiPlacementNow() == MochizukiPlace::Present,
                                             sdr8 && sdr,
                                             in.terminalImage,
                                             cfg.MochizukiFrameReuse.value_or_default(),
                                             cfg.MochizukiFrameReuseMode.value_or_default(),
                                             cfg.MochizukiRenoPassesMode.value_or_default(),
                                             4u, // Fast always uses the two-slot pair, even in older profiles.
                                             match10,
                                             backendMayLag };
            guard.lateReference = mochizuki && match > 0 && path.CanBindLate() && prepareReference();
            const bool unpaired = !path.Aligned() && !guard.lateReference;
            if (legacy)
            {
                guard.tone = cfg.LemmyToneFidelity.value_or_default();
                guard.colour = cfg.LemmyColourFidelity.value_or_default();
                if (path.OldGameSdr())
                {
                    guard.adaptiveBlack = cfg.LemmyAdaptiveBlack.value_or_default();
                    guard.lightColour = cfg.LemmyLightColour.value_or_default();
                }
            }
            else if (path.OldGameSdr())
                guard.levelMatch = match;
            const bool guardDelayed = unpaired && (guard.tone > 0 || guard.colour > 0 || guard.halo || guard.temporal ||
                                                   guard.hud > 0 || guard.levelMatch > 0 || guard.Scene());
            if (unpaired)
            {
                // Dither needs only the output. All other passes need this result's original game frame.
                const bool dither = guard.dither;
                guard = {};
                guard.dither = dither;
            }
            ID3D12Resource* const nrAnswer = result;
            pair = path;
            pair.sdr10 = false; // Capture accepts only aligned 8-bit frames from this same settings snapshot.
            if (!guard.lateReference)
            {
                guardDelayedAt.store(guardDelayed ? GetTickCount64() : 0, std::memory_order_relaxed);
                if (references.previous[0] || (references.unavailable && match <= 0))
                    references.Reset();
            }
            else
                ReferenceBarriers(D3D12_RESOURCE_STATE_COMMON, D3D12_RESOURCE_STATE_NON_PIXEL_SHADER_RESOURCE);
            if (guardDelayed)
            {
                static bool delayedReported = false;
                if (!delayedReported)
                    LOG_INFO("Lemmylevni image guard: no verified frame reference for Frame Reuse mode {}",
                             cfg.MochizukiFrameReuseMode.value_or_default());
                delayedReported = true;
            }
            try
            {
                result = koruma->Record(cmd.Get(), input.Get(), result, width, height, guard, f.reset,
                                        format == DXGI_FORMAT_R10G10B10A2_UNORM);
                bindLate = guard.lateReference && result != nrAnswer;
                if (result != nrAnswer)
                    resultState = D3D12_RESOURCE_STATE_NON_PIXEL_SHADER_RESOURCE |
                                  D3D12_RESOURCE_STATE_PIXEL_SHADER_RESOURCE;
                // 2.1.14: the light HUD pass could not be made; the guard runs the full block pass (same image).
                static bool changesReported = false;
                if (!changesReported && koruma->ChangesUnavailable())
                {
                    changesReported = true;
                    LOG_WARN("Lemmylevni image guard: light HUD pass unavailable ({}); the full block pass runs instead",
                             koruma->ChangesError());
                }
                // 2.1.16: the tone and colour match could not be made; the rest of the guard runs. Reported once.
                static bool matchReported = false;
                if (!matchReported && koruma->MatchUnavailable())
                {
                    matchReported = true;
                    LOG_ERROR("Lemmylevni image guard: tone and colour match off ({})", koruma->MatchError());
                }
            }
            catch (const std::exception& e)
            {
                // A guard that cannot run (its shaders, a texture) leaves NR's result as it was; reported once.
                static bool reported = false;
                if (!reported)
                    LOG_ERROR("Lemmylevni image guard off: {}", e.what());
                reported = true;
            }
            if (guard.lateReference)
            {
                ReferenceBarriers(D3D12_RESOURCE_STATE_NON_PIXEL_SHADER_RESOURCE, D3D12_RESOURCE_STATE_COMMON);
                if (!bindLate)
                {
                    references.Invalidate();
                    guardDelayedAt.store(GetTickCount64(), std::memory_order_relaxed);
                }
            }
            // The meter binds before enqueue. Do not compare a delayed answer with the current frame.
            if (result == nrAnswer)
                guard = {};
            else if (koruma->MatchUnavailable())
                guard.levelMatch = 0;
            if (!meterFailed && path.Aligned() && SdrBackBuffer(format))
            {
                try
                {
                    const auto tick = GetTickCount64();
                    if (!meter)
                    {
                        meter = std::make_unique<LemmySdr::SdrMeter>();
                        meter->timer.Start(tick);
                    }
                    // Level 2 is an explicit diagnostic run. Use the existing meter and its fence,
                    // including the frame of a cut. Never sample a delayed/unmatched reference.
                    if (trace220 == 2 && !meter->timer.pending)
                        meter->timer.deadline = tick;
                    if (meter->timer.Due(tick, !f.reset || trace220 == 2))
                    {
                        std::ostringstream label;
                        label.imbue(std::locale::classic());
                        if (trace220)
                            label << "present220=" << gridSerial << " ";
                        label << "engine=mochizuki"
                              << " size=" << width << "x" << height << " foveated=" << foveated
                              << " stable=" << strength << " tone=" << guard.tone << " colour=" << guard.colour
                              << " hud=" << guard.hud << " dither=" << guard.dither << " temporal=" << guard.temporal
                              << " shadow=0 halo=" << guard.halo << " fine=0";
                        label << " bits=" << (format == DXGI_FORMAT_R10G10B10A2_UNORM ? 10 : 8);
                        if (guard.Scene())
                            label << " adaptiveBlack=" << guard.adaptiveBlack << " lightColour=" << guard.lightColour
                                  << " levelMatch=" << guard.levelMatch;
                        meter->settings = label.str();
                        sampling = meter->Record(device.Get(), cmd.Get(), tick, width, height, input.Get(), nrAnswer,
                                                 result, true);
                        if (!sampling)
                        {
                            meter->timer.Skipped(tick);
                            const auto formatOf = [](ID3D12Resource* r) { return r ? (UINT) r->GetDesc().Format : 0u; };
                            if (!meterSkipReported)
                                LOG_INFO("LemmySDR: frame not sampled (formats in={} nr={} out={})",
                                         formatOf(input.Get()), formatOf(nrAnswer), formatOf(result));
                            meterSkipReported = true;
                        }
                    }
                }
                catch (const std::exception& e)
                {
                    meterFailed = true;
                    sampling = false;
                    LOG_WARN("LemmySDR disabled: {}", e.what());
                }
            }
        }
        else
        {
            references.Reset();
            koruma->Idle();
        }
        // Composition uses a separate heap: guide descriptors must remain unchanged.
        // A skipped record is allowed; never reuse an old neural frame.
        Transition(cmd.Get(), input.Get(), D3D12_RESOURCE_STATE_NON_PIXEL_SHADER_RESOURCE, D3D12_RESOURCE_STATE_COMMON);
        Transition(cmd.Get(), motion.Get(), D3D12_RESOURCE_STATE_NON_PIXEL_SHADER_RESOURCE,
                   D3D12_RESOURCE_STATE_COMMON);
        Transition(cmd.Get(), depth.Get(), D3D12_RESOURCE_STATE_NON_PIXEL_SHADER_RESOURCE, D3D12_RESOURCE_STATE_COMMON);
        if (modified)
            Compose(back, backState, result, !foveated && result == runtimeAnswer, resultState);
        if (record)
        {
            neuralTimer->End(cmd.Get());
            // A refused record puts nothing between the timestamps: that frame ran no model.
            if (auto ms = neuralTimer->ReadGpuTime(queue.Get()); ms.has_value() && ms.value() > .1)
            {
                // 2.1.15: the log's GPU samples only from a slot whose list the GPU had finished (the fence below);
                // the continuity decision keeps 2.1.14's input unchanged.
                if (const auto done = neuralTimer->LastCompletion();
                    done == GpuTime_Dx12::Completion::Done || done == GpuTime_Dx12::Completion::Unknown)
                {
                    DlssNr::Perf212::Gpu(ms.value());
                    DlssNr::Events213::Gpu(neuralTimer->ReadTicket(), ms.value());
                }
                DlssNr::AmdBridge::ReportNeuralMs(static_cast<float>(ms.value()));
            }
        }
        const auto dumpDir = OpenFG::DumpFolder();
        // One explicit request only. Copy after composition and outside the NR timestamps, on this same list.
        // Keep the network's own answer (before stabilization) and the game's final 8-bit buffer (after rounding).
        LemmyCapture216::Attempt attempt { comparison, fence.Get() };
        if (attempt.active)
        {
            if (!modified || foveated || !pair.Allowed())
                attempt.Reject(LemmyCapture216::Unsupported);
            else if (!comparison.Record(device.Get(), cmd.Get(), width, height, input.Get(), runtimeAnswer, back,
                                        backState))
                attempt.Reject(LemmyCapture216::Error);
        }
        if (!dumpDir.empty())
            DumpRecord(back, backState);
        Check(cmd->Close());
        ID3D12CommandList* lists[] = { cmd.Get() };
        Check(queue->Signal(started.Get(), ++startSerial));
        // Held only once GPU work reads it: a failure before this point leaves the game's buffer alone.
        if (!pipelined)
            heldBack = back;
        bool confirmed = false;
        bool* ran = nullptr;
        DlssNr::Backend::MochizukiBackend::FrameOrigin splitOrigin;
        auto splitStatus = Divider222::Status::Unverified;
        const bool observe = bench || DlssNr::Status222::monitor.Wanted();
        const bool identify = observe || (gridWatch.pending && gridWatch.selected);
        if (producer)
        {
            ran = attempt.BeginSubmit();
            if ((split || trace220 || boil.Active() || (gridWatch.pending && gridWatch.selected)) && !ran)
                ran = &confirmed;
            mochizuki->SubmitOwnLists(queue.Get(), producer.Get(), cmd.Get(), nullptr, ran,
                                      bindLate ? &BindReference : nullptr, this, (split || identify) ? &splitOrigin : nullptr);
            if (boil.Active() && (!ran || !*ran))
            {
                // A recorded consumer can be a pass-through. Never carry that edit into a later image.
                boil.Invalidate();
                stabilizer->Invalidate();
            }
            // Only after the runtime identifies what it actually submitted. The unmodified input
            // and the fully composed output are both available, in the same format, on this queue.
            if (split && Divider222::control.Read() == split)
            {
                const auto& space = PresentOutput::current.space;
                const bool sdr = (!space.valid || space.transfer == ColorTransfer::SRGB) &&
                                 Config::Instance()->MochizukiRenoSourceEncoding.value_or_default() <= 1u;
                splitStatus = Divider222::CheckFrame(splitOrigin, modified && ran && *ran, !gridChanged, sdr);
                if (splitStatus == Divider222::Status::Shown &&
                    !divider.Submit(device.Get(), allocator.Get(), queue.Get(), input.Get(), back, backState,
                                    width, height, split & 0x7fffu))
                    splitStatus = Divider222::Status::Recording;
            }
        }
        else
            queue->ExecuteCommandLists(1, lists);
        // The depth clear, recorded before the producer list was closed, is on the queue now.
        if (depthCleared)
            depthHalf = true;
        Check(queue->Signal(fence.Get(), ++serial));
        if (split)
            Divider222::control.Publish(split, splitStatus);
        // A successful Record alone can still mean pass-through, or output from a previous frame.
        const bool current220 = trace220 && ran && *ran;
        const auto proof = DlssNr::Status222::Result(modified && splitOrigin.submitted, splitOrigin.clean,
            splitOrigin.bypass, splitOrigin.inputId, splitOrigin.currentId, splitOrigin.sourceId, splitOrigin.age);
        gridWatch.Acknowledge(modified && ran && *ran && proof.output == DlssNr::Status222::Output::Current);
        if (bench)
            LemmyBench222::ModelResult(bench, proof.Valid(), proof.output == DlssNr::Status222::Output::Delayed,
                                        statusTicket, in.width, in.height, unsigned(DlssNr::Status222::Path::Present), proof.input, statusStream);
        if (observe) DlssNr::Status222::monitor.Publish(statusTicket, [&] {
            using namespace DlssNr::Status222;
            Sample entry { Path::Present, width, height, modified, realDepth != nullptr, flowValid, foveated, usedF5,
                           ghost503Enabled, ghost503Requested, ghost503Ready, boil.GhostActive(), boil.GhostHistory(),
                           boil.GhostActive() && boilStrength > 0, gridSerial };
            const auto& c = *Config::Instance();
            entry.barriers = Blockers(c.MochizukiTemporal.value_or_default(), c.MochizukiApplyModel.value_or_default(),
                c.MochizukiInt4.value_or_default(), c.MochizukiUseDepth.value_or_default(), false, f.reset,
                boil.GhostFailed(), realDepth && !depthDirectionKnown);
            entry.Confirm(proof);
            entry.fenceValue = serial;
            entry.stream = statusStream;
            entry.format = unsigned(format);
            entry.inputKnown = c.MochizukiRenoSourceEncoding.value_or_default() <= 1u && SdrBackBuffer(format);
            observedSubmission = statusTicket;
            return View { entry, GetTickCount64() };
        });
        attempt.Covered(serial);
        if (record)
            neuralTimer->Covered(fence.Get(), serial);
        if (sampling)
            meter->ticket = serial;
        if (trace220)
        {
            using Answer = DlssNr::Trace220::Result;
            const auto flags = DlssNr::Trace220::Flags(flowValid, sceneCut, flowJustValid, gridChanged,
                                                       restarted220, usedF5, foveated, guides);
            TracePresent(flags, !record ? Answer::Guides : refusedConsumer ? Answer::Consumer :
                                !modified ? Answer::NoRecord : current220 ? Answer::Current : Answer::Unconfirmed);
        }
        if (!dumpDir.empty())
            DumpWrite(dumpDir);
        if (!pipelined)
            ReleaseBackBuffer();
        // Reuse the status string capacity. Preserve every transition and keep statusMutex local to the append.
        if (!stopped)
        {
            status.assign("NR without upscaling (");
            status.append(usedF5       ? (flowValid ? "F5 motion" : "F5 warming up")
                          : flowValid  ? "FidelityFX Optical Flow"
                          : flowFailed ? "synthetic guides; Optical Flow unavailable"
                                       : "Optical Flow warming up");
            status.append(realDepth ? ", real depth" : ", synthetic depth");
            if (sceneCut)
                status.append(", scene reset");
            status.append(", stabilized): ");
            if (!neural)
                status.append("NR off, guides only");
            else if (mochizuki)
                mochizuki->AppendStatus(status);
            else
                status.append("NR runs on the game's other D3D12 device; restart the game for NR");
        }
        return modified && !stopped;
    }
    ComPtr<ID3D12DescriptorHeap> composeHeap;
    // The foveated grid the settings ask for at this output, or none (FoveationGrid().Active() false).
    AmdPreSr::Foveation::Grid FoveationGrid() const
    {
        const auto& cfg = *Config::Instance();
        const int mode = cfg.NrFoveation.value_or_default();
        if (mode <= 0)
            return { width, height, width, height };
        auto params = AmdPreSr::Foveation::Preset(mode);
        if (mode >= 4)
            params = { cfg.NrFoveationCentreWidth.value_or_default(), cfg.NrFoveationCentreHeight.value_or_default(),
                       cfg.NrFoveationFalloff.value_or_default(), cfg.NrFoveationEdge.value_or_default() };
        return AmdPreSr::Foveation::MakeGrid(width, height, params);
    }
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
            D3D12_GRAPHICS_PIPELINE_STATE_DESC pso {};
            pso.pRootSignature = graphicsRoot.Get();
#ifdef LEMMY_GUARD_DXBC
            pso.VS = { LemmyGuardDxbc::PresentVS, sizeof(LemmyGuardDxbc::PresentVS) };
            pso.PS = { LemmyGuardDxbc::PresentPS, sizeof(LemmyGuardDxbc::PresentPS) };
#else
            const auto& vs = LemmyPresentSource::PresentVS;
            const auto& ps = LemmyPresentSource::PresentPS;
            ComPtr<ID3DBlob> vertex, pixel;
            Check(D3DCompile(vs, strlen(vs), "Final-image VS", nullptr, nullptr, "main", "vs_5_0", 0, 0, &vertex,
                             &errors));
            Check(D3DCompile(ps, strlen(ps), "Final-image PS", nullptr, nullptr, "main", "ps_5_0", 0, 0, &pixel,
                             &errors));
            pso.VS = { vertex->GetBufferPointer(), vertex->GetBufferSize() };
            pso.PS = { pixel->GetBufferPointer(), pixel->GetBufferSize() };
#endif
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
    // PresentPS and PresentCompose store the texels they load, including alpha. Copy only a runtime answer in
    // NON_PIXEL_SHADER_RESOURCE with the same typed UNORM format and one 2D subresource covering the frame.
    // BGRA8 copies preserve byte order. A different source format or a post-processed result still uses the shader.
    bool ComposeCopies(ID3D12Resource* result, bool runtimeAnswer) const
    {
        if (!runtimeAnswer || !result || result == output.Get() ||
            (format != DXGI_FORMAT_R8G8B8A8_UNORM && format != DXGI_FORMAT_B8G8R8A8_UNORM &&
             format != DXGI_FORMAT_R10G10B10A2_UNORM))
            return false;
        const auto d = result->GetDesc();
        return d.Dimension == D3D12_RESOURCE_DIMENSION_TEXTURE2D && d.Format == format && d.SampleDesc.Count == 1 &&
               d.MipLevels == 1 && d.DepthOrArraySize == 1 && d.Width >= width && d.Height >= height;
    }
    void Compose(ID3D12Resource* back, D3D12_RESOURCE_STATES backState, ID3D12Resource* result,
                 bool runtimeAnswer = false,
                 D3D12_RESOURCE_STATES resultState = D3D12_RESOURCE_STATE_NON_PIXEL_SHADER_RESOURCE)
    {
        if (ComposeCopies(result, runtimeAnswer) && back != result)
        {
            // Crop to the active area even if the runtime has a larger allocation (compose214.py).
            Transition(cmd.Get(), result, D3D12_RESOURCE_STATE_NON_PIXEL_SHADER_RESOURCE,
                       D3D12_RESOURCE_STATE_COPY_SOURCE);
            Transition(cmd.Get(), back, backState, D3D12_RESOURCE_STATE_COPY_DEST);
            D3D12_TEXTURE_COPY_LOCATION dst {}, src {};
            dst.pResource = back;
            dst.Type = D3D12_TEXTURE_COPY_TYPE_SUBRESOURCE_INDEX;
            src.pResource = result;
            src.Type = D3D12_TEXTURE_COPY_TYPE_SUBRESOURCE_INDEX;
            const D3D12_BOX box { 0, 0, 0, width, height, 1 };
            cmd->CopyTextureRegion(&dst, 0, 0, 0, &src, &box);
            Transition(cmd.Get(), back, D3D12_RESOURCE_STATE_COPY_DEST, backState);
            Transition(cmd.Get(), result, D3D12_RESOURCE_STATE_COPY_SOURCE,
                       D3D12_RESOURCE_STATE_NON_PIXEL_SHADER_RESOURCE);
            return;
        }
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
            // 2.1.14: the draw's pixel shader reads `result`, which needs PIXEL_SHADER_RESOURCE. The runtime's answer,
            // the stabilizer's and the foveated unwarp rest in NON_PIXEL_SHADER_RESOURCE only (GPU-based validation
            // reported the read before 2.1.14; tests/lemmylevni2/compose214.py), so they are given both read states for
            // the draw and put back. The same texels are read either way.
            constexpr auto both =
                D3D12_RESOURCE_STATE_NON_PIXEL_SHADER_RESOURCE | D3D12_RESOURCE_STATE_PIXEL_SHADER_RESOURCE;
            const bool lift = (resultState & D3D12_RESOURCE_STATE_PIXEL_SHADER_RESOURCE) == 0;
            if (lift)
                Transition(cmd.Get(), result, resultState, both);
            ComposeBgra(back, backState);
            if (lift)
                Transition(cmd.Get(), result, both, resultState);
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
// One per D3D12 device the game presented from, kept for the process like the runtime.
inline std::vector<Context*> contexts;
// A game can present from another queue or device than before, as Red Dead Redemption does when its frame
// generation swapchain replaces the first one. Every frame waits for its own work, so after that wait the
// context moves to the new queue; the runtime orders its own work across the move.
inline bool Follow(ID3D12Device* device, ID3D12CommandQueue* queue)
{
    static UINT moves = 0;
    if (context && context->device.Get() != device)
    {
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
    if (context->queue.Get() == queue)
        return true;
    if (!context->Resume())
        return false;
    if (!context->WaitForFrame())
    {
        context->TimedOut("before moving to the game's new queue");
        return false;
    }
    context->boil.Invalidate();
    context->queue = queue;
    if (++moves <= 3 || moves % 300 == 0)
        LOG_INFO("NR without upscaling: the game presents from another D3D12 queue ({})", moves);
    return true;
}
struct Guides
{
    ComPtr<ID3D12Resource> motion, depth;
    UINT width = 0, height = 0;
    bool reset = false;
};
inline std::mutex shownMutex;
inline std::string shown = status;
// Holds the NR work and, on release, shows the status it left. The menu and the FPS overlay read it from the present
// thread, so they never wait for a frame's NR work.
struct Lock
{
    std::unique_lock<std::mutex> work;
    static std::unique_lock<std::mutex> BeforeLock()
    {
        DlssNr::Perf212::Poll();
        DlssNr::Perf212::Scope lock212(DlssNr::Perf212::Stage::Lock);
        return std::unique_lock<std::mutex>(mutex);
    }
    Lock() : work(BeforeLock()) {}
    ~Lock()
    {
        std::lock_guard g(shownMutex);
        shown = status;
    }
};
inline std::string Status()
{
    std::lock_guard g(shownMutex);
    return shown;
}
inline void Report(std::string message)
{
    Lock g;
    status = std::move(message);
}
inline bool Render(IDXGISwapChain* sc, ID3D12CommandQueue* queue, const std::filesystem::path& directory,
                   AmdPreSr::Settings s, Guides* guides = nullptr, bool neural = true, bool pipelined = false,
                   bool terminal = false)
{
    DlssNr::Events213::Observer sample213(neural ? 2 : 0);
    Lock g;
    if (guides)
        *guides = {};
    if (!queue)
        return false;
    try
    {
        ComPtr<IDXGISwapChain3> swap;
        Check(sc->QueryInterface(IID_PPV_ARGS(&swap)));
        ComPtr<ID3D12Device> d;
        Check(queue->GetDevice(IID_PPV_ARGS(&d)));
        if (!Follow(d.Get(), queue))
            return false;
        // Without the runtime on this device only frame generation's guides are left to make.
        if (!guides && !context->mochizuki && runtimeLoaded)
        {
            status = "NR without upscaling: NR runs on the game's other D3D12 device; restart the game for NR";
            return false;
        }
        ComPtr<ID3D12Resource> b;
        Check(swap->GetBuffer(swap->GetCurrentBackBufferIndex(), IID_PPV_ARGS(&b)));
        PresentOutput output(sc); // FG also calls Render before the overlay's Present.
        context->pipelined = pipelined;
        context->Frame(b.Get(), D3D12_RESOURCE_STATE_PRESENT, directory, s, nullptr, neural, guides != nullptr,
                       terminal);
        if (guides && !context->stopped && context->lastFlowValid)
        {
            guides->motion = context->fgMotion.Of(context->motion);
            guides->depth = context->depth;
            guides->width = context->width;
            guides->height = context->height;
            guides->reset = context->lastReset;
            return true;
        }
    }
    catch (const std::exception& e)
    {
        status = e.what();
        if (context)
            context->stopped = true;
    }
    return false;
}
// With `neural` off only XeFG's guides are made. A `pipelined` caller orders the queue's work around this frame on
// the GPU and returns at once; otherwise this waits for the frame, since Vulkan copies the image back next.
inline bool RenderResource(ID3D12Resource* resource, ID3D12Device* device, ID3D12CommandQueue* queue,
                           const std::filesystem::path& directory, AmdPreSr::Settings settings,
                           Guides* guides = nullptr, bool neural = true, bool pipelined = false, bool terminal = false)
{
    DlssNr::Events213::Observer sample213(neural ? 2 : 0);
    Lock g;
    if (guides)
        *guides = {};
    try
    {
        if (!context)
            context = new Context(device, queue);
        if (context->device.Get() != device || context->queue.Get() != queue)
        {
            status = "NR without upscaling: Vulkan D3D12 device changed; restart required";
            return false;
        }
        context->pipelined = pipelined;
        context->Frame(resource, D3D12_RESOURCE_STATE_COMMON, directory, settings, nullptr, neural, guides != nullptr,
                       terminal);
        if (!pipelined && !context->stopped && !context->WaitForFrame())
            context->TimedOut("on NR's frame");
        if (guides && !context->stopped && context->lastFlowValid)
        {
            guides->motion = context->fgMotion.Of(context->motion);
            guides->depth = context->depth;
            guides->width = context->width;
            guides->height = context->height;
            guides->reset = context->lastReset;
        }
        return !context->stopped;
    }
    catch (const std::exception& e)
    {
        status = e.what();
        if (context)
            context->stopped = true;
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
    DXGI_FORMAT previousColour = DXGI_FORMAT_UNKNOWN; // diagnostic only, survives ResizeBuffers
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
        previousColour = f;
        formatReported = false;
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
    bool CaptureDepth(UINT w, UINT h, DepthGuide11& depthGuide)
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
        if (desc.Width != w || desc.Height != h || desc.SampleDesc.Count != 1 || desc.ArraySize != 1 ||
            !(desc.BindFlags & D3D11_BIND_SHADER_RESOURCE) ||
            AmdPreSr::DepthReadFormat(desc.Format) == DXGI_FORMAT_UNKNOWN)
            return false;
        // The capture shader reads mip zero of a single 2D texture.
        D3D11_DEPTH_STENCIL_VIEW_DESC viewDesc {};
        dsv->GetDesc(&viewDesc);
        if (viewDesc.ViewDimension != D3D11_DSV_DIMENSION_TEXTURE2D || viewDesc.Texture2D.MipSlice != 0)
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
#ifdef LEMMY_GUARD_DXBC
                Check(game->CreateVertexShader(LemmyGuardDxbc::PresentVS, sizeof(LemmyGuardDxbc::PresentVS), nullptr,
                                               &depthVs));
                Check(game->CreatePixelShader(LemmyGuardDxbc::PresentDepth, sizeof(LemmyGuardDxbc::PresentDepth),
                                              nullptr, &depthPs));
#else
                const auto& vs = LemmyPresentSource::PresentVS;
                const auto& ps = LemmyPresentSource::PresentDepth;
                ComPtr<ID3DBlob> blob, errors;
                Check(D3DCompile(vs, sizeof(vs), "Depth capture VS", nullptr, nullptr, "main", "vs_5_0", 0, 0, &blob,
                                 &errors));
                Check(game->CreateVertexShader(blob->GetBufferPointer(), blob->GetBufferSize(), nullptr, &depthVs));
                Check(D3DCompile(ps, sizeof(ps), "Depth capture PS", nullptr, nullptr, "main", "ps_5_0", 0, 0, &blob,
                                 &errors));
                Check(game->CreatePixelShader(blob->GetBufferPointer(), blob->GetBufferSize(), nullptr, &depthPs));
#endif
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
            // Take the OM state while the original game view is still bound,
            // before executing our capture. No readback or state change.
            DepthGuide11 observed;
            if (Config::Instance()->MochizukiGhost503.value_or_default())
            {
                ComPtr<ID3D11DepthStencilState> state;
                immediate->OMGetDepthStencilState(&state, nullptr);
                if (state)
                {
                    D3D11_DEPTH_STENCIL_DESC stencil {};
                    state->GetDesc(&stencil);
                    observed = DepthGuide11::From(viewDesc, stencil);
                }
            }
            immediate->ExecuteCommandList(commands.Get(), TRUE);
            depthGuide = observed;
            return true;
        }
        catch (...)
        {
            depthDisabled = true;
            return false;
        }
    }
    void FrameTexture(ID3D11Texture2D* back, ID3D11Device* device, const std::filesystem::path& directory,
                      AmdPreSr::Settings settings, bool captureDepth, bool terminal)
    {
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
            foreignFrames = 0;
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
        if (desc.SampleDesc.Count != 1 || desc.MipLevels != 1 || desc.ArraySize != 1 || !SdrBackBuffer(sharedFormat))
        {
            // Frame() would invalidate continuity here. This early D3D11 exit skips it.
            if (engine && sharedFormat == DXGI_FORMAT_R10G10B10A2_UNORM)
                engine->stableLast = engine->lastFlowValid = engine->lastNeural = false;
            status = "NR without upscaling: D3D11 backbuffer format or MSAA unsupported";
            if (!formatReported)
                LOG_WARN("{} (format {}, samples {}{})", status, static_cast<UINT>(desc.Format), desc.SampleDesc.Count,
                         SdrBackBuffer(sharedFormat) ? "" : std::string(", ") + UnsupportedNote(sharedFormat, previousColour));
            formatReported = true;
            return;
        }
        EnsureShared(desc.Width, desc.Height, sharedFormat);
        if (stopped || engine->stopped)
            return;
        DepthGuide11 depthGuide;
        const bool realDepth = captureDepth && CaptureDepth(desc.Width, desc.Height, depthGuide);
        CopyUnconditional11(immediate.Get(), shared11.Get(), back);
        if (!fence11)
        {
            if (!Wait11())
                throw std::runtime_error("NR without upscaling: D3D11 input copy timed out");
            const bool modified = engine->Frame(shared12.Get(), D3D12_RESOURCE_STATE_COMMON, directory, settings,
                                                realDepth ? sharedDepth12.Get() : nullptr, true, false, terminal, depthGuide);
            if (!engine->WaitForFrame())
            {
                engine->TimedOut("on NR's frame");
                immediate->Flush();
                return;
            }
            if (modified)
                CopyUnconditional11(immediate.Get(), back, shared11.Get());
            immediate->Flush();
            return;
        }
        Check(immediate4->Signal(fence11.Get(), ++fenceValue));
        immediate->Flush();
        Check(queue->Wait(fence12.Get(), fenceValue));
        const bool modified = engine->Frame(shared12.Get(), D3D12_RESOURCE_STATE_COMMON, directory, settings,
                                            realDepth ? sharedDepth12.Get() : nullptr, true, false, terminal, depthGuide);
        Check(queue->Signal(fence12.Get(), ++fenceValue));
        Check(immediate4->Wait(fence11.Get(), fenceValue));
        if (modified)
            CopyUnconditional11(immediate.Get(), back, shared11.Get());
    }
    void Frame(IDXGISwapChain* sc, ID3D11Device* device, const std::filesystem::path& directory,
               AmdPreSr::Settings settings)
    {
        ComPtr<IDXGISwapChain3> swap3;
        const UINT index = SUCCEEDED(sc->QueryInterface(IID_PPV_ARGS(&swap3))) ? swap3->GetCurrentBackBufferIndex() : 0;
        ComPtr<ID3D11Texture2D> back;
        Check(sc->GetBuffer(index, IID_PPV_ARGS(&back)));
        FrameTexture(back.Get(), device, directory, settings, true, true);
    }
};
inline Bridge11* bridge11 = nullptr;
inline void Render11(IDXGISwapChain* sc, ID3D11Device* device, const std::filesystem::path& directory,
                     AmdPreSr::Settings settings)
{
    DlssNr::Events213::Observer sample213(2);
    Lock g;
    try
    {
        if (!bridge11)
            bridge11 = new Bridge11;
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
                            AmdPreSr::Settings settings)
{
    DlssNr::Events213::Observer sample213(2);
    Lock g;
    try
    {
        if (!bridge11)
            bridge11 = new Bridge11;
        bridge11->FrameTexture(texture, device, directory, settings, false, true);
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
    DXGI_FORMAT previousColour = DXGI_FORMAT_UNKNOWN; // diagnostic only, survives ResizeBuffers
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
                         SdrBackBuffer(twin) ? "" : std::string(", ") + UnsupportedNote(twin, previousColour));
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
        previousColour = twin;
        reported = false;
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
// Only native DX12 Present placement with an upscaler. Here FG obtains
// its own inputs; never reclaim optical-flow guides used by the legacy path.
inline void ReleaseDisabledPresent()
{
    if (!holdsNetwork.load(std::memory_order_acquire) || !State::Instance().currentFeature ||
        DlssNr::AmdBridge::Exiting() || State::Instance().isShuttingDown)
        return;
    std::unique_lock guard(mutex, std::try_to_lock);
    if (!guard || Config::Instance()->DlssNrEnabled.value_or_default())
        return;

    bool pending = false;
    for (auto* c : contexts)
    {
        if (!c || !c->mochizuki)
            continue;
        // No Frame call will resume a disabled network. A completed timeout can retire without waiting.
        if ((c->stopped && !c->timedOut) || !Dx12Retirement::FrameComplete(c->fence->GetCompletedValue(), c->serial))
        {
            pending = true;
            continue;
        }
        // A background build may outlive Destroy. Keep its code mapped, as in ReleaseForUpscaler.
        HMODULE pinned = nullptr;
        if (!GetModuleHandleExW(GET_MODULE_HANDLE_EX_FLAG_PIN, L"MochizukiNrRuntime.dll", &pinned))
        {
            pending = true;
            continue;
        }
        const auto luid = c->device->GetAdapterLuid();
        const auto before = DlssNr::AmdBridge::LocalVram(luid);
        if (!c->ReleaseNetwork(false))
        {
            pending = true;
            continue;
        }
        LOG_INFO("LemmyNR: disabled Present network released, process before={}, after={}", before,
                 DlssNr::AmdBridge::LocalVram(luid));
        DeferredRelease::Enqueue(
            [luid]
            {
                if (!DlssNr::AmdBridge::Exiting())
                    LOG_INFO("LemmyNR: post-release process {}, NR enabled={}", DlssNr::AmdBridge::LocalVram(luid),
                             Config::Instance()->DlssNrEnabled.value_or_default());
            });
    }
    if (!pending)
    {
        // Listed networks have been released. An interop owner outside that list may still be
        // waiting for its hand-off. Only ReleaseForUpscaler can retire it and its FG guides.
        if (takeoverPending.load(std::memory_order_relaxed) &&
            ((context && context->mochizuki) || (bridge11 && bridge11->engine && bridge11->engine->mochizuki)))
            return;

        runtimeLoaded = false;
        takeoverPending = false;
        holdsNetwork = false;
    }
}
// The upscaler path is about to run NR (AmdBridge Run, on the game's render thread): the mochizuki network NR without
// upscaling built is freed first, so the upscaler path's own fits in the VRAM.
inline void ReleaseForUpscaler()
{
    if (!holdsNetwork.load(std::memory_order_acquire) ||
        DlssNr::Backend::MochizukiPlacementNow() == DlssNr::Backend::MochizukiPlace::Present)
        return;
    std::unique_lock guard(mutex, std::defer_lock);
    if (takeoverPending.load(std::memory_order_acquire))
    {
        if (!guard.try_lock())
            return;
    }
    else
        guard.lock();
    if (!holdsNetwork || DlssNr::AmdBridge::Exiting() || State::Instance().isShuttingDown ||
        DlssNr::Backend::MochizukiPlacementNow() == DlssNr::Backend::MochizukiPlace::Present)
        return;

    const bool retry = takeoverPending.load(std::memory_order_relaxed);
    const auto start = GetTickCount64();
    // Keep the module mapped for a build which can outlive the network. During a retry do no
    // loader work while the fence is outstanding, and never treat device removal as completion.
    bool kept = false;
    auto retire = [&](Context* c)
    {
        if (!c || !c->mochizuki)
            return;
        if ((c->stopped && !c->timedOut) ||
            (retry && !Dx12Retirement::FrameComplete(c->fence->GetCompletedValue(), c->serial)))
        {
            kept = true;
            return;
        }
        HMODULE pinned = nullptr;
        if (!GetModuleHandleExW(GET_MODULE_HANDLE_EX_FLAG_PIN, L"MochizukiNrRuntime.dll", &pinned) ||
            !c->ReleaseNetwork(!retry))
            kept = true;
    };
    // The current context can also occur in the per-device list. Visit each owner only once.
    for (auto* c : contexts)
        retire(c);
    if (context && std::find(contexts.begin(), contexts.end(), context) == contexts.end())
        retire(context);
    if (bridge11 && bridge11->engine != context &&
        std::find(contexts.begin(), contexts.end(), bridge11->engine) == contexts.end())
        retire(bridge11->engine);
    if (retry && kept)
        return;
    takeoverPending = kept;
    if (!kept)
    {
        runtimeLoaded = false;
        holdsNetwork = false;
    }
    LOG_INFO("NR without upscaling: upscaler takeover {} ({} ms)",
             kept ? "deferred" : (retry ? "completed after deferral" : "completed"), GetTickCount64() - start);
}
// The motion and depth last handed to XeFG, which keeps plain pointers to them and may still read them on its own
// queue: a resize of XeFG's swapchain holds them until it returns.
inline Guides LastGuides()
{
    Lock g;
    Guides guides;
    if (context)
    {
        guides.motion = context->fgMotion.Of(context->motion);
        guides.depth = context->depth;
    }
    return guides;
}
} // namespace AmdPresentExperimental
