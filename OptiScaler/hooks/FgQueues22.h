#pragma once

#include "Fence22.h"
#include <memory>
#include <mutex>
#include <utility>
#include <vector>

// Only used during swapchain transitions. No queue tracking, waits or locks on Present.
namespace FgQueues22
{
template <typename T> inline auto Adopt(T* value)
{
    return std::shared_ptr<T>(value,
                              [](T* p)
                              {
                                  if (p)
                                      p->Release();
                              });
}

inline bool Same(IUnknown* left, IUnknown* right)
{
    if (left == right)
        return true;
    if (!left || !right)
        return false;
    IUnknown *a = nullptr, *b = nullptr;
    const bool same = SUCCEEDED(left->QueryInterface(IID_PPV_ARGS(&a))) &&
                      SUCCEEDED(right->QueryInterface(IID_PPV_ARGS(&b))) && a && a == b;
    if (a)
        a->Release();
    if (b)
        b->Release();
    return same;
}

using Queue = std::shared_ptr<ID3D12CommandQueue>;
inline auto Device(ID3D12CommandQueue* queue)
{
    ID3D12Device* device = nullptr;
    if (!queue || FAILED(queue->GetDevice(IID_PPV_ARGS(&device))))
        device = nullptr;
    return Adopt(device);
}

// These references cover precisely one swapchain generation. They leave the
// registry before the provider destroys its context. No COM release under lock.
struct Session
{
    IUnknown* chain = nullptr;
    Queue game;
    Queue present;
    UINT64 generation = 0;
};

inline std::mutex registryMutex;
inline Session active;
inline HWND creatingWindow = nullptr;
inline Queue observed;
inline bool creating = false;
inline UINT64 serial = 0;

inline void Observe(HWND window, IUnknown* object)
{
    if (!object || !window)
        return;
    UINT64 observedSerial = 0;
    {
        std::lock_guard lock(registryMutex);
        if (!creating || creatingWindow != window)
            return;
        observedSerial = serial;
    }
    ID3D12CommandQueue* queue = nullptr;
    if (FAILED(object->QueryInterface(IID_PPV_ARGS(&queue))) || !queue)
        return;
    auto owned = Adopt(queue);
    if (queue->GetDesc().Type != D3D12_COMMAND_LIST_TYPE_DIRECT)
        return;
    std::lock_guard lock(registryMutex);
    if (creating && serial == observedSerial && creatingWindow == window)
        observed.swap(owned);
}

inline Session Snapshot(IUnknown* chain)
{
    std::lock_guard lock(registryMutex);
    return chain && active.chain == chain ? active : Session {};
}

inline void Forget(IUnknown* chain)
{
    Session retired;
    std::lock_guard lock(registryMutex);
    if (chain && chain == active.chain)
        retired = std::exchange(active, Session {});
}

struct Capture
{
    bool acquired = false;
    explicit Capture(HWND window)
    {
        std::lock_guard lock(registryMutex);
        if (!creating)
        {
            ++serial;
            creatingWindow = window;
            acquired = creating = true;
        }
    }
    Capture(const Capture&) = delete;

    ~Capture()
    {
        if (!acquired)
            return;
        Queue unused;
        std::lock_guard lock(registryMutex);
        creating = false;
        creatingWindow = nullptr;
        unused.swap(observed);
    }

