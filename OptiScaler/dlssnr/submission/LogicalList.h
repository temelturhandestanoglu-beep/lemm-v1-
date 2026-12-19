#pragma once
#include "SubmissionTls.h"
#include <d3d12.h>
#include <atomic>
#include <cstdint>
#include <memory>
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

// A closed recording can be executed again. A CPU readback therefore needs BOTH its final
// completion value and proof that the list has been reset or released. One ticket per ring slot.
class ReadbackTicket
{
    friend class LogicalList;
    std::atomic<bool> returned { true };
    ID3D12Fence* fence = nullptr;
    UINT64 value = 0;

    void Return(ID3D12Fence* last, UINT64 signal)
    {
        if (last)
            last->AddRef();
        if (fence)
            fence->Release();
        fence = last;
        value = signal;
        returned.store(true, std::memory_order_release);
    }

  public:
    ~ReadbackTicket()
    {
        if (fence)
            fence->Release();
    }

    // The recording thread alone polls and re-arms a slot. A discarded recording is writable only.
    bool Ready(bool forRead) const
    {
        if (!returned.load(std::memory_order_acquire))
            return false;
        if (!fence)
            return !forRead;
        const UINT64 done = fence->GetCompletedValue();
        return done != UINT64_MAX && done >= value;
    }
};

// Bookkeeping for one logical list mapped to producer + optional continuation.
// Not a COM proxy: callers record on Current(). Game wrapping is a later increment.
class LogicalList
{
    struct RetiredCont
    {
        ID3D12CommandAllocator* alloc = nullptr;
        ID3D12GraphicsCommandList* list = nullptr;
        UINT64 fenceValue = 0;
        ID3D12Fence* fence = nullptr;
        ID3D12Resource* ring = nullptr;
    };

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
    std::shared_ptr<ReadbackTicket> readback;
    ID3D12Resource* ring = nullptr; // The continuation keeps its own COM reference, even after backend shutdown.
    bool quarantined = false;
    uintptr_t signalQueue = 0;

    void ReturnReadback()
    {
        if (readback)
        {
            readback->Return(executed ? retireFence : nullptr, retireFenceValue);
            readback.reset();
        }
    }

    // An outstanding signal on a different queue may arrive AFTER the new one. Keep each retired
    // continuation on its original fence. No extra Signal or queue wait is required.
    HRESULT SelectRetireFence(ID3D12CommandQueue* queue)
    {
        const uintptr_t next = reinterpret_cast<uintptr_t>(queue);
        if (signalQueue && signalQueue != next && ContinuationStillInFlight())
        {
            ID3D12Fence* fresh = nullptr;
            const HRESULT hr = device->CreateFence(0, D3D12_FENCE_FLAG_NONE, IID_PPV_ARGS(&fresh));
            if (FAILED(hr))
                return hr;
            if (executed && continuation)
            {
                // Early replay without a Reset. Retain one reference for each queue and
                // quarantine the readback: the last signal alone cannot prove both copies.
                try
                {
                    retired.push_back({ contAlloc, continuation, retireFenceValue, retireFence, ring });
                }
                catch (const std::bad_alloc&)
                {
                    fresh->Release();
                    return E_OUTOFMEMORY;
                }
                contAlloc->AddRef();
                continuation->AddRef();
                retireFence->AddRef();
                if (ring)
                    ring->AddRef();
                readback.reset();
            }
            retireFence->Release();
            retireFence = fresh;
            retireFenceValue = 0;
        }
        signalQueue = next;
        return EnsureRetireFence();
    }

    static void ReleaseIf(IUnknown*& p)
    {
        if (p)
        {
            p->Release();
            p = nullptr;
        }
    }

    // There is no completion credential for this submission. Preserve the actual game work
    // and pin its objects once per recording, without signalling a fence owned by another queue.
    void QuarantineRecording()
    {
        if (quarantined)
            return;
        quarantined = true;
        readback.reset();
        device->AddRef();
        producer->AddRef();
        if (producerAlloc)
            producerAlloc->AddRef();
        if (continuation)
            continuation->AddRef();
        if (contAlloc)
            contAlloc->AddRef();
        if (ring)
            ring->AddRef();
    }

