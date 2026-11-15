#pragma once
#include "SubmissionTls.h"
#include <d3d12.h>
#include <cstdint>
#include <mutex>
#include <new>
#include <vector>

namespace DlssNr::Submission
{
enum class Phase : uint32_t
{
    Idle = 0,
    RecordingProducer = 1,
    RecordingContinuation = 2,
    Closed = 3,
};

// Optional between-slot callback executed after the producer command list has been submitted
// to the queue, but before the continuation command list is submitted.
using BetweenCallback = void (*)(ID3D12CommandQueue* queue, void* ctx);

// Bookkeeping for one logical list mapped to producer + optional continuation.
// Not a COM proxy: callers record on Current(). Game wrapping is a later increment.
class LogicalList
{
    struct RetiredCont
    {
        ID3D12CommandAllocator* alloc = nullptr;
        ID3D12GraphicsCommandList* list = nullptr;
        ID3D12CommandAllocator* producerAlloc = nullptr;
        UINT64 fenceValue = 0;
    };
    struct QueueOwner
    {
        IUnknown* identity = nullptr;
        UINT64 fenceValue = 0;
    };

    mutable std::recursive_mutex lifecycleMutex;
    ID3D12Device* device = nullptr;
    ID3D12CommandAllocator* producerAlloc = nullptr;
    ID3D12GraphicsCommandList* producer = nullptr;
    ID3D12CommandAllocator* contAlloc = nullptr;
    ID3D12GraphicsCommandList* continuation = nullptr;
    ID3D12Fence* retireFence = nullptr;
    UINT64 retireFenceValue = 0;
    std::vector<RetiredCont> retired;
    uint64_t generation = 0;
    Phase phase = Phase::Idle;
    bool split = false;
    bool executed = false;
    // Set before the first actual submit; only a successful Signal clears it.
    // A later signal or Reset must never turn an unconfirmed submit into proof.
    bool unconfirmedSubmission = false;
    bool executing = false;
    IUnknown* lastQueueIdentity = nullptr; // borrowed from queueOwners
    std::vector<QueueOwner> queueOwners;

    static void ReleaseIf(IUnknown*& p)
    {
        if (p)
        {
            p->Release();
            p = nullptr;
        }
    }

    HRESULT EnsureRetireFence()
    {
        if (retireFence || !device)
            return retireFence ? S_OK : E_UNEXPECTED;
        return device->CreateFence(0, D3D12_FENCE_FLAG_NONE, IID_PPV_ARGS(&retireFence));
    }

    bool DeviceRemoved() const
    {
        return device && FAILED(device->GetDeviceRemovedReason());
    }

    void FlushQueueOwners(UINT64 done, bool removed)
    {
        if (!removed && (executing || unconfirmedSubmission || done == UINT64_MAX)) return;
        size_t write = 0;
        for (size_t i = 0; i < queueOwners.size(); ++i)
        {
            auto& owner = queueOwners[i];
            if (removed || owner.fenceValue <= done)
            {
                if (lastQueueIdentity == owner.identity) lastQueueIdentity = nullptr;
                ReleaseIf(owner.identity);
            }
            else
                queueOwners[write++] = owner;
        }
        queueOwners.resize(write);
    }

    // Free only entries whose fence value is actually complete.
    // On wait failure/timeout, keep ownership of everything still in flight.
    void FlushRetired(bool waitAll)
    {
        if (!retireFence)
            return;
        UINT64 done = retireFence->GetCompletedValue();
        if (waitAll && !unconfirmedSubmission && !DeviceRemoved() && done != UINT64_MAX && retireFenceValue > done)
        {
            HANDLE ev = CreateEventW(nullptr, FALSE, FALSE, nullptr);
            if (ev)
            {
                if (SUCCEEDED(retireFence->SetEventOnCompletion(retireFenceValue, ev)))
                {
                    const DWORD wr = WaitForSingleObject(ev, 30000);
                    (void) wr; // success or not: always re-read completed value below
                }
                CloseHandle(ev);
            }
            // Never treat the target fence value as done unless GetCompletedValue says so.
            done = retireFence->GetCompletedValue();
        }
        size_t w = 0;
        const bool removed = DeviceRemoved();
        for (size_t i = 0; i < retired.size(); ++i)
        {
            // UINT64_MAX is the removed-device sentinel, not normal completion.
            if (removed || (done != UINT64_MAX && retired[i].fenceValue <= done))
            {
                IUnknown* a = retired[i].alloc;
                IUnknown* l = retired[i].list;
                IUnknown* p = retired[i].producerAlloc;
                retired[i].alloc = nullptr;
                retired[i].list = nullptr;
                retired[i].producerAlloc = nullptr;
                ReleaseIf(a);
                ReleaseIf(l);
                ReleaseIf(p);
            }
            else
            {
                if (w != i)
                    retired[w] = retired[i];
                ++w;
            }
        }
        retired.resize(w);
        FlushQueueOwners(done, removed);
    }

