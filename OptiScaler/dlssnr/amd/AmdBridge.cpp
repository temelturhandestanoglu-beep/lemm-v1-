#include "pch.h"
#include <chrono>
#include "AmdBridge.h"
#include "../Status222.h"
#include "Divider222.h"
#include <misc/Benchmark222.h>
#include <dlssnr/Performance212.h>
#include <dlssnr/FrameEvents213.h>
#include "AwaitingListTracker.h"
#include "../submission/SubmissionTls.h"
#include "AmdPreSr.h"
#include "StallWatch.h"
#include "Foveation.h"
#include "ResidualStabilizer.h"
#include "BoilPass.h"
#include "GoruntuKoruma.h"
#include "DynamicScale.h"
#include "PresentExperimental.h"
#include "../person/PersonPartition.h"
#include "../backend/MochizukiBackend.h"
#include "../backend/ContinuityReuse.h"
#include "../backend/Selector.h"
#include "../backend/MochizukiEvaluateCut.h"
#include "../submission/SubmissionHooks.h"
#include <State.h>
#include <Util.h>
#include <misc/SkipSpoof.h>
#include <misc/IdentifyGpu.h>
#include <with_dx12/with_dx12.h>
#include <gpu_time/GpuTime_Dx12.h>
#include <detours/detours.h>
#include <atomic>
#include <chrono>
#include <cstdint>
#include <cstdio>
#include <filesystem>
#include <fstream>
#include <mutex>
#include <wrl/client.h>

namespace DlssNr::AmdBridge
{
namespace
{
// Why NR was switched off by the stall watch, until it is switched on again.
std::mutex standDownMutex;
std::string standDown;
std::atomic<DlssNr::Backend::Host*> backend { nullptr };
// COM identity and adapter of the device the backend was built on (guarded by initMutex). The backend lives for
// the process, so this reference is never released either.
IUnknown* backendDevice = nullptr;
LUID backendAdapter {};
using ExecuteFn = void(STDMETHODCALLTYPE*)(ID3D12CommandQueue*, UINT, ID3D12CommandList* const*);
using ExitFn = void(NTAPI*)(LONG);
ExecuteFn executeOriginal = nullptr;
ExitFn exitOriginal = nullptr;
bool submissionHookReady = false; // guarded by initMutex
std::string message = "AMD pre-SR: waiting for an upscaler frame";
std::mutex messageMutex;
std::mutex initMutex;
void Message(const char* s)
{
    std::lock_guard l(messageMutex);
    if (message == s)
        return;
    if (*s)
    {
        std::ofstream log(Util::DllPath().parent_path() / L"amd_bridge.log", std::ios::app);
        log << GetTickCount64() << " thread=" << GetCurrentThreadId() << " " << s << '\n';
    }
    message = s;
}
thread_local NVSDK_NGX_Parameter* replacedParams = nullptr;
thread_local ID3D12Resource* originalColour = nullptr;
struct FrameIdentity
{
    ID3D12Resource* colour = nullptr;
    ID3D12Resource* motion = nullptr;
    ID3D12Resource* depth = nullptr;
    UINT width = 0, height = 0;
};
std::mutex frameMutex;
FrameIdentity lastFrame {};
UINT stableFrames = 0;
uint64_t runSerial = 0;
// A switch or explicit history invalidation may arrive on another thread. The
// render thread owns the cadence, jitter and loss state under frameMutex.
std::atomic<bool> historyBreak { false };

// The bridge's D3D12 passes, for the process's life: static destructors run at its exit, when the driver's threads are
// already gone and a resource can no longer be released: the game ended with 0xC0000409 (OpenNR 0.8.1).
template <typename T> std::unique_ptr<T>& Kept() { return *new std::unique_ptr<T>; }

// GPU time of everything Record puts on the game's list: the input copies, the wait for the model
// and the applied result, every pass together. Used under frameMutex; the menu reads neuralMsNow.
auto& neuralTimer = Kept<GpuTime_Dx12>();
std::atomic<float> neuralMsNow { 0 };
// The last reading as it was, and when, for the FPS overlay's line and graph; and the runtime the
// backend was built for, named once (the overlay draws every frame).
std::atomic<float> neuralMsLast { 0 };
std::atomic<UINT64> neuralAt { 0 };
std::atomic<UINT64> lastContinuity217 { 0 };
std::mutex runtimeLabelMutex;
std::string runtimeLabel;

// The residual stabilizer between the runtime and SR (pre-SR, Mochizuki), made with the backend; the
// last Run it filtered and when. Used under frameMutex, except Invalidate.
auto& stabilizer = Kept<AmdPreSr::ResidualStabilizer>();
uint64_t lastStabilizedSerial = 0;
ULONGLONG lastStabilizedTick = 0;
bool stabilizerFailed = false;
// Before and after SR share one stream. The GPU filter itself is lazy and its list tracking
// survives renderer shutdown, just like the backend that owns the device.
auto& boil = Kept<AmdPreSr::BoilPass>();
uint64_t lastBoilSerial = 0;
ULONGLONG lastBoilTick = 0;
auto& edgeGuard = Kept<AmdPreSr::GoruntuKoruma>();
bool edgeGuardFailed = false, edgeGuardReported = false;
// Person protection (NrPersonPartition) between the runtime and the stabilizer, mochizuki before SR, made
// with the backend; the last Run it composed and when. Record and Idle under frameMutex; Submitted on the submitting
// thread.
auto& person = Kept<DlssNr::Person::Partition>();
uint64_t lastPersonSerial = 0;
ULONGLONG lastPersonTick = 0;
// Foveated NR before SR ([DlssNr] Foveation, Foveation.h), mochizuki: the runtime gets a warped copy of the render
// frame and its change goes back on the render grid before the stabilizer and SR. The grid at the fixed extent (the
// colour allocation under dynamic resolution) decides the textures, the log and the history; the jitter step is
// folded into the warped vectors with MochizukiJitterHistory. Made with the backend, used under frameMutex.
auto& foveation = Kept<AmdPreSr::Foveation::Passes>();
AmdPreSr::Foveation::Grid foveationGrid;
float foveationJitterX = 0, foveationJitterY = 0;
bool foveationJitter = false, foveationFailed = false;

thread_local uint64_t submitOrdinal = 0; // Monotonic per-thread submission counter.

class ConfirmedQueueHolder
{
    mutable std::mutex mu_;
    ID3D12CommandQueue* queue_ = nullptr;