    void ReleaseRing()
    {
        if (ring)
            ring->Release();
        ring = nullptr;
    }

    HRESULT EnsureRetireFence()
    {
        if (retireFence || !device)
            return retireFence ? S_OK : E_UNEXPECTED;
        return device->CreateFence(0, D3D12_FENCE_FLAG_NONE, IID_PPV_ARGS(&retireFence));
    }

    // Final release only. All queues share the original 30 s budget. Retired entries are
    // appended in signal order, so visit the latest value of each fence first.
    void WaitForRetired()
    {
        const UINT64 start = GetTickCount64();
        const auto wait = [start](ID3D12Fence* fence, UINT64 target)
        {
            if (target <= fence->GetCompletedValue() || GetTickCount64() - start >= 30000)
                return;
            HANDLE ev = CreateEventW(nullptr, FALSE, FALSE, nullptr);
            if (ev)
            {
                if (SUCCEEDED(fence->SetEventOnCompletion(target, ev)))
                {
                    const UINT64 elapsed = GetTickCount64() - start;
                    if (elapsed < 30000)
                        WaitForSingleObject(ev, static_cast<DWORD>(30000 - elapsed));
                }
                CloseHandle(ev);
            }
        };
        ID3D12Fence* last = retireFence;
        wait(last, retireFenceValue);
        for (auto it = retired.rbegin(); it != retired.rend(); ++it)
            if (it->fence != last)
            {
                last = it->fence;
                wait(last, it->fenceValue);
            }
    }

    // Free only entries whose fence value is actually complete.
    // On wait failure/timeout, keep ownership of everything still in flight.
    void FlushRetired(bool waitAll)
    {
        if (!retireFence)
            return;
        if (waitAll)
            WaitForRetired();
        const UINT64 done = retireFence->GetCompletedValue();
        size_t w = 0;
        for (size_t i = 0; i < retired.size(); ++i)
        {
            auto& entry = retired[i];
            if (entry.fenceValue <= (entry.fence == retireFence ? done : entry.fence->GetCompletedValue()))
            {
                entry.fence->Release();
                if (entry.ring)
                    entry.ring->Release();
                IUnknown* a = retired[i].alloc;
                IUnknown* l = retired[i].list;
                retired[i].alloc = nullptr;
                retired[i].list = nullptr;
                ReleaseIf(a);
                ReleaseIf(l);
            }
            else
            {
                if (w != i)
                    retired[w] = retired[i];
                ++w;
            }
        }
        retired.resize(w);
    }

    // Intentionally leak COM refs so GPU-live allocators are never freed on a failed wait.
    void AbandonUnfinishedRetired()
    {
        for (size_t i = 0; i < retired.size(); ++i)
        {
            retired[i].alloc = nullptr;
            retired[i].list = nullptr;
        }
        retired.clear();
    }

    bool ContinuationStillInFlight() const
    {
        if (!retireFence || retireFenceValue == 0)
            return false;
        return retireFence->GetCompletedValue() < retireFenceValue;
    }

    void RetireCurrentContinuation(UINT64 fenceValue)
    {
        if (!contAlloc && !continuation)
            return;
        try
        {
            retired.push_back({ contAlloc, continuation, fenceValue, retireFence, ring });
            retireFence->AddRef();
        }
        catch (const std::bad_alloc&)
        {
            // Reset already succeeded. Abandon only the still-live continuation references.
        }
        ring = nullptr;
        contAlloc = nullptr;
        continuation = nullptr;
    }

  public:
    ~LogicalList() { Release(); }

    LogicalList() = default;
    LogicalList(const LogicalList&) = delete;
    LogicalList& operator=(const LogicalList&) = delete;

    uint64_t Generation() const { return generation; }
    Phase GetPhase() const { return phase; }
    bool WasSplit() const { return split; }