    // Intentionally leak COM refs so GPU-live allocators are never freed on a failed wait.
    void AbandonUnfinishedRetired()
    {
        for (size_t i = 0; i < retired.size(); ++i)
        {
            retired[i].alloc = nullptr;
            retired[i].list = nullptr;
            retired[i].producerAlloc = nullptr;
        }
        retired.clear();
    }

    bool ContinuationStillInFlight() const
    {
        if (DeviceRemoved())
            return false;
        if (unconfirmedSubmission)
            return true;
        if (!executed)
            return false;
        if (!retireFence || retireFenceValue == 0)
            return true;
        const auto done = retireFence->GetCompletedValue();
        return done == UINT64_MAX || done < retireFenceValue;
    }

    // Capacity is reserved before native Reset so this ownership transfer cannot
    // allocate or fail after the old recording has already been invalidated.
    void RetireCurrentRecording(UINT64 fenceValue)
    {
        RetiredCont r {};
        r.alloc = contAlloc;
        r.list = continuation;
        r.producerAlloc = producerAlloc;
        r.fenceValue = fenceValue;
        contAlloc = nullptr;
        continuation = nullptr;
        producerAlloc = nullptr;
        retired.push_back(r);
    }

  public:
    ~LogicalList() { Release(); }

    LogicalList() = default;
    LogicalList(const LogicalList&) = delete;
    LogicalList& operator=(const LogicalList&) = delete;

    uint64_t Generation() const { std::lock_guard lock(lifecycleMutex); return generation; }
    Phase GetPhase() const { std::lock_guard lock(lifecycleMutex); return phase; }
    bool WasSplit() const { std::lock_guard lock(lifecycleMutex); return split; }

    ID3D12GraphicsCommandList* Current() const
    {
        std::lock_guard lock(lifecycleMutex);
        if (phase == Phase::RecordingContinuation)
            return continuation;
        // Closed (incl. CreateCommandList1 before first Reset) still exposes producer for GetDevice/QI.
        if (phase == Phase::RecordingProducer || phase == Phase::Closed)
            return producer;
        return nullptr;
    }

    HRESULT BindProducer(ID3D12Device* dev, ID3D12CommandAllocator* alloc, ID3D12GraphicsCommandList* list)
    {
        std::lock_guard lock(lifecycleMutex);
        if (executing) return E_UNEXPECTED;
        if (!dev || !alloc || !list)
            return E_INVALIDARG;
        Release();
        device = dev;
        device->AddRef();
        producerAlloc = alloc;
        producerAlloc->AddRef();
        producer = list;
        producer->AddRef();
        phase = Phase::RecordingProducer;
        split = false;
        executed = false;
        ++generation;
        return S_OK;
    }

    // CreateCommandList1: closed list, allocator arrives on first Reset.
    HRESULT BindClosedProducer(ID3D12Device* dev, ID3D12GraphicsCommandList* list)
    {
        std::lock_guard lock(lifecycleMutex);
        if (executing) return E_UNEXPECTED;
        if (!dev || !list)
            return E_INVALIDARG;
        Release();
        device = dev;
        device->AddRef();
        producer = list;
        producer->AddRef();
        producerAlloc = nullptr;
        phase = Phase::Closed;
        split = false;
        executed = false;
        ++generation;
        return S_OK;
    }

    HRESULT Split()
    {
        std::lock_guard lock(lifecycleMutex);
        if (executing) return E_UNEXPECTED;
        if (phase != Phase::RecordingProducer || !device || !producer)
            return E_UNEXPECTED;
        // Allocate before closing the producer: allocation failure must leave recording usable.
        ID3D12CommandAllocator* nextAlloc = nullptr;
        ID3D12GraphicsCommandList* nextList = nullptr;
        HRESULT hr = device->CreateCommandAllocator(D3D12_COMMAND_LIST_TYPE_DIRECT, IID_PPV_ARGS(&nextAlloc));
        if (FAILED(hr))
            return hr;
        // Continuation must be a real list, not another proxy (hook re-entrancy).
        SuppressProxyWrap suppress;
        hr = device->CreateCommandList(0, D3D12_COMMAND_LIST_TYPE_DIRECT, nextAlloc, nullptr, IID_PPV_ARGS(&nextList));
        if (FAILED(hr))
        {
            nextAlloc->Release();
            return hr;
        }
        hr = producer->Close();
        if (FAILED(hr))
        {
            nextList->Release();
            nextAlloc->Release();
            return hr;
        }
        contAlloc = nextAlloc;
        continuation = nextList;
        phase = Phase::RecordingContinuation;
        split = true;
        return S_OK;
    }

