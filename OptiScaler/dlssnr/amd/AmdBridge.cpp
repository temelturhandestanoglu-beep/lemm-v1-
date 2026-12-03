#include "pch.h"
#include <menu/LemmylevniTranslation.h>
#include "AmdBridge.h"
#include "AwaitingListTracker.h"
#include "RetainedQueue.h"
#include <diagnostics/NrFrameDiagnostics.h>
#include <diagnostics/NrCompletionLedger.h>
#include <thread>
#include "../submission/SubmissionTls.h"
#include "AmdPreSr.h"
#include "StallWatch.h"
#include "../LemmyLutDx12.h"
#include "ResidualStabilizer.h"
#include "Foveation.h"
#include "PresentExperimental.h"
#include "PreSrGameSubmission.h"
#include "../person/PersonPartition.h"
#include "../backend/LmxxfBackend.h"
#include "../backend/mochizuki_runtime/MochizukiMemoryStatus.h"
#include "../backend/DanielNrBackend.h"
#include "../backend/DanielFastFrame.h"
#include <framegen/nvngx/DanielRuntime.h>
#include <framegen/nvngx/DanielRuntimeGpu.h>
#include "../backend/Selector.h"
#include "../backend/LmxxfEvaluateCut.h"
#include "../backend/LmxxfGenerationObserver.h"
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
#include <unordered_set>