    bool TrackReadback(const std::shared_ptr<ReadbackTicket>& ticket, ID3D12Resource* buffer)
    {
        if (phase != Phase::RecordingContinuation || readback || !ticket || !buffer || !ticket->Ready(false))
            return false;
        buffer->AddRef();
        ring = buffer;
        ticket->returned.store(false, std::memory_order_relaxed);
        readback = ticket;
        return true;
    }

    ID3D12GraphicsCommandList* Current() const
    {
        if (phase == Phase::RecordingContinuation)
            return continuation;
        // Closed (incl. CreateCommandList1 before first Reset) still exposes producer for GetDevice/QI.
        if (phase == Phase::RecordingProducer || phase == Phase::Closed)
            return producer;
        return nullptr;
    }

    HRESULT BindProducer(ID3D12Device* dev, ID3D12CommandAllocator* alloc, ID3D12GraphicsCommandList* list)
    {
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
        if (!queue || !producer)
            return E_INVALIDARG;
        if (phase == Phase::RecordingProducer || phase == Phase::RecordingContinuation)
        {
            const HRESULT hr = Close();
            if (FAILED(hr))
                return hr;
        }
        if (phase != Phase::Closed)
            return E_UNEXPECTED;
        // A failed retirement allocation must not swallow the game's submission.
        HRESULT hr = SelectRetireFence(queue);

        // Bypass Detoured ECL (AmdBridge Submitted / expand). Internal producer submit
        // must not ClearPendingEnqueue before the Vulkan between-slot runs.
        LogicalExecuteScope logicalExecScope;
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
        // Completion credential for deferred continuation allocator recycle.
        if (FAILED(hr))
        {
            QuarantineRecording();
            return hr;
        }
        const UINT64 v = ++retireFenceValue;
        hr = queue->Signal(retireFence, v);
        executed = true;
        // Signal failure: GPU work is already submitted; keep resources (fence never reaches v).
        if (FAILED(hr))
        {
            // Never return this ticket. Even a later successful Signal cannot prove this write is complete.
            readback.reset();
            return hr;
        }
        return S_OK;
    }

    HRESULT Reset(ID3D12CommandAllocator* alloc, ID3D12PipelineState* initial)
    {
        if (!producer || !alloc)
            return E_INVALIDARG;
        // Still recording: cannot Reset (matches "must be closed" spirit).
        if (phase == Phase::RecordingProducer || phase == Phase::RecordingContinuation)
            return E_UNEXPECTED;
        // A rejected Reset must preserve the closed generation (including its continuation).
        const HRESULT hr = producer->Reset(alloc, initial);
        if (FAILED(hr))
            return hr;
        // CreateCommandList1 path: first Reset supplies the producer allocator.
        // Closed never-executed (Create→Close→Reset) and post-Execute are both OK.
        ReturnReadback();
        quarantined = false;
        FlushRetired(false);
        if (continuation || contAlloc)
        {
            // Do not free GPU-live continuation storage; retire until fence completes.
            // hold==0 means never submitted under a retire fence (e.g. Close without Execute) — safe to free.
            if (ContinuationStillInFlight())
                RetireCurrentContinuation(retireFenceValue);
            else
            {
                IUnknown* c = continuation;
                IUnknown* a = contAlloc;
                continuation = nullptr;
                contAlloc = nullptr;
                ReleaseIf(c);
                ReleaseIf(a);
                ReleaseRing();
            }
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
        ReturnReadback();
        quarantined = false;
        signalQueue = 0;
        FlushRetired(true);
        // If wait failed or GPU still busy, park current continuation then abandon unfinished refs.
        if ((continuation || contAlloc) && ContinuationStillInFlight())
            RetireCurrentContinuation(retireFenceValue);
        ReleaseRing();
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
            phase = Phase::Idle;
            split = false;
            executed = false;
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
        ReleaseIf(cont);
        ReleaseIf(ca);
        ReleaseIf(prod);
        ReleaseIf(pa);
        ReleaseIf(ff);
        ReleaseIf(dev);
        phase = Phase::Idle;
        split = false;
        executed = false;
        retireFenceValue = 0;
    }
};
} // namespace DlssNr::Submission
