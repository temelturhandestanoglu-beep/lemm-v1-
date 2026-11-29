#pragma once
#include "../submission/CommandListProxy.h"
#include "Selector.h"
#include "../../diagnostics/FaultEvidenceOperations.h"
#include "../submission/SubmissionHooks.h"
#include <array>
#include <atomic>
#include <cstdint>
#include <mutex>
#include <functional>
#include <unordered_map>

// Evaluate-time cut for lmxxf: Split the recording proxy, then HIP in the Execute between slot.
// Product call site is gated by SubmissionHooksWanted() (LmxxfWired() && NrBackend=lmxxf).
// AmdBridge calls this every Evaluate; no-op unless SubmissionHooksWanted(). Harnesses can call helpers directly.
namespace DlssNr::Backend::LmxxfCut
{
using EnqueueHipFn = int32_t (*)(void* session, void* job, void* command_queue);
using GetLastErrorFn = int32_t (*)(char* buffer, uint32_t buffer_chars);

// lastEnqueueRc when BetweenThunk ran but Pending was empty (HIP skipped).
constexpr int32_t kEnqueueSkipped = static_cast<int32_t>(0x534B4950);       // 'SKIP'
constexpr int32_t kEnqueueQueueMismatch = static_cast<int32_t>(0x514D4953); // 'QMIS'

struct PendingHip
{
    struct PublicWork
    {
        ID3D12CommandQueue* expectedQueue = nullptr; // retained by the callback owner
        std::function<void(ID3D12CommandQueue*)> submit;
        std::function<void(ID3D12CommandQueue*)> observeMismatch;
    };
    std::mutex mutex;
    // Public host dispatch is deferred until submission, so independent game
    // lists need independent callbacks. Existing owned pools admit at most 27
    // live/parked recordings; this bound rejects excess without replacing one.
    std::unordered_map<ID3D12CommandList*,PublicWork> publicWork;
    void* session = nullptr;
    void* job = nullptr;
    LmvEvidence::Correlation evidence{};
    EnqueueHipFn enqueueHip = nullptr;
    GetLastErrorFn getLastError = nullptr;
    ID3D12CommandList* targetList = nullptr; // Identity only; the backend owns the pending job.
    ID3D12CommandQueue* expectedQueue = nullptr;
    std::function<void(ID3D12CommandQueue*)> submitGame;
    std::array<char, 256> lastEnqueueError {};
    ID3D12CommandQueue* lastEnqueueQueue = nullptr;
    std::atomic<int> betweenHits { 0 };
    std::atomic<int> enqueueCalls { 0 };
    std::atomic<int> skippedHits { 0 };
    std::atomic<int32_t> lastEnqueueRc { 0 };
};

inline PendingHip& Pending()
{
    // Boundary: process-wide singleton. First product version is one NR session;
    // multi-feature / multi-context must not share this without a map keyed by session.
    static PendingHip p;
    return p;
}

// Set once by the process-exit hook (AmdBridge::Exit) before any teardown, and never cleared. It lives here, the
// lowest header the bridge, the backend and the standalone tests share, so BetweenThunk can read it without
// linking AmdBridge.cpp. Everyone else reads it through AmdBridge::Exiting().
inline std::atomic<bool> g_exiting { false };

inline void ClearPendingEnqueue()
{
    auto& p = Pending();
    std::lock_guard lock(p.mutex);
    p.session = nullptr;
    p.job = nullptr;
    p.enqueueHip = nullptr;
    p.getLastError = nullptr;
    p.targetList = nullptr;
    p.expectedQueue = nullptr;
    p.submitGame = {};
    p.publicWork.clear();
}

inline void ClearPendingEnqueueIfSubmitted(UINT count, ID3D12CommandList* const* lists)
{
    if (!lists)
        return;
    auto& p = Pending();
    std::lock_guard lock(p.mutex);
    for (UINT i = 0; i < count; ++i)
    {
        p.publicWork.erase(lists[i]);
        if (p.targetList && lists[i] == p.targetList)
        {
            p.session = nullptr;
            p.job = nullptr;
            p.enqueueHip = nullptr;
            p.getLastError = nullptr;
            p.targetList = nullptr;
            p.expectedQueue = nullptr;
            p.submitGame = {};
        }
    }
}

// The list was Reset or released without being executed, so its between-slot will never run. Clears only while the
// pending enqueue is still that list's and that job's, so a newer arm survives.
inline void ClearPendingEnqueueIf(ID3D12CommandList* list, void* job)
{
    if (!list)
        return;
    auto& p = Pending();
    std::lock_guard lock(p.mutex);
    if (!job) p.publicWork.erase(list);
    if (p.targetList != list || p.job != job)
        return;
    p.session = nullptr;
    p.job = nullptr;
    p.enqueueHip = nullptr;
    p.getLastError = nullptr;
    p.targetList = nullptr;
    p.expectedQueue = nullptr;
    p.submitGame = {};
}

inline void BetweenThunk(ID3D12CommandQueue* queue, ID3D12CommandList* list, void* /*ctx*/)
{
    // Past the exit hook nothing new enters the runtime; the list's halves still run, in order.
    if (g_exiting.load(std::memory_order_acquire))
        return;
    auto& p = Pending();
    PendingHip::PublicWork current;
    {
        std::lock_guard lock(p.mutex);
        if (auto found=p.publicWork.find(list);found!=p.publicWork.end()) {
            current=std::move(found->second);
            p.publicWork.erase(found); // consume before the callback can reenter
        }
    }
    if (current.submit)
    {
        bool same=queue&&current.expectedQueue&&queue==current.expectedQueue;
        if(!same&&queue&&current.expectedQueue) {
            IUnknown *actual=nullptr,*expected=nullptr;
            queue->QueryInterface(IID_IUnknown,reinterpret_cast<void**>(&actual));
            current.expectedQueue->QueryInterface(IID_IUnknown,reinterpret_cast<void**>(&expected));
            same=actual&&expected&&actual==expected;
            if(actual)actual->Release();
            if(expected)expected->Release();
        }
        if(!same) {
            p.skippedHits.fetch_add(1,std::memory_order_relaxed);
            p.lastEnqueueRc.store(kEnqueueQueueMismatch,std::memory_order_relaxed);
            if(current.observeMismatch)current.observeMismatch(queue);
            return;
        }
        p.betweenHits.fetch_add(1,std::memory_order_relaxed);
        current.submit(queue);
        return;
    }
    void* session;
    void* job;
    LmvEvidence::Correlation evidence{};
    EnqueueHipFn fn;
    GetLastErrorFn getLastError = nullptr;
    bool match = true;
    bool publicWork = false;
    std::function<void(ID3D12CommandQueue*)> submitGame;
    {
        std::lock_guard lock(p.mutex);
        if (!p.targetList || p.targetList != list)
            return;
        publicWork = p.submitGame && !p.enqueueHip && !p.session && !p.job;
        if (!publicWork && !(p.enqueueHip && p.session && p.job))
        {
            p.skippedHits.fetch_add(1, std::memory_order_relaxed);
            p.lastEnqueueError = {};
            p.lastEnqueueQueue = nullptr;
            p.lastEnqueueRc.store(kEnqueueSkipped, std::memory_order_relaxed);
            p.targetList = nullptr;
            p.expectedQueue = nullptr;
            p.submitGame = {};
            return;
        }
        if (p.expectedQueue && queue)
        {
            match = (queue == p.expectedQueue);
            if (!match)
            {
                IUnknown* id1 = nullptr;
                IUnknown* id2 = nullptr;
                queue->QueryInterface(IID_IUnknown, reinterpret_cast<void**>(&id1));
                p.expectedQueue->QueryInterface(IID_IUnknown, reinterpret_cast<void**>(&id2));
                match = (id1 && id2 && id1 == id2);
                if (id1)
                    id1->Release();
                if (id2)
                    id2->Release();
            }
            if (!match)
            {
                p.skippedHits.fetch_add(1, std::memory_order_relaxed);
            }
        }
        else if (publicWork)
            match = false; // Public owned work must have a known actual queue.
        submitGame = std::move(p.submitGame);
        // Consume before call so a nested submission cannot enqueue twice.
        session = p.session;
        job = p.job;
        evidence = p.evidence;
        fn = p.enqueueHip;
        getLastError = p.getLastError;
        p.session = nullptr;
        p.job = nullptr;
        p.enqueueHip = nullptr;
        p.getLastError = nullptr;
        p.targetList = nullptr;
        p.expectedQueue = nullptr;
        p.submitGame = {};
    }
    p.betweenHits.fetch_add(1, std::memory_order_relaxed);
    // Game producer has no private transfers: the owned producer, enqueue and
    // mandatory outputs/effects all execute inside this one-shot callback. It
    // takes frameMutex before any backend job lock, never the reverse.
    if (submitGame)
    {
        // Public FFX contexts do not have Mochizuki's queue-migration contract.
        // Consume a foreign/null queue once, preserving the producer's current
        // fallback image, rather than enter the bound context on that queue.
        if (publicWork && !match) {
            p.lastEnqueueRc.store(kEnqueueQueueMismatch,std::memory_order_relaxed);
            return;
        }
        submitGame(queue);
        return;
    }
    p.enqueueCalls.fetch_add(1, std::memory_order_relaxed);
    const auto invoke=[&] {
        LmvEvidence::Context context(evidence);
        return LmvEvidence::ExactStatus(LmvEvidence::Site::MochiDirectEnqueue,LmvEvidence::ResultDomain::Lmxxf,0,
            [&] { return fn(session,job,queue); },LmvEvidence::Object(job));
    };
    const int32_t rc = fn ? invoke() : -1;
    std::array<char, 256> error {};
    if (getLastError)
        getLastError(error.data(), static_cast<uint32_t>(error.size()));
    error.back() = 0;
    {
        std::lock_guard lock(p.mutex);
        if (!match)
        {
            if (rc == 0)
            {
                p.lastEnqueueRc.store(kEnqueueQueueMismatch, std::memory_order_relaxed);
                if (error[0] != 0)
                    p.lastEnqueueError = error;
                else
                {
                    // The text below ("output zeroed") holds for lmxxf only, which clears its output on a queue
                    // other than the session's so that the original colour passes through (it normally says so in
                    // its own error, used above). It is wrong for a runtime with MOCHIZUKI_NR_FEATURE_ANY_QUEUE
                    // (mochizuki): rc 0 there means the network ran on this queue after it waited for the last
                    // frame (Session::Follow; that frame may look wrong and the history restarts), nothing was
                    // zeroed, and the host keeps the session; only a network that fails on a frame passes that
                    // frame's colour through. So for mochizuki this rc/text only records that the queue changed.
                    std::array<char, 256> errBuf {};
                    std::snprintf(
                        errBuf.data(), errBuf.size(),
                        "command queue %p does not match session queue (output zeroed for original Color passthrough)",
                        reinterpret_cast<void*>(queue));
                    p.lastEnqueueError = errBuf;
                }
            }
            else
            {
                p.lastEnqueueRc.store(rc, std::memory_order_relaxed);
                p.lastEnqueueError = error;
            }
        }
        else
        {
            p.lastEnqueueError = error;
            p.lastEnqueueRc.store(rc, std::memory_order_relaxed);
        }
        p.lastEnqueueQueue = queue;
    }
}

// QI for ILogicalCommandList and SplitSegments. S_FALSE = not our proxy (cannot sandwich).
inline HRESULT TrySplitAtEvaluate(ID3D12GraphicsCommandList* cmd)
{
    if (!cmd)
        return E_INVALIDARG;
    DlssNr::Submission::ILogicalCommandList* logical = nullptr;
    if (FAILED(cmd->QueryInterface(__uuidof(DlssNr::Submission::ILogicalCommandList),
                                   reinterpret_cast<void**>(&logical))) ||
        !logical)
        return S_FALSE;
    const HRESULT hr = logical->SplitSegments();
    logical->Release();
    return hr;
}

inline void SetPendingEnqueue(void* session, void* job, EnqueueHipFn enqueueHip, GetLastErrorFn getLastError,
                              ID3D12CommandList* targetList, ID3D12CommandQueue* expectedQueue = nullptr,
                              std::function<void(ID3D12CommandQueue*)> submitGame = {}, LmvEvidence::Correlation evidence = {})
{
    auto& p = Pending();
    std::lock_guard lock(p.mutex);
    p.session = session;
    p.job = job;
    p.evidence = evidence;
    p.enqueueHip = enqueueHip;
    p.getLastError = getLastError;
    p.targetList = targetList;
    p.expectedQueue = expectedQueue;
    p.submitGame = std::move(submitGame);
}

inline bool HasPendingWork(ID3D12CommandList* list)
{
    auto& p=Pending();std::lock_guard lock(p.mutex);return p.publicWork.contains(list);
}
inline bool SetPendingWork(ID3D12CommandList* list, ID3D12CommandQueue* queue,
                           std::function<void(ID3D12CommandQueue*)> work,
                           std::function<void(ID3D12CommandQueue*)> observeMismatch = {})
{
    if(!list||!queue||!work)return false;
    auto& p=Pending();std::lock_guard lock(p.mutex);
    if(p.publicWork.contains(list)||p.publicWork.size()>=32)return false;
    p.publicWork.emplace(list,PendingHip::PublicWork{queue,std::move(work),std::move(observeMismatch)});
    return true;
}

struct EnqueueDiagnostic
{
    int32_t rc = 0;
    std::array<char, 256> error {};
    ID3D12CommandQueue* queue = nullptr;
};

inline EnqueueDiagnostic LastEnqueueDiagnostic()
{
    auto& p = Pending();
    std::lock_guard lock(p.mutex);
    return { p.lastEnqueueRc.load(std::memory_order_relaxed), p.lastEnqueueError, p.lastEnqueueQueue };
}

inline void ArmBetweenSlot() { DlssNr::Submission::Hooks::SetBetween(&BetweenThunk, nullptr); }

inline void DisarmBetweenSlot()
{
    DlssNr::Submission::Hooks::SetBetween(nullptr, nullptr);
    ClearPendingEnqueue();
}

// Product Evaluate/Before hook. Split + SetPendingEnqueue live in LmxxfBackend::Record
// (after RecordInputs). Kept as a no-op gate so call sites stay stable.
inline void OnEvaluateBeforeRecord(ID3D12GraphicsCommandList* /*cmd*/)
{
    if (!DlssNr::Backend::SubmissionHooksWanted())
        return;
}
} // namespace DlssNr::Backend::LmxxfCut