namespace DlssNr::AmdBridge
{
namespace
{
// Why NR was switched off by the stall watch, until it is switched on again.
std::mutex standDownMutex;
std::string standDown;
std::atomic<DlssNr::Backend::Host*> backend { nullptr };
std::atomic<DlssNr::Backend::LmxxfBackend*> mochiBackend{nullptr};
// The pending facade is permanent, but its warning is eligible only for this selected generation.
std::atomic<std::uint64_t> mochiPreparingRequest{0};
std::atomic<DlssNr::Backend::DanielNrBackend*> danielBackend{nullptr};
DlssNr::Backend::Live::Owner nrOwner;
unsigned int nrSourceHandle=0;
std::uint64_t nrSourceGeneration=1,nrRetirementEpoch=0;
bool nrRetirementPending=false;
bool nrFirstFramePending=false;
// COM identity and adapter of the device the backend was built on (guarded by initMutex). The backend lives for
// the process, so this reference is never released either.
IUnknown* backendDevice = nullptr;
Microsoft::WRL::ComPtr<ID3D12CommandQueue> danielBackendQueue;
LUID backendAdapter {};
using ExecuteFn = void(STDMETHODCALLTYPE*)(ID3D12CommandQueue*, UINT, ID3D12CommandList* const*);
using ExitFn = void(NTAPI*)(LONG);
ExecuteFn executeOriginal = nullptr;
std::atomic_bool amdNotifications{false};
ExitFn exitOriginal = nullptr;
bool submissionHookReady = false; // guarded by initMutex
std::string message = "AMD pre-SR: waiting for an upscaler frame";
std::mutex messageMutex;
std::mutex initMutex;
std::mutex observedMutex;
std::unordered_set<ID3D12CommandList*> observedLists;
void Message(const char* s)
{
    std::lock_guard l(messageMutex);
    if (*s && message != s)
    {
        std::ofstream log(Util::DllPath().parent_path() / L"amd_bridge.log", std::ios::app);
        log << GetTickCount64() << " thread=" << GetCurrentThreadId() << " " << s << '\n';
    }
    message = s;
}
// Diagnostics: always written (Message keeps only changes of its one line).
void Diag(const std::string& s)
{
    if (s.empty())
        return;
    std::lock_guard l(messageMutex);
    std::ofstream log(Util::DllPath().parent_path() / L"amd_bridge.log", std::ios::app);
    log << GetTickCount64() << " thread=" << GetCurrentThreadId() << " " << s << '\n';
}
namespace NrDiag = Lemmylevni::NrDiagnostics;
// The pinned worker outlives CRT static destruction; retain its bounded storage.
NrDiag::BoundedEvents<>& frameEvents = *new NrDiag::BoundedEvents<>;
std::atomic<uint64_t> diagnosticFrame {0};
void FrameDiagnosticWorker()
{
    for (;;)
    {
        Sleep(1000);
        try
        {
            // Producers never take messageMutex or touch the filesystem.
            std::string batch;
            frameEvents.Drain([&](const NrDiag::Event& event) { batch += NrDiag::Format(event) + "\n"; });
            if (batch.empty()) continue;
            batch += "NR_FRAME suppressed_enqueue_total=" + std::to_string(frameEvents.Dropped()) + "\n";
            // A separate sink avoids introducing worker disk-I/O contention
            // with the legacy Message/Diag mutex used by rendering.
            NrDiag::AppendBounded(Util::DllPath().parent_path() / L"amd_nr_frames.log", batch);
        }
        catch (...) {} // Diagnostics cannot escape into rendering or terminate the process.
    }
}
void PublishFrameDiagnostic(const NrDiag::Event& event,bool observedDefer=false) noexcept
{
    using R=NrDiag::Reason;
    switch(event.reason){
    case R::Warming:case R::Settling:case R::SlotsUnavailable:case R::InvalidInput:case R::EpochChanged:
    case R::ProofUnavailable:case R::RecordFailed:case R::SubmissionFailed:case R::ForeignDevice:
    case R::SubmissionUnavailable:case R::ResultUnavailable:{
        LmvEvidence::Details d{};d.valid=d.Phase|d.Detail;d.phase=unsigned(event.phase);d.detail=unsigned(event.reason);
        const bool deferred=observedDefer || event.reason==R::Warming || event.reason==R::Settling || event.reason==R::SlotsUnavailable;
        LmvEvidence::Decision(LmvEvidence::Site::NrTypedDecision,event.evidence,d,deferred?LmvEvidence::Outcome::Deferred:LmvEvidence::Outcome::Failed);
        break;}
    default:break;
    }
    try
    {
        static std::atomic_flag started = ATOMIC_FLAG_INIT;
        // Concurrent producers never wait for the first worker's startup.
        if (!started.test_and_set(std::memory_order_relaxed)) {
            HMODULE self = nullptr;
            if (GetModuleHandleExW(GET_MODULE_HANDLE_EX_FLAG_FROM_ADDRESS | GET_MODULE_HANDLE_EX_FLAG_PIN,
                                  reinterpret_cast<LPCWSTR>(&FrameDiagnosticWorker), &self))
                std::thread(FrameDiagnosticWorker).detach();
        }
        frameEvents.TryPush(event, GetTickCount64());
    }
    catch (...) {}
}
struct FrameDiagnosticScope
{
    NrDiag::Event event;
    bool observedDefer=false;
    ~FrameDiagnosticScope() { PublishFrameDiagnostic(event,observedDefer); }
};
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
std::uint64_t nrInputSession=0;
uint64_t danielQueueObservationSerial = 0; // guarded by frameMutex
NrDiag::CompletionLedger<> completionLedger; // guarded by frameMutex
// Guarded by frameMutex. A skipped explicit input must reset the next admitted
// runtime job; an older pending callback cannot acknowledge a newer gap.
uint64_t stageHistoryGap = 0, stageHistoryAcceptedGap = 0;

// Dynamic NR resolution. The controller is stepped under frameMutex; the menu reads the atomics,
// which stay zero while it is off.

// GPU time of everything Record puts on the game's list: the input copies, the wait for the model
// and the applied result, every pass together. Used under frameMutex; the menu reads neuralMsNow.
std::unique_ptr<GpuTime_Dx12> neuralTimer;
// Process-lifetime ownership; publication precedes the backend pointer.
std::atomic<LemmyLut::Dx12*> postLut {nullptr};
std::atomic<AmdPreSr::Foveation::Passes*> foveation {nullptr};
std::atomic<AmdPreSr::PreSrSubmission::GameSubmissions*> preSrSubmissions {nullptr};
AmdPresentExperimental::ResidualContinuity preSrHistory;
AmdPreSr::DanielOutput::Continuity danielPreSrHistory;
uint64_t danielPreSrCookie=0;
ID3D12Resource* preSrHistorySource=nullptr;
ID3D12Resource* preSrHistoryDepth=nullptr;
uint64_t preSrEpoch=1,preSrHistorySerial=0;
AmdPreSr::Foveation::Grid lastFoveationGrid{};
float lastFoveationJitterX=0, lastFoveationJitterY=0;
uint64_t lastFoveationSerial=0;
bool haveFoveationJitter=false;
std::atomic<float> neuralMsNow { 0 };
// The last reading as it was, and when, for the FPS overlay's line and graph; and the runtime the
// backend was built for, named once (the overlay draws every frame).
std::atomic<float> neuralMsLast { 0 };
std::atomic<UINT64> neuralAt { 0 };
std::mutex runtimeLabelMutex;
std::string runtimeLabel;

// The residual stabilizer between the runtime and SR (pre-SR, Mochizuki), made with the backend; the
// last Run it filtered and when. Used under frameMutex, except Invalidate.
std::unique_ptr<AmdPreSr::ResidualStabilizer> stabilizer;
bool stabilizerFailed = false;
// Person protection (NrPersonPartition) between the runtime and the stabilizer, lmxxf and mochizuki before SR, made
// with the backend; the last Run it composed and when. Record and Idle under frameMutex; Submitted on the submitting
// thread.
std::unique_ptr<DlssNr::Person::Partition> person;

thread_local uint64_t submitOrdinal = 0; // Monotonic per-thread submission counter.

class ConfirmedQueueHolder : public AmdPreSr::RetainedQueue<ID3D12CommandQueue>
{
  public:
    bool Matches(ID3D12CommandQueue* q) const
    {
        if (Holds(q)) return true;
        auto reference = Borrow();
        auto* queue = reference.Get();
        if (!queue || !q || queue == q)
            return queue == q;
        IUnknown* id1 = nullptr;
        IUnknown* id2 = nullptr;
        queue->QueryInterface(IID_IUnknown, reinterpret_cast<void**>(&id1));
        q->QueryInterface(IID_IUnknown, reinterpret_cast<void**>(&id2));
        const bool same = id1 && id2 && id1 == id2;
        if (id1) id1->Release();
        if (id2) id2->Release();
        return same;
    }
};

static ConfirmedQueueHolder s_confirmedRenderQueue;
static AwaitingListTracker s_awaitingTracker;

void SetConfirmedRenderQueueInternal(ID3D12CommandQueue* q) { s_confirmedRenderQueue.Set(q); }

// The between slot supplies execution evidence for this exact game recording.
// The newest confirmed queue wins even if this recording matched its original hint.
void ObserveDanielNativeQueue(ID3D12CommandQueue* queue, uint64_t epoch, uint64_t serial)
{
    if (!queue || epoch != preSrEpoch || serial <= danielQueueObservationSerial ||
        nrOwner.Active() != DlssNr::Backend::Kind::Daniel)
        return;
    if (!s_confirmedRenderQueue.Matches(queue))
    {
        Microsoft::WRL::ComPtr<IUnknown> device;
        if (queue->GetDesc().Type != D3D12_COMMAND_LIST_TYPE_DIRECT ||
            FAILED(queue->GetDevice(IID_PPV_ARGS(&device))) || !device.Get() || device.Get() != backendDevice)
            return;
        s_confirmedRenderQueue.Set(queue);
        LOG_INFO("Daniel NR: observed replacement pre-SR queue {:p} on the current source; next frame may rebind",
                 static_cast<void*>(queue));
    }
    danielQueueObservationSerial = serial;
}

// frameMutex protects source ownership. Closing a source cancels new optional
// work, but callbacks and retained inputs still belong to their original facade.
void PollNrRetirement()
{
    DlssNr::Backend::MochizukiFrameOwnerScope mochiOwnerScope(nrOwner,nrRetirementPending);
    if(!nrRetirementPending || nrOwner.Epoch()!=nrRetirementEpoch)return;
    auto* pool=preSrSubmissions.load();auto* mochi=mochiBackend.load();auto* daniel=danielBackend.load();
    if((pool&&!pool->Quiescent()) || (mochi&&!mochi->Quiescent()) || (daniel&&!daniel->Quiescent()))return;
    if((daniel && !daniel->RetireGeneration()) || (mochi && !mochi->RetireGeneration()))return;
    DanielRuntime::SetNrDemand(reinterpret_cast<std::uintptr_t>(&nrOwner),nrRetirementEpoch,false);
    nrRetirementPending=false;
}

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
    if(auto host=mochiBackend.load())host->Submitting(q,n,c);
    if(auto host=danielBackend.load())host->Submitting(q,n,c);
    // Execute every game list exactly once. Private runtime Notify callbacks
    // publish HIP jobs afterwards and have their internal ECL call neutralized.
    // When lmxxf submission expand is armed, unwrap CommandListProxy (between = HIP slot).
    // Expand runs for every ExecuteBatch when ExpandEnabled ? independent of PendingListIndex
    // (isolation of a private neural list).
    static const DlssNr::Submission::Hooks::BatchNotifications lifetime {
        [](ID3D12CommandQueue* queue,UINT count,ID3D12CommandList* const* lists) {
            if(auto pool=preSrSubmissions.load(std::memory_order_acquire))pool->Submitting(queue,count,lists);
        },
        [](ID3D12CommandQueue* queue,UINT count,ID3D12CommandList* const* lists) {
            // A notification failure must not unwind an already executed game
            // batch. Unconfirmed/poisoned leases remain unavailable for reuse.
            try {if(auto pool=preSrSubmissions.load(std::memory_order_acquire))pool->Submitted(queue,count,lists);} catch(...) {}
            try {if(auto host=mochiBackend.load())host->Submitted(queue,count,lists);} catch(...) {}
            try {if(auto host=danielBackend.load())host->Submitted(queue,count,lists);} catch(...) {}
        }
    };
    if (DlssNr::Submission::Hooks::ExpandEnabled())
    {
        // Past the exit hook nothing is enqueued between a list's halves; both still run, in order.
        const auto between =
            Exiting() ? DlssNr::Submission::Hooks::BetweenState {} : DlssNr::Submission::Hooks::GetBetween();
        DlssNr::Submission::Hooks::ExecuteExpanded(q, n, c, between.fn, between.ctx, executeOriginal, &lifetime);
    }
    else {
        std::lock_guard submitLock(DlssNr::Submission::Hooks::g_executeMu);
        lifetime.before(q,n,c);
        DlssNr::Submission::Hooks::LogicalUseSubmission103 submission(q,n,c);
        Dx12SceneDepth::PhysicalExecute(q,n,c,executeOriginal);
        submission.Complete();
        lifetime.after(q,n,c);
    }
    if (auto lut = postLut.load(std::memory_order_acquire)) lut->Submitted(q, n, c);
    // The actual expanded producer/network/consumer submission has completed on
    // the CPU; its queue fence, not a frame count, owns the warp resources.
    if (auto pass = foveation.load(std::memory_order_acquire)) pass->Submitted(q, n, c);
    // Published before the backend: a capture person protection recorded on one of these lists reads back after this.
    if (b && person)
        person->Submitted(q, n, c);
    {
        std::unique_lock frame(frameMutex,std::try_to_lock);
        if(frame)PollNrRetirement();
    }
    {
        std::lock_guard guard(observedMutex);
        if (observedLists.size() > 256)
            observedLists.clear();
        for (UINT i = 0; i < n; ++i)
            observedLists.insert(c[i]);
    }

}
void STDMETHODCALLTYPE Execute(ID3D12CommandQueue* q, UINT n, ID3D12CommandList* const* c)
{
    if (DlssNr::Submission::PhysicalSubmissionScope104::Contains(q,n,c) || Dx12SceneDepth::forwardingNative || Dx12SceneDepth::internalDepth || (!amdNotifications.load() && !DlssNr::Submission::Hooks::ExpandEnabled())) {
        Dx12SceneDepth::PhysicalExecute(q,n,c,executeOriginal);
        return;
    }
    int index=-1;
    for(auto* host:{static_cast<DlssNr::Backend::Host*>(mochiBackend.load()),
                    static_cast<DlssNr::Backend::Host*>(danielBackend.load())})if(host){
        const auto pending=host->PendingListIndex(n,c);
        if(pending>=0 && (index<0 || pending<index))index=pending;
    }
    if (n > 1 && index >= 0)
    {
        // Separate Execute calls establish an execution boundary around the
        // interop list. Preserve list order and execute each list exactly once.
        // Once: Run clears the message every frame, so a note set every frame was a line each frame (29 MB of
        // amd_bridge.log in one Cyberpunk report).
        static std::atomic<bool> noted { false };
        if (!noted.exchange(true))
            Message("AMD isolated neural command list from a render batch");
        if (index)
            ExecuteBatch(q, static_cast<UINT>(index), c);
        ExecuteBatch(q, 1, c + index);
        auto remaining = n - static_cast<UINT>(index) - 1;
        if (remaining)
            ExecuteBatch(q, remaining, c + index + 1);
        return;
    }
    ExecuteBatch(q, n, c);
}
void NTAPI Exit(LONG code)
{
    DlssNr::Idle::processTerminating.store(true);
    // The game's other threads still run until exitOriginal terminates them. From here on Run passes the
    // original colour through and nothing new enters the runtime; the backend decides what it can tear down.
    DlssNr::Backend::LmxxfCut::g_exiting.store(true, std::memory_order_release);
    s_confirmedRenderQueue.Clear();
    s_awaitingTracker.Clear();
    if(auto host=mochiBackend.load())host->OnProcessExit();
    if(auto host=danielBackend.load())host->OnProcessExit();
    exitOriginal(code);
}
// Caller holds initMutex. Install once, before any proxy can escape into game submission.
bool InstallSubmissionHook(ID3D12Device* device, ID3D12CommandQueue* q, bool depthOnly=false)
{
    if(!depthOnly) amdNotifications=true;
    if (submissionHookReady)
        return Dx12SceneDepth::NativeQueue(q);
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
    else return false; // An unproven proxy implementation cannot be used as a native trampoline.
    auto* nativeTarget=reinterpret_cast<void*>(executeOriginal);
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
    Dx12SceneDepth::amdQueueHook.Bind(nativeTarget,executeOriginal,true);
    submissionHookReady = true;
    return Dx12SceneDepth::NativeQueue(q);
}
std::filesystem::path Directory() { return Util::DllPath().parent_path(); }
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
bool Exiting() { return DlssNr::Backend::LmxxfCut::g_exiting.load(std::memory_order_acquire); }
void UpdateConfirmedRenderQueue(ID3D12CommandQueue* q) { SetConfirmedRenderQueueInternal(q); }
bool EnsureSubmissionHook(ID3D12CommandQueue* q,bool depthOnly)
{
    if (!q)
        return false;
    std::lock_guard lock(initMutex);
    if(!depthOnly) amdNotifications=true;
    if (submissionHookReady) return Dx12SceneDepth::NativeQueue(q);
    ID3D12Device* device = nullptr;
    if (FAILED(q->GetDevice(IID_PPV_ARGS(&device))))
        return false;
    const bool ready = InstallSubmissionHook(device, q, depthOnly);
    device->Release();
    return ready;
}
AmdPreSr::Settings SettingsFromConfig(const Config& cfg, float modelScale)
{
    // Model, pass, encoding and image controls belong to MochizukiNrSetControls.
    // This common host structure carries only the pre-SR frame contract.
    AmdPreSr::Settings settings {};
    settings.modelScale = modelScale;
    settings.passes = std::clamp(cfg.MochizukiRenoPasses.value_or_default(), 1u,
                                cfg.MochizukiRenoUnlockPasses.value_or_default() ? 30u : 4u);
    return settings;
}

std::filesystem::path LibraryFolder()
{
    // Before DllMain resolves OptiDllPath (the INI's first read) the default stands in for it.
    if (Config::Instance()->MainDllPath.has_value())
    {
        std::filesystem::path folder(Config::Instance()->MainDllPath.value());
        return folder.is_relative() ? Directory() / folder : folder;
    }
    return Directory() / L"OptiScaler";
}





bool HasFiles()
{
    // Proxy loading can precede Util::DllPath initialization. Do not cache absence.
    std::error_code ec;
    return backend.load() || DanielRuntime::NrReady() ||
           std::filesystem::is_regular_file(Directory() / L"MochizukiNrRuntime.dll", ec);
}

// The game recording contains only its replay-safe source copy. Public host
// dispatch and every private consumer are deferred to the real between slot,
// and are recorded on lists owned by this product exactly once.
static bool RunDanielOwned(DlssNr::Backend::DanielNrBackend* runtime,ID3D12GraphicsCommandList* game,
    NVSDK_NGX_Parameter* params,ID3D12CommandQueue* queue,const AmdPreSr::Frame& frame,
    const AmdPreSr::Settings& settings,bool afterUpscale,ID3D12Resource** outResult,
    const ExplicitStage* stage,NrDiag::Event& event,bool sourceFlagsKnown,UINT flags,bool jitteredMotion,uint64_t stageGap,
    bool learnNativeQueue)
{
    using Microsoft::WRL::ComPtr;
    if (!runtime || !queue || !DanielRuntime::NrReady()) {event.reason=NrDiag::Reason::RuntimeUnavailable;return true;}
    if (DlssNr::Backend::LmxxfCut::HasPendingWork(game)) {
        ++stageHistoryGap;event.reason=NrDiag::Reason::DuplicateStage;return true;
    }
    ComPtr<IUnknown> actualId,boundId;
    queue->QueryInterface(IID_PPV_ARGS(&actualId));
    if(danielBackendQueue)danielBackendQueue->QueryInterface(IID_PPV_ARGS(&boundId));
    if(!actualId || !boundId) {event.reason=NrDiag::Reason::QueueUnavailable;return true;}
    if(actualId!=boundId) {
        // A deferred old game callback owns no vendor recording yet; it can
        // only retain its original fallback once this instance is stopped.
        if(!runtime->Rebind(queue)) {event.reason=NrDiag::Reason::SubmissionUnavailable;return true;}
        danielBackendQueue=queue;
        danielPreSrCookie=0;danielPreSrHistory={};++preSrEpoch;
        person->Invalidate();stabilizer->Invalidate();
    }
    const auto& cfg=*Config::Instance();
    const auto personSettings=DlssNr::Person::Settings{cfg.NrPersonStrength.value_or_default(),
        cfg.NrPersonDetailGain.value_or_default(),cfg.NrPersonDebugMask.value_or_default()}.Bounded();
    const bool personWanted=cfg.NrPersonPartition.value_or_default()&&!afterUpscale&&personSettings.ChangesSinglePass();
    const int personModel=std::clamp(cfg.NrPersonModel.value_or_default(),0,2);
    const unsigned faceSize=DlssNr::Person::Face::BoundedSize(cfg.NrFaceInputSize.value_or_default());
    const bool personReady=DlssNr::Person::Prepare(personWanted,Directory(),personModel,faceSize);
    const float strength=std::clamp(cfg.MochizukiStabilizerStrength.value_or_default(),0.f,1.f);
    const float threshold=std::clamp(cfg.MochizukiStabilizerThreshold.value_or_default(),.5f,8.f);
    const bool sourceSdr=sourceFlagsKnown && !(flags&NVSDK_NGX_DLSS_Feature_Flags_IsHDR);
    // An SDR flag does not establish the transfer function of an untagged
    // UNORM or float source. The typed sRGB format provides that evidence.
    const bool encodedSdr = DlssNr::Backend::DanielFast::EncodedNgxInput(sourceSdr, frame.colour->GetDesc().Format);
    namespace Fov=AmdPreSr::Foveation;
    const int foveationMode=cfg.NrFoveation.value_or_default();
    const auto api=State::Instance().api;
    const auto transport=api==API::DX11?DlssNr::LegacyFrame::Transport::Dx11:
        api==API::DX12?DlssNr::LegacyFrame::Transport::Dx12:DlssNr::LegacyFrame::Transport::Unknown;
    const bool foveationSupported=!afterUpscale&&!personWanted&&Fov::Supported(transport,"exact");
    const auto requestedGrid=Fov::MakeGrid(frame.width,frame.height,Fov::Preset(foveationMode));
    auto* foveationPass=foveation.load(std::memory_order_acquire);
    const bool useFoveation=!nrFirstFramePending&&foveationSupported&&requestedGrid.Active()&&foveationPass;
    struct HostSettings {
        DlssNr::Person::Settings person;float strength,threshold;int mode,model;unsigned face;
        bool personWanted,sourceSdr;
        bool operator==(const HostSettings&)const=default;
    };
    const HostSettings hostSettings{personSettings,strength,threshold,foveationMode,personModel,faceSize,personWanted,sourceSdr};
    static std::optional<HostSettings> previous;
    if(!previous || *previous!=hostSettings) {
        previous=hostSettings;++preSrEpoch;danielPreSrHistory={};person->Invalidate();stabilizer->Invalidate();
        event.reset|=NrDiag::Reset::HostSettings;
    }
    auto* pool=preSrSubmissions.load(std::memory_order_acquire);
    AmdPreSr::PreSrSubmission::GameSubmissions::Slot* slot=nullptr;
    try {
        if(pool)slot=pool->Reserve(game,frame,[](ID3D12CommandList* list){
            if(auto lut=postLut.load(std::memory_order_acquire))lut->Reset(list,true);
            if(auto pass=foveation.load(std::memory_order_acquire))pass->Reset(list,true);
            if(person)person->CancelRecorded(list);
        });
        if(!slot) {event.reason=NrDiag::Reason::SlotsUnavailable;danielPreSrHistory={};return true;}
        pool->Initialize(*slot,game,frame);
        if(stage){slot->stage=*stage;slot->stageDestination=stage->destination;}
        if(DlssNr::Backend::LmxxfCut::TrySplitAtEvaluate(game)!=S_OK) {
            event.reason=NrDiag::Reason::HookUnavailable;danielPreSrHistory={};return true;
        }
    } catch(const std::exception& e) {
        event.reason=NrDiag::Reason::RecordFailed;Message(e.what());danielPreSrHistory={};return true;
    }
    const auto serial=runSerial,epoch=preSrEpoch,inputAt=GetTickCount64();
    const auto inputDiagnostic=event;
    const auto capturedRequest=DlssNr::Backend::RequestedSelection();
    const ComPtr<ID3D12CommandQueue> expectedQueue=danielBackendQueue;
    const auto mask=DlssNr::Person::Worker().Latest();
    auto submit=[=](ID3D12CommandQueue* actualQueue) {
        LmvEvidence::Context callbackEvidence(inputDiagnostic.evidence);
        std::lock_guard frameGuard(frameMutex);
        if(learnNativeQueue)ObserveDanielNativeQueue(actualQueue,epoch,serial);
        FrameDiagnosticScope diagnostic;diagnostic.event=inputDiagnostic;
        auto& observed=diagnostic.event;observed.phase=NrDiag::Phase::Submit;observed.reason=NrDiag::Reason::SubmissionUnavailable;
        if(!LmvEvidence::SameRequest(capturedRequest,DlssNr::Backend::RequestedSelection()) ||
           !LmvEvidence::Equal(LmvEvidence::Site::PreSrSubmitDecision,LmvEvidence::ReceiptCheck::SessionEpoch,epoch,preSrEpoch) ||
           !LmvEvidence::Equal(LmvEvidence::Site::PreSrSubmitDecision,LmvEvidence::ReceiptCheck::OwnerEpoch,frame.nrEpoch,nrOwner.Epoch()) ||
           !LmvEvidence::Eligible(LmvEvidence::Site::PreSrSubmitDecision,LmvEvidence::ReceiptCheck::Draining,!nrOwner.Draining()) ||
           !LmvEvidence::Eligible(LmvEvidence::Site::PreSrSubmitDecision,LmvEvidence::ReceiptCheck::PoolBegin,pool->Begin(*slot,actualQueue),LmvEvidence::Object(actualQueue))) {danielPreSrHistory={};return;}
        auto* producer=slot->list[0].Get();auto* effects=slot->list[2].Get();
        AmdPreSr::DanielOutput::UnsubmittedRecording<DlssNr::Backend::DanielNrBackend,ID3D12GraphicsCommandList>
            recording{runtime,producer};
        bool accepted=false,executed=false;
        struct FallbackGuard {std::function<void()> finish;~FallbackGuard(){finish();}} fallback{[&]{
            if(accepted&&executed)return;
            danielPreSrHistory={};runtime->InvalidateHistory();person->Invalidate();stabilizer->Invalidate();
            if(!recording.escaped)person->CancelRecorded(effects);
        }};
        Fov::RecordScope foveationScope{useFoveation?foveationPass:nullptr,[&]{return effects;}};
        try {
            auto input=frame;
            // Recording order may differ from execution order. Only adjacent
            // admitted source frames can share the vendor's temporal history.
            input.reset=input.reset || preSrHistorySerial+1!=serial || !danielPreSrHistory.accepted.Valid(reinterpret_cast<uintptr_t>(runtime));
            if(useFoveation) {
                input=foveationPass->Warp(producer,input,requestedGrid);
            } else if(foveationPass)foveationPass->Idle();
            const bool warped=input.colour!=frame.colour;
            input.identity=frame.identity;input.nrEpoch=frame.nrEpoch;
            const auto preparation=runtime->PrepareAsync(input,input.nrEpoch);
            if(preparation!=DlssNr::Backend::Live::Preparation::Ready){
                static uint64_t lastPreparationLog=0; // frameMutex
                const auto now=GetTickCount64();
                if(!lastPreparationLog || now-lastPreparationLog>=2000){
                    lastPreparationLog=now;
                    LOG_INFO("Daniel NR pre-SR hazırlık bekleniyor: girişSırası={} kaynakNesli={} sonuç={} durum={}",
                             serial,epoch,preparation==DlssNr::Backend::Live::Preparation::Deferred?"ertelendi":"başarısız",
                             runtime->RuntimeStatus());
                }
                // Status formatting can throw, so only mark the completed deferred exit.
                diagnostic.observedDefer=preparation==DlssNr::Backend::Live::Preparation::Deferred;
                return;
            }
            input.danielEncodedSdr = encodedSdr;
            auto* result=runtime->RecordOwned(producer,input,settings);
            const auto receipt=runtime->LastReceipt();
            const bool discard=runtime->MustDiscard(producer);
            if(receipt.failed || discard) {
                static uint64_t lastFailureLog=0; // frameMutex
                const auto now=GetTickCount64();
                if(!lastFailureLog || now-lastFailureLog>=2000) {
                    lastFailureLog=now;
                    LOG_WARN("Daniel NR pre-SR kayıt hatası: girişSırası={} kaynakNesli={} listeAtılmalı={} {}",
                             serial,epoch,discard,receipt.DiagnosticText().text);
                }
            }
            else if(!result) {
                static uint64_t lastDeferredLog=0; // frameMutex; normal fallback is not a recording error.
                const auto now=GetTickCount64();
                if(!lastDeferredLog || now-lastDeferredLog>=2000){
                    lastDeferredLog=now;
                    LOG_INFO("Daniel NR pre-SR çıktı bekleniyor: girişSırası={} kaynakNesli={} hostKaynakDeğişti={} {}",
                             serial,epoch,receipt.sourceSubstituted,receipt.DiagnosticText().text);
                }
            }
            if(discard) {
                observed.reason=NrDiag::Reason::RecordFailed;
                if(FAILED(producer->Close()))slot->state.lifetime.Poison();
                danielPreSrHistory={};person->Invalidate();stabilizer->Invalidate();
                return; // Scoped discard; the stable current-source copy survives.
            }
            const auto identity=AmdPreSr::DanielOutput::Identity(receipt,reinterpret_cast<uintptr_t>(runtime),epoch,
                danielPreSrCookie,reinterpret_cast<uintptr_t>(producer),reinterpret_cast<uintptr_t>(expectedQueue.Get()));
            if(receipt.cookie>danielPreSrCookie)danielPreSrCookie=receipt.cookie;
            slot->runtimeRecorded=receipt.cookie && receipt.copyRecorded && receipt.input.identity==input.identity &&
                receipt.listIdentity==reinterpret_cast<std::uintptr_t>(producer);
            slot->retained[4]=result;
            const auto recordedImage=reinterpret_cast<uintptr_t>(result);
            const auto recordedList=reinterpret_cast<uintptr_t>(producer);
            const auto recordedQueue=reinterpret_cast<uintptr_t>(expectedQueue.Get());
            accepted=result&&LmvEvidence::Eligible(LmvEvidence::Site::DanielPreSrReceipt,LmvEvidence::ReceiptCheck::Identity,
                identity.Valid(reinterpret_cast<uintptr_t>(runtime))) &&
                LmvEvidence::Eligible(LmvEvidence::Site::DanielPreSrReceipt,LmvEvidence::ReceiptCheck::Recorded,
                    receipt.RecordedOutput(input.identity,input.nrEpoch,recordedImage,recordedList,recordedQueue));
            if(accepted) {
                if(warped)result=foveationPass->Unwarp(effects,frame,result,producer);
                accepted=result!=nullptr;
            }
            const bool continuous=accepted&&preSrHistorySerial+1==serial&&preSrHistorySource==frame.colour&&
                preSrHistoryDepth==frame.depth&&danielPreSrHistory.CanBlend(identity,inputAt,
                    frame.depth&&frame.motion,!frame.depth||frame.reset);
            if(accepted) {
                if(personWanted&&personReady)
                    // The public API exposes only its final output. Person
                    // protection compares it with the real source, never an
                    // invented first neural pass.
                    result=person->Record(effects,frame,result,result,jitteredMotion,continuous,mask,personSettings);
                else person->Invalidate();
                if(strength>0&&!stabilizerFailed)
                    result=stabilizer->Record(effects,frame,result,continuous,strength,threshold);
                else stabilizer->Invalidate();
                if(auto lut=postLut.load(std::memory_order_acquire))
                    result=lut->Record(effects,result,frame.width,frame.height,sourceSdr);
                pool->Write(*slot,result,frame.width,frame.height);
            }
            foveationScope.Finish();
            if(!slot->runtimeRecorded) {
                observed.reason=receipt.failed?NrDiag::Reason::RecordFailed:NrDiag::Reason::ResultUnavailable;
                diagnostic.observedDefer=!receipt.failed && receipt.deferReason!=DlssNr::Backend::NrDeferReason::None;
                return;
            }
            if(FAILED(producer->Close()) || (accepted&&FAILED(effects->Close())))
                throw std::runtime_error("Daniel pre-SR owned list Close failed");
            ID3D12CommandList* lists[]{producer,effects};const UINT count=accepted?2u:1u;
            runtime->Submitting(actualQueue,count,lists);
            recording.escaped=true;
            executed=LmvEvidence::Boolean(LmvEvidence::Site::DanielBridgeExecute,[&]{return DanielRuntime::Gpu::ExecuteOwned(actualQueue,count,lists);},LmvEvidence::EvidenceClass::QueueSubmission);
            if(!executed) {runtime->SubmissionDeclined(producer);recording.escaped=false;observed.reason=NrDiag::Reason::SubmissionUnavailable;return;}
            // This fence follows BOTH the host producer and all image consumers.
            runtime->Submitted(actualQueue,count,lists);
            slot->effectsRecorded=accepted;
            accepted=accepted && LmvEvidence::Eligible(LmvEvidence::Site::DanielPreSrReceipt,LmvEvidence::ReceiptCheck::Submitted,
                runtime->LastReceipt().SubmittedOutput(input.identity,input.nrEpoch,recordedImage,recordedList,recordedQueue));
            if(foveationPass)foveationPass->Submitted(actualQueue,count,lists);
            if(accepted) {
                nrOwner.SubmittedOutput(input.nrEpoch,DlssNr::Backend::RequestedSelection());
                nrFirstFramePending=false;
                person->Submitted(actualQueue,count,lists);
                if(auto lut=postLut.load(std::memory_order_acquire))lut->Submitted(actualQueue,count,lists);
                danielPreSrHistory.Commit(identity,inputAt,true);
                preSrHistorySerial=serial;preSrHistorySource=frame.colour;preSrHistoryDepth=frame.depth;
                if(stageGap==stageHistoryGap)stageHistoryAcceptedGap=stageGap;
                observed.reason=NrDiag::Reason::PublicOutputRecorded;
            } else {observed.reason=NrDiag::Reason::ResultUnavailable;danielPreSrHistory={};runtime->InvalidateHistory();}
            Fov::Report report;report.context=reinterpret_cast<uintptr_t>(runtime);report.selectedProfile=foveationMode;
            report.pathSupported=foveationSupported;report.publicOutputRecorded=accepted;report.imageRecorded=accepted;
            report.atMs=Util::MillisecondsNow();
            if(useFoveation)report.pass=foveationPass->Status();
            else {report.pass.requestedGrid=requestedGrid;report.pass.grid=Fov::MakeGrid(frame.width,frame.height,Fov::Preset(0));
                report.pass.reason=foveationMode&&!foveationSupported?Fov::Reason::Unsupported:Fov::Reason::Off;}
            Fov::PublishedReport.Publish(report);
        } catch(const std::exception& e) {
            observed.reason=NrDiag::Reason::SubmissionFailed;Message(e.what());
            danielPreSrHistory={};person->Invalidate();stabilizer->Invalidate();
            if(!recording.escaped)person->CancelRecorded(effects);
        }
        if(!accepted || !executed) {danielPreSrHistory={};person->Invalidate();stabilizer->Invalidate();}
    };
    std::function<void(ID3D12CommandQueue*)> observeMismatch;
    if(learnNativeQueue)observeMismatch=[epoch,serial](ID3D12CommandQueue* actualQueue){
        std::lock_guard frameGuard(frameMutex);
        ObserveDanielNativeQueue(actualQueue,epoch,serial);
    };
    if(!DlssNr::Backend::LmxxfCut::SetPendingWork(game,expectedQueue.Get(),std::move(submit),std::move(observeMismatch))) {
        event.reason=NrDiag::Reason::SubmissionUnavailable;return true;
    }
    DlssNr::Backend::LmxxfCut::ArmBetweenSlot();
    event.reason=NrDiag::Reason::Prepared;
    if(stage || afterUpscale) {if(outResult)*outResult=slot->stable.Get();}
    else {originalColour=frame.colour;replacedParams=params;params->Set(NVSDK_NGX_Parameter_Color,slot->stable.Get());}
    return true;
}



static bool Run(ID3D12GraphicsCommandList* cmd, NVSDK_NGX_Parameter* params, ID3D12CommandQueue* q, bool afterUpscale,
                ID3D12Resource** outResult, const ExplicitStage* stage = nullptr)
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
    FrameDiagnosticScope diagnostic;
    auto& event = diagnostic.event;
    event.frame = diagnosticFrame.fetch_add(1, std::memory_order_relaxed) + 1;
    event.stream = reinterpret_cast<uintptr_t>(params);
    // Process exit has begun: the original colour goes to SR.
    if (Exiting()) { event.reason=NrDiag::Reason::Exiting; return true; }
    // This evaluate's colour is already the model's answer (DlssNrPreUpscale or DualFeature offering the pre-SR
    // seam a second time). Running again would only be refused, and would cost the model its history.
    if (!afterUpscale && HasReplacement(params)) { event.reason=NrDiag::Reason::AlreadyReplaced; return true; }
    // A single backend consumes one SR stream even if the engine rotates worker threads.
    // Serialize shared settling/identity state; thread-local replacement ownership stays unchanged.
    std::lock_guard frameGuard(frameMutex);
    // Count this real input even when duplicate private work is suppressed:
    // its source may have been rewritten. A pending earlier callback can still
    // commit its captured serial, but cannot erase this gap for later host
    // person/residual or foveation-jitter continuity.
    ++runSerial;
    if(stage)if(auto* pool=preSrSubmissions.load(std::memory_order_acquire))
        if(pool->HasStageRecording(cmd,*stage)) {++stageHistoryGap;event.reason=NrDiag::Reason::DuplicateStage;return true;}
    DlssNr::Backend::LmxxfProbe::CurrentEvidence() = {};
    DlssNr::Backend::MochizukiFrameOwnerScope mochiOwnerScope(nrOwner,nrRetirementPending);
    const auto rawRequest=DlssNr::Backend::RequestedSelection();
    auto requested = DlssNr::Backend::MochizukiFrameRequest(rawRequest);
    // The native handoff must retire an existing frame owner even when the
    // newly selected model's assets are not ready. Asset discovery is not a
    // completion signal and must not strand the old owner before its Off path.
    const bool nativeHandoff=rawRequest.kind==DlssNr::Backend::Kind::Mochizuki &&
        requested.kind==DlssNr::Backend::Kind::Off;
    if (!HasFiles() && !nativeHandoff) {
        mochiPreparingRequest.store(0, std::memory_order_release);
        event.reason=DlssNr::Backend::ActiveKindFromConfig()==DlssNr::Backend::Kind::Off
            ? NrDiag::Reason::Disabled : NrDiag::Reason::RuntimeUnavailable;
        return false;
    }
    auto active = nrOwner.Active();
    if(!Config::Instance()->NrProfile(requested.kind).enabled)requested.kind=DlssNr::Backend::Kind::Off;
    PollNrRetirement();
    // Off has no model/geometry preparation and must remain reachable while
    // resolution is unstable or the last source has stopped producing frames.
    if(requested.kind==DlssNr::Backend::Kind::Off){
        mochiPreparingRequest.store(0, std::memory_order_release);
        auto* pool=preSrSubmissions.load();auto* mochi=mochiBackend.load();auto* daniel=danielBackend.load();
        const bool settled=(!pool||pool->Quiescent()) && (!mochi||mochi->Quiescent()) && (!daniel||daniel->Quiescent());
        if(nrOwner.Advance(requested,settled,[](auto){return false;},[&](auto old){
            return old==DlssNr::Backend::Kind::Daniel?(!daniel || daniel->RetireGeneration()):
                                                      (!mochi || mochi->RetireGeneration());
        })){
            ++preSrEpoch;preSrHistory={};danielPreSrHistory={};danielPreSrCookie=0;
            backend.store(nullptr);nrFirstFramePending=false;
            DlssNr::Backend::ObserveSelection(reinterpret_cast<std::uintptr_t>(&nrOwner),DlssNr::Backend::Kind::Off);
        }
        if(settled){
            if(daniel)daniel->SetActive(false);if(mochi)mochi->SetLiveDemand(false);
            DanielRuntime::SetNrDemand(reinterpret_cast<std::uintptr_t>(&nrOwner),nrOwner.Epoch(),false);
        }
        DlssNr::Backend::ObserveSelection(reinterpret_cast<std::uintptr_t>(&nrOwner),nrOwner.Active(),!settled);
        event.reason=NrDiag::Reason::Disabled;return true;
    }
    if(active==DlssNr::Backend::Kind::Off && requested.kind==active){
        event.reason=NrDiag::Reason::Disabled;return true;
    }
    ID3D12Device* device = nullptr;
    if (!cmd || !params || FAILED(cmd->GetDevice(IID_PPV_ARGS(&device)))) {event.reason=NrDiag::Reason::InvalidInput;return true;}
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
        event.reason=NrDiag::Reason::NonAmd;
        device->Release();
        return false;
    }
    // A queue rotation may release the holder's old queue at any point. Keep
    // this borrowed reference alive through the final neuralTimer->ReadGpuTime(q).
    const bool learnNativeQueue = !q;
    auto confirmedReference = !q ? s_confirmedRenderQueue.Borrow()
                                : AmdPreSr::QueueReference<ID3D12CommandQueue>();
    ID3D12CommandQueue* confirmedQ = confirmedReference.Get();
    if (!q)
    {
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
                {
                    q = confirmedQ;
                }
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
        event.reason=NrDiag::Reason::QueueUnavailable;
        // Target list not yet observed on any execution queue.
        // Register cmd as awaiting observation, and bypass NR this frame (original Color to SR).
        amdNotifications=true;
        s_awaitingTracker.Add(cmd);
        std::lock_guard hookLock(initMutex);
        if (!submissionHookReady)
        {
            auto* fallback = reinterpret_cast<ID3D12CommandQueue*>(State::Instance().currentCommandQueue);
            if (fallback)
                InstallSubmissionHook(device, fallback);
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
    if (!backendDevice)
    {
        if (!InstallSubmissionHook(device, q))
        {
            device->Release();
            event.reason=NrDiag::Reason::HookUnavailable;
            return true;
        }
        if (DlssNr::Backend::SubmissionHooksWanted() && DlssNr::Submission::Hooks::IsArmed())
            DlssNr::Submission::Hooks::SetProxyWrap(true);
        device->QueryInterface(IID_IUnknown, reinterpret_cast<void**>(&backendDevice));
        backendAdapter = adapter;
        // Before the backend is published: InvalidateHistory reaches the stabilizer through it.
        preSrSubmissions.store(new AmdPreSr::PreSrSubmission::GameSubmissions(device),std::memory_order_release);
        stabilizer = std::make_unique<AmdPreSr::ResidualStabilizer>(device);
        person = std::make_unique<DlssNr::Person::Partition>(device);
        person->RequireSubmissionProof();
        postLut.store(new LemmyLut::Dx12(device), std::memory_order_release);
        foveation.store(new (std::nothrow) AmdPreSr::Foveation::Passes(device), std::memory_order_release);
        DlssNr::Submission::Hooks::g_onLutListRecycled.store([](ID3D12CommandList* list){LutListReset(list,true);},std::memory_order_release);
        neuralTimer = std::make_unique<GpuTime_Dx12>(device);
    }
    // The backend and its runtime session belong to the device they were built on. A frame recorded on another
    // one (a second adapter) goes to SR untouched rather than reach resources that device cannot use. A different
    // COM identity on the same adapter is the same device behind a wrapper: D3D12 has one device per adapter.
    {
        IUnknown* deviceId = nullptr;
        device->QueryInterface(IID_IUnknown, reinterpret_cast<void**>(&deviceId));
        const bool sameDevice = deviceId && deviceId == backendDevice;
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
            event.reason=NrDiag::Reason::ForeignDevice;
            return true;
        }
    }
    // Stable facades are published once per real device/family, never per flip.
    // A pending target cannot replace the object a late callback still uses.
    if(requested.kind==DlssNr::Backend::Kind::Daniel && !danielBackend.load() && DanielRuntime::NrReady()){
        danielBackend.store(new DlssNr::Backend::DanielNrBackend(device,q,Directory()));danielBackendQueue=q;
    }
    if(requested.kind==DlssNr::Backend::Kind::Mochizuki && !mochiBackend.load())
        mochiBackend.store(new DlssNr::Backend::LmxxfBackend(device,q,Directory(),L"MochizukiNrRuntime.dll"));
    device->Release();
    // The hook observes this list when the current frame is submitted and then
    // binds the actual queue before waking HIP. Engines that rotate command-list
    // objects may never submit the same object twice, so do not require a prior
    // observation here.
    Message("");
    // The swapchain's present queue can change when FG is enabled. It is
    // only a bootstrap hint; Submitted identifies the queue executing our list.
    AmdPreSr::Frame f {};
    f.afterUpscale = afterUpscale;
    f.colour =
        stage ? stage->source :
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
    if (afterUpscale)
    {
        params->Get(NVSDK_NGX_Parameter_OutWidth, &f.width);
        params->Get(NVSDK_NGX_Parameter_OutHeight, &f.height);
        f.guideWidth = renderWidth;
        f.guideHeight = renderHeight;
    }
    else
    {
        f.width = renderWidth;
        f.height = renderHeight;
    }
    if (stage)
    {
        f.width=stage->width;f.height=stage->height;
        f.guideWidth=renderWidth;f.guideHeight=renderHeight;
    }
    if (f.colour)
    {
        const auto extent = f.colour->GetDesc();
        if (!f.width)
            f.width = static_cast<UINT>(extent.Width);
        if (!f.height)
            f.height = extent.Height;
    }
    if (afterUpscale && (!f.guideWidth || !f.guideHeight) && f.depth)
    {
        const auto guideExtent = f.depth->GetDesc();
        f.guideWidth = static_cast<UINT>(guideExtent.Width);
        f.guideHeight = guideExtent.Height;
    }
    UINT x = 0, y = 0, flags = 0, reset = 0;
    params->Get(NVSDK_NGX_Parameter_DLSS_Input_Color_Subrect_Base_X, &x);
    params->Get(NVSDK_NGX_Parameter_DLSS_Input_Color_Subrect_Base_Y, &y);
    if (!stage && (x || y))
    {
        event.reason=NrDiag::Reason::SubrectUnsupported;
        Message("AMD pre-SR: nonzero colour subrect origin unsupported");
        return true;
    }
    auto haveFlags = params->Get(NVSDK_NGX_Parameter_DLSS_Feature_Create_Flags, &flags) == NVSDK_NGX_Result_Success;
    const bool sourceFlagsKnown=haveFlags; // only this evaluated params block binds transfer to this source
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
        switch (AmdPreSr::ReadFormat(f.colour->GetDesc().Format))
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
    if (haveFlags && !(flags & NVSDK_NGX_DLSS_Feature_Flags_MVLowRes) && f.motion)
    {
        params->Get(NVSDK_NGX_Parameter_OutWidth, &f.motionWidth);
        params->Get(NVSDK_NGX_Parameter_OutHeight, &f.motionHeight);
        if (!f.motionWidth)
            f.motionWidth = static_cast<UINT>(f.motion->GetDesc().Width);
        if (!f.motionHeight)
            f.motionHeight = f.motion->GetDesc().Height;
    }
    const auto guideWidth = f.guideWidth ? f.guideWidth : f.width;
    const auto guideHeight = f.guideHeight ? f.guideHeight : f.height;
    const auto depthDesc = f.depth ? f.depth->GetDesc() : D3D12_RESOURCE_DESC{};
    const auto motionDesc = f.motion ? f.motion->GetDesc() : D3D12_RESOURCE_DESC{};
    event.depth = NrDiag::ExtentValidity(f.depth != nullptr, depthDesc.Width, depthDesc.Height, guideWidth, guideHeight);
    event.motion = NrDiag::ExtentValidity(f.motion != nullptr, motionDesc.Width, motionDesc.Height,
                                         f.motionWidth ? f.motionWidth : guideWidth,
                                         f.motionHeight ? f.motionHeight : guideHeight);
    // Let SR finish its reconfiguration before rebuilding the private HIP model.
    // Do not retain or replay the old image while input sizes are settling.
    static UINT settlingWidth = 0, settlingHeight = 0;
    static DXGI_FORMAT settlingFormat = DXGI_FORMAT_UNKNOWN;
    static float settlingScale = 1.f;
    static ULONGLONG settlingSince = 0;
    // Mochizuki keeps its own model resolution. Render subrect changes inside a
    // shared allocation reset temporal history without rebuilding that model.
    bool mochizuki = active == DlssNr::Backend::Kind::Mochizuki;
    const bool dynamicResolution = mochizuki && Config::Instance()->MochizukiDynamicResolution.value_or_default() != "exact";
    constexpr float requestedScale = 1.f;
    // What the gate settles on: the render subrect, or with mochizuki's dynamic resolution the colour allocation.
    UINT gateWidth = f.width, gateHeight = f.height;
    DXGI_FORMAT gateFormat = DXGI_FORMAT_UNKNOWN;
    if (dynamicResolution && f.colour)
    {
        const auto allocation = f.colour->GetDesc();
        gateWidth = static_cast<UINT>(allocation.Width);
        gateHeight = allocation.Height;
        gateFormat = allocation.Format;
    }
    const auto now = GetTickCount64();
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
        if (b && !std::exchange(altLogged, true))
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
        if(b)b->TraceBoundary("settings change: input " + std::to_string(settlingWidth) + "x" +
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
        event.reset |= NrDiag::Reset::Resolution;
        if(b)b->InvalidateHistory();
    }
    if (now - settlingSince < 300)
    {
        event.reason=NrDiag::Reason::Settling;
        Message("AMD neural: waiting for resolution settings to settle");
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
        if(b)b->InvalidateHistory();
        event.reason=NrDiag::Reason::Warming;
        event.reset |= NrDiag::Reset::Resolution;
        Message("AMD pre-SR: warming up after an upscaler/resource change");
        return true;
    }
    if (stableFrames < 2 && ++stableFrames < 2)
    {
        event.reason=NrDiag::Reason::Warming;
        Message("AMD pre-SR: warming up after an upscaler/resource change");
        return true;
    }
    // mochizuki's dynamic resolution: a render subrect change inside the allocation needs no settling, only a new
    // history (the runtime restarts it too).
    static UINT subrectWidth = 0, subrectHeight = 0;
    if (dynamicResolution && (subrectWidth != f.width || subrectHeight != f.height)) {
        event.reset |= NrDiag::Reset::Subrect;
        if(b)b->InvalidateHistory();
    }
    subrectWidth = f.width;
    subrectHeight = f.height;
    f.depthInverted = (flags & NVSDK_NGX_DLSS_Feature_Flags_DepthInverted) != 0;
    event.sourceResetKnown = params->Get(NVSDK_NGX_Parameter_Reset, &reset) == NVSDK_NGX_Result_Success;
    if (reset) event.reset |= NrDiag::Reset::Source;
    const auto stageGap = stageHistoryGap;
    const bool stageGapReset = stageGap != stageHistoryAcceptedGap;
    f.reset = reset != 0 || stageGapReset;
    if(stageGapReset)event.reset |= NrDiag::Reset::StageGap;
    params->Get(NVSDK_NGX_Parameter_MV_Scale_X, &f.motionScaleX);
    params->Get(NVSDK_NGX_Parameter_MV_Scale_Y, &f.motionScaleY);
    const auto& cfg = *Config::Instance();
    const bool jitteredMotion = cfg.JitterCancellation.has_value()
                                    ? cfg.JitterCancellation.value()
                                    : haveFlags && (flags & NVSDK_NGX_DLSS_Feature_Flags_MVJittered) != 0;
    if (!jitteredMotion)
    {
        params->Get(NVSDK_NGX_Parameter_Jitter_Offset_X, &f.jitterX);
        params->Get(NVSDK_NGX_Parameter_Jitter_Offset_Y, &f.jitterY);
    }
    if (stage)
        f.colourState = stage->sourceState;
    else if (afterUpscale)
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
    auto s = SettingsFromConfig(cfg, 1.f);
    // Preparation must reserve the same first-pass output as the first real
    // Mochizuki frame. The normal geometry is used until that frame is admitted.
    const auto candidatePasses=std::clamp(cfg.MochizukiRenoPasses.value_or_default(),1u,
        cfg.MochizukiRenoUnlockPasses.value_or_default()?30u:4u);
    s.firstPass=cfg.NrPersonPartition.value_or_default()&&!afterUpscale&&candidatePasses>1;
    const auto* sourceFeature=State::Instance().currentFeature;
    const auto sourceHandle=sourceFeature && sourceFeature->Handle()?sourceFeature->Handle()->Id:0;
    if(nrOwner.CurrentSource().identity!=reinterpret_cast<std::uintptr_t>(params) || nrSourceHandle!=sourceHandle){
        mochiPreparingRequest.store(0, std::memory_order_release);
        if(nrSourceGeneration==UINT64_MAX){event.reason=NrDiag::Reason::InvalidInput;return true;}
        nrSourceHandle=sourceHandle;
        nrInputSession=FrameLifecycle::NewSession();
        nrOwner.Follow({reinterpret_cast<std::uintptr_t>(params),++nrSourceGeneration});++preSrEpoch;
    }
    f.identity={nrInputSession,runSerial,0,nrSourceGeneration,0};
    const auto frameKey=LmvEvidence::Request(LmvEvidence::Source(LmvEvidence::LocalFrame(f.identity,
        Lemmylevni::Diagnostics::HostProgress::Capture()),reinterpret_cast<uintptr_t>(params),nrSourceGeneration),requested.generation);
    event.evidence=frameKey;
    LmvEvidence::Context frameEvidence(frameKey);
    auto* mochi=mochiBackend.load();auto* daniel=danielBackend.load();
    if(mochi)mochi->SetLiveDemand(active==DlssNr::Backend::Kind::Mochizuki || requested.kind==DlssNr::Backend::Kind::Mochizuki);
    auto* poolForSwitch=preSrSubmissions.load();
    const bool settled=DlssNr::Backend::MochizukiNativeDrained() &&
        (!poolForSwitch || poolForSwitch->Quiescent()) &&
        (active!=DlssNr::Backend::Kind::Mochizuki || (mochi && mochi->Quiescent())) &&
        (active!=DlssNr::Backend::Kind::Daniel || (daniel && daniel->Quiescent()));
    {
        // 1.1.7.1: a handover that cannot finish is reported once, with the
        // gate that holds it. Nothing is released or forced here.
        static std::atomic<long long> drainSince{0};static std::atomic<bool> drainReported{false};
        const auto now=std::chrono::duration_cast<std::chrono::milliseconds>(
            std::chrono::steady_clock::now().time_since_epoch()).count();
        if(!nrOwner.Draining()){drainSince.store(0);drainReported.store(false);}
        else if(long long since=0;drainSince.compare_exchange_strong(since,now)){}
        else if(now-since>5000 && !drainReported.exchange(true))
            LOG_WARN("NR handover waiting >5s: phase={} active={} requested={} nativeDrained={} pool={} mochi={} daniel={}",
                static_cast<int>(nrOwner.CurrentPhase()),static_cast<int>(active),static_cast<int>(requested.kind),
                DlssNr::Backend::MochizukiNativeDrained(),!poolForSwitch||poolForSwitch->Quiescent(),
                !mochi||mochi->Quiescent(),!daniel||daniel->Quiescent());
    }
    if(auto pool=preSrSubmissions.load(std::memory_order_acquire)){
        const auto epoch=pool->TakeSubmittedModelEpoch();
        if(epoch && nrOwner.SubmittedOutput(epoch,requested))nrFirstFramePending=false;
    }
    const bool changed=nrOwner.Advance(requested,settled,[&](DlssNr::Backend::Kind kind){
        using Result=DlssNr::Backend::Live::Preparation;auto ready=Result::Failed;
        if(kind==DlssNr::Backend::Kind::Daniel){
            if(!DanielRuntime::SetNrDemand(reinterpret_cast<std::uintptr_t>(&nrOwner),nrOwner.Epoch(),true))
                ready=DanielRuntime::NrDemandWriteFailed()?Result::Failed:Result::Deferred;
            else if(!daniel || !daniel->Rebind(q))ready=Result::Failed;
            else ready=daniel->PrepareAsync(f,nrOwner.Epoch());
        }
        else if(mochi)ready=mochi->PrepareAsync(f,s,nrOwner.Epoch());
        auto latest=DlssNr::Backend::MochizukiFrameRequest(DlssNr::Backend::RequestedSelection());
        if(!Config::Instance()->NrProfile(latest.kind).enabled)latest.kind=DlssNr::Backend::Kind::Off;
        nrOwner.RequestChanged(latest);return ready;
    },[&](DlssNr::Backend::Kind old){
        return old==DlssNr::Backend::Kind::Daniel?(!daniel || daniel->RetireGeneration()):
                                                  (!mochi || mochi->RetireGeneration());
    });
    if(changed){
        ++preSrEpoch;preSrHistory={};danielPreSrHistory={};danielPreSrCookie=0;
        nrFirstFramePending=nrOwner.Active()!=DlssNr::Backend::Kind::Off;
        person->Invalidate();stabilizer->Invalidate();
    }
    active=nrOwner.Active();mochizuki=active==DlssNr::Backend::Kind::Mochizuki;
    b=active==DlssNr::Backend::Kind::Daniel?static_cast<DlssNr::Backend::Host*>(daniel):
        mochizuki?static_cast<DlssNr::Backend::Host*>(mochi):nullptr;
    backend.store(b,std::memory_order_release);
    mochiPreparingRequest.store(requested.kind==DlssNr::Backend::Kind::Mochizuki && nrOwner.Preparing(requested)
        ? requested.generation : 0, std::memory_order_release);
    if(daniel)daniel->SetActive(active==DlssNr::Backend::Kind::Daniel);
    if(active==DlssNr::Backend::Kind::Daniel)
        DanielRuntime::SetNrDemand(reinterpret_cast<std::uintptr_t>(&nrOwner),nrOwner.Epoch(),true);
    if(active!=DlssNr::Backend::Kind::Daniel && requested.kind!=DlssNr::Backend::Kind::Daniel &&
        (!daniel || daniel->Quiescent()))
        DanielRuntime::SetNrDemand(reinterpret_cast<std::uintptr_t>(&nrOwner),nrOwner.Epoch(),false);
    DlssNr::Backend::ObserveSelection(reinterpret_cast<std::uintptr_t>(&nrOwner),nrOwner.PublishedKind(),requested.kind!=nrOwner.PublishedKind());
    const auto profile=cfg.NrProfile(active);
    if(mochi)mochi->SetLiveDemand((mochizuki&&profile.enabled) || requested.kind==DlssNr::Backend::Kind::Mochizuki);
    if(!b || nrOwner.Draining() || !profile.enabled){event.reason=NrDiag::Reason::Disabled;return true;}
    f.nrEpoch=nrOwner.Epoch();
    s.rawGuidesForActivation=nrFirstFramePending;
    {std::lock_guard label(runtimeLabelMutex);runtimeLabel=mochizuki?"mochizuki":"Daniel NeuralHub 0.10";}
    // Evaluate cut: Split proxy + SetBetween(EnqueueHip). Live only when SubmissionHooksWanted() (NrBackend=lmxxf
    // or mochizuki).
    DlssNr::Backend::LmxxfCut::OnEvaluateBeforeRecord(cmd);
    // The original colour goes to SR.
    if (StandDownIfTripped()) {event.reason=NrDiag::Reason::Stall;return true;}
    if (active == DlssNr::Backend::Kind::Daniel)
        return RunDanielOwned(static_cast<DlssNr::Backend::DanielNrBackend*>(b),cmd,params,q,f,s,
                              afterUpscale,outResult,stage,event,sourceFlagsKnown,flags,jitteredMotion,stageGap,
                              learnNativeQueue);
    // Explicit submission/copy diagnostics keep their own route and do not
    // acquire model-dependent host edits without observed neural work.
    if(static_cast<DlssNr::Backend::LmxxfBackend*>(b)->DiagnosticMode()) {
        event.reason=NrDiag::Reason::Diagnostic;
        if(stage){event.reason=NrDiag::Reason::StageDiagnosticUnsupported;return true;} // legacy diagnostic pointer substitution is not an explicit stage contract
        if(auto diagnostic=b->Record(cmd,f,s)) {
            originalColour=f.colour;replacedParams=params;
            params->Set(NVSDK_NGX_Parameter_Color,diagnostic);
        }
        return true;
    }
    // Person protection (NrPersonPartition, from TheAutomatic/dlss-5-amd-project): lmxxf and mochizuki before SR. With
    // more than one pass the runtime also hands over its first pass (mochizuki: the RenoDX stage's, in the frame's
    // encoding); in single pass it does something only with Strength or DetailGain below 1, as theirs.
    const auto personSettings =
        DlssNr::Person::Settings { cfg.NrPersonStrength.value_or_default(), cfg.NrPersonDetailGain.value_or_default(),
                                   cfg.NrPersonDebugMask.value_or_default() }
            .Bounded();
    const UINT personPasses = mochizuki ? std::clamp(cfg.MochizukiRenoPasses.value_or_default(), 1u,
                                                     cfg.MochizukiRenoUnlockPasses.value_or_default() ? 30u : 4u)
                                        : s.passes;
    const bool personWanted = cfg.NrPersonPartition.value_or_default() && !afterUpscale &&
                              (personPasses > 1 || personSettings.ChangesSinglePass());
    const int personModel = std::clamp(cfg.NrPersonModel.value_or_default(), 0, 2);
    const unsigned faceSize = DlssNr::Person::Face::BoundedSize(cfg.NrFaceInputSize.value_or_default());
    {
        // Another model or setting: the masks and the stabilizer's history of the old composite go.
        static DlssNr::Person::Settings lastSettings;
        static int lastModel = -1;
        static unsigned lastFaceSize = 320;
        if (!(lastSettings == personSettings) || lastModel != personModel || lastFaceSize != faceSize)
        {
            event.reset |= NrDiag::Reset::HostSettings;
            ++preSrEpoch;
            person->Invalidate();
            stabilizer->Invalidate();
        }
        lastSettings = personSettings;
        lastModel = personModel;
        lastFaceSize = faceSize;
    }
    const bool personReady = DlssNr::Person::Prepare(personWanted, Directory(), personModel, faceSize);
    s.firstPass = personWanted && personPasses > 1;
    auto* pool=preSrSubmissions.load(std::memory_order_acquire);
    AmdPreSr::PreSrSubmission::GameSubmissions::Slot* slot=nullptr;
    try {
        if(pool)slot=pool->Reserve(cmd,f,[](ID3D12CommandList* list){
            if(auto lut=postLut.load(std::memory_order_acquire))lut->Reset(list,true);
            if(auto pass=foveation.load(std::memory_order_acquire))pass->Reset(list,true);
        });
    } catch(const std::exception& e) {
        event.reason=NrDiag::Reason::SlotsUnavailable;
        preSrHistory={};person->Invalidate();stabilizer->Invalidate();Message(e.what());return true;
    }
    if(!slot) {
        event.reason=NrDiag::Reason::SlotsUnavailable;
        preSrHistory={};person->Invalidate();stabilizer->Invalidate();
        Message("AMD pre-SR: owned destinations unavailable; original current source retained");
        if(pool)Diag(pool->RefusalReport());
        return true;
    }
    Diag(pool->RecoveryReport());
    Diag(pool->ParkReport());
    // This is the only private command recorded on a game list. On replay it
    // refreshes fallback from the current source; no runtime/effects are replayed.
    if(neuralTimer)neuralTimer->Start(cmd);
    pool->Initialize(*slot,cmd,f);
    if(stage)slot->stage=*stage;
    if(stage)slot->stageDestination=stage->destination;
    auto* producer=slot->list[0].Get();
    auto* effects=slot->list[2].Get();
    namespace Fov = AmdPreSr::Foveation;
    const int foveationMode = cfg.NrFoveation.value_or_default();
    const auto gameApi = State::Instance().api;
    const auto transport = gameApi == API::DX11 ? DlssNr::LegacyFrame::Transport::Dx11 :
                           gameApi == API::DX12 ? DlssNr::LegacyFrame::Transport::Dx12 :
                                                DlssNr::LegacyFrame::Transport::Unknown;
    const bool foveationSupported = !afterUpscale && !personWanted &&
                                    Fov::Supported(transport, cfg.MochizukiDynamicResolution.value_or_default());
    const auto requestedGrid = Fov::MakeGrid(f.width, f.height, Fov::Preset(foveationMode));
    auto* foveationPass = foveation.load(std::memory_order_acquire);
    const bool useFoveation = !nrFirstFramePending && foveationSupported && requestedGrid.Active() && foveationPass;
    Fov::RecordScope foveationScope{useFoveation ? foveationPass : nullptr, [&]{return effects;}};
    AmdPreSr::Frame neuralInput = f;
    if (useFoveation)
    {
        // Mochizuki's network consumes colour and motion. A typeless game depth
        // view is neither needed here nor invented for the smaller grid.
        AmdPreSr::Frame source = f;
        source.depth = nullptr;
        Fov::Passes::Options options;
        const auto allocationGrid = Fov::MakeGrid(gateWidth, gateHeight, Fov::Preset(foveationMode));
        options.allocWidth = allocationGrid.workWidth;
        options.allocHeight = allocationGrid.workHeight;
        const bool jitterHistory = cfg.MochizukiJitterHistory.value_or_default() && f.motion;
        if (jitterHistory && haveFoveationJitter && !f.reset && lastFoveationSerial == runSerial-1 &&
            lastFoveationGrid == requestedGrid)
        {
            options.jitterStepX = lastFoveationJitterX-f.jitterX;
            options.jitterStepY = lastFoveationJitterY-f.jitterY;
        }
        neuralInput = foveationPass->Warp(producer, source, requestedGrid, options);
        if (neuralInput.colour == f.colour) neuralInput = f;
        // Motion endpoints already include the jitter step in the full grid.
        // The runtime must not add it a second time in the smaller grid.
        if (neuralInput.colour != f.colour && jitterHistory)
            neuralInput.jitterX = neuralInput.jitterY = 0;
    }
    else if (foveationPass)
        foveationPass->Idle();
    const bool foveated = neuralInput.colour != f.colour;
    const auto actualGrid = foveated ? requestedGrid : Fov::MakeGrid(f.width, f.height, Fov::Preset(0));
    if (lastFoveationGrid.Valid() && lastFoveationGrid != actualGrid &&
        (lastFoveationGrid.Active() || actualGrid.Active()))
    {
        b->InvalidateHistory();
        if (stabilizer) stabilizer->Invalidate();
        f.reset = neuralInput.reset = true;
        event.reset |= NrDiag::Reset::Foveation;
    }
    lastFoveationGrid = actualGrid;
    struct Deferred {
        AmdPresentExperimental::FrameIdentity identity{};
        ID3D12Resource* result=nullptr;
        ID3D12Resource* first=nullptr;
    };
    auto deferred=std::make_shared<Deferred>();
    const auto inputAt=GetTickCount64(), serial=runSerial;
    const bool applyModel=cfg.MochizukiApplyModel.value_or_default();
    // This source's valid NGX flags are the transfer evidence. Display colour
    // state from another chain cannot authorize or veto this pre-SR source.
    const bool sourceSdr=AmdPreSr::PreSrSubmission::SourceSdr(sourceFlagsKnown,
        (flags&NVSDK_NGX_DLSS_Feature_Flags_IsHDR)!=0,cfg.MochizukiRenoSourceEncoding.value_or_default());
    const float strength=std::clamp(cfg.MochizukiStabilizerStrength.value_or_default(),0.f,1.f);
    const float threshold=std::clamp(cfg.MochizukiStabilizerThreshold.value_or_default(),.5f,8.f);
    static float lastStrength=-1.f,lastThreshold=-1.f;
    static int lastMode=-1;static bool lastApply=true,lastSdr=false,lastPerson=false;
    if(lastStrength!=strength || lastThreshold!=threshold || lastMode!=foveationMode ||
       lastApply!=applyModel || lastSdr!=sourceSdr || lastPerson!=personWanted) {
        event.reset |= NrDiag::Reset::HostSettings;
        ++preSrEpoch;preSrHistory={};person->Invalidate();stabilizer->Invalidate();
    }
    lastStrength=strength;lastThreshold=threshold;lastMode=foveationMode;
    lastApply=applyModel;lastSdr=sourceSdr;lastPerson=personWanted;
    const auto epoch=preSrEpoch;
    const auto mask=DlssNr::Person::Worker().Latest();
    auto* runtime=static_cast<DlssNr::Backend::LmxxfBackend*>(b);
    const auto inputDiagnostic=event;
    const auto capturedRequest=DlssNr::Backend::RequestedSelection();
    auto submit=[=](ID3D12CommandQueue* actualQueue) {
        LmvEvidence::Context callbackEvidence(inputDiagnostic.evidence);
        // No jobMutex is held by the between thunk. This is the same lock order
        // as Run: frameMutex -> backend jobMutex. Immutable frame/resource/settings
        // snapshots remain valid through reset and covering-fence retirement.
        std::lock_guard frameGuard(frameMutex);
        FrameDiagnosticScope submissionDiagnostic;
        auto& submitted=submissionDiagnostic.event;
        submitted=inputDiagnostic;
        submitted.phase=NrDiag::Phase::Submit;
        submitted.runtimeFrame=deferred->identity.frame;
        submitted.reason=NrDiag::Reason::SubmissionFailed;
        bool allow=false,accepted=false;
        try {
            allow=LmvEvidence::SameRequest(capturedRequest,DlssNr::Backend::RequestedSelection()) &&
                LmvEvidence::Equal(LmvEvidence::Site::PreSrSubmitDecision,LmvEvidence::ReceiptCheck::SessionEpoch,epoch,preSrEpoch) &&
                LmvEvidence::Equal(LmvEvidence::Site::PreSrSubmitDecision,LmvEvidence::ReceiptCheck::OwnerEpoch,f.nrEpoch,nrOwner.Epoch()) &&
                LmvEvidence::Eligible(LmvEvidence::Site::PreSrSubmitDecision,LmvEvidence::ReceiptCheck::Draining,!nrOwner.Draining()) &&
                LmvEvidence::Eligible(LmvEvidence::Site::PreSrSubmitDecision,LmvEvidence::ReceiptCheck::PoolBegin,pool->Begin(*slot,actualQueue),LmvEvidence::Object(actualQueue));
            if(!allow)submitted.reason=NrDiag::Reason::SubmissionUnavailable;
            accepted=runtime->SubmitGameLists(cmd,actualQueue,producer,slot->list[1].Get(),allow,
                [&](const MochizukiNrInfo* proof) {
                    if(proof) {
                        if(auto completed=completionLedger.Observe(*proof,runSerial,diagnosticFrame.load(std::memory_order_relaxed)))
                            PublishFrameDiagnostic(*completed);
                        if(proof->struct_size>=MOCHIZUKI_NR_INFO_COMPLETION_BYTES &&
                           (proof->completion_flags&MOCHIZUKI_NR_DIAGNOSTIC_PREPARED) &&
                           proof->prepared_frame==deferred->identity.frame) {
                            submitted.runtimeSession=proof->prepared_session;submitted.runtimeJob=proof->prepared_job;
                            submitted.runtimeResetKnown=true;submitted.runtimeReset=proof->prepared_reset_mask;
                        }
                    }
                    const auto& preparedIdentity=deferred->identity;
                    const auto admission=NrDiag::ModelAdmission(applyModel,epoch==preSrEpoch,
                        AmdPresentExperimental::AdmittedModel(preparedIdentity, proof, inputAt));
                    if(admission!=NrDiag::Reason::Admitted) {
                        submitted.reason=admission;
                        return false;
                    }
                    submitted.observationAgeMs=NrDiag::ObservationAge(GetTickCount64(),proof->fast_observed_tick);
                    ID3D12Resource* result=deferred->result;
                    if(foveated)result=foveationPass->Unwarp(effects,f,result,producer);
                    if(!result){submitted.reason=NrDiag::Reason::ResultUnavailable;return false;}
                    const bool continuous=preSrHistorySerial+1==serial && preSrHistorySource==f.colour && preSrHistoryDepth==f.depth &&
                        preSrHistory.passes==proof->fast_real_passes &&
                        preSrHistory.CanBlend(preparedIdentity,inputAt,f.depth && f.motion,!f.depth || f.reset);
                    if(personWanted && personReady) {
                        // Fast may reduce the saved stack to one actual pass, which has
                        // no separate first output. Use this admitted job's pass count.
                        result=person->Record(effects,f,proof->fast_real_passes>1?deferred->first:result,result,
                            jitteredMotion,continuous,mask,personSettings);
                    } else person->Invalidate();
                    if(strength>0 && !stabilizerFailed) {
                        result=stabilizer->Record(effects,f,result,continuous,strength,threshold);
                    } else stabilizer->Invalidate();
                    if(auto lut=postLut.load(std::memory_order_acquire))
                        result=lut->Record(effects,result,f.width,f.height,sourceSdr);
                    pool->Write(*slot,result,f.width,f.height);
                    if(FAILED(effects->Close()))throw std::runtime_error("pre-SR effects Close failed");
                    ID3D12CommandList* list=effects;
                    DlssNr::Submission::g_rawExecuteCommandLists(actualQueue,1,&list);
                    slot->effectsRecorded=true;
                    if(auto lut=postLut.load(std::memory_order_acquire))lut->Submitted(actualQueue,1,&list);
                    person->Submitted(actualQueue,1,&list);
                    // Only this reset-bearing admitted job can acknowledge its
                    // captured gap. A later duplicate still requires a new reset.
                    if(stageGapReset && stageGap==stageHistoryGap)stageHistoryAcceptedGap=stageGap;
                    preSrHistory.Commit(preparedIdentity,proof,inputAt);
                    preSrHistorySource=f.colour;preSrHistoryDepth=f.depth;preSrHistorySerial=serial;
                    submitted.reason=NrDiag::Reason::Admitted;
                    return true;
                });
        } catch(const std::exception& e) {Message(e.what());}
        catch(...) {Message("AMD pre-SR: deferred recording failed; original current source retained");}
        // A failed attempt retains its lease just like a successful one. Native
        // effects are never replayed; Idle must not free shared resources by age.
        if(accepted)pool->AdmitModelOutput(*slot,f.nrEpoch);
        if(!accepted) {preSrHistory={};person->Invalidate();stabilizer->Invalidate();
            if(!slot->effectsRecorded)person->CancelRecorded(effects);}
        ID3D12CommandList* native[]{producer,effects};
        if(allow && slot->runtimeRecorded && foveationPass)foveationPass->Submitted(actualQueue,2,native);
    };
    auto replacement=runtime->RecordGame(cmd,producer,slot->list[1].Get(),neuralInput,s,std::move(submit));
    event.reason=replacement?NrDiag::Reason::Prepared:NrDiag::Reason::RecordFailed;
    slot->runtimeRecorded=replacement!=nullptr;
    deferred->result=replacement;deferred->first=runtime->FirstPass();
    slot->retained[4]=replacement;slot->retained[5]=deferred->first;
    MochizukiNrInfo prepared{};
    if(replacement && runtime->ReadMochizukiInfo(prepared)) {
        deferred->identity=AmdPresentExperimental::PreparedIdentity(prepared,reinterpret_cast<uintptr_t>(b),epoch,0);
        if(prepared.struct_size>=MOCHIZUKI_NR_INFO_COMPLETION_BYTES &&
           (prepared.completion_flags&MOCHIZUKI_NR_DIAGNOSTIC_PREPARED) &&
           prepared.prepared_frame==deferred->identity.frame) {
            event.runtimeSession=prepared.prepared_session;event.runtimeJob=prepared.prepared_job;
            event.runtimeResetKnown=true;event.runtimeReset=prepared.prepared_reset_mask;
            completionLedger.Remember(prepared,event.frame,serial,event,LmvEvidence::Owner(frameKey,f.nrEpoch));
        }
        if(auto completed=completionLedger.Observe(prepared,runSerial,event.frame))PublishFrameDiagnostic(*completed);
    }
    event.runtimeFrame=deferred->identity.frame;
    foveationScope.Finish();
    haveFoveationJitter=foveated && replacement;
    lastFoveationJitterX=f.jitterX;lastFoveationJitterY=f.jitterY;lastFoveationSerial=serial;
    Fov::Report report;report.context=reinterpret_cast<uintptr_t>(b);report.selectedProfile=foveationMode;
    report.pathSupported=foveationSupported;report.networkRecorded=replacement!=nullptr;
    report.imageRecorded=replacement && applyModel;report.atMs=Util::MillisecondsNow();
    if(useFoveation)report.pass=foveationPass->Status();
    else {report.pass.requestedGrid=requestedGrid;report.pass.grid=actualGrid;
        report.pass.reason=foveationMode&&!foveationSupported?Fov::Reason::Unsupported:Fov::Reason::Off;}
    Fov::PublishedReport.Publish(report);
    if(neuralTimer) {
        neuralTimer->End(cmd);
        if(auto ms=neuralTimer->ReadGpuTime(q);ms && *ms>.1) {
            const float measured=float(*ms),shown=neuralMsNow.load();
            neuralMsNow=shown>0?shown*.9f+measured*.1f:measured;
            neuralMsLast=measured;neuralAt=GetTickCount64();
        }
    }
    // Explicit network-only still executes the private producer/network/outputs,
    // but the original pointer remains the game's colour and no post effects run.
    if(stage) {
        if(replacement && applyModel && outResult)*outResult=slot->stable.Get();
    } else if(replacement && applyModel) {
        originalColour=f.colour;replacedParams=params;
        params->Set(NVSDK_NGX_Parameter_Color,slot->stable.Get());
    }
    return true;
}