    // The preserve path calls ResizeBuffers on the old chain. An actual create
    // can return a new chain at its predecessor's address and requires new queues.
    void Publish(IUnknown* chain, ID3D12CommandQueue* queue, bool preserved)
    {
        Queue presentation;
        {
            std::lock_guard lock(registryMutex);
            presentation.swap(observed);
            if (preserved && !presentation && active.chain == chain && active.game)
                return;
        }
        if (presentation)
        {
            auto device = Device(queue);
            auto other = Device(presentation.get());
            if (!device || !other || !Same(device.get(), other.get()) || Same(queue, presentation.get()))
                presentation.reset();
        }

        queue->AddRef();
        Session next { chain, Adopt(queue), std::move(presentation) };
        std::lock_guard lock(registryMutex);
        next.generation = serial;
        std::swap(active, next);
    }
};

// One absolute deadline covers nested DX11 -> FG -> DXGI resize calls, even if a
// failed resize is retried. A zero-time retry checks a marker without a CPU wait.
struct Scope
{
    inline static thread_local Scope* current = nullptr;
    Scope* parent = current;
    ULONGLONG deadline = parent ? parent->deadline : GetTickCount64() + 5000;
    UINT64 finished = 0;
    Scope() { current = this; }
    Scope(const Scope&) = delete;
    ~Scope() { current = parent; }
    static ULONGLONG Deadline() { return current ? current->deadline : GetTickCount64() + 5000; }
    static bool Drained(UINT64 generation)
    {
        for (auto* p = current; p; p = p->parent)
            if (generation && generation == p->finished)
                return true;
        return false;
    }
};

struct Marker
{
    Queue owner;
    std::shared_ptr<ID3D12Fence> fence;
    HRESULT Check(ULONGLONG deadline)
    {
        if (!owner)
            return S_OK;
        if (!fence)
        {
            auto device = Device(owner.get());
            if (!device)
                return E_FAIL;
            ID3D12Fence* raw = nullptr;
            const HRESULT created = device->CreateFence(0, D3D12_FENCE_FLAG_NONE, IID_PPV_ARGS(&raw));
            auto next = Adopt(raw);
            if (FAILED(created) || !next || FAILED(owner->Signal(next.get(), 1)))
                return FAILED(device->GetDeviceRemovedReason()) ? DXGI_ERROR_DEVICE_REMOVED : E_FAIL;
            fence = std::move(next);
        }
        const auto completed = fence->GetCompletedValue();
        if (completed == UINT64_MAX)
            return DXGI_ERROR_DEVICE_REMOVED;
        if (completed >= 1)
            return S_OK;
        if (GetTickCount64() >= deadline)
            return DXGI_ERROR_WAS_STILL_DRAWING;
        HANDLE event = CreateEvent(nullptr, FALSE, FALSE, nullptr);
        if (!event)
            return E_FAIL;
        const HRESULT result = Fence22::Wait(fence.get(), event, 1, deadline);
        CloseHandle(event);
        return result;
    }
};

struct Drain
{
    Marker game, present;
    UINT64 generation = 0;
    explicit Drain(IUnknown* chain)
    {
        auto snapshot = Snapshot(chain);
        generation = snapshot.generation;
        if (!Scope::Drained(generation))
        {
            game.owner = std::move(snapshot.game);
            present.owner = std::move(snapshot.present);
        }
    }

    HRESULT Check(ULONGLONG deadline)
    {
        const HRESULT first = game.Check(deadline);
        if (first == DXGI_ERROR_DEVICE_REMOVED)
            return first; // Both queues must belong to this device.
        const HRESULT second = present.Check(deadline);
        return FAILED(first) && second != DXGI_ERROR_DEVICE_REMOVED ? first : second;
    }
};

inline HRESULT Wait(IUnknown* chain, Scope& scope)
{
    Drain drain(chain);
    const HRESULT hr = drain.Check(scope.deadline);
    if (SUCCEEDED(hr) && drain.game.owner)
        scope.finished = drain.generation;
    if (FAILED(hr))
        LOG_ERROR("FG transition stopped before buffer release: {:X}", (UINT) hr);
    return hr;
}
// A final Release has no HRESULT for a transient failure. Retain that reference
// and retry on the next lifecycle operation, never from a presentation callback.
// In particular, do not call into the provider from its own worker thread.
inline std::mutex pendingMutex;
inline std::vector<IUnknown*> pending;
inline bool retrying = false;

inline void Defer(IUnknown* held)
{
    std::lock_guard lock(pendingMutex);
    pending.push_back(held);
}

inline bool Retry()
{
    std::vector<IUnknown*> todo;
    {
        std::lock_guard lock(pendingMutex);
        if (retrying)
            return false;
        retrying = true;
        todo.swap(pending);
    }
    for (auto* item : todo)
        item->Release();
    std::lock_guard lock(pendingMutex);
    retrying = false;
    return pending.empty();
}
} // namespace FgQueues22
