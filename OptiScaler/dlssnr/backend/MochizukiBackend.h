#pragma once
#include "Host.h"
#include "../Status222.h"
#include "MochizukiEvaluateCut.h"
#include <atomic>
#include <filesystem>
#include <mutex>

struct MochizukiNrInfo; // mochizuki_runtime/MochizukiNrControls.h

namespace DlssNr::Backend
{
// Record: PrepareFrame → RecordInputs → Split → RecordOutputs → SetPendingEnqueue(EnqueueNetwork).
class MochizukiBackend final : public Host
{
    ID3D12Device* device = nullptr;
    ID3D12CommandQueue* queue = nullptr; // Swapped only by MigrateQueue, under recordMutex and jobMutex.
    std::filesystem::path directory;
    void* runtimeDll = nullptr; // HMODULE
    void* session = nullptr;
    bool sessionReady = false;
    // mochizuki: failed session starts since the last good one, when the next may run, and the permanent latch
    // set when the runtime reports this GPU or driver unsupported. Render thread only.
    uint32_t sessionFailures = 0;
    ULONGLONG nextSessionRetry = 0;
    bool sessionUnavailable = false;
    uint64_t frameId = 0; // Advanced only when a frame reaches PrepareFrame.
    float GameExposure(ID3D12GraphicsCommandList* cmd, const AmdPreSr::Frame& frame);
    // Both strings are written by the render, submit and exit threads and copied by the menu.
    mutable std::mutex statusMutex;
    std::string status { "mochizuki: idle" };
    std::string runtimeStatus;           // api GetStatus, refreshed by Record at most every 500 ms
    ULONGLONG runtimeStatusTick = 0;     // Render thread only.
    std::atomic<bool> exiting { false }; // Set by OnProcessExit; every entry point returns early after it.
    // Deferred menu invalidation or a failed submission. Only Record can clear its local guide history.
    std::atomic<bool> historyResetPending { false };
    // Function table copied from MochizukiNrGetApi (opaque here to keep header free of C ABI).
    struct Api;
    Api* api = nullptr;
    struct PendingJobInfo
    {
        void* job = nullptr;
        ID3D12CommandList* cmd = nullptr;
        uint64_t inputId = 0; // Paired with PrepareFrame's frame_id.
        uint64_t reservation = 0;
        bool mayShowDelayed = true, modelEnabled = false;
    };
    mutable std::mutex recordMutex; // The runtime session has one active job.
    mutable std::mutex jobMutex;
    PendingJobInfo pendingJobInfo;
    struct Observation
    {
        uint64_t reservation = 0, bench = 0;
        Status222::View view {};
    } observation;
    // pendingJobInfo.cmd, written under jobMutex and read without it: every proxy Reset and final Release reaches
    // ListRecycled, and one on a list without the job must cost a load, not the lock.
    std::atomic<ID3D12CommandList*> pendingList { nullptr };
    // ListRecycled is cancelling the pending job outside jobMutex (under jobMutex).
    bool cancelling = false;
    // The queue that executed the last job, when it is not the session's (AddRef'd; under jobMutex). Record
    // migrates the session to it on the render thread, never the submit thread.
    ID3D12CommandQueue* migrateTo = nullptr;
    // mochizuki's guides as its runtime takes them (MochizukiGuides.h), and the last frame's jitter for their step.
    std::unique_ptr<class MochizukiGuides> guides;
    float lastJitterX = 0.f, lastJitterY = 0.f;
    bool haveJitter = false;
    // Active extents can change while the Vulkan images and reuse stage keep the same capacity.
    // Record commits this only after recording the inputs and outputs. Empty means no usable anchor.
    struct ReuseGrid
    {
        UINT width = 0, height = 0, motionWidth = 0, motionHeight = 0;
        bool crop = false;
        bool interleavedPair = false;
        bool operator==(const ReuseGrid&) const = default;
    } lastReuseGrid;
    // The last frame that reached PrepareFrame, to tell a second Evaluate of that same frame (NBA 2K27 sends one
    // before the first list is executed) from a new one while its job is pending. Render thread, under recordMutex.
    struct LastFrame
    {
        ID3D12Resource* colour = nullptr;
        UINT width = 0, height = 0;
        float jitterX = 0.f, jitterY = 0.f;
        ULONGLONG tick = 0;     // GetTickCount64 when it was recorded
        ULONGLONG interval = 0; // from the frame before it, 0 when unknown

        bool Matches(const AmdPreSr::Frame& input, ULONGLONG elapsed) const noexcept
        {
            const bool jittered = input.jitterX != 0.f || input.jitterY != 0.f;
            return !input.reset && input.colour == colour && input.width == width && input.height == height &&
                   input.jitterX == jitterX && input.jitterY == jitterY &&
                   (jittered || (interval && elapsed * 2 < interval));
        }
    } lastFrame;
    bool repeatLogged = false;
    bool boundaryLogged = false;
    // Person protection: the last Record's first pass (MZ_NR_FRAME_FLAG_FIRST_PASS), and whether the runtime
    // refused the flag (one from before it), which then is not asked again.
    ID3D12Resource* firstPass = nullptr;
    bool firstPassRefused = false;