void LutListReset(ID3D12CommandList* list,bool succeeded)
{
 if(succeeded)DlssNr::Backend::LmxxfCut::ClearPendingEnqueueIf(list,nullptr);
 if(succeeded)if(auto pool=preSrSubmissions.load(std::memory_order_acquire))pool->Recycled(list);
 if(auto lut=postLut.load(std::memory_order_acquire))lut->Reset(list,succeeded);
 if(auto pass=foveation.load(std::memory_order_acquire))pass->Reset(list,succeeded);
}
AmdPreSr::Foveation::Report FoveationReport() {return AmdPreSr::Foveation::PublishedReport.Read();}
AmdPresentExperimental::LegacyGuideSafety::Snapshot LegacyGuideStatus()
{
    return AmdPresentExperimental::GuideSafetyStatus();
}
bool Before(ID3D12GraphicsCommandList* cmd, NVSDK_NGX_Parameter* params, ID3D12CommandQueue* q)
{
    return Run(cmd, params, q, false, nullptr);
}

bool Stage(ID3D12GraphicsCommandList* cmd, NVSDK_NGX_Parameter* params, ID3D12CommandQueue* q,
           const ExplicitStage& frame)
{
    if(!params || frame.sourceState!=D3D12_RESOURCE_STATE_UNORDERED_ACCESS ||
       frame.destinationState!=D3D12_RESOURCE_STATE_UNORDERED_ACCESS || !StageDeviceMatches(cmd,frame))return false;
    ID3D12Resource* stable=nullptr;
    Run(cmd,params,q,false,&stable,&frame);
    auto output=frame;
    if(stable) {
        output.source=stable;
        output.sourceState=D3D12_RESOURCE_STATE_NON_PIXEL_SHADER_RESOURCE;
    }
    // Run's split has already moved cmd to the continuation. Replay refreshes
    // stable from this source; only the one-shot between work can enhance it.
    return CopyStage(cmd,output);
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
    if (auto b = backend.load())
    {
        b->InvalidateHistory();
        stabilizer->Invalidate();
        person->Invalidate();
    }
}
uintptr_t UpscalerStatusOwner() { return reinterpret_cast<uintptr_t>(backend.load(std::memory_order_acquire)); }