  public:
    ~ConfirmedQueueHolder() { Clear(); }
    void Clear() { Set(nullptr); }
    void Set(ID3D12CommandQueue* q)
    {
        ID3D12CommandQueue* previous;
        {
            std::lock_guard lock(mu_);
            if (queue_ == q)
                return;
            if (q)
                q->AddRef();
            previous = queue_;
            queue_ = q;
        }
        // The last Release can call back into the bridge. Publish the replacement first.
        if (previous)
            previous->Release();
    }
    ID3D12CommandQueue* Get() const
    {
        std::lock_guard lock(mu_);
        if (queue_)
            queue_->AddRef();
        return queue_; // Caller must Release()
    }
    bool Matches(ID3D12CommandQueue* q) const
    {
        ID3D12CommandQueue* held;
        {
            std::lock_guard lock(mu_);
            if (!queue_ || !q || queue_ == q)
                return queue_ == q;
            held = queue_;
            held->AddRef();
        }
        // Query and release the COM identity outside mu_.
        IUnknown* id1 = nullptr;
        IUnknown* id2 = nullptr;
        held->QueryInterface(IID_IUnknown, reinterpret_cast<void**>(&id1));
        q->QueryInterface(IID_IUnknown, reinterpret_cast<void**>(&id2));
        const bool same = (id1 && id2 && id1 == id2);
        if (id1)
            id1->Release();
        if (id2)
            id2->Release();
        held->Release();
        return same;
    }
};

static ConfirmedQueueHolder s_confirmedRenderQueue;
static AwaitingListTracker s_awaitingTracker;

void SetConfirmedRenderQueueInternal(ID3D12CommandQueue* q) { s_confirmedRenderQueue.Set(q); }

void ExecuteBatch(ID3D12CommandQueue* q, UINT n, ID3D12CommandList* const* c)
{
    if (q && q->GetDesc().Type == D3D12_COMMAND_LIST_TYPE_DIRECT)
    {
        ID3D12GraphicsCommandList* matched = s_awaitingTracker.MatchAndRemove(n, c);
        if (matched)
        {
            s_confirmedRenderQueue.Set(q);
            LOG_INFO("AMD pre-SR: confirmed execution queue {:p} for target list {:p}", reinterpret_cast<void*>(q),
                     reinterpret_cast<void*>(matched));
        }
    }
    auto b = backend.load();
    if (b)
        b->Submitting(q, n, c);
    // Execute every game list exactly once. Private runtime Notify callbacks
    // publish Vulkan jobs afterwards and have their internal ECL call neutralized.
    if (DlssNr::Submission::Hooks::ExpandEnabled())
    {
        // Past the exit hook nothing is enqueued between a list's halves; both still run, in order.
        const auto between =
            Exiting() ? DlssNr::Submission::Hooks::BetweenState {} : DlssNr::Submission::Hooks::GetBetween();
        DlssNr::Submission::Hooks::ExecuteExpanded(q, n, c, between.fn, between.ctx, executeOriginal);
    }
    else
        executeOriginal(q, n, c);
    // Published before the backend: a capture person protection recorded on one of these lists reads back after this.
    if (b && person)
        person->Submitted(q, n, c);
    if (b)
    {
        boil->Submitted(q, n, c);
        b->Submitted(q, n, c);
    }
}
void STDMETHODCALLTYPE Execute(ID3D12CommandQueue* q, UINT n, ID3D12CommandList* const* c)
{
    // OpenNR bdffd21fe72: submissions may originate on a short game worker stack.
    Util::RunWithStackHeadroom([&] { ExecuteBatch(q, n, c); }, Util::FrameStackHeadroom);
}
void NTAPI Exit(LONG code)
{
    // The game's other threads still run until exitOriginal terminates them. From here on Run passes the
    // original colour through and nothing new enters the runtime; the backend decides what it can tear down.
    DlssNr::Backend::MochizukiCut::g_exiting.store(true, std::memory_order_release);
    s_confirmedRenderQueue.Clear();
    s_awaitingTracker.Clear();
    if (auto b = backend.load())
        b->OnProcessExit();
    exitOriginal(code);
}
// Caller holds initMutex. Install once, before any proxy can escape into game submission.
bool InstallSubmissionHook(ID3D12Device* device, ID3D12CommandQueue* q)
{
    if (submissionHookReady)
        return true;
    executeOriginal = reinterpret_cast<ExecuteFn>((*reinterpret_cast<void***>(q))[10]);
    // FG can expose a proxy present queue. Hook the device's execution
    // implementation so actual render submissions are still observed.
    ID3D12CommandQueue* probe = nullptr;
    D3D12_COMMAND_QUEUE_DESC queueDesc {};
    if (SUCCEEDED(device->CreateCommandQueue(&queueDesc, IID_PPV_ARGS(&probe))))
    {
        executeOriginal = reinterpret_cast<ExecuteFn>((*reinterpret_cast<void***>(probe))[10]);
        probe->Release();
    }
    exitOriginal = reinterpret_cast<ExitFn>(GetProcAddress(GetModuleHandleW(L"ntdll.dll"), "RtlExitUserProcess"));
    LONG err = DetourTransactionBegin();
    if (err == NO_ERROR)
        err = DetourUpdateThread(GetCurrentThread());
    if (err == NO_ERROR)
        err = DetourAttach(reinterpret_cast<PVOID*>(&executeOriginal), Execute);
    if (err == NO_ERROR && exitOriginal)
        err = DetourAttach(reinterpret_cast<PVOID*>(&exitOriginal), Exit);
    if (err == NO_ERROR)
        err = DetourTransactionCommit();
    else
        DetourTransactionAbort();
    if (err != NO_ERROR)
    {
        Message("AMD pre-SR: could not install submission notification");
        return false;
    }
    DlssNr::Submission::NoteRawExecuteCommandLists(executeOriginal);
    submissionHookReady = true;
    return true;
}
std::filesystem::path Directory() { return Util::DllPath().parent_path(); }
static Person::Installation personFiles;
static Person::Availability PersonInstalled(int model, bool refresh)
{
    return personFiles.Check(model, refresh, [model] {
        return Person::InspectFiles(Directory() / L"person-model", Person::ModelFileName(model));
    });
}
ID3D12Resource* Resource(NVSDK_NGX_Parameter* p, const char* name)
{
    ID3D12Resource* r = nullptr;
    if (p->Get(name, &r) != NVSDK_NGX_Result_Success)
        p->Get(name, reinterpret_cast<void**>(&r));
    return r;
}
// Calls use with the physical adapter behind luid, past the vendor spoof.
template <class Use> void WithPhysicalAdapter(LUID luid, Use&& use)
{
    struct PhysicalAdapterScope
    {
        uint64_t id = SkipSpoof::AddEntry(SkipSpoofType::Thread);
        ~PhysicalAdapterScope() { SkipSpoof::RemoveEntry(id); }
    } physicalAdapterScope;
    IDXGIFactory4* f = nullptr;
    IDXGIAdapter1* a = nullptr;
    if (SUCCEEDED(CreateDXGIFactory1(IID_PPV_ARGS(&f))))
    {
        if (SUCCEEDED(f->EnumAdapterByLuid(luid, IID_PPV_ARGS(&a))))
        {
            use(a);
            a->Release();
        }
        f->Release();
    }
}
bool IsAmd(ID3D12Device* d)
{
    bool amd = false;
    WithPhysicalAdapter(d->GetAdapterLuid(),
                        [&](IDXGIAdapter1* a)
                        {
                            DXGI_ADAPTER_DESC1 desc {};
                            amd = SUCCEEDED(a->GetDesc1(&desc)) && desc.VendorId == 0x1002;
                            LOG_INFO("AMD pre-SR physical adapter vendor: {:04X}, AMD: {}", desc.VendorId, amd);
                        });
    // Under Wine DXGI's vendor can be spoofed by DXVK itself; IdentifyGpu took it from the Vulkan driver
    if (!amd && Util::IsWine() && IdentifyGpu::isAmdAdapter(d->GetAdapterLuid()))
    {
        LOG_INFO("AMD pre-SR: Wine, the Vulkan driver says AMD");
        amd = true;
    }
    return amd;
}
// This process's share of the adapter's local memory. Logged at every resolution change, because
// the runtime keeps a little more after each rebuild and this is how much.
std::string VramUsage(LUID luid)
{
    std::string text = "vram unknown";
    WithPhysicalAdapter(luid,
                        [&](IDXGIAdapter1* a)
                        {
                            IDXGIAdapter3* a3 = nullptr;
                            DXGI_QUERY_VIDEO_MEMORY_INFO info {};
                            if (FAILED(a->QueryInterface(IID_PPV_ARGS(&a3))))
                                return;
                            if (SUCCEEDED(a3->QueryVideoMemoryInfo(0, DXGI_MEMORY_SEGMENT_GROUP_LOCAL, &info)))
                                text = "vram " + std::to_string(info.CurrentUsage >> 20) + "/" +
                                       std::to_string(info.Budget >> 20) + " MB";
                            a3->Release();
                        });
    return text;
}
// "14.4/12.5 GB" while this process uses more of the adapter's local memory than its budget, else empty.
std::string VramOverBudget(LUID luid)
{
    std::string text;
    WithPhysicalAdapter(luid,
                        [&](IDXGIAdapter1* a)
                        {
                            IDXGIAdapter3* a3 = nullptr;
                            DXGI_QUERY_VIDEO_MEMORY_INFO info {};
                            if (FAILED(a->QueryInterface(IID_PPV_ARGS(&a3))))
                                return;
                            if (SUCCEEDED(a3->QueryVideoMemoryInfo(0, DXGI_MEMORY_SEGMENT_GROUP_LOCAL, &info)) &&
                                info.Budget && info.CurrentUsage > info.Budget)
                            {
                                char gb[48];
                                std::snprintf(gb, sizeof(gb), "%.1f/%.1f GB", info.CurrentUsage / 1073741824.0,
                                              info.Budget / 1073741824.0);
                                text = gb;
                            }
                            a3->Release();
                        });
    return text;
}
} // namespace
Person::Inspection PersonFiles(int model, bool refresh)
{
    if (refresh)
    {
        PersonInstalled(model, true);
        DlssNr::Status222::monitor.Clear();
    }
    return personFiles.Read(model);
}
Person::Availability PersonAvailability(int model, unsigned faceSize)
{
    const auto installed = personFiles.Read(model).state;
    if (installed != Person::Availability::Installed) return installed;
    if (personFiles.restart.load()) return Person::Availability::Loading;
    return Person::Worker().Health(Person::ModelFileName(model), model == 2 ? Person::Face::BoundedSize(faceSize) : 320);
}
bool PersonRunning() { return Person::Worker().Available() && !personFiles.restart.load(); }
std::string LocalVram(LUID luid) { return VramUsage(luid); }
bool Exiting() { return DlssNr::Backend::MochizukiCut::g_exiting.load(std::memory_order_acquire); }
ID3D12CommandQueue* AcquireConfirmedRenderQueue() { return s_confirmedRenderQueue.Get(); }
void UpdateConfirmedRenderQueue(ID3D12CommandQueue* q) { SetConfirmedRenderQueueInternal(q); }

// Never take frameMutex from a list callback. The SR host and these passes live for the process.
// While the backend cancels this job a new recording cannot be admitted.
void DiscardRecording(ID3D12CommandList* list)
{
    boil->DiscardRecording(list);
    person->DiscardRecording(list);
    stabilizer->Invalidate();
    edgeGuard->Invalidate();
    historyBreak.store(true, std::memory_order_release);
}
bool EnsureSubmissionHook(ID3D12CommandQueue* q)
{
    if (!q)
        return false;
    std::lock_guard lock(initMutex);
    if (submissionHookReady)
        return true;
    ID3D12Device* device = nullptr;
    if (FAILED(q->GetDevice(IID_PPV_ARGS(&device))))
        return false;
    const bool ready = InstallSubmissionHook(device, q);
    device->Release();
    return ready;
}
AmdPreSr::Settings SettingsFromConfig(const Config& cfg, float modelScale)
{
    AmdPreSr::Settings s {};
    s.modelScale = modelScale;
    s.passes = cfg.DlssNrPasses.value_or_default();
    return s;
}

bool HasFiles()
{
    // Proxy names such as winmm.dll can load before Util::DllPath is finalized.
    // A negative result cached at that point disabled the AMD backend for the
    // rest of the process and left the menu at "waiting for a DirectX 12 SR
    // frame". Recheck until the package path becomes available.
    if (DlssNr::Backend::ActiveKindFromConfig() != DlssNr::Backend::Kind::Mochizuki)
        return false;
    // StartBackend publishes the process-lifetime host only after a successful probe.
    // Do not repeat filesystem operations on the render thread once it exists.
    if (backend.load())
        return true;
    std::error_code ec;
    return std::filesystem::exists(Directory() / L"MochizukiNrRuntime.dll", ec);
}
// The backend for `active` on device and q, and what runs with it, published (caller holds initMutex); null when the
// submission hook could not be installed.
static DlssNr::Backend::Host* StartBackend(ID3D12Device* device, ID3D12CommandQueue* q, DlssNr::Backend::Kind active)
{
    const auto adapter = device->GetAdapterLuid();
    if (!InstallSubmissionHook(device, q))
        return nullptr;
    DlssNr::Backend::Host* b = nullptr;
    if (DlssNr::Backend::SubmissionHooksWanted() && DlssNr::Submission::Hooks::IsArmed())
        DlssNr::Submission::Hooks::SetProxyWrap(true);
    if (active != DlssNr::Backend::Kind::Mochizuki)
        return nullptr;
    std::string label;
    {
        b = new DlssNr::Backend::MochizukiBackend(device, q, Directory());
        label = "mochizuki";
        if (Util::IsWine())
            LOG_WARN("AMD neural: mochizuki under Wine/Proton {}: untested on Linux; its log says how far it got",
                     Util::WineVersion());
    }
    {
        const auto raw = Config::Instance()->NrBackend.value_or_default();
        LOG_INFO("AMD neural: NrBackend={} runs {}", raw, label);
    }
    {
        std::lock_guard guard(runtimeLabelMutex);
        runtimeLabel = std::move(label);
    }
    device->QueryInterface(IID_IUnknown, reinterpret_cast<void**>(&backendDevice));
    backendAdapter = adapter;
    // Before the backend is published: InvalidateHistory reaches the stabilizer through it.
    stabilizer = std::make_unique<AmdPreSr::ResidualStabilizer>(device);
    boil = std::make_unique<AmdPreSr::BoilPass>(device, true);
    edgeGuard = std::make_unique<AmdPreSr::GoruntuKoruma>(device);
    if (Config::Instance()->LemmyGuardHalo.value_or_default() && !Util::IsWine())
        edgeGuard->PrepareSurface();
    edgeGuardFailed = edgeGuardReported = false;
    person = std::make_unique<DlssNr::Person::Partition>(device);
    foveation = std::make_unique<AmdPreSr::Foveation::Passes>(device);
    backend.store(b);
    neuralTimer = std::make_unique<GpuTime_Dx12>(device);
    return b;
}

void ReserveAtStart(IDXGISwapChain* sc, ID3D12CommandQueue* q)
{
    static std::atomic<bool> tried { false };
    if (!sc || !q || tried.exchange(true))
        return;
    const auto& cfg = *Config::Instance();
    if (!cfg.DlssNrEnabled.value_or_default() || !cfg.DlssNrReserveAtStart.value_or_default() || Exiting() ||
        DlssNr::Backend::ActiveKindFromConfig() != DlssNr::Backend::Kind::Mochizuki || !HasFiles())
        return;
    // NR without upscaling builds its own network at its first frame; an upscaler already made sizes it at its first.
    if (DlssNr::Backend::MochizukiPlacementNow() == DlssNr::Backend::MochizukiPlace::Present ||
        cfg.DlssNrPresent.value_or_default() || State::Instance().currentFeature)
    {
        LOG_INFO("AMD neural: no reservation at start: {}",
                 State::Instance().currentFeature ? "the upscaler is up already"
                                                  : "NR without upscaling takes the frames until an upscaler comes");
        return;
    }
    DXGI_SWAP_CHAIN_DESC desc {};
    ID3D12Device* device = nullptr;
    if (FAILED(sc->GetDesc(&desc)) || !desc.BufferDesc.Width || !desc.BufferDesc.Height ||
        FAILED(q->GetDevice(IID_PPV_ARGS(&device))))
        return;
    std::lock_guard initGuard(initMutex);
    auto b = backend.load();
    if (IsAmd(device) && !b)
        b = StartBackend(device, q, DlssNr::Backend::Kind::Mochizuki);
    device->Release();
    if (!b)
        return;
    // The swapchain's size, which NR without upscaling, the frame after the upscaler and native resolution (DLAA,
    // FSR native AA) have, and a float colour: the first frame of another size or format rebuilds it, the reserved
    // network freed first when the VRAM asks for it.
    const bool reserved = b->Reserve(desc.BufferDesc.Width, desc.BufferDesc.Height, DXGI_FORMAT_R16G16B16A16_FLOAT);
    LOG_INFO("AMD neural: mochizuki reservation at start for {}x{}: {}", desc.BufferDesc.Width, desc.BufferDesc.Height,
             reserved ? "made (see mochizuki_nr.log)" : "not made; NR starts at its first frame");
}

static bool Run(ID3D12GraphicsCommandList* cmd, NVSDK_NGX_Parameter* params, ID3D12CommandQueue* q, bool afterUpscale,
                ID3D12Resource** outResult)
{
    if (outResult)
        *outResult = nullptr;
    // A layer that wraps the game's lists, ReShade loaded as dxgi.dll, hands NGX its wrapper and gives
    // ExecuteCommandLists ours from under it. Work with ours, so the list and its device are the ones
    // the queue sees; otherwise the list is never observed and NR stays off.
    DlssNr::Submission::ILogicalCommandList* logical = nullptr;
    if (cmd &&
        SUCCEEDED(cmd->QueryInterface(__uuidof(DlssNr::Submission::ILogicalCommandList),
                                      reinterpret_cast<void**>(&logical))) &&
        logical)
    {
        ID3D12GraphicsCommandList* ours = nullptr;
        if (SUCCEEDED(logical->QueryInterface(IID_PPV_ARGS(&ours))) && ours)
        {
            cmd = ours;
            ours->Release(); // the game holds the list for this evaluate
        }
        logical->Release();
    }
    // Process exit has begun: the original colour goes to SR.
    if (Exiting())
        return true;
    // This evaluate's colour is already the model's answer (DlssNrPreUpscale or DualFeature offering the pre-SR
    // seam a second time). Running again would only be refused, and would cost the model its history.
    if (!afterUpscale && HasReplacement(params))
        return true;
    DlssNr::Perf212::Poll();
    DlssNr::Events213::Observer sample213(1);
    DlssNr::Perf212::Scope profile212(DlssNr::Perf212::Stage::Bridge);
    // A single backend consumes one SR stream even if the engine rotates worker threads.
    // Serialize shared settling/identity state; thread-local replacement ownership stays unchanged.
    DlssNr::Perf212::Scope lock212(DlssNr::Perf212::Stage::Lock);
    std::lock_guard frameGuard(frameMutex);
    lock212.Stop();
    ++runSerial;
    const auto bench = LemmyBench222::meter.Token();
    // The game's SR list has not been submitted. Its answer cannot be paired at record time.
    if (const auto split = Divider222::control.Read())
        Divider222::control.Publish(split, Divider222::Status::Upscaler);
    if (!HasFiles())
        return false;
    const auto active = DlssNr::Backend::ActiveKindFromConfig();
    if (active == DlssNr::Backend::Kind::Off)
        return true;
    ID3D12Device* device = nullptr;
    if (!cmd || !params || FAILED(cmd->GetDevice(IID_PPV_ARGS(&device))))
        return true;
    thread_local LUID checkedAdapter {};
    thread_local bool checked = false, amd = false;
    const auto adapter = device->GetAdapterLuid();
    if (!checked || adapter.HighPart != checkedAdapter.HighPart || adapter.LowPart != checkedAdapter.LowPart)
    {
        amd = IsAmd(device);
        checkedAdapter = adapter;
        checked = true;
    }
    if (!amd)
    {
        device->Release();
        return false;
    }
    // NR without upscaling's mochizuki network goes before this path builds its own (or uses the one it kept).
    AmdPresentExperimental::ReleaseForUpscaler();
    // The submit thread may replace the confirmed queue while this frame still needs it for timing.
    Microsoft::WRL::ComPtr<ID3D12CommandQueue> confirmedQ;
    if (!q)
    {
        confirmedQ.Attach(s_confirmedRenderQueue.Get());
        if (confirmedQ)
        {
            ID3D12Device* qDev = nullptr;
            if (SUCCEEDED(confirmedQ->GetDevice(IID_PPV_ARGS(&qDev))))
            {
                IUnknown* devId1 = nullptr;
                IUnknown* devId2 = nullptr;
                device->QueryInterface(IID_IUnknown, reinterpret_cast<void**>(&devId1));
                qDev->QueryInterface(IID_IUnknown, reinterpret_cast<void**>(&devId2));
                if (devId1 && devId2 && devId1 == devId2)
                    q = confirmedQ.Get();
                if (devId1)
                    devId1->Release();
                if (devId2)
                    devId2->Release();
                qDev->Release();
            }
        }
    }
    if (!q)
    {
        // Target list not yet observed on any execution queue.
        // Register cmd as awaiting observation, and bypass NR this frame (original Color to SR).
        s_awaitingTracker.Add(cmd);
        {
            // Startup or OpenRR may already be installing the hook. Never wait on this bypassed frame.
            std::unique_lock initGuard(initMutex, std::try_to_lock);
            if (initGuard && !submissionHookReady)
            {
                auto* fallback = reinterpret_cast<ID3D12CommandQueue*>(State::Instance().currentCommandQueue);
                if (fallback)
                    InstallSubmissionHook(device, fallback);
            }
        }
        device->Release();
        static bool s_loggedWait = false;
        if (!s_loggedWait)
        {
            s_loggedWait = true;
            LOG_INFO("AMD pre-SR: awaiting execution queue observation for target command list {:p}; bypassing NR this "
                     "frame",
                     reinterpret_cast<void*>(cmd));
        }
        return true;
    }
    std::lock_guard initGuard(initMutex);
    auto b = backend.load();
    if (!b && !(b = StartBackend(device, q, active)))
    {
        device->Release();
        return true;
    }
    // The backend and its runtime session belong to the device they were built on. A frame recorded on another
    // one (a second adapter) goes to SR untouched rather than reach resources that device cannot use. A different
    // COM identity on the same adapter is the same device behind a wrapper: D3D12 has one device per adapter.
    {
        IUnknown* deviceId = nullptr;
        device->QueryInterface(IID_IUnknown, reinterpret_cast<void**>(&deviceId));
        const bool sameDevice = deviceId == backendDevice || (adapter.HighPart == backendAdapter.HighPart &&
                                                              adapter.LowPart == backendAdapter.LowPart);
        if (deviceId)
            deviceId->Release();
        if (!sameDevice)
        {
            static bool loggedForeignDevice = false;
            if (!loggedForeignDevice)
            {
                loggedForeignDevice = true;
                LOG_WARN("AMD pre-SR: frame recorded on device {:p} (adapter {:08X}{:08X}), not the backend's {:p}; "
                         "passing it through without NR",
                         reinterpret_cast<void*>(deviceId), static_cast<uint32_t>(adapter.HighPart),
                         static_cast<uint32_t>(adapter.LowPart), reinterpret_cast<void*>(backendDevice));
            }
            device->Release();
            return true;
        }
    }
    device->Release();
    // The hook observes this list when the current frame is submitted and then
    // binds the actual queue before waking Vulkan. Engines that rotate command-list
    // objects may never submit the same object twice, so do not require a prior
    // observation here.
    // The swapchain's present queue can change when FG is enabled. It is
    // only a bootstrap hint; Submitted identifies the queue executing our list.
    AmdPreSr::Frame f {};
    f.afterUpscale = afterUpscale;
    f.colour =
        afterUpscale ? Resource(params, NVSDK_NGX_Parameter_Output) : Resource(params, NVSDK_NGX_Parameter_Color);
    f.motion = Resource(params, NVSDK_NGX_Parameter_MotionVectors);
    f.depth = Resource(params, NVSDK_NGX_Parameter_Depth);
    f.exposure = Resource(params, NVSDK_NGX_Parameter_ExposureTexture);
    params->Get(NVSDK_NGX_Parameter_DLSS_Pre_Exposure, &f.preExposure);
    params->Get(NVSDK_NGX_Parameter_DLSS_Exposure_Scale, &f.exposureScale);
    // The render grid: the colour's extent before the upscale, and the guides' extent always.
    UINT renderWidth = 0, renderHeight = 0;
    params->Get(NVSDK_NGX_Parameter_DLSS_Render_Subrect_Dimensions_Width, &renderWidth);
    params->Get(NVSDK_NGX_Parameter_DLSS_Render_Subrect_Dimensions_Height, &renderHeight);
    // GetOptimalSettings writes the render size to the block's OutWidth/OutHeight, and Streamline calls it on the block it
    // also evaluates with (The Witcher 3 in a cutscene, OpenNR 0.8.1): NR after the upscaler then ran on the top left corner
    // of the output, and full resolution vectors were read at the render size. The upscaler knows its output.
    const auto outputSize = [&](ID3D12Resource* on, UINT& width, UINT& height)
    {
        params->Get(NVSDK_NGX_Parameter_OutWidth, &width);
        params->Get(NVSDK_NGX_Parameter_OutHeight, &height);
        auto* upscaler = std::to_address(State::Instance().currentFeature);
        if (!on || !upscaler || !width || !height || width != renderWidth || height != renderHeight)
            return;
        const UINT displayWidth = upscaler->DisplayWidth(), displayHeight = upscaler->DisplayHeight();
        const auto held = on->GetDesc();
        if (displayWidth > width && displayHeight > height && displayWidth <= held.Width && displayHeight <= held.Height)
        {
            width = displayWidth;
            height = displayHeight;
        }
    };
    if (afterUpscale)
    {
        outputSize(f.colour, f.width, f.height);
        f.guideWidth = renderWidth;
        f.guideHeight = renderHeight;
    }
    else
    {
        f.width = renderWidth;
        f.height = renderHeight;
    }
    const auto extent = f.colour ? f.colour->GetDesc() : D3D12_RESOURCE_DESC {};
    if (f.colour)
    {
        if (!f.width)
            f.width = static_cast<UINT>(extent.Width);
        if (!f.height)
            f.height = extent.Height;
    }
    UINT x = 0, y = 0, flags = 0, reset = 0;
    params->Get(NVSDK_NGX_Parameter_DLSS_Input_Color_Subrect_Base_X, &x);
    params->Get(NVSDK_NGX_Parameter_DLSS_Input_Color_Subrect_Base_Y, &y);
    UINT outputX = 0, outputY = 0;
    if (afterUpscale)
    {
        params->Get(NVSDK_NGX_Parameter_DLSS_Output_Subrect_Base_X, &outputX);
        params->Get(NVSDK_NGX_Parameter_DLSS_Output_Subrect_Base_Y, &outputY);
    }
    const auto fits = [](const D3D12_RESOURCE_DESC& d, UINT width, UINT height)
    {
        return d.Dimension == D3D12_RESOURCE_DIMENSION_TEXTURE2D && d.SampleDesc.Count == 1 &&
               d.DepthOrArraySize == 1 && !(d.Flags & D3D12_RESOURCE_FLAG_DENY_SHADER_RESOURCE) && width && height &&
               width <= d.Width && height <= d.Height;
    };
    if (x || y || outputX || outputY || !fits(extent, f.width, f.height))
    {
        historyBreak.store(true);
        Message("AMD neural: unsupported colour subrect or surface");
        return true;
    }
    // Some NGX providers expose only the signed overload. A canonical zero is
    // authoritative even if an older MV key still holds a previous frame's offset.
    const auto guideOrigin = [&](auto key, const char* legacy = nullptr)
    {
        const auto read = [&](auto name, UINT& value)
        {
            if (params->Get(name, &value) == NVSDK_NGX_Result_Success)
                return true;
            int signedValue = 0;
            if (params->Get(name, &signedValue) != NVSDK_NGX_Result_Success)
                return false;
            value = static_cast<UINT>(signedValue);
            return true;
        };
        UINT value = 0;
        return read(key, value) || (legacy && read(legacy, value)) ? value : 0u;
    };
    // The stabilizer and person pass also read f.depth from (0,0). Validate
    // before branching, not just on the runtime's private copy of the frame.
    if (f.depth)
    {
        const auto d = f.depth->GetDesc();
        const UINT w = afterUpscale ? (f.guideWidth ? f.guideWidth : UINT(d.Width)) : f.width;
        const UINT h = afterUpscale ? (f.guideHeight ? f.guideHeight : d.Height) : f.height;
        if (!fits(d, w, h) || guideOrigin(NVSDK_NGX_Parameter_DLSS_Input_Depth_Subrect_Base_X) ||
            guideOrigin(NVSDK_NGX_Parameter_DLSS_Input_Depth_Subrect_Base_Y))
            f.depth = nullptr;
        else if (afterUpscale)
        {
            f.guideWidth = w;
            f.guideHeight = h;
        }
    }
    auto haveFlags = params->Get(NVSDK_NGX_Parameter_DLSS_Feature_Create_Flags, &flags) == NVSDK_NGX_Result_Success;
    if (!haveFlags && State::Instance().currentFeature != nullptr)
    {
        flags = static_cast<UINT>(State::Instance().currentFeature->GetFeatureFlags());
        haveFlags = true;
    }
    // NGX applies the exposure texture to HDR input only. An SDR colour (no IsHDR, or an 8- or 10-bit UNORM one) is
    // already exposed: Watch Dogs: Legion hands an R8G8B8A8 colour with an exposure that grows huge in the dark, and
    // applied again it overflowed the network into a green frame.
    if (f.exposure && f.colour)
    {
        switch (AmdPreSr::ReadFormat(extent.Format))
        {
        case DXGI_FORMAT_R8G8B8A8_UNORM:
        case DXGI_FORMAT_R8G8B8A8_UNORM_SRGB:
        case DXGI_FORMAT_B8G8R8A8_UNORM:
        case DXGI_FORMAT_B8G8R8A8_UNORM_SRGB:
        case DXGI_FORMAT_B8G8R8A8_TYPELESS:
        case DXGI_FORMAT_R10G10B10A2_UNORM:
            f.exposure = nullptr;
            break;
        default:
            if (haveFlags && !(flags & NVSDK_NGX_DLSS_Feature_Flags_IsHDR))
                f.exposure = nullptr;
        }
    }
    const auto motion = f.motion ? f.motion->GetDesc() : D3D12_RESOURCE_DESC {};
    bool displayMotionDeclared = false;
    if (haveFlags && !(flags & NVSDK_NGX_DLSS_Feature_Flags_MVLowRes) && f.motion)
    {
        outputSize(f.motion, f.motionWidth, f.motionHeight);
        displayMotionDeclared = f.motionWidth && f.motionHeight;
        // FFX can advertise its maximum output in OutWidth/Height and bind a smaller active
        // rectangle per dispatch. Read both axes together. Padding is never an active guide.
        UINT activeW = 0, activeH = 0;
        if (!afterUpscale)
        {
            params->Get("FSR.upscaleSize.width", &activeW);
            params->Get("FSR.upscaleSize.height", &activeH);
        }
        if (activeW || activeH)
        {
            if (!activeW || !activeH || (f.motionWidth && activeW > f.motionWidth) ||
                (f.motionHeight && activeH > f.motionHeight))
            {
                f.motion = nullptr;
                f.motionWidth = f.motionHeight = 0;
                f.frameReuseEligible = false;
            }
            else
            {
                f.motionWidth = activeW;
                f.motionHeight = activeH;
                displayMotionDeclared = true;
            }
        }
        else if (!displayMotionDeclared)
        {
            // A legacy fallback can read the allocation. Never treat that guess as a known active grid.
            if (!f.motionWidth)
                f.motionWidth = static_cast<UINT>(motion.Width);
            if (!f.motionHeight)
                f.motionHeight = motion.Height;
        }
    }
    // Let SR finish its reconfiguration before rebuilding the private Vulkan model.
    // Do not retain or replay the old image while input sizes are settling.
    static UINT settlingWidth = 0, settlingHeight = 0;
    static DXGI_FORMAT settlingFormat = DXGI_FORMAT_UNKNOWN;
    static float settlingScale = 1.f;
    static ULONGLONG settlingSince = 0;
    // mochizuki builds its network from its own keys and swaps a rebuilt one in while the frames keep the old, so
    const bool mochizuki = active == DlssNr::Backend::Kind::Mochizuki;
    // After the upscale the vectors are still on the render grid; the runtime would take them for the frame's extent.
    if (mochizuki && afterUpscale && f.motion && !f.motionWidth)
    {
        f.motionWidth = f.guideWidth;
        f.motionHeight = f.guideHeight;
    }
    const bool scaleXKnown = params->Get(NVSDK_NGX_Parameter_MV_Scale_X, &f.motionScaleX) == NVSDK_NGX_Result_Success;
    const bool scaleYKnown = params->Get(NVSDK_NGX_Parameter_MV_Scale_Y, &f.motionScaleY) == NVSDK_NGX_Result_Success;
    // All vector consumers sample from (0,0). Keep spatial NR when the advertised grid cannot be read.
    if (f.motion)
    {
        const UINT motionX = guideOrigin(NVSDK_NGX_Parameter_DLSS_Input_MV_SubrectBase_X, "DLSS.Input.MV.SubrectBase.X");
        const UINT motionY = guideOrigin(NVSDK_NGX_Parameter_DLSS_Input_MV_SubrectBase_Y, "DLSS.Input.MV.SubrectBase.Y");
        if (motionX || motionY || !std::isfinite(f.motionScaleX) || !std::isfinite(f.motionScaleY) ||
            !fits(motion, f.motionWidth ? f.motionWidth : f.width, f.motionHeight ? f.motionHeight : f.height))
        {
            f.motion = nullptr;
            f.motionWidth = f.motionHeight = 0;
            f.motionScaleX = f.motionScaleY = 1.f;
            f.frameReuseEligible = false;
        }
        else if (mochizuki && afterUpscale && haveFlags && scaleXKnown && scaleYKnown && f.motionScaleX != 0.f &&
                 f.motionScaleY != 0.f)
        {
            // Keep the existing fallback for the model. Auto detail must not treat a depth texture's extent,
            // a padded allocation or an unchanged 1.0 default as evidence about the current motion field.
            const bool lowRes = (flags & NVSDK_NGX_DLSS_Feature_Flags_MVLowRes) != 0;
            f.postMotionConfirmed = lowRes ? renderWidth && renderHeight && f.motionWidth == renderWidth &&
                                                 f.motionHeight == renderHeight
                                           : displayMotionDeclared && f.motionWidth == f.width &&
                                                 f.motionHeight == f.height;
        }
    }
    const bool dynamicResolution =
        mochizuki && Config::Instance()->MochizukiDynamicResolution.value_or_default() != "exact";
    params->Get(NVSDK_NGX_Parameter_Reset, &reset);
    f.reset = reset != 0;
    const auto& cfg = *Config::Instance();
    const bool jitteredMotion = cfg.JitterCancellation.has_value()
                                    ? cfg.JitterCancellation.value()
                                    : haveFlags && (flags & NVSDK_NGX_DLSS_Feature_Flags_MVJittered) != 0;
    if (!jitteredMotion)
    {
        params->Get(NVSDK_NGX_Parameter_Jitter_Offset_X, &f.jitterX);
        params->Get(NVSDK_NGX_Parameter_Jitter_Offset_Y, &f.jitterY);
    }
    // A duplicate is not a game frame. Recognize it before advancing continuity, timers,
    // mask state or the descriptor ring used by a foveated input.
    auto* sr = static_cast<DlssNr::Backend::MochizukiBackend*>(b);
    if (sr->PendingDuplicate(cmd, f))
    {
        --runSerial;
        return true;
    }
    constexpr float sessionScale = 1.f;
    constexpr float requestedScale = sessionScale;
    // What the gate settles on: the render subrect, or with mochizuki's dynamic resolution the colour allocation.
    UINT gateWidth = f.width, gateHeight = f.height;
    DXGI_FORMAT gateFormat = DXGI_FORMAT_UNKNOWN;
    if (dynamicResolution && f.colour)
    {
        gateWidth = static_cast<UINT>(extent.Width);
        gateHeight = extent.Height;
        gateFormat = extent.Format;
    }
    DlssNr::Continuity::Action continuity {};
    const auto& policy = *Config::Instance();
    auto& screen = State::Instance();
    const auto chain = screen.currentRealSwapchain ? screen.currentRealSwapchain : screen.currentSwapchain;
    const auto& surface = screen.currentSwapchainDesc.BufferDesc;
    auto* feature = std::to_address(screen.currentFeature);
    const auto colourFormat = !dynamicResolution && f.colour ? extent.Format : gateFormat;
    const DlssNr::Continuity::Source sourceKey { reinterpret_cast<uintptr_t>(chain),
                                                 reinterpret_cast<uintptr_t>(q),
                                                 surface.Width,
                                                 surface.Height,
                                                 UINT(surface.Format),
                                                 UINT(colourFormat),
                                                 feature ? UINT(feature->GetUpscalerType()) : UINT(-1),
                                                 afterUpscale };
    static DlssNr::Continuity::SourceWatch sources;
    static DlssNr::Continuity::OutputWatch output;
    static bool resetNext = false;
    const bool interrupted = historyBreak.load(std::memory_order_relaxed) && historyBreak.exchange(false);
    const bool changedSource = sources.Changed(sourceKey, GetTickCount64());
    if (interrupted || changedSource)
    {
        // Time away from the source (load screen, focus loss or another path)
        // must not be charged to model failure or borrowed from a different path.
        output = {};
        resetNext = true;
        b->continuity.Finish(false);
    }
    const bool selected = policy.MochizukiContinuity.value_or_default();
    static int lastSelection = -1; // Run holds frameMutex.
    if (mochizuki && !afterUpscale && lastSelection != int(selected))
    {
        lastSelection = int(selected);
        LOG_INFO("NR continuity: selected={}", selected);
    }
    const bool extentCut =
        !afterUpscale && DlssNr::Continuity::FitsExtent(gateWidth, gateHeight, settlingWidth, settlingHeight);
    static DlssNr::Continuity::TransitionTrace trace;
    const bool reportCut = trace.Begin(mochizuki && selected && !afterUpscale, extentCut, runSerial);
    const char* skipped = selected ? "policy-or-input" : "disabled";
    if (!afterUpscale && (!selected || !dynamicResolution))
        b->continuity.Finish(false);
    const bool sdr8 = gateFormat == DXGI_FORMAT_R8G8B8A8_UNORM || gateFormat == DXGI_FORMAT_B8G8R8A8_UNORM;
    const bool supportedColour = gateFormat == DXGI_FORMAT_R11G11B10_FLOAT ||
                                 gateFormat == DXGI_FORMAT_R16G16B16A16_FLOAT ||
                                 (sdr8 && haveFlags && !(flags & NVSDK_NGX_DLSS_Feature_Flags_IsHDR));
    if (selected && !supportedColour)
        skipped = sdr8 ? "sdr-flags" : "colour-format";
    if (selected && dynamicResolution && !afterUpscale && screen.swapchainApi == API::DX12 &&
        screen.swapchainInteropApi == SwapchainInteropApi::None &&
        policy.MochizukiDynamicResolution.value_or_default() == "auto" && DlssNr::Continuity::ReuseAllowed(policy) &&
        !(policy.NrPersonPartition.value_or_default() && PersonRunning()) &&
        !policy.MochizukiPreprocess.value_or_default() &&
        policy.MochizukiTemporal.value_or_default() && !policy.MochizukiJitterHistory.value_or_default() &&
        policy.MochizukiRenoSourceEncoding.value_or_default() == 0 &&
        !policy.MochizukiRenoFollowInputRes.value_or_default() && f.motion && f.colour && q && renderWidth &&
        renderHeight && gateWidth == f.width && gateHeight == f.height && supportedColour)
    {
        const auto sample = GetTickCount64();
        const auto stamp = neuralAt.load();
        const double cost = stamp && sample >= stamp && sample - stamp <= 100 ? neuralMsLast.load() : 0.;
        const int mode = policy.NrFoveation.value_or_default();
        skipped = "motion-or-surface";
        const bool lowRes = (flags & NVSDK_NGX_DLSS_Feature_Flags_MVLowRes) != 0;
        const UINT mvW = lowRes ? f.width : f.motionWidth;
        const UINT mvH = lowRes ? f.height : f.motionHeight;
        if (haveFlags && (lowRes || displayMotionDeclared) && f.frameReuseEligible &&
            motion.Format == DXGI_FORMAT_R16G16_FLOAT && motion.DepthOrArraySize == 1 && extent.DepthOrArraySize == 1 &&
            mvW && mvH && mvW <= motion.Width && mvH <= motion.Height && mvW <= 16384 && mvH <= 16384 &&
            std::isfinite(f.motionScaleX) && std::isfinite(f.motionScaleY) && f.motionScaleX && f.motionScaleY &&
            mode >= 0 && mode <= 3 && !foveationFailed && chain && surface.Width && surface.Height)
        {
            const UINT reuse =
                policy.MochizukiFrameReuse.value_or_default() ? policy.MochizukiFrameReuseMode.value_or_default() : 0u;
            const DlssNr::Continuity::Surface view { reinterpret_cast<uintptr_t>(chain),
                                                     reinterpret_cast<uintptr_t>(q),
                                                     surface.Width,
                                                     surface.Height,
                                                     UINT(gateFormat),
                                                     UINT(motion.Format),
                                                     UINT(mode),
                                                     !lowRes,
                                                     reuse,
                                                     policy.MochizukiRenoPassesMode.value_or_default() == 1 };
            auto setup = DlssNr::Continuity::SetupScope::Take(params);
            // Only engine-provided time can corroborate a cap change. Never synthesize
            // it from the presentation clock or alter the value supplied to SR / FG.
            if (extentCut && b->continuity.NeedsRateSample() && !setup.begin && !setup.end)
            {
                float gameMs = 0.f;
                if (params->Get("FSR.frameTimeDelta", &gameMs) == NVSDK_NGX_Result_Success ||
                    params->Get(NVSDK_NGX_Parameter_FrameTimeDeltaInMsec, &gameMs) == NVSDK_NGX_Result_Success)
                    setup.gameMs = gameMs;
            }
            const auto tick = DlssNr::Continuity::StampUs();
            continuity = b->continuity.BeginExtent(
                view, f.width, f.height, runSerial, tick, cost,
                [&](UINT capacityW, UINT capacityH, bool entering)
                {
                    if (entering && mode)
                    {
                        const auto preset = AmdPreSr::Foveation::Preset(mode);
                        const auto viewGrid = AmdPreSr::Foveation::MakeGrid(f.width, f.height, preset);
                        const auto anchor = AmdPreSr::Foveation::MakeGrid(capacityW, capacityH, preset);
                        if (!DlssNr::Continuity::CompatibleExtentGrid(viewGrid, anchor))
                            return false;
                    }
                    return b->CanKeepNetwork(q);
                },
                setup);
            skipped = continuity.reason;
            if (setup.end && reportCut)
            {
                const double setupMs = double(setup.end - setup.begin) / 1000.;
                LOG_INFO("NR continuity: FFX setup {:.3f} ms, game {:.3f} ms, recent GPU {:.3f} ms, "
                         "interval {:.3f} ms, remainder {:.3f} ms, limit {:.3f} ms, decision={}",
                         setupMs, setup.gameMs, cost, continuity.intervalMs, continuity.intervalMs - setupMs,
                         continuity.limitMs, continuity.reason);
            }
        }
    }
    if (reportCut && !continuity.keep)
        LOG_INFO("NR continuity: bypass {}x{} -> {}x{}, reason={}", settlingWidth, settlingHeight, gateWidth,
                 gateHeight, skipped);
    if (continuity.keep)
    {
        gateWidth = continuity.capacityWidth;
        gateHeight = continuity.capacityHeight;
    }
    if (continuity.reset)
    {
        foveationJitter = false;
        stabilizer->Invalidate();
        b->InvalidateHistory();
        LOG_INFO("NR continuity: {} at {}x{}, capacity {}x{}, reason={}", continuity.keep ? "enter" : "leave", f.width,
                 f.height, gateWidth, gateHeight, continuity.reason);
    }
    static UINT drsWidth = 0, drsHeight = 0;
    static DXGI_FORMAT drsFormat = DXGI_FORMAT_UNKNOWN;
    if (dynamicResolution && f.colour && !afterUpscale)
    {
        const auto format = f.colour->GetDesc().Format;
        const bool sameAspect =
            drsHeight && gateHeight && std::abs(double(gateWidth) / gateHeight - double(drsWidth) / drsHeight) < .02;
        if (format == drsFormat && sameAspect && gateWidth <= drsWidth && gateHeight <= drsHeight)
        {
            gateWidth = drsWidth;
            gateHeight = drsHeight;
        }
        else
        {
            drsWidth = gateWidth;
            drsHeight = gateHeight;
            drsFormat = format;
        }
    }
    const auto now = GetTickCount64();
    using Completion = DlssNr::Continuity::OutputWatch::State;
    const auto observeResult = [&](Completion result, const char* reason)
    {
        if (!mochizuki)
            return;
        const auto report = output.Observe(runSerial, GetTickCount64(), result);
        const char* path = afterUpscale ? "post" : "pre";
        if (report.began || report.delayed)
            LOG_INFO("NR {}-SR: {} reason={} calls={} elapsed_ms={} input={}x{}", path,
                     result == Completion::Waiting ? "waiting" : "no replacement", reason, report.calls,
                     report.elapsedMs, f.width, f.height);
        if (report.noOutput)
            LOG_WARN("NR {}-SR: enabled=true no-output reason={} calls={} elapsed_ms={} failed_ms={} status={}", path,
                     reason, report.calls, report.elapsedMs, report.failedMs, b->Status());
        if (report.resumed)
            LOG_INFO("NR {}-SR: replacement resumed after {} missed bridge calls elapsed_ms={} failed_ms={}", path,
                     report.calls, report.elapsedMs, report.failedMs);
    };
    // mochizuki: a game that renders into two colour textures in turn (Forza Horizon 6) changes the gate's key every
    // frame, A B A B, and the wait never ended. Back to the key before the last is a flip, not a change: the wait and
    // the history stay. Anything else is a change as before.
    static UINT altWidth = 0, altHeight = 0;
    static DXGI_FORMAT altFormat = DXGI_FORMAT_UNKNOWN;
    static bool altValid = false, altLogged = false;
    const bool keyChanged = settlingWidth != gateWidth || settlingHeight != gateHeight ||
                            settlingFormat != gateFormat || settlingScale != requestedScale;
    const bool flip = keyChanged && mochizuki && altValid && altWidth == gateWidth && altHeight == gateHeight &&
                      altFormat == gateFormat && settlingScale == requestedScale;
    if (flip)
    {
        if (!std::exchange(altLogged, true))
            b->TraceBoundary("the game alternates two colour textures: " + std::to_string(settlingWidth) + "x" +
                             std::to_string(settlingHeight) + " and " + std::to_string(gateWidth) + "x" +
                             std::to_string(gateHeight) + "; NR runs on both");
        std::swap(altWidth, settlingWidth);
        std::swap(altHeight, settlingHeight);
        std::swap(altFormat, settlingFormat);
    }
    else if (keyChanged)
    {
        altWidth = settlingWidth;
        altHeight = settlingHeight;
        altFormat = settlingFormat;
        altValid = settlingWidth != 0;
        b->TraceBoundary("settings change: input " + std::to_string(settlingWidth) + "x" +
                         std::to_string(settlingHeight) + " -> " + std::to_string(gateWidth) + "x" +
                         std::to_string(gateHeight) +
                         (dynamicResolution ? " (colour allocation, DXGI " + std::to_string(UINT(gateFormat)) + ")"
                                            : std::string()) +
                         "; NR scale " + std::to_string(settlingScale) + " -> " + std::to_string(requestedScale) +
                         "; " + VramUsage(adapter));
        settlingWidth = gateWidth;
        settlingHeight = gateHeight;
        settlingFormat = gateFormat;
        settlingScale = requestedScale;
        settlingSince = now;
        b->InvalidateHistory();
    }
    if (now - settlingSince < 300)
    {
        Message("AMD neural: waiting for resolution settings to settle");
        observeResult(Completion::Waiting, "resolution-settle");
        return true;
    }
    const FrameIdentity current { f.colour, f.motion, f.depth, gateWidth, gateHeight };
    // Resource addresses rotate in Unreal's frame buffers. Only an extent
    // change requires warm-up; pointer equality can suppress every frame.
    // The other of mochizuki's two alternating textures (above) is the same frame too.
    const bool sameFrame = (current.width == lastFrame.width && current.height == lastFrame.height) ||
                           (flip && lastFrame.width == altWidth && lastFrame.height == altHeight);
    if (sameFrame && flip)
        lastFrame = current;
    if (!sameFrame)
    {
        lastFrame = current;
        stableFrames = 0;
        b->InvalidateHistory();
        Message("AMD pre-SR: warming up after an upscaler/resource change");
        observeResult(Completion::Waiting, "resource-warmup");
        return true;
    }
    if (stableFrames < 2 && ++stableFrames < 2)
    {
        Message("AMD pre-SR: warming up after an upscaler/resource change");
        observeResult(Completion::Waiting, "resource-warmup");
        return true;
    }
    // Keep the wait message through the whole gate. Clearing it before testing
    // the gate would reopen amd_bridge.log for the same status every frame.
    Message("");
    // mochizuki's dynamic resolution: a render subrect change inside the allocation needs no settling, only a new
    // history (the runtime restarts it too).
    static UINT subrectWidth = 0, subrectHeight = 0;
    const bool changedSubrect = dynamicResolution && (subrectWidth != f.width || subrectHeight != f.height);
    f.reset = reset != 0 || continuity.reset || changedSubrect;
    f.subrectOnly = changedSubrect && subrectWidth && subrectHeight && !afterUpscale && !keyChanged && !resetNext &&
                    !reset && !continuity.reset;
    if (f.subrectOnly)
        b->InvalidateSubrect();
    else if (changedSubrect)
        b->InvalidateHistory();
    subrectWidth = f.width;
    subrectHeight = f.height;
    f.depthInverted = (flags & NVSDK_NGX_DLSS_Feature_Flags_DepthInverted) != 0;
    if (afterUpscale)
        f.colourState = cfg.OutputResourceBarrier.has_value()
                            ? static_cast<D3D12_RESOURCE_STATES>(cfg.OutputResourceBarrier.value())
                            : D3D12_RESOURCE_STATE_UNORDERED_ACCESS;
    else if (cfg.ColorResourceBarrier.has_value())
        f.colourState = static_cast<D3D12_RESOURCE_STATES>(cfg.ColorResourceBarrier.value());
    if (cfg.MVResourceBarrier.has_value())
        f.motionState = static_cast<D3D12_RESOURCE_STATES>(cfg.MVResourceBarrier.value());
    if (cfg.DepthResourceBarrier.has_value())
        f.depthState = static_cast<D3D12_RESOURCE_STATES>(cfg.DepthResourceBarrier.value());
    if (cfg.ExposureResourceBarrier.has_value())
        f.exposureState = static_cast<D3D12_RESOURCE_STATES>(cfg.ExposureResourceBarrier.value());
    auto s = SettingsFromConfig(cfg, sessionScale);
    DlssNr::Backend::MochizukiCut::OnEvaluateBeforeRecord(cmd);
    // The original colour goes to SR.
    if (StandDownIfTripped() || !cfg.DlssNrEnabled.value_or_default() || Exiting())
    {
        observeResult(Completion::Stopped, "inactive");
        return true;
    }
    // A normal eligible call may discard stale temporal state once. The host
    // still owns all pending jobs, memory checks, backoffs and device-loss policy.
    if (output.TakeReset(runSerial) || resetNext)
    {
        resetNext = false;
        f.reset = true;
        f.subrectOnly = false;
        foveationJitter = false;
        stabilizer->Invalidate();
        person->Invalidate();
        if (!changedSubrect && !continuity.reset)
            b->InvalidateHistory();
    }
    // Person protection (NrPersonPartition, from TheAutomatic/dlss-5-amd-project): mochizuki before SR. With
    // more than one pass the runtime also hands over its first pass (mochizuki: the RenoDX stage's, in the frame's
    // encoding); in single pass it does something only with Strength or DetailGain below 1, as theirs.
    const auto personSettings =
        DlssNr::Person::Settings { cfg.NrPersonStrength.value_or_default(), cfg.NrPersonDetailGain.value_or_default(),
                                   cfg.NrPersonDebugMask.value_or_default() }
            .Bounded();
    const UINT personPasses = !mochizuki ? s.passes : DlssNr::Person::PassCount(cfg);
    const bool personWanted = DlssNr::Person::Wanted(cfg.NrPersonPartition.value_or_default(), afterUpscale,
                                                   personPasses, personSettings);
    const int personModel = std::clamp(cfg.NrPersonModel.value_or_default(), 0, 2);
    const unsigned faceSize = DlssNr::Person::Face::BoundedSize(cfg.NrFaceInputSize.value_or_default());
    {
        // Another model or setting: the masks and the stabilizer's history of the old composite go.
        static DlssNr::Person::Settings lastSettings;
        static int lastModel = -1;
        static unsigned lastFaceSize = 320;
        if (!(lastSettings == personSettings) || lastModel != personModel || lastFaceSize != faceSize)
        {
            person->Invalidate();
            if (DlssNr::Person::Worker().Available())
            {
                stabilizer->Invalidate();
                boil->Invalidate();
            }
        }
        lastSettings = personSettings;
        lastModel = personModel;
        lastFaceSize = faceSize;
    }
    // 2.1.14: with person protection off and its worker already stopped (Provider::Off), Prepare would only rebuild the
    // model folder's path and store it; it returns false either way. Any other state still goes through Prepare.
    const bool installed = personWanted && PersonInstalled(personModel, false) == Person::Availability::Installed;
    if (personFiles.restart.load() && personFiles.restart.exchange(false))
    {
        if (!DlssNr::Person::Worker().Off())
            DlssNr::Person::Prepare(false, Directory(), personModel, faceSize);
        person->Invalidate();
        lastPersonSerial = 0;
    }
    const auto independentDepth = [&] { return f.depth && f.depth != f.colour && f.depth != f.motion; };
    const auto currentMotion = [&] {
        return renderWidth && renderHeight && haveFlags && f.motion && scaleXKnown && scaleYKnown &&
               f.motionScaleX && f.motionScaleY && (afterUpscale ? f.postMotionConfirmed :
                   (flags & NVSDK_NGX_DLSS_Feature_Flags_MVLowRes) || displayMotionDeclared);
    };
    const bool personReady = (installed || !DlssNr::Person::Worker().Off()) &&
                             DlssNr::Person::Prepare(installed, Directory(), personModel, faceSize) &&
                             !continuity.keep && !jitteredMotion && independentDepth() && currentMotion() &&
                             DlssNr::Person::ReliableGuides(f);
    s.firstPass = personReady && personPasses > 1;
    // Foveated NR: this frame's grid warps it, the fixed extent's sizes the textures and is the one logged; a new one
    // restarts the history (a dynamic resolution step restarts it anyway).
    AmdPreSr::Foveation::Grid grid { f.width, f.height, f.width, f.height }, fixedGrid = grid;
    if (const int mode = std::clamp(cfg.NrFoveation.value_or_default(), 0, 4);
        mode > 0 && !afterUpscale && !foveationFailed)
    {
        static const char* loggedOff = nullptr;
        const char* off = !mochizuki     ? "runs on mochizuki only; this runtime gets the whole frame"
                          : personReady ? "is off while person protection runs"
                                         : nullptr;
        if (off && loggedOff != off)
            LOG_INFO("AMD pre-SR: foveated NR {}", off);
        loggedOff = off;
        if (!off)
        {
            auto params = AmdPreSr::Foveation::Preset(mode);
            if (mode >= 4)
                params = { cfg.NrFoveationCentreWidth.value_or_default(),
                           cfg.NrFoveationCentreHeight.value_or_default(), cfg.NrFoveationFalloff.value_or_default(),
                           cfg.NrFoveationEdge.value_or_default() };
            grid = AmdPreSr::Foveation::MakeGrid(f.width, f.height, params);
            fixedGrid = AmdPreSr::Foveation::MakeGrid(gateWidth, gateHeight, params);
        }
    }
    if (f.reset)
        DlssNr::Status222::monitor.Clear();
    const auto statusTicket = DlssNr::Status222::monitor.Ticket();
    const bool foveated = grid.Active();
    if (const auto key = foveated ? fixedGrid : AmdPreSr::Foveation::Grid {}; !(key == foveationGrid))
    {
        if (foveated)
            LOG_INFO("AMD pre-SR: foveated NR, the network at {}x{} for {}x{} ({:.0f}% of the pixels; edge density "
                     "{:.2f} x {:.2f})",
                     fixedGrid.workWidth, fixedGrid.workHeight, gateWidth, gateHeight, 100 * fixedGrid.Share(),
                     fixedGrid.x.e, fixedGrid.y.e);
        else if (foveationGrid.Active())
            LOG_INFO("AMD pre-SR: foveated NR off at {}x{}", f.width, f.height);
        foveationGrid = key;
        foveationJitter = false;
        b->InvalidateHistory();
        stabilizer->Invalidate();
        boil->Invalidate();
    }
    if (neuralTimer)
        neuralTimer->StartTagged(cmd, DlssNr::Events213::Ticket());
    // The warp has no corresponding depth transform. Only pass a native, aligned guide.
    AmdPreSr::Frame in = f, source = f;
    source.depth = nullptr;
    // Do not write a new warp into textures referenced by a still unsubmitted list.
    const bool heldGrid = foveated && sr->PendingGameList();
    if (foveated && !heldGrid)
    {
        AmdPreSr::Foveation::Passes::Options o;
        o.allocWidth = fixedGrid.workWidth;
        o.allocHeight = fixedGrid.workHeight;
        // The jitter step goes through the warp with the vectors: in render pixels it is only right in the centre.
        const bool fold = cfg.MochizukiJitterHistory.value_or_default() && f.motion;
        if (fold)
        {
            if (foveationJitter && !f.reset)
            {
                o.jitterStepX = foveationJitterX - f.jitterX;
                o.jitterStepY = foveationJitterY - f.jitterY;
            }
            foveationJitterX = f.jitterX;
            foveationJitterY = f.jitterY;
            foveationJitter = true;
        }
        try
        {
            in = foveation->Warp(cmd, source, grid, o);
            if (fold)
                in.jitterX = in.jitterY = 0;
        }
        catch (const std::exception& e)
        {
            foveationFailed = true;
            in = f;
            LOG_ERROR("AMD pre-SR: foveated NR off for this session: {}", e.what());
        }
    }
    else if (!sr->PendingGameList())
        foveation->Idle();
    if (mochizuki && in.depth)
    {
        if (!haveFlags || foveated || afterUpscale || continuity.keep || screen.swapchainApi != API::DX12 ||
            screen.swapchainInteropApi != SwapchainInteropApi::None || !cfg.MochizukiUseDepth.value_or_default() ||
            cfg.MochizukiRenoPassesMode.value_or_default() != 1 ||
            !(cfg.MochizukiRenoFastStrength.value_or_default() > 2.f))
            in.depth = nullptr;
    }
    in.continuityCrop = continuity.keep && (!foveated || in.colour != f.colour);
    // If Warp failed after preflight, the unwarped input does not fit the approved network.
    ID3D12Resource* replacement = nullptr;
    bool dualHaloApplied = false;
    in.dualHaloApplied = &dualHaloApplied;
    bool duplicate = false;
    in.duplicateEvaluation = &duplicate;
    if (in.colour != f.colour)
        in.evaluationInput = &f;
    // #503 samples the game's original guides after NR. A guessed/padded render extent, warped
    // input, stale crop or reset cannot seed it. Keep the runtime's own depth routing unchanged.
    bool ghost503Ready = false;
    const bool ghost503Enabled = mochizuki && cfg.MochizukiGhost503.value_or_default();
    if (ghost503Enabled && cfg.MochizukiTemporal.value_or_default() && cfg.MochizukiInt4.value_or_default() &&
        cfg.MochizukiUseDepth.value_or_default() && cfg.MochizukiApplyModel.value_or_default() &&
        !foveated && !continuity.keep && !f.reset && independentDepth() && currentMotion())
        in.ghost503Ready = &ghost503Ready;
    if (!continuity.keep || in.continuityCrop)
    {
        DlssNr::Perf212::Scope record212(DlssNr::Perf212::Stage::Record);
        if (!heldGrid)
            replacement = b->Record(cmd, in, s);
    }
    if (duplicate)
    {
        // The pending job still owns the answer. This call is neither a new input nor an idle frame.
        // Close any timestamp opened above, without consuming another GPU sample or publishing status.
        if (neuralTimer)
            neuralTimer->End(cmd);
        --runSerial;
        return true;
    }
    // A real gap invalidates temporal data. It is not permission to retire pending textures.
    const bool preserveRecording = !replacement && sr->PendingGameList();
    if (heldGrid)
    {
        foveationJitter = false;
        historyBreak.store(true, std::memory_order_release);
    }
    const char* missingReason = continuity.keep && !in.continuityCrop ? "warp" : "backend-no-result";
    if (replacement && in.colour != f.colour)
    {
        missingReason = "unwarp";
        try
        {
            const auto allocation = f.colour->GetDesc();
            replacement = foveation->Unwarp(cmd, source, replacement,
                                            continuity.keep ? continuity.capacityWidth : UINT(allocation.Width),
                                            continuity.keep ? continuity.capacityHeight : allocation.Height);
        }
        catch (const std::exception& e)
        {
            foveationFailed = true;
            replacement = nullptr;
            LOG_ERROR("AMD pre-SR: foveated NR off for this session: {}", e.what());
        }
    }
    uint64_t personMaskUntil = 0;
    if (replacement && personWanted && personReady)
    {
        missingReason = "person-partition";
        ID3D12Resource* first = personPasses > 1 ? b->FirstPass() : replacement;
        const bool continuous = lastPersonSerial == runSerial - 1 && now - lastPersonTick < 250 && !f.reset;
        replacement = person->Record(cmd, f, first, replacement, jitteredMotion, continuous,
                                     DlssNr::Person::Worker().Latest(), personSettings, &personMaskUntil);
        lastPersonSerial = runSerial;
        lastPersonTick = now;
        if (const auto report = person->DiagnosticReport(); !report.empty())
            LOG_INFO("{}", report);
    }
    else if (preserveRecording)
        person->Invalidate();
    else
        person->Idle();
    // Filter the restored grid once, after the person mask and before any optional residual smoothing.
    // Keep the runtime's fallback guides unchanged; a guessed or padded field cannot reproject history.
    const float boilStrength = boil->Strength(cfg.MochizukiBoilFilter.value_or_default());
    if ((boilStrength > 0 || ghost503Ready) && replacement && mochizuki && cfg.MochizukiApplyModel.value_or_default())
    {
        AmdPreSr::Frame guides = f;
        guides.fastMotionAvailable = afterUpscale
                                         ? f.postMotionConfirmed
                                         : scaleXKnown && scaleYKnown && haveFlags &&
                                               ((flags & NVSDK_NGX_DLSS_Feature_Flags_MVLowRes) || displayMotionDeclared);
        const bool continuous = lastBoilSerial == runSerial - 1 && now - lastBoilTick < 250;
        replacement = boil->Record(cmd, guides, replacement, continuous, boilStrength, ghost503Ready);
        if (boil->Active())
        {
            lastBoilSerial = runSerial;
            lastBoilTick = now;
        }
    }
    else
        boil->Idle();
    boil->Observe503(ghost503Enabled, in.ghost503Ready != nullptr, ghost503Ready, f.depth != nullptr, f.reset);
    if (boil->Changed())
        stabilizer->Invalidate();
    const float stabilizerStrength = cfg.MochizukiStabilizerStrength.value_or_default();
    if (ghost503Enabled)
        DlssNr::Status222::monitor.Cover(statusTicket, false, boil->LastCompleted());
    if (bench || DlssNr::Status222::monitor.Wanted())
    {
        using namespace DlssNr::Status222;
        Sample entry { afterUpscale ? Path::After : Path::Before, f.width, f.height, replacement != nullptr,
                       independentDepth(), currentMotion(), foveated, false, ghost503Enabled,
                       in.ghost503Ready != nullptr, ghost503Ready, boil->GhostActive(), boil->GhostHistory(),
                       boil->GhostActive() && boilStrength > 0, runSerial };
        entry.format = unsigned(extent.Format);
        entry.jittered = jitteredMotion;
        entry.inputKnown = haveFlags;
        entry.hdrInput = haveFlags && (flags & NVSDK_NGX_DLSS_Feature_Flags_IsHDR);
        entry.personMaskUntil = personMaskUntil;
        entry.personModel = personModel;
        entry.barriers = Blockers(cfg.MochizukiTemporal.value_or_default(), cfg.MochizukiApplyModel.value_or_default(),
            cfg.MochizukiInt4.value_or_default(), cfg.MochizukiUseDepth.value_or_default(), continuity.keep,
            f.reset, boil->GhostFailed(), !haveFlags);
        entry.Confirm({ replacement ? Output::Recorded : Output::Failed });
        entry.fenceValue = boil->GhostTicket();
        View view { entry, GetTickCount64(), statusTicket };
        if (replacement && mochizuki)
        {
            // StartBackend installs only Mochizuki. SR records a split list and submits it later.
            sr->ObserveRecord(cmd, view, bench);
        }
        else
        {
            monitor.Publish(statusTicket, [&] { return view; });
            if (bench) LemmyBench222::meter.Reject(bench);
        }
    }
    const float stabilizerThreshold = cfg.MochizukiStabilizerThreshold.value_or_default();
    if (replacement && !afterUpscale && stabilizerStrength > 0 && !stabilizerFailed)
    {
        // The history bridges the runtime's own restarts. A Run that returned early, a reset or a 250 ms gap drops it.
        const bool continuous = lastStabilizedSerial == runSerial - 1 && now - lastStabilizedTick < 250 && !f.reset;
        try
        {
            const auto stabilized =
                stabilizer->Record(cmd, f, replacement, continuous, std::min(stabilizerStrength, 1.f),
                                   std::clamp(stabilizerThreshold, .5f, 8.f));
            if (stabilized != replacement)
            {
                replacement = stabilized;
                lastStabilizedSerial = runSerial;
                lastStabilizedTick = now;
            }
            else
            {
                static bool loggedDepth = false;
                if (!loggedDepth)
                {
                    loggedDepth = true;
                    LOG_INFO("AMD pre-SR: residual stabilizer skipped: the game's depth is not shader readable");
                }
            }
        }
        catch (const std::exception& e)
        {
            stabilizerFailed = true;
            LOG_ERROR("AMD pre-SR: residual stabilizer off for this session: {}", e.what());
        }
    }
    else if (preserveRecording)
        stabilizer->Invalidate();
    else
        stabilizer->Idle();
    // Compare the restored render grid, never the foveated network input, with the actual NR output.
    if (replacement && mochizuki && cfg.LemmyGuardHalo.value_or_default() && !dualHaloApplied && !edgeGuardFailed)
    {
        try
        {
            auto guarded =
                edgeGuard->RecordSurface(cmd, f, replacement, cfg.MochizukiRenoSourceEncoding.value_or_default(),
                                         AmdPreSr::GoruntuKoruma::SadeRuns(cfg));
            if (guarded != replacement && !edgeGuardReported)
            {
                edgeGuardReported = true;
                LOG_INFO("NR bright edge guard: {}-SR, {}x{}, format {}", afterUpscale ? "post" : "pre", f.width,
                         f.height, UINT(f.colour->GetDesc().Format));
            }
            replacement = guarded;
        }
        catch (const std::exception& e)
        {
            edgeGuardFailed = true;
            LOG_ERROR("NR bright edge guard off for this session: {}", e.what());
        }
    }
    else if (preserveRecording)
        edgeGuard->Invalidate();
    else
        edgeGuard->Idle();
    bool measured = false;
    if (neuralTimer)
    {
        neuralTimer->End(cmd);
        // A refused Record puts nothing between the timestamps: that frame ran no model.
        if (auto ms = neuralTimer->ReadGpuTime(q); ms.has_value() && ms.value() > .1)
        {
            const float now = static_cast<float>(ms.value()), shown = neuralMsNow.load();
            neuralMsNow = shown > 0 ? shown * .9f + now * .1f : now;
            measured = std::isfinite(now);
            if (measured)
                DlssNr::Perf212::Gpu(ms.value());
            DlssNr::Events213::Gpu(neuralTimer->ReadTicket(), ms.value());
            neuralMsLast = now;
            neuralAt = GetTickCount64();
        }
    }
    if (policy.MochizukiContinuity.value_or_default() && !afterUpscale)
        b->continuity.Finish(replacement && measured);
    if (!afterUpscale && continuity.keep && replacement && b->continuity.Keeping())
        lastContinuity217.store(GetTickCount64(), std::memory_order_relaxed);
    if (!replacement && (!f.colour || !f.width || !f.height))
        observeResult(Completion::Waiting, "missing-colour-or-extent");
    else if (!replacement && mochizuki && (!continuity.keep || in.continuityCrop) &&
             DlssNr::Backend::MochizukiBackend::waitingForBuild)
        observeResult(Completion::Waiting, "model-build");
    else
        observeResult(replacement ? Completion::Answer : Completion::Unavailable, missingReason);
    uint64_t missedCalls = 0;
    if (replacement && trace.Result(runSerial, missedCalls))
        LOG_INFO("NR continuity: bridge calls without replacement before first result={}", missedCalls);
    if (replacement && afterUpscale)
    {
        // Nothing is substituted here: the upscaler has already run. The caller writes this into
        // the frame, which is the only place that knows the surface's format and resting state.
        if (outResult)
            *outResult = replacement;
    }
    else if (replacement)
    {
        originalColour = f.colour;
        replacedParams = params;
        params->Set(NVSDK_NGX_Parameter_Color, replacement);
    }
    return true;
}

bool Before(ID3D12GraphicsCommandList* cmd, NVSDK_NGX_Parameter* params, ID3D12CommandQueue* q)
{
    return Run(cmd, params, q, false, nullptr);
}

bool After(ID3D12GraphicsCommandList* cmd, NVSDK_NGX_Parameter* params, ID3D12CommandQueue* q,
           ID3D12Resource** outResult)
{
    return Run(cmd, params, q, true, outResult);
}
bool HasReplacement(NVSDK_NGX_Parameter* params) { return params && replacedParams == params && originalColour; }
void Restore(NVSDK_NGX_Parameter* params)
{
    if (params && replacedParams == params)
    {
        params->Set(NVSDK_NGX_Parameter_Color, originalColour);
        replacedParams = nullptr;
        originalColour = nullptr;
    }
}
void InvalidateHistory()
{
    DlssNr::Status222::monitor.Clear();
    historyBreak.store(true);
    if (auto b = backend.load())
    {
        b->InvalidateHistory();
        stabilizer->Invalidate();
        boil->Invalidate();
        person->Invalidate();
    }
}
std::string PersonStatus()
{
    std::string text;
    if (backend.load() && PersonRunning())
        text = person->Status();
    const std::string worker = DlssNr::Person::Worker().Status();
    return text.empty() ? worker : text + " | " + worker;
}
void TraceContextRelease(unsigned int handle, bool after)
{
    if (auto b = backend.load())
        b->TraceBoundary(std::string(after ? "after" : "before") +
                         " SR context release handle=" + std::to_string(handle));
}
float NeuralMs() { return neuralMsNow.load(); }
bool ContinuityRecent()
{
    const auto stamp = lastContinuity217.load(std::memory_order_relaxed);
    return stamp && GetTickCount64() - stamp < 1000;
}

float NeuralMsLast() { return GetTickCount64() - neuralAt.load() < 1000 ? neuralMsLast.load() : 0.f; }
void ReportNeuralMs(float ms)
{
    const float shown = neuralMsNow.load();
    neuralMsNow = shown > 0 ? shown * .9f + ms * .1f : ms;
    neuralMsLast = ms;
    neuralAt = GetTickCount64();
    static std::atomic<bool> logged { false };
    if (!logged.exchange(true))
        LOG_INFO("Final-image NR: first GPU time of the model, {:.2f} ms", ms);
    std::lock_guard guard(runtimeLabelMutex);
    if (runtimeLabel.empty() && DlssNr::Backend::ActiveKindFromConfig() == DlssNr::Backend::Kind::Mochizuki)
        runtimeLabel = "mochizuki";
}
std::string NeuralRuntime()
{
    std::lock_guard guard(runtimeLabelMutex);
    return runtimeLabel;
}
bool GraphicsRestartNeeded(UINT activePasses)
{
    if (auto b = backend.load())
        return b->GraphicsRestartNeeded(activePasses);
    return false;
}

bool StandDownIfTripped()
{
    // One job the GPU held for seconds is the warning before the one that locks the PC (StallWatch.h):
    // NR switches off for this session without touching the INI, and the menu says why. Switched on
    // again (menu or the NR key), it starts with a fresh watch.
    auto& stall = stallwatch::Watch::Get();
    stall.limitMs.store(static_cast<UINT64>(std::max(0, Config::Instance()->AmdStallStandDownMs.value_or_default())));
    std::lock_guard lock(standDownMutex);
    const UINT64 held = stall.Tripped();
    if (!held)
    {
        standDown.clear();
        return false;
    }
    char seconds[16];
    std::snprintf(seconds, sizeof(seconds), "%.1f", static_cast<double>(held) / 1000.0);
    const std::string over = VramOverBudget(backendAdapter);
    standDown = std::string("Turned off: the GPU held one NR job for ") + seconds + " s" +
                (over.empty() ? std::string() : "; VRAM was over budget (" + over + ")") +
                ", the warning before a freeze that can lock the PC. Turn NR on again to retry. "
                "AmdStallStandDownMs=0 turns this check off.";
    LOG_WARN("AMD neural: source=gpu-stall enabled=false held_ms={} {}", held, standDown);
    Message(standDown.c_str());
    stall.Clear();
    Config::Instance()->DlssNrEnabled.set_volatile_value(false);
    historyBreak.store(true);
    return true;
}

std::string StandDownNote()
{
    std::lock_guard lock(standDownMutex);
    return standDown;
}

std::string Status()
{
    // The final image's status only while it is the path that runs: Mochizuki, no upscaler, or
    // mochizuki's Present placement.
    if ((AmdPresentExperimental::IsTarget() && !State::Instance().currentFeature &&
         DlssNr::Backend::PresentRuntimeSupported()) ||
        DlssNr::Backend::MochizukiPlacementNow() == DlssNr::Backend::MochizukiPlace::Present)
        return AmdPresentExperimental::Status();
    {
        std::lock_guard l(messageMutex);
        if (!message.empty())
            return message;
    }
    if (auto b = backend.load())
        return b->Status();
    return "AMD pre-SR: idle";
}
void Note(const std::string& text) { Message(text.c_str()); }
std::string RuntimeStatus()
{
    if (auto b = backend.load())
        return b->RuntimeStatus();
    return {};
}
} // namespace DlssNr::AmdBridge

// Called by OptiScalerDx9Host before the first frame of a same-size D3D9 Reset.
extern "C" __declspec(dllexport) void OptiScalerDx9ResetHistory()
{
    AmdPresentExperimental::resetHistoryDx9.store(true, std::memory_order_release);
}