    HRESULT Close()
    {
        std::lock_guard lock(lifecycleMutex);
        if (executing) return E_UNEXPECTED;
        ID3D12GraphicsCommandList* cur = Current();
        if (!cur)
            return phase == Phase::Closed ? S_OK : E_UNEXPECTED;
        const HRESULT hr = cur->Close();
        if (FAILED(hr))
            return hr;
        phase = Phase::Closed;
        return S_OK;
    }

    // Optional between-slot callback executed after the producer command list has been submitted
    // to the queue, but before the continuation command list is submitted.
    using BetweenCallback = void (*)(ID3D12CommandQueue* queue, void* ctx);

    // Closed lists may be re-submitted after prior GPU work (D3D12 allows multiple Execute).
    HRESULT Execute(ID3D12CommandQueue* queue, BetweenCallback between = nullptr, void* betweenCtx = nullptr)
    {
        // Different queue threads must share one ordering decision and fence
        // sequence. Recursive locking lets callbacks inspect state, while the
        // executing/unconfirmed guards reject lifecycle changes from callbacks.
        std::lock_guard lock(lifecycleMutex);
        if (!queue || !producer)
            return E_INVALIDARG;
        if (executing || unconfirmedSubmission || retireFenceValue >= UINT64_MAX - 1)
            return E_UNEXPECTED;
        if (device)
        {
            const auto removed = device->GetDeviceRemovedReason();
            if (FAILED(removed)) return removed;
        }
        if (phase == Phase::RecordingProducer || phase == Phase::RecordingContinuation)
        {
            const HRESULT hr = Close();
            if (FAILED(hr))
                return hr;
        }
        if (phase != Phase::Closed)
            return E_UNEXPECTED;
        // Fence must exist before submit so Reset/Release can retain on failure.
        HRESULT hr = EnsureRetireFence();
        if (FAILED(hr))
            return hr;
        const auto done = retireFence->GetCompletedValue();
        if (done == UINT64_MAX)
            return E_UNEXPECTED;

        // Compare COM identities, not interface addresses. A queue is owned
        // until its own last submission is proven complete on the ordered fence.
        IUnknown* identity = nullptr;
        hr = queue->QueryInterface(IID_PPV_ARGS(&identity));
        if (FAILED(hr) || !identity)
            return FAILED(hr) ? hr : E_NOINTERFACE;
        // The temporary QI reference also keeps the incoming queue alive if its
        // earlier completed ownership is pruned here.
        FlushRetired(false);
        size_t ownerIndex = queueOwners.size();
        for (size_t i = 0; i < queueOwners.size(); ++i)
            if (queueOwners[i].identity == identity) ownerIndex = i;
        const bool owned = ownerIndex < queueOwners.size();
        if (!owned)
        {
            if (queueOwners.size() == queueOwners.max_size()) { identity->Release(); return E_OUTOFMEMORY; }
            try { queueOwners.reserve(queueOwners.size() + 1); }
            catch (const std::bad_alloc&) { identity->Release(); return E_OUTOFMEMORY; }
        }
        if (lastQueueIdentity && lastQueueIdentity != identity && done < retireFenceValue)
        {
            hr = queue->Wait(retireFence, retireFenceValue);
            if (FAILED(hr)) { identity->Release(); return hr; } // no producer/continuation submitted here
        }
        if (owned) identity->Release(); // existing stored identity keeps its reference
        else queueOwners.push_back({identity, 0}); // capacity was reserved before queue Wait
        lastQueueIdentity = identity;

        // Bypass Detoured ECL (AmdBridge Submitted / expand). Internal producer submit
        // must not ClearPendingEnqueue before the HIP between-slot runs.
        LogicalExecuteScope logicalExecScope;
        struct ExecutionGuard { bool& active; ~ExecutionGuard() { active = false; } } running { executing };
        executing = true;
        unconfirmedSubmission = true;
        executed = true;
        try
        {
            ID3D12CommandList* first = producer;
            if (g_rawExecuteCommandLists)
                g_rawExecuteCommandLists(queue, 1, &first);
            else
                queue->ExecuteCommandLists(1, &first);
            if (split)
                g_splitSubmissions.fetch_add(1, std::memory_order_relaxed);
            if (split && between)
                between(queue, betweenCtx);
            if (split && continuation)
            {
                ID3D12CommandList* second = continuation;
                if (g_rawExecuteCommandLists)
                    g_rawExecuteCommandLists(queue, 1, &second);
                else
                    queue->ExecuteCommandLists(1, &second);
                g_continuationSubmissions.fetch_add(1, std::memory_order_relaxed);
            }
            // Completion credential covers producer, queue-local between work and continuation.
            const UINT64 v = retireFenceValue + 1;
            hr = queue->Signal(retireFence, v);
            if (FAILED(hr)) return hr;
            retireFenceValue = v;
            queueOwners[ownerIndex].fenceValue = v;
            unconfirmedSubmission = false;
        }
        catch (...) { return E_FAIL; } // partial submit retains the sticky unconfirmed state
        return S_OK;
    }