std::string PersonStatus()
{
    std::string text;
    if (backend.load())
        text = Lemmylevni::Locale::TranslateDisplay(person->Status());
    const auto worker = Lemmylevni::Locale::TranslateDisplay(DlssNr::Person::Worker().Status());
    return text.empty() ? worker : text + " | " + worker;
}
void TraceContextRelease(unsigned int handle, bool after)
{
    std::lock_guard frame(frameMutex);
    DlssNr::Backend::MochizukiFrameOwnerScope mochiOwnerScope(nrOwner,nrRetirementPending);
    if (auto b = backend.load())
        b->TraceBoundary(std::string(after ? "after" : "before") +
                         " SR context release handle=" + std::to_string(handle));
    if(after && handle && handle==nrSourceHandle && nrOwner.Cancel(nrOwner.CurrentSource())){
        mochiPreparingRequest.store(0, std::memory_order_release);
        ++preSrEpoch;nrSourceHandle=0;backend.store(nullptr);
        if(auto* mochi=mochiBackend.load())mochi->SetLiveDemand(false);
        if(auto* daniel=danielBackend.load())daniel->SetActive(false);
        DlssNr::Backend::ObserveSelection(reinterpret_cast<std::uintptr_t>(&nrOwner),DlssNr::Backend::Kind::Off);
        nrRetirementEpoch=nrOwner.Epoch();nrRetirementPending=true;PollNrRetirement();
    }
}
float NeuralMs() { return neuralMsNow.load(); }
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
    // No upscaler backend named the final image's runtime: Mochizuki.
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
    LOG_WARN("AMD neural: {}", standDown);
    Message(standDown.c_str());
    stall.Clear();
    Config::Instance()->DlssNrEnabled.set_volatile_value(false);
    return true;
}

