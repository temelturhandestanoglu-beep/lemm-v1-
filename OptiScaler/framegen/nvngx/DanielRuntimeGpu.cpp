#include "pch.h"
#include "DanielRuntimeGpu.h"
#include "DanielRuntime.h"
#include <dlssnr/amd/DepthSubmission.h>
#include <dlssnr/submission/CommandListProxy.h>
#include <mutex>
#include <atomic>
#include <wrl/client.h>

namespace DlssNr::AmdBridge { bool EnsureSubmissionHook(ID3D12CommandQueue*, bool depthOnly); }

namespace DanielRuntime::Gpu
{
namespace
{
using Submit = void (*)(void*);
bool OrderBatch(ID3D12CommandQueue*, UINT, ID3D12CommandList* const*, bool, Submit, void*);
using Microsoft::WRL::ComPtr;
constexpr GUID TimelineTag {0xaf011b80,0xf8dc,0x4e95,{0x88,0x48,0xbe,0xe7,0x47,0x11,0x76,0x51}};
constexpr UINT TagValue = 0x444e4636;
struct State
{
    std::recursive_mutex mutex;
    ComPtr<IUnknown> identity;
    ComPtr<ID3D12Fence> fence;
    ComPtr<ID3D12CommandQueue> lastQueue;
    UINT64 serial = 0;
    std::atomic<bool> armed {false}, failed {false};
};
State& Get() { static auto* state = new State; return *state; }

void OrderedPhysical(ID3D12CommandQueue* q, UINT n, ID3D12CommandList* const* lists, Dx12SceneDepth::RawExecute raw)
{
    auto work = [&] { Dx12SceneDepth::SubmissionBook::Instance().Execute(q, n, lists, raw); };
    OrderBatch(q, n, lists, false, [](void* p) { (*static_cast<decltype(work)*>(p))(); }, &work);
}
bool Arm(ID3D12GraphicsCommandList* list, ID3D12CommandQueue* knownQueue)
{
    if (!NrReady() || !FgReady()) return true;
    auto& s = Get();
    if (!list || s.failed.load(std::memory_order_acquire)) return false;
    ComPtr<ID3D12Device> device;
    if (FAILED(list->GetDevice(IID_PPV_ARGS(&device)))) return false;
    auto identity = Dx12SceneDepth::Identity(device.Get());
    if (!identity) return false;

    // Prove the device's native Execute implementation is intercepted before the
    // first FG command list can escape. Never hold the submission mutex in Detours.
    if (!s.armed.load(std::memory_order_acquire))
    {
        ComPtr<ID3D12CommandQueue> probe;
        ID3D12CommandQueue* queue = knownQueue;
        if (!queue)
        {
            D3D12_COMMAND_QUEUE_DESC desc {};
            desc.Type = D3D12_COMMAND_LIST_TYPE_DIRECT;
            if (FAILED(device->CreateCommandQueue(&desc, IID_PPV_ARGS(&probe)))) return false;
            queue = probe.Get();
        }
        if (!Dx12SceneDepth::NativeQueue(queue) && !DlssNr::AmdBridge::EnsureSubmissionHook(queue, true)) return false;
        std::lock_guard lock(s.mutex);
        if (!s.armed.load(std::memory_order_relaxed))
        {
            if (FAILED(device->CreateFence(0, D3D12_FENCE_FLAG_NONE, IID_PPV_ARGS(&s.fence)))) return false;
            s.identity = identity;
            Dx12SceneDepth::SubmissionBook::physicalOrder.store(OrderedPhysical, std::memory_order_release);
            s.armed.store(true, std::memory_order_release);
        }
    }
    if (s.identity.Get() != identity.Get() || (knownQueue && !Dx12SceneDepth::NativeQueue(knownQueue))) return false;
    // Replay of this recording remains ordered. Leaving the tag on a reused list
    // can only serialize extra work; losing a live tag could miss an FG replay.
    return SUCCEEDED(list->SetPrivateData(TimelineTag, sizeof(TagValue), &TagValue));
}
} // namespace

bool TrackFgList(ID3D12GraphicsCommandList* list) { return Arm(list, nullptr); }
bool TrackNrList(ID3D12GraphicsCommandList* list, ID3D12CommandQueue* queue) { return Arm(list, queue); }

namespace
{
bool OrderBatch(ID3D12CommandQueue* q, UINT n, ID3D12CommandList* const* lists, bool owned, Submit submit, void* data)
{
    auto& s = Get();
    if (!s.armed.load(std::memory_order_acquire) || !q || !lists || !n)
    {
        submit(data); return true;
    }
    bool tagged = false;
    for (UINT i=0; i<n && !tagged; ++i)
    {
        UINT value = 0, size = sizeof(value);
        if (!lists[i]) continue;
        const auto hr = lists[i]->GetPrivateData(TimelineTag, &size, &value);
        // An opaque list on a tracked device may contain FG. Order it conservatively.
        tagged = hr != DXGI_ERROR_NOT_FOUND;
    }
    if (!tagged) { submit(data); return true; }
    // A virtual submission can enter the physical hook synchronously. Both may
    // see the same batch. Only the outer wrapper issues Wait and Signal.
    static thread_local ID3D12CommandQueue* forwarding = nullptr;
    if (forwarding == q) { submit(data); return true; }
    std::lock_guard lock(s.mutex);
    ComPtr<ID3D12Device> device;
    if (FAILED(q->GetDevice(IID_PPV_ARGS(&device))) || Dx12SceneDepth::Identity(device.Get()).Get() != s.identity.Get())
    {
        // A separate device has its own command stream and cannot use these resources.
        if (owned) return false;
        submit(data); return true;
    }
    bool ready = !s.failed.load() && s.serial < UINT64_MAX - 1;
    if (ready && s.serial && s.lastQueue.Get() != q)
    {
        const auto done = s.fence->GetCompletedValue();
        ready = done != UINT64_MAX && (done >= s.serial || SUCCEEDED(q->Wait(s.fence.Get(), s.serial)));
    }
    if (!ready)
    {
        s.failed.store(true, std::memory_order_release);
        if (owned) return false;
        // The application still owns this batch; a failed D3D12 synchronization
        // permanently closes subsequent shared host recording on this device.
        submit(data); return true;
    }
    struct Forward
    {
        ID3D12CommandQueue*& slot;
        ID3D12CommandQueue* old;
        ~Forward() { slot = old; }
    } scope {forwarding, forwarding};
    forwarding = q;
    try { submit(data); }
    catch (...) { s.failed.store(true, std::memory_order_release); throw; }
    if (FAILED(q->Signal(s.fence.Get(), s.serial + 1))) s.failed.store(true, std::memory_order_release);
    else { ++s.serial; s.lastQueue = q; }
    return true;
}
} // namespace

bool ExecuteOwned(ID3D12CommandQueue* q, UINT n, ID3D12CommandList* const* lists)
{
    if (!q || !n || !lists) return false;
    // Validate the whole batch before either physical or virtual forwarding.
    // Owned NR lists must be created without the game's logical proxy; feeding
    // that facade to a native ExecuteCommandLists can crash inside D3D12Core.
    for (UINT i = 0; i < n; ++i)
    {
        if (!lists[i]) return false;
        ComPtr<DlssNr::Submission::ILogicalCommandList> logical;
        const auto hr = lists[i]->QueryInterface(IID_PPV_ARGS(&logical));
        if (hr != E_NOINTERFACE || logical) return false;
    }
    const auto raw = Dx12SceneDepth::QueueRaw(q);
    if (!raw)
    {
        if (Get().armed.load(std::memory_order_acquire)) return false;
        q->ExecuteCommandLists(n, lists);
        return true;
    }
    // Avoid an inversion with g_executeMu in the virtual queue hook. This is
    // already a physical list. Even if a native trampoline chains to a second
    // detour, it must bypass logical expansion and the outer submission mutex.
    auto submit = [&] {
        struct PhysicalForward
        {
            PhysicalForward() { ++Dx12SceneDepth::forwardingNative; }
            ~PhysicalForward() { --Dx12SceneDepth::forwardingNative; }
        } forward;
        Dx12SceneDepth::SubmissionBook::Instance().Execute(q, n, lists, raw);
    };
    return OrderBatch(q, n, lists, true, [](void* p){ (*static_cast<decltype(submit)*>(p))(); }, &submit);
}
} // namespace DanielRuntime::Gpu