    HRESULT Reset(ID3D12CommandAllocator* alloc, ID3D12PipelineState* initial)
    {
        std::lock_guard lock(lifecycleMutex);
        if (!producer || !alloc)
            return E_INVALIDARG;
        if (executing || unconfirmedSubmission)
            return E_UNEXPECTED;
        // Still recording: cannot Reset (matches "must be closed" spirit).
        if (phase == Phase::RecordingProducer || phase == Phase::RecordingContinuation)
            return E_UNEXPECTED;
        const bool pending = ContinuationStillInFlight();
        if (pending)
        {
            if (retired.size() == retired.max_size()) return E_OUTOFMEMORY;
            try { retired.reserve(retired.size() + 1); }
            catch (const std::bad_alloc&) { return E_OUTOFMEMORY; }
        }
        // A rejected Reset must preserve the closed generation (including its continuation).
        const HRESULT hr = producer->Reset(alloc, initial);
        if (FAILED(hr))
            return hr;
        // CreateCommandList1 path: first Reset supplies the producer allocator.
        // Closed never-executed (Create→Close→Reset) and post-Execute are both OK.
        FlushRetired(false);
        if (pending)
            RetireCurrentRecording(retireFenceValue);
        else if (continuation || contAlloc)
        {
            // Never submitted, completed, or a confirmed removed device.
            IUnknown* c = continuation;
            IUnknown* a = contAlloc;
            continuation = nullptr;
            contAlloc = nullptr;
            ReleaseIf(c);
            ReleaseIf(a);
        }
        alloc->AddRef();
        if (producerAlloc)
            producerAlloc->Release();
        producerAlloc = alloc;
        phase = Phase::RecordingProducer;
        split = false;
        executed = false;
        ++generation;
        return S_OK;
    }

    void Release()
    {
        std::lock_guard lock(lifecycleMutex);
        // A same-thread between callback cannot dismantle the enclosing submit.
        // Other threads wait for its whole admission/submit/signal transaction.
        if (executing) return;
        FlushRetired(true);
        // No allocations during destruction. A timeout/failed Signal cannot prove
        // completion; keep producer, continuation, allocators, queues and fence.
        const bool abandon = !retired.empty() || ContinuationStillInFlight();
        if (abandon)
        {
            AbandonUnfinishedRetired();
            // Drop pointers without Release — fail-closed intentional COM leak.
            continuation = nullptr;
            contAlloc = nullptr;
            producer = nullptr;
            producerAlloc = nullptr;
            device = nullptr;
            retireFence = nullptr;
            queueOwners.clear(); // raw owning references are intentionally abandoned
            lastQueueIdentity = nullptr;
            phase = Phase::Idle;
            split = false;
            executed = false;
            unconfirmedSubmission = false;
            retireFenceValue = 0;
            return;
        }
        IUnknown* cont = continuation;
        IUnknown* ca = contAlloc;
        IUnknown* prod = producer;
        IUnknown* pa = producerAlloc;
        IUnknown* dev = device;
        IUnknown* ff = retireFence;
        continuation = nullptr;
        contAlloc = nullptr;
        producer = nullptr;
        producerAlloc = nullptr;
        device = nullptr;
        retireFence = nullptr;
        for (auto& queue : queueOwners) ReleaseIf(queue.identity);
        queueOwners.clear();
        lastQueueIdentity = nullptr;
        ReleaseIf(cont);
        ReleaseIf(ca);
        ReleaseIf(prod);
        ReleaseIf(pa);
        ReleaseIf(ff);
        ReleaseIf(dev);
        phase = Phase::Idle;
        split = false;
        executed = false;
        unconfirmedSubmission = false;
        retireFenceValue = 0;
    }
};
} // namespace DlssNr::Submission