std::string StandDownNote()
{
    std::lock_guard lock(standDownMutex);
    return standDown;
}

static std::string PreSrMemoryWarning()
{
    namespace B = DlssNr::Backend;
    const auto request = B::MochizukiFrameRequest(B::RequestedSelection());
    if (request.kind!=B::Kind::Mochizuki || !Config::Instance()->DlssNrEnabled.value_or_default()) return {};
    auto* mochi = mochiBackend.load(std::memory_order_acquire);
    if (!mochi) return {};
    if (backend.load(std::memory_order_acquire)==mochi)
        return Lemmylevni::MochizukiMemoryStatus::Warning(mochi->Status());
    if (mochiPreparingRequest.load(std::memory_order_acquire)==request.generation)
        return Lemmylevni::MochizukiMemoryStatus::Warning(mochi->RuntimeStatus());
    return {};
}

std::string Status()
{
    // The final image's status only while it is the path that runs: Mochizuki, no upscaler.
    if (AmdPresentExperimental::IsTarget() && !State::Instance().currentFeature &&
        DlssNr::Backend::PresentRuntimeSupported())
        return AmdPresentExperimental::Status();
    {
        std::lock_guard l(messageMutex);
        if (!message.empty())
            return message;
    }
    if (auto warning = PreSrMemoryWarning(); !warning.empty()) return warning;
    if (auto b = backend.load())
        return b->Status();
    return "AMD pre-SR: idle";
}
std::string MochizukiMemoryWarning()
{
    if (!AmdPresentExperimental::IsTarget() || State::Instance().currentFeature ||
        !DlssNr::Backend::PresentRuntimeSupported())
    {
        // Preserve bridge-message precedence without waiting for its log writer.
        std::unique_lock l(messageMutex, std::try_to_lock);
        if (!l || !message.empty()) return {};
        l.unlock();
        return PreSrMemoryWarning();
    }
    const auto current = AmdPresentExperimental::Status();
    std::string_view reason = current;
    // On the final-image path the same runtime status follows the guide summary.
    constexpr std::string_view guideEnd = ", stabilized): ";
    if (reason.starts_with("NR without upscaling ("))
    {
        const auto boundary = reason.find(guideEnd);
        if (boundary == std::string_view::npos)
            return {};
        reason.remove_prefix(boundary + guideEnd.size());
    }
    return Lemmylevni::MochizukiMemoryStatus::IsWarning(reason) ? std::string(reason) : std::string();
}
void Note(const std::string& text) { Message(text.c_str()); }
std::string RuntimeStatus()
{
    if (auto b = backend.load())
        return b->RuntimeStatus();
    return {};
}
} // namespace DlssNr::AmdBridge
