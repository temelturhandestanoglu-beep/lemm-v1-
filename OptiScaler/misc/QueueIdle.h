#pragma once
#include "GpuFence.h"
#include "GpuRetirement.h"
#include "StageTiming103.h"

// One absolute budget can be shared by an old pending marker, the fresh marker
// needed for newly submitted work, and every independently owned queue.
class QueueWaitBudget
{
    const UINT64 started;
    const DWORD limit;
  public:
    explicit QueueWaitBudget(DWORD milliseconds):started(GetTickCount64()),limit(milliseconds){}
    DWORD Remaining() const
    {
        const auto now=GetTickCount64();
        if(now<started)return 0;
        const auto elapsed=now-started;
        return elapsed>=limit?0:limit-static_cast<DWORD>(elapsed);
    }
};

// One queue owner. Callers serialize submission/resize; this is not a per-frame wait.
// Pending registrations and the queue survive a timeout, including destruction of this owner.
class QueueIdle
{
    ID3D12CommandQueue* queue_ = nullptr;
    ID3D12Fence* fence_ = nullptr;
    HANDLE event_ = nullptr;
    UINT64 target_ = 0;
    bool pending_ = false;
    bool completed_ = false;

    HRESULT Finish(DWORD milliseconds)
    {
        auto state = GpuFence::Read(fence_, target_);
        if (state == GpuFence::State::Removed) return DXGI_ERROR_DEVICE_REMOVED;
        if (state == GpuFence::State::Complete) { pending_ = false; completed_ = true; return S_OK; }
        if (state != GpuFence::State::Pending) return E_FAIL;
        // Reuse only our own event. A wake alone never proves completion.
        if (!ResetEvent(event_)) return HRESULT_FROM_WIN32(GetLastError());
        const auto registered = fence_->SetEventOnCompletion(target_, event_);
        if (FAILED(registered)) return registered;
        DWORD wake, waitError = 0;
        {
            using namespace Lemmylevni::Diagnostics::Stage103;
            NativeScope timing(Kind::FenceWait, "QueueIdle.WaitForSingleObject",
                               reinterpret_cast<std::uintptr_t>(queue_), Domain::Win32Wait);
            wake = WaitForSingleObject(event_, milliseconds);
            if (wake == WAIT_FAILED) waitError = GetLastError();
            timing.Returned(wake, wake == WAIT_OBJECT_0);
        }
        state = GpuFence::Read(fence_, target_);
        if (state == GpuFence::State::Removed) return DXGI_ERROR_DEVICE_REMOVED;
        if (wake == WAIT_OBJECT_0 && state == GpuFence::State::Complete)
        { pending_ = false; completed_ = true; return S_OK; }
        if (wake == WAIT_FAILED) return HRESULT_FROM_WIN32(waitError);
        return DXGI_ERROR_WAS_STILL_DRAWING;
    }

  public:
    explicit QueueIdle(ID3D12CommandQueue* queue) : queue_(queue) { if (queue_) queue_->AddRef(); }
    QueueIdle(const QueueIdle&) = delete;
    QueueIdle& operator=(const QueueIdle&) = delete;
    ~QueueIdle()
    {
        if (pending_ && GpuFence::Read(fence_, target_) == GpuFence::State::Pending)
        {
            auto* batch = new GpuRetirement::Batch(fence_, target_);
            batch->Take(queue_);
            batch->Take(fence_);
            batch->TakeHandle(event_);
            batch->Schedule();
        }
        if (event_) CloseHandle(event_);
        if (fence_) fence_->Release();
        if (queue_) queue_->Release();
    }
    ID3D12CommandQueue* Queue() const { return queue_; }
    HRESULT Poll() { return pending_ ? Finish(0) : completed_ ? S_OK : Wait(0); }
    HRESULT Wait(DWORD milliseconds = 5000)
    {
        const QueueWaitBudget budget(milliseconds);
        return WaitBudget(budget);
    }
    HRESULT WaitBudget(const QueueWaitBudget& budget)
    {
        if (!queue_) return E_POINTER;
        if (!fence_)
        {
            ID3D12Device* device = nullptr;
            auto result = queue_->GetDevice(IID_PPV_ARGS(&device));
            if (FAILED(result)) return result;
            result = device->CreateFence(0, D3D12_FENCE_FLAG_NONE, IID_PPV_ARGS(&fence_));
            device->Release();
            if (FAILED(result)) return result;
        }
        if (!event_)
        {
            event_ = CreateEvent(nullptr, FALSE, FALSE, nullptr);
            if (!event_) return HRESULT_FROM_WIN32(GetLastError());
        }
        if (pending_)
        {
            const auto result = Finish(budget.Remaining());
            if (FAILED(result)) return result;
        }
        if (target_ == UINT64_MAX - 1) return E_FAIL;
        completed_ = false;
        const auto result = queue_->Signal(fence_, ++target_);
        if (FAILED(result)) return result;
        pending_ = true;
        return Finish(budget.Remaining());
    }
};

#include <memory>
#include <vector>
class QueueIdleSet
{
    std::vector<std::unique_ptr<QueueIdle>> queues_;
  public:
    void Add(ID3D12CommandQueue* queue)
    {
        for (const auto& owner : queues_) if (owner->Queue() == queue) return;
        queues_.push_back(std::make_unique<QueueIdle>(queue));
    }
    HRESULT Wait(DWORD milliseconds = 5000)
    {
        if (queues_.empty()) return E_NOINTERFACE;
        const QueueWaitBudget budget(milliseconds);
        HRESULT failure = S_OK;
        for (auto& queue : queues_)
        {
            const auto result = queue->WaitBudget(budget);
            if (FAILED(result) && SUCCEEDED(failure)) failure = result;
        }
        return failure;
    }
    HRESULT Poll()
    {
        if (queues_.empty()) return E_NOINTERFACE;
        HRESULT failure = S_OK;
        for (auto& queue : queues_)
        {
            const auto result = queue->Poll();
            if (FAILED(result) && SUCCEEDED(failure)) failure = result;
        }
        return failure;
    }
    // Called before ResizeBuffers1, committed only after the native resize succeeds.
    HRESULT Capture(UINT count, IUnknown* const* queues)
    {
        if (!queues || !count) return E_INVALIDARG;
        for (UINT i = 0; i < count; ++i)
        {
            if (!queues[i]) return E_INVALIDARG;
            ID3D12CommandQueue* queue = nullptr;
            const auto result = queues[i]->QueryInterface(IID_PPV_ARGS(&queue));
            if (FAILED(result)) return result;
            Add(queue);
            queue->Release();
        }
        return S_OK;
    }
};
