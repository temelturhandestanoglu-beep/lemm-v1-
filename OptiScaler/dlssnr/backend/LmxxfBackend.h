#pragma once
#include "../../diagnostics/FaultEvidenceOperations.h"
#include "Host.h"
#include "NrLiveSwitch.h"
#include "MochizukiIdle.h"
#include "MochizukiRouteController.h"
#include <array>
#include <condition_variable>
#include "LmxxfEvaluateCut.h"
#include "LmxxfColorProbe.h"
#include "LmxxfStagingProbe.h"
#include <atomic>
#include <filesystem>
#include <functional>
#include <mutex>

namespace Lemmylevni::NrCapture {class Dx12;}
struct MochizukiNrControls;
struct MochizukiNrInfo; // mochizuki_runtime/MochizukiNrControls.h

namespace DlssNr::Backend
{
// Full Host for lmxxf, and for mochizuki's runtime, which implements the same ABI.
// Record: PrepareFrame → RecordInputs → Split → RecordOutputs → SetPendingEnqueue(EnqueueHip).
struct IdleRegistration;
class LmxxfBackend final : public Host
{
    ID3D12Device* device = nullptr;
    ID3D12CommandQueue* queue = nullptr; // Swapped only by MigrateQueue, under recordMutex and jobMutex.
    std::filesystem::path directory;
    std::wstring runtimeFile;   // LmxxfNrRuntime.dll or MochizukiNrRuntime.dll
    void* runtimeDll = nullptr; // HMODULE
    void* session = nullptr;
    bool sessionReady = false;
    std::atomic<bool> preparingSession{false};
    std::atomic<int> liveDemand{-1}; // -1 keeps the legacy global idle policy
    std::shared_ptr<MochizukiRouteRegistration> mochiRouteRegistration;
    static DWORD WINAPI PrepareSessionWorker(void*);
    struct PreparationView {
        std::uint64_t width=0;
        std::uint32_t height=0,format=0,flags=0;
        bool operator==(const PreparationView&) const=default;
    };
    struct ModelLayout {
        std::uint64_t epoch=0;
        UINT width=0,height=0,motionWidth=0,motionHeight=0,guideWidth=0,guideHeight=0;
        UINT modelFlags=0,passes=0;
        bool firstPass=false,depthInverted=false;
        PreparationView colour{},motion{},depth{};
        UINT sourceEncoding=0,drsMode=0;
        float linearUnitNits=0.f,resolutionScale=1.f;
        bool temporalMotion=false,followInputResolution=false;
        bool operator==(const ModelLayout&) const=default;
    };
    struct ModelPreparation;
    std::atomic<bool> preparingModel{false};
    std::mutex modelMutex;
    std::condition_variable modelDone;
    bool closingModels=false;
    ModelLayout readyModel{};
    ULONGLONG modelRetryAfter=0;
    static DWORD WINAPI PrepareModelWorker(void*);
    friend struct IdleRegistration;
    IdleRegistration* idleNode = nullptr;
    bool idleLeased = false;
    bool idleQuarantined = false;
    std::atomic<bool> idleUntracked {false};
    // References cover real D3D12 submissions even if EnqueueHip fails before Follow.
    std::array<ID3D12CommandQueue*, 8> idleQueues{};
    unsigned idleQueueCount = 0;
    void TrackIdleQueue(ID3D12CommandQueue*);
    void ClearIdleQueues();
    bool IdleTick(uint64_t policyWord);
    void RegisterIdle();
    void StopIdle();
    void RetainIdle(IdleRegistration*,void*);
    // mochizuki: failed session starts since the last good one, when the next may run, and the permanent latch
    // set when the runtime reports this GPU or driver unsupported. Render thread only.
    uint32_t sessionFailures = 0;
    ULONGLONG nextSessionRetry = 0;
    bool sessionUnavailable = false;
    uint64_t frameId = 0; // Advanced only when a frame reaches PrepareFrame.
    float GameExposure(ID3D12GraphicsCommandList* cmd, const AmdPreSr::Frame& frame);
    // Both strings are written by the render, submit and exit threads and copied by the menu.
    mutable std::mutex statusMutex;
    std::string status { "lmxxf: idle" };
    std::string runtimeStatus;           // api GetStatus, refreshed by Record at most every 500 ms
    ULONGLONG runtimeStatusTick = 0;     // Render thread only.
    std::atomic<bool> exiting { false }; // Set by OnProcessExit; every entry point returns early after it.
    // InvalidateHistory found a Record running (the menu never waits on one); the next Record resets instead.
    std::atomic<bool> historyResetPending { false };
    // Function table copied from LmxxfNrGetApi (opaque here to keep header free of C ABI).
    struct Api;
    Api* api = nullptr;
    struct PendingJobInfo
    {
        LmvEvidence::Correlation evidence{};
        void* job = nullptr;
        ID3D12CommandList* cmd = nullptr;
        bool producerSubmitted = false; // owned game producer escaped; recycle must not cancel it
    };
    mutable std::mutex recordMutex; // The runtime session has one active job.
    mutable std::mutex jobMutex;
    PendingJobInfo pendingJobInfo;
    // pendingJobInfo.cmd, written under jobMutex and read without it: every proxy Reset and final Release reaches
    // ListRecycled, and one on a list without the job must cost a load, not the lock.
    std::atomic<ID3D12CommandList*> pendingList { nullptr };
    // ListRecycled is cancelling the pending job outside jobMutex (under jobMutex).
    bool cancelling = false;
    // The queue that executed the last job, when it is not the session's (AddRef'd; under jobMutex). Record
    // migrates the session to it on the render thread, never the submit thread.
    ID3D12CommandQueue* migrateTo = nullptr;
    LmxxfProbe::Mode diagnostic = LmxxfProbe::Mode::Off;
    LmxxfProbe::ColorCopy colorProbe;
    // mochizuki's guides as its runtime takes them (MochizukiGuides.h), and the last frame's jitter for their step.
    std::unique_ptr<class MochizukiGuides> guides;
    float lastJitterX = 0.f, lastJitterY = 0.f;
    bool haveJitter = false;
    // The last frame that reached PrepareFrame, to tell a second Evaluate of that same frame (NBA 2K27 sends one
    // before the first list is executed) from a new one while its job is pending. Render thread, under recordMutex.
    struct LastFrame
    {
        ID3D12Resource* colour = nullptr;
        UINT width = 0, height = 0;
        float jitterX = 0.f, jitterY = 0.f;
        ULONGLONG tick = 0;     // GetTickCount64 when it was recorded
        ULONGLONG interval = 0; // from the frame before it, 0 when unknown
    } lastFrame;
    bool repeatLogged = false;
    bool boundaryLogged = false;
    // Person protection: the last Record's first pass (LMXXF_NR_FRAME_FLAG_FIRST_PASS), and whether the runtime
    // refused the flag (one from before it), which then is not asked again.
    std::atomic<ID3D12Resource*> firstPass {nullptr};
    bool firstPassRefused = false;
    LmxxfProbe::StagingProbe stagingProbe;
    uint64_t probeEvaluateId = 0;   // Host ordinal, NOT an engine frame ID or GPU completion.
    uint64_t evaluateSequence_ = 0; // Monotonic sequence across all Evaluate calls including bypassed.
    uint64_t boundaryProxyHits = 0;
    uint64_t boundaryCuts = 0;
    uint64_t boundaryRejects = 0;
    ID3D12Resource* RecordDiagnostic(ID3D12GraphicsCommandList*, const AmdPreSr::Frame&);