    bool EnsureRuntime();
    ID3D12Resource* FinishRecord(ID3D12GraphicsCommandList* recordCmd, void* jobHandle, void* privateOutput);
    bool ownLists = false; // the constructor's: see RecordConsumer
    ID3D12Resource* RecordProducer(ID3D12GraphicsCommandList* producer, void* jobHandle, void* privateOutput);
    bool EnsureSession();
    bool SessionStartFailed(const char* step, const char* err);
    void MigrateQueue(ID3D12CommandQueue* q);
    void RefreshRuntimeStatus();
    void ClearRuntimeStatus();
    void ResetHistoryNow();
    void ResetTemporalNow();
    void RequestReset(bool subrectOnly);
    bool SendControls();
    // Submission::Hooks::g_onListRecycled: routes to the backend constructed last, until it unregisters.
    static void OnListRecycled(ID3D12CommandList* list);
    void ListRecycled(ID3D12CommandList* list);
    void UnregisterListRecycled();
    uint32_t FrameInfoSize() const;
    void SetStatus(const char* s);

  public:
    MochizukiBackend(ID3D12Device* device, ID3D12CommandQueue* queue, const std::filesystem::path& directory,
                     bool ownLists = false);
    ~MochizukiBackend() override;
    MochizukiBackend(const MochizukiBackend&) = delete;
    MochizukiBackend& operator=(const MochizukiBackend&) = delete;

    ID3D12Resource* Record(ID3D12GraphicsCommandList*, const AmdPreSr::Frame&, const AmdPreSr::Settings&) override;
    bool CanKeepNetwork(ID3D12CommandQueue*) override;
    bool PendingGameList() const noexcept { return pendingList.load(std::memory_order_acquire) != nullptr; }
    // Query only a live reservation. A concurrent submission falls back to Record's ordinary recheck.
    bool PendingDuplicate(ID3D12CommandList* list, const AmdPreSr::Frame& input) const
    {
        if (!PendingGameList())
            return false;
        std::unique_lock lock(jobMutex, std::try_to_lock);
        // FinishRecord publishes lastFrame under this mutex. A new frame cannot overwrite it until
        // the pending job is retired or cancelled under the same mutex.
        return lock && pendingJobInfo.job && pendingJobInfo.cmd && pendingJobInfo.reservation &&
               (pendingJobInfo.cmd == list || lastFrame.Matches(input, GetTickCount64() - lastFrame.tick));
    }
    // Set by the synchronous Record on this thread only. An older status snapshot or a
    // different game's Present path must not classify an ordinary refusal as startup.
    inline static thread_local bool waitingForBuild = false;
    bool HoldPresentGrid(UINT oldWidth, UINT oldHeight, UINT width, UINT height, UINT64 extraBytes,
                         DXGI_FORMAT targetColour, ID3D12Resource* outer, bool firstPass,
                         AmdPreSr::Frame::GridSettings& snapshot);
    int PendingListIndex(UINT, ID3D12CommandList* const*) const override;
    void Submitting(ID3D12CommandQueue*, UINT, ID3D12CommandList* const*) override;
    void TraceBoundary(const std::string&) override;
    void ObserveRecord(ID3D12CommandList* list, const Status222::View& view, uint64_t bench) noexcept;
    void Submitted(ID3D12CommandQueue*, UINT, ID3D12CommandList* const*) override;
    bool Shutdown() override;
    void OnProcessExit() override;
    void InvalidateHistory() override;
    void InvalidateSubrect() override;
    std::string Status() const override;
    void AppendStatus(std::string& line) const;
    std::string RuntimeStatus() const override;
    ID3D12Resource* FirstPass() const override { return firstPass; }
    bool GraphicsRestartNeeded(UINT activePasses) const override;
    bool Reserve(UINT width, UINT height, DXGI_FORMAT format) override;
    // What mochizuki's MochizukiNrGetInfo said when the render thread last asked (at most every 500 ms, with the
    // runtime status), for the menu. False while no mochizuki session runs. Never waits on a frame being recorded.
    static bool MochizukiInfo(MochizukiNrInfo& out);
    // NR without upscaling (constructed with ownLists): the host owns its command lists, so Record takes the producer
    // list and records only the inputs; RecordConsumer adds the outputs to a second list, and SubmitOwnLists executes
    // the producer, runs the network after it on the queue, then executes the consumer and retires the job.
    bool RecordConsumer(ID3D12GraphicsCommandList* consumer);
    // Terminal Present, after RecordConsumer. The accepted controls for this job can differ from the menu.
    bool MayShowDelayed() const;
    // exec: how the lists reach the queue, for a caller inside a submission (the between slot holds the queue hook,
    // so it passes the raw ExecuteCommandLists); null = the queue's own.
    // Optional for a one-frame comparison. Enqueue can return OK with a pass-through image.
    using ExecFn = void(WINAPI*)(ID3D12CommandQueue*, UINT, ID3D12CommandList* const*);
    // Optional, synchronous binding just before the consumer runs. No backend calls from the callback.
    // Keep currentId on warm-up, but only use sourceId and age when valid. IDs are backend-local.
    struct FrameOrigin
    {
        uint64_t currentId = 0, sourceId = 0;
        uint32_t age = 0;
        bool valid = false;
        bool submitted = false, clean = false, bypass = false;
        uint64_t inputId = 0;
    };
    FrameOrigin ReadOrigin() const;
    using BindOrigin = void (*)(void*, const FrameOrigin&) noexcept;
    void SubmitOwnLists(ID3D12CommandQueue* q, ID3D12CommandList* producer, ID3D12CommandList* consumer,
                        ExecFn exec = nullptr, bool* networkRan = nullptr, BindOrigin bind = nullptr,
                        void* opaque = nullptr, FrameOrigin* reported = nullptr);
    // Own lists that will not be submitted: the job recorded into them is dropped.
    void CancelOwnLists();
};
} // namespace DlssNr::Backend