    struct GameRecording {
        ID3D12GraphicsCommandList* game;
        ID3D12GraphicsCommandList* outputs;
        std::function<void(ID3D12CommandQueue*)> submit;
    };
    ID3D12Resource* RecordImpl(ID3D12GraphicsCommandList*, const AmdPreSr::Frame&, const AmdPreSr::Settings&, GameRecording*);
    bool EnsureRuntime();
    ID3D12Resource* FinishRecord(ID3D12GraphicsCommandList* recordCmd, void* jobHandle, void* privateOutput, GameRecording* game = nullptr);
    Lemmylevni::NrCapture::Dx12* capture = nullptr; // Explicit diagnostic; uncertain GPU resources remain process-owned.
    bool ownLists = false; // the constructor's: see RecordConsumer
    ID3D12Resource* RecordProducer(ID3D12GraphicsCommandList* producer, void* jobHandle, void* privateOutput);
    bool EnsureSession();
    bool SessionStartFailed(const char* step, const char* err);
    void MigrateQueue(ID3D12CommandQueue* q);
    void RefreshRuntimeStatus();
    void ClearRuntimeStatus();
    void InvalidateFastInfo(uint32_t reason);
    void ResetHistoryNow();
    bool SendControls(const MochizukiNrControls* captured=nullptr);
    // Submission::Hooks::g_onListRecycled: routes to the backend constructed last, until it unregisters.
    static void OnListRecycled(ID3D12CommandList* list);
    void ListRecycled(ID3D12CommandList* list);
    void UnregisterListRecycled();
    bool Lmxxf() const { return runtimeFile == L"LmxxfNrRuntime.dll"; }
    uint32_t FrameInfoSize() const;
    void SetStatus(const char* s);

  public:
    LmxxfBackend(ID3D12Device* device, ID3D12CommandQueue* queue, const std::filesystem::path& directory,
                 const wchar_t* runtime = L"LmxxfNrRuntime.dll", bool ownLists = false);
    ~LmxxfBackend() override;
    LmxxfBackend(const LmxxfBackend&) = delete;
    LmxxfBackend& operator=(const LmxxfBackend&) = delete;

    ID3D12Resource* Record(ID3D12GraphicsCommandList*, const AmdPreSr::Frame&, const AmdPreSr::Settings&) override;
    bool DiagnosticMode() const {return diagnostic != LmxxfProbe::Mode::Off;}
    // Private commands live only on owned lists. game is used for split/lifecycle
    // identity; submit is a one-shot between callback and must acquire bridge
    // frameMutex before calling SubmitGameLists. This outer submit callback runs
    // outside jobMutex; SubmitGameLists invokes finish under jobMutex, after the
    // caller has acquired frameMutex.
    ID3D12Resource* RecordGame(ID3D12GraphicsCommandList* game, ID3D12GraphicsCommandList* producer,
        ID3D12GraphicsCommandList* outputs, const AmdPreSr::Frame&, const AmdPreSr::Settings&,
        std::function<void(ID3D12CommandQueue*)> submit);
    bool SubmitGameLists(ID3D12CommandList* game, ID3D12CommandQueue*, ID3D12CommandList* producer,
        ID3D12CommandList* outputs, bool allow, const std::function<bool(const MochizukiNrInfo*)>& finish);
    int PendingListIndex(UINT, ID3D12CommandList* const*) const override;
    void Submitting(ID3D12CommandQueue*, UINT, ID3D12CommandList* const*) override;
    void TraceBoundary(const std::string&) override;
    void Submitted(ID3D12CommandQueue*, UINT, ID3D12CommandList* const*) override;
    bool Shutdown() override;
    void OnProcessExit() override;
    void InvalidateHistory() override;
    std::string Status() const override;
    std::string RuntimeStatus() const override;
    ID3D12Resource* FirstPass() const override { return firstPass; }
    bool GraphicsRestartNeeded(UINT activePasses) const override;
    // What mochizuki's MochizukiNrGetInfo said when the render thread last asked (at most every 500 ms, with the
    // runtime status), for the menu. False while no mochizuki session runs. Never waits on a frame being recorded.
    static bool MochizukiInfo(MochizukiNrInfo& out);
    static bool TryMochizukiInfo(MochizukiNrInfo& out, uint64_t& published, bool& finalImage, uintptr_t& owner);
    // Exact session snapshot after Record; telemetry only. Unlike the menu cache
    // this cannot carry a prior network's identity across a model installation.
    bool ReadMochizukiInfo(MochizukiNrInfo& out) const;
    Live::Preparation Prepare(const AmdPreSr::Frame&, const AmdPreSr::Settings&, const ModelLayout* captured=nullptr, const MochizukiNrControls* controls=nullptr,
                              bool* confirmedPending=nullptr);
    Live::Preparation PrepareAsync(const AmdPreSr::Frame&,const AmdPreSr::Settings&,std::uint64_t epoch);
    bool Quiescent();
    bool RetireGeneration(); // CPU recording ownership; caller also proves its covering GPU fences
    void SetLiveDemand(bool);
    // NR without upscaling (constructed with ownLists): the host owns its command lists, so Record takes the producer
    // list and records only the inputs; RecordConsumer adds the outputs to a second list, and SubmitOwnLists executes
    // the producer, runs the network after it on the queue, then executes the consumer and retires the job.
    bool RecordConsumer(ID3D12GraphicsCommandList* consumer);
    // True only when this call's pending job was accepted by EnqueueHip. This is
    // SDK acceptance, not proof of neural dispatch or GPU completion. Valid
    // producer/consumer fallback lists still run when EnqueueHip refuses the job.
    using BeforeOwnConsumer = void (*)(void*,ID3D12CommandList*,const MochizukiNrInfo*) noexcept;
    struct OwnSubmission { bool producerExecuted=false, consumerExecuted=false, producerSignaled=false; };
    // Called synchronously after enqueue/current capability-gated proof, with the
    // output-copy list still open. Append selected work and Close, or throw.
    // Return true only for exact current observed model work; capture uses the
    // same decision. false selects source fallback but still executes the list.
    // On throw: producer may be live, consumer is NOT executed, Retire still runs;
    // caller must quarantine all affected resources/state until its owner recovers.
    using FinishOwnConsumer = std::function<bool(const MochizukiNrInfo*)>;
    bool SubmitOwnLists(ID3D12CommandQueue* q, ID3D12CommandList* producer, ID3D12CommandList* consumer,
                        BeforeOwnConsumer beforeConsumer=nullptr,void* consumerContext=nullptr,
                        const FinishOwnConsumer& finishConsumer={},OwnSubmission* outcome=nullptr,
                        ID3D12Fence* producerFence=nullptr,std::uint64_t producerValue=0);
};
} // namespace DlssNr::Backend
