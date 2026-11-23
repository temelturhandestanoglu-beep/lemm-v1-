#include "pch.h"
#include "DanielSwapchainInterop.h"
#include "DanielRuntime.h"
#include <State.h>
#include <dlssnr/backend/Selector.h>
#include <d3d12.h>
#include <dxgi1_6.h>
#include <wrl/client.h>
#include <array>
#include <atomic>
#include <cstdint>
#include <new>
#include <utility>

namespace DanielSwapchainInterop
{
bool Wanted()
{
    return State::Instance().activeFgNvngx == FGNvngxReplacement::Daniel ||
           DlssNr::Backend::ActiveKindFromConfig() == DlssNr::Backend::Kind::Daniel;
}

namespace
{
using Microsoft::WRL::ComPtr;
// If an explicit-queue resize cannot read its prior association, clearing the
// key cannot invalidate readers that already retained it. Close our host
// compatibility endpoint for the process; native calls keep their results.
std::atomic<bool> lookupSafe { true };
// Private association interface/key. Never interpret arbitrary private data as
// our object: size, HRESULT and this interface's QueryInterface must all agree.
constexpr GUID BindingId { 0x3d81fe6e, 0xa501, 0x4af6, { 0x9e, 0xab, 0x43, 0x71, 0xbd, 0x20, 0xdf, 0x67 } };
struct IQueueBinding : IUnknown
{
    virtual HRESULT STDMETHODCALLTYPE Resolve(void** queue) = 0;
    virtual void STDMETHODCALLTYPE Invalidate() = 0;
    virtual BindResult STDMETHODCALLTYPE Retry(IDXGISwapChain* object) = 0;
    virtual void STDMETHODCALLTYPE CancelPending() = 0;
};

class QueueBinding final : public IQueueBinding
{
    std::atomic<ULONG> references { 1 };
    enum class Phase { Pending, Installing, Bound, Invalid };
    std::atomic<Phase> phase { Phase::Installing };
    std::atomic<ID3D12CommandQueue*> queue;
    // Identity only: an owning reference here would form a private-data cycle.
    // Retry is admitted at the exact endpoint retained by the outer owner.
    IDXGISwapChain* const owner;
    void ReleaseQueue()
    {
        if (auto* retained = queue.exchange(nullptr, std::memory_order_acq_rel)) retained->Release();
    }
    ~QueueBinding() { ReleaseQueue(); }
  public:
    QueueBinding(ID3D12CommandQueue* value, IDXGISwapChain* object) : queue(value), owner(object) { value->AddRef(); }
    HRESULT STDMETHODCALLTYPE QueryInterface(REFIID iid, void** value) override
    {
        if (!value) return E_POINTER;
        *value = nullptr;
        if (iid != IID_IUnknown && iid != BindingId) return E_NOINTERFACE;
        *value = static_cast<IQueueBinding*>(this);
        AddRef();
        return S_OK;
    }
    ULONG STDMETHODCALLTYPE AddRef() override { return references.fetch_add(1, std::memory_order_relaxed) + 1; }
    ULONG STDMETHODCALLTYPE Release() override
    {
        const auto remaining = references.fetch_sub(1, std::memory_order_acq_rel) - 1;
        if (!remaining) delete this;
        return remaining;
    }
    HRESULT STDMETHODCALLTYPE Resolve(void** value) override
    {
        if (!value) return E_POINTER;
        *value = nullptr;
        if (phase.load(std::memory_order_acquire) != Phase::Bound ||
            !lookupSafe.load(std::memory_order_acquire)) return E_NOINTERFACE;
        // Once Bound, invalidation retains this reference until all record
        // readers finish. Pending/Installing records never reach this access.
        const auto result = queue.load(std::memory_order_acquire)->QueryInterface(IID_ID3D12CommandQueue, value);
        if (phase.load(std::memory_order_acquire) != Phase::Bound || !lookupSafe.load(std::memory_order_acquire))
        {
            if (SUCCEEDED(result) && *value) static_cast<IUnknown*>(*value)->Release();
            *value = nullptr;
            return E_NOINTERFACE;
        }
        return result;
    }
    void STDMETHODCALLTYPE Invalidate() override
    {
        // A retry that already owns Installing can be inside a queue callback.
        // Its completion releases the queue after that callback has returned.
        if (phase.exchange(Phase::Invalid, std::memory_order_acq_rel) == Phase::Pending) ReleaseQueue();
    }
    BindResult FinishInstall(BindResult result)
    {
        if (!lookupSafe.load(std::memory_order_acquire)) result = BindResult::Rejected;
        const auto next = result == BindResult::Bound ? Phase::Bound :
                          result == BindResult::RetryLater ? Phase::Pending : Phase::Invalid;
        auto expected = Phase::Installing;
        if (!phase.compare_exchange_strong(expected, next, std::memory_order_acq_rel))
            result = BindResult::Rejected;
        if (result == BindResult::Rejected) ReleaseQueue();
        return result;
    }
    BindResult STDMETHODCALLTYPE Retry(IDXGISwapChain* object) override;
    void STDMETHODCALLTYPE CancelPending() override
    {
        // A native resize can start before its hook is installed and finish
        // after a retry becomes Bound. Its successful wrapper boundary must
        // also invalidate that completed creation association.
        Invalidate();
    }
};

HRESULT ReadBinding(IDXGIDeviceSubObject* object, ComPtr<IQueueBinding>& binding)
{
    ComPtr<IUnknown> stored;
    UINT bytes = sizeof(IUnknown*);
    const auto result = object->GetPrivateData(BindingId, &bytes, stored.GetAddressOf());
    if (FAILED(result)) return result;
    if (bytes != sizeof(IUnknown*) || !stored) return E_INVALIDARG;
    const auto queried = stored->QueryInterface(BindingId, reinterpret_cast<void**>(binding.GetAddressOf()));
    if (FAILED(queried)) return queried;
    return binding ? S_OK : E_NOINTERFACE;
}

using GetDeviceFn = HRESULT(STDMETHODCALLTYPE*)(IDXGIDeviceSubObject*, REFIID, void**);
using ResizeBuffers1Fn = HRESULT(STDMETHODCALLTYPE*)(IDXGISwapChain3*, UINT, UINT, UINT, DXGI_FORMAT, UINT,
                                                    const UINT*, IUnknown* const*);
// Native interfaces may have different vtables even on the same COM object.
// Each actual entry gets its own immutable original and thunk. Published thunk
// records are never recycled, including after a protection/attachment rollback:
// another thread or hook may still hold the previously visible thunk pointer.
constexpr std::size_t MaximumTargets = 32;
template<class Function> struct HookSlot
{
    PVOID volatile* entry = nullptr; // Only accessed under the nonblocking install gate.
    std::atomic<Function> original { nullptr };
    bool ready = false;
    bool protectionDirty = false;
    DWORD restoreProtection = 0;
};
std::array<HookSlot<GetDeviceFn>, MaximumTargets> deviceSlots;
std::array<HookSlot<ResizeBuffers1Fn>, MaximumTargets> resizeSlots;
std::atomic_flag installing = ATOMIC_FLAG_INIT;
std::atomic<bool> reportedLookup { false };

template<std::size_t Index>
HRESULT STDMETHODCALLTYPE GetDevice(IDXGIDeviceSubObject* object, REFIID iid, void** value)
{
    const auto original = deviceSlots[Index].original.load(std::memory_order_acquire);
    if (!original) return E_FAIL;
    if (object && iid == IID_ID3D12CommandQueue && DanielRuntime::IsHostCaller(_ReturnAddress()))
    {
        if (!value) return E_POINTER;
        *value = nullptr;
        if (!lookupSafe.load(std::memory_order_acquire)) return E_NOINTERFACE;
        ComPtr<IQueueBinding> binding;
        if (SUCCEEDED(ReadBinding(object, binding)))
        {
            const auto result = binding->Resolve(value);
            if (SUCCEEDED(result) && *value && !reportedLookup.exchange(true, std::memory_order_relaxed))
                LOG_INFO("Daniel native swapchain creation queue resolved for host");
            return result;
        }
        const auto result = original(object, iid, value);
        if (!lookupSafe.load(std::memory_order_acquire))
        {
            if (SUCCEEDED(result) && *value) static_cast<IUnknown*>(*value)->Release();
            *value = nullptr;
            return E_NOINTERFACE;
        }
        return result;
    }
    return original(object, iid, value);
}

template<std::size_t Index>
HRESULT STDMETHODCALLTYPE ResizeBuffers1(IDXGISwapChain3* object, UINT count, UINT width, UINT height,
                                         DXGI_FORMAT format, UINT flags, const UINT* nodeMasks,
                                         IUnknown* const* presentQueues)
{
    const auto original = resizeSlots[Index].original.load(std::memory_order_acquire);
    if (!original) return E_FAIL;
    ComPtr<IQueueBinding> binding;
    HRESULT known = DXGI_ERROR_NOT_FOUND;
    if (object && presentQueues)
        known = ReadBinding(object, binding);
    const auto result = original(object, count, width, height, format, flags, nodeMasks, presentQueues);
    if (SUCCEEDED(result) && object && presentQueues)
    {
        // Explicit per-buffer queues can differ from the creation queue.
        // Invalidate before clearing: a failed private-data clear must not
        // let the host resolve the stale queue. Failed resizes retain it.
        if (binding) binding->Invalidate();
        // Remove the key itself. Native DXGI stores a pointer-sized null entry
        // for SetPrivateDataInterface(nullptr), which a later resize/cancel
        // must conservatively treat as unreadable metadata, not proven absence.
        [[maybe_unused]] const auto cleared = object->SetPrivateData(BindingId, 0, nullptr);
        if (!binding && known != DXGI_ERROR_NOT_FOUND && known != E_NOINTERFACE)
        {
            if (lookupSafe.exchange(false, std::memory_order_acq_rel))
                LOG_WARN("Daniel queue lookup closed: resize association read {:X}, clear {:X}; restart required",
                         static_cast<unsigned>(known), static_cast<unsigned>(cleared));
        }
        else if (binding)
            LOG_INFO("Daniel native swapchain queue association invalidated after explicit-queue resize: {:X}",
                     static_cast<unsigned>(cleared));
    }
    return result;
}

template<std::size_t... Index>
constexpr auto DeviceDetours(std::index_sequence<Index...>)
{
    return std::array<GetDeviceFn, sizeof...(Index)> { &GetDevice<Index>... };
}
template<std::size_t... Index>
constexpr auto ResizeDetours(std::index_sequence<Index...>)
{
    return std::array<ResizeBuffers1Fn, sizeof...(Index)> { &ResizeBuffers1<Index>... };
}
constexpr auto deviceDetours = DeviceDetours(std::make_index_sequence<MaximumTargets> {});
constexpr auto resizeDetours = ResizeDetours(std::make_index_sequence<MaximumTargets> {});

struct HookEntries
{
    std::array<PVOID volatile*, 7> device {};
    std::array<PVOID volatile*, 2> resize {};
    std::size_t deviceCount = 0, resizeCount = 0;
    // Keep queried tearoffs alive until installation has finished.
    std::array<ComPtr<IDXGIDeviceSubObject>, 6> aliases;
};

template<std::size_t Count>
void AddEntry(std::array<PVOID volatile*, Count>& entries, std::size_t& count, IUnknown* object, std::size_t method)
{
    auto* entry = &(*reinterpret_cast<PVOID**>(object))[method];
    for (std::size_t i = 0; i < count; ++i)
        if (entries[i] == entry) return;
    if (count < Count) entries[count++] = entry;
}

bool EntryProtection(PVOID volatile* entry, DWORD& protection)
{
    const auto address = reinterpret_cast<std::uintptr_t>(entry);
    if (!entry || address % alignof(PVOID)) return false;
    MEMORY_BASIC_INFORMATION memory {};
    if (VirtualQuery(const_cast<PVOID*>(entry), &memory, sizeof(memory)) != sizeof(memory) ||
        memory.State != MEM_COMMIT || (memory.Protect & PAGE_GUARD)) return false;
    const auto base = reinterpret_cast<std::uintptr_t>(memory.BaseAddress);
    if (address < base || memory.RegionSize < sizeof(PVOID) ||
        address - base > memory.RegionSize - sizeof(PVOID)) return false;
    switch (memory.Protect & 0xff)
    {
    case PAGE_READONLY: case PAGE_READWRITE: case PAGE_WRITECOPY:
    case PAGE_EXECUTE_READ: case PAGE_EXECUTE_READWRITE: case PAGE_EXECUTE_WRITECOPY:
        protection = memory.Protect;
        return true;
    default:
        return false;
    }
}

bool IsOwnThunk(PVOID target)
{
    for (std::size_t i = 0; i < MaximumTargets; ++i)
        if (target == reinterpret_cast<PVOID>(deviceDetours[i]) ||
            target == reinterpret_cast<PVOID>(resizeDetours[i])) return true;
    return false;
}

template<class Function>
bool InstallEntry(PVOID volatile* entry, std::array<HookSlot<Function>, MaximumTargets>& slots,
                  const std::array<Function, MaximumTargets>& detours)
{
    std::size_t index = MaximumTargets;
    for (std::size_t i = 0; i < MaximumTargets; ++i)
        if (slots[i].entry == entry) { index = i; break; }
    DWORD protection = 0;
    if (!EntryProtection(entry, protection))
    {
        LOG_WARN("Daniel queue compatibility: native vtable entry is not safely readable");
        return false;
    }
    if (index != MaximumTargets && slots[index].protectionDirty)
    {
        DWORD ignored = 0;
        if (!VirtualProtect(const_cast<PVOID*>(entry), sizeof(PVOID), slots[index].restoreProtection, &ignored))
        {
            LOG_WARN("Daniel queue compatibility: native vtable protection recovery failed: {}", GetLastError());
            return false;
        }
        slots[index].protectionDirty = false;
        if (!EntryProtection(entry, protection)) return false;
    }
    // A failed CMPXCHG is still a write access on x86/x64. Use an acquire
    // LOAD while the entry is readonly, then CAS only after writable protection.
    const auto current = ReadPointerAcquire(entry);
    if (!current) return false;
    if (index == MaximumTargets)
    {
        // A copied thunk belongs to its original entry, not this new alias.
        if (IsOwnThunk(current))
        {
            LOG_WARN("Daniel queue compatibility: native vtable contains a foreign entry's thunk");
            return false;
        }
        for (std::size_t i = 0; i < MaximumTargets; ++i)
            if (!slots[i].entry) { index = i; break; }
        if (index == MaximumTargets)
        {
            LOG_WARN("Daniel queue compatibility: native vtable entry capacity exhausted ({})", MaximumTargets);
            return false;
        }
        slots[index].entry = entry;
        slots[index].original.store(reinterpret_cast<Function>(current), std::memory_order_release);
    }
    auto& slot = slots[index];
    const auto thunk = reinterpret_cast<PVOID>(detours[index]);
    const auto original = reinterpret_cast<PVOID>(slot.original.load(std::memory_order_acquire));
    if (current == thunk)
    {
        slot.ready = true;
        return true;
    }
    slot.ready = false;
    if (current != original)
    {
        LOG_WARN("Daniel queue compatibility: native vtable entry changed after registration");
        return false;
    }

    const bool executable = (protection & (PAGE_EXECUTE_READ | PAGE_EXECUTE_READWRITE | PAGE_EXECUTE_WRITECOPY)) != 0;
    const auto writable = (executable ? PAGE_EXECUTE_READWRITE : PAGE_READWRITE) |
                          (protection & (PAGE_NOCACHE | PAGE_WRITECOMBINE));
    if (!VirtualProtect(const_cast<PVOID*>(entry), sizeof(PVOID), writable, &slot.restoreProtection))
    {
        LOG_WARN("Daniel queue compatibility: native vtable write protection failed: {}", GetLastError());
        return false;
    }
    slot.protectionDirty = true;
    const auto replaced = InterlockedCompareExchangePointer(entry, thunk, original);
    DWORD ignored = 0;
    if (!VirtualProtect(const_cast<PVOID*>(entry), sizeof(PVOID), slot.restoreProtection, &ignored))
    {
        // Roll back only our pointer. A competing hook's later write must not
        // be erased; its captured reference to our thunk remains valid forever.
        if (replaced == original) InterlockedCompareExchangePointer(entry, original, thunk);
        if (VirtualProtect(const_cast<PVOID*>(entry), sizeof(PVOID), slot.restoreProtection, &ignored))
            slot.protectionDirty = false;
        LOG_WARN("Daniel queue compatibility: native vtable protection restore failed; association not published");
        return false;
    }
    slot.protectionDirty = false;
    if (replaced != original)
    {
        LOG_WARN("Daniel queue compatibility: concurrent native vtable change; association not published");
        return false;
    }
    slot.ready = true;
    return true;
}

BindResult Install(const HookEntries& entries)
{
    // This gate never waits, suspends another thread, or surrounds COM calls.
    // Partly installed entries remain valid passthroughs; a retry can complete
    // the missing endpoints without recycling an original or publishing early.
    if (installing.test_and_set(std::memory_order_acquire))
    {
        LOG_WARN("Daniel queue compatibility: concurrent native vtable installation; association not published");
        return BindResult::RetryLater;
    }
    struct ReleaseGate { ~ReleaseGate() { installing.clear(std::memory_order_release); } } release;
    for (std::size_t i = 0; i < entries.deviceCount; ++i)
        if (!InstallEntry(entries.device[i], deviceSlots, deviceDetours)) return BindResult::Rejected;
    for (std::size_t i = 0; i < entries.resizeCount; ++i)
        if (!InstallEntry(entries.resize[i], resizeSlots, resizeDetours)) return BindResult::Rejected;
    return BindResult::Bound;
}

bool PrepareBinding(IDXGISwapChain* created, IUnknown* creationDevice, ComPtr<ID3D12CommandQueue>& queue,
                    HookEntries& entries)
{
    if (!Wanted() ||
        !created || !creationDevice || !lookupSafe.load(std::memory_order_acquire)) return false;
    if (FAILED(creationDevice->QueryInterface(IID_ID3D12CommandQueue, reinterpret_cast<void**>(queue.GetAddressOf()))) ||
        !queue || queue->GetDesc().Type != D3D12_COMMAND_LIST_TYPE_DIRECT) return false;
    ComPtr<ID3D12Device> nativeDevice, queueDevice;
    if (FAILED(created->GetDevice(IID_ID3D12Device, reinterpret_cast<void**>(nativeDevice.GetAddressOf()))) || !nativeDevice ||
        FAILED(queue->GetDevice(IID_ID3D12Device, reinterpret_cast<void**>(queueDevice.GetAddressOf()))) || !queueDevice)
        return false;
    ComPtr<IUnknown> nativeIdentity, queueIdentity;
    if (FAILED(nativeDevice->QueryInterface(IID_IUnknown, reinterpret_cast<void**>(nativeIdentity.GetAddressOf()))) ||
        FAILED(queueDevice->QueryInterface(IID_IUnknown, reinterpret_cast<void**>(queueIdentity.GetAddressOf()))) ||
        !nativeIdentity || nativeIdentity.Get() != queueIdentity.Get()) return false;

    AddEntry(entries.device, entries.deviceCount, created, 7);
    // The host can QueryInterface before presenting/resolving. COM does not
    // require all supported swapchain interfaces to share an address/vtable.
    constexpr std::array<const GUID*, 6> aliasIds { &IID_IDXGISwapChain, &IID_IDXGISwapChain1,
        &IID_IDXGISwapChain2, &IID_IDXGISwapChain3, &IID_IDXGISwapChain4, &IID_IDXGIDeviceSubObject };
    for (std::size_t i = 0; i < entries.aliases.size(); ++i)
    {
        const auto result = created->QueryInterface(*aliasIds[i], reinterpret_cast<void**>(entries.aliases[i].GetAddressOf()));
        if (result == E_NOINTERFACE) continue;
        if (FAILED(result) || !entries.aliases[i]) return false;
        AddEntry(entries.device, entries.deviceCount, entries.aliases[i].Get(), 7);
        if (i == 3 || i == 4) AddEntry(entries.resize, entries.resizeCount, entries.aliases[i].Get(), 39);
    }
    return true;
}

BindResult QueueBinding::Retry(IDXGISwapChain* object)
{
    // A proxy may forward private data while owning a different vtable. Leave
    // the record pending for its retained native endpoint in that case.
    if (object != owner) return BindResult::Rejected;
    auto expected = Phase::Pending;
    if (!phase.compare_exchange_strong(expected, Phase::Installing, std::memory_order_acq_rel))
        return expected == Phase::Bound ? BindResult::Bound :
               expected == Phase::Installing ? BindResult::RetryLater : BindResult::Rejected;
    ComPtr<ID3D12CommandQueue> retained;
    HookEntries entries;
    const auto result = PrepareBinding(object, queue.load(std::memory_order_acquire), retained, entries) ?
                        Install(entries) : BindResult::Rejected;
    // Resize may invalidate this very record while native hooks are installed.
    // Never replace private data here: a newer explicit Bind owns its own record.
    return FinishInstall(result);
}
} // namespace

BindResult TryBind(IDXGISwapChain* created, IUnknown* creationDevice)
{
    ComPtr<ID3D12CommandQueue> queue;
    HookEntries entries;
    if (!PrepareBinding(created, creationDevice, queue, entries)) return BindResult::Rejected;

    // All COM callbacks and reference releases occur outside the install gate.
    // DXGI owns the association, and releases its queue when the SC dies or is
    // rebound. No global current-queue guess or process-long SC registry exists.
    ComPtr<QueueBinding> binding;
    binding.Attach(new (std::nothrow) QueueBinding(queue.Get(), created));
    if (!binding || !lookupSafe.load(std::memory_order_acquire)) return BindResult::Rejected;
    const auto result = created->SetPrivateDataInterface(BindingId, binding.Get());
    if (FAILED(result)) return BindResult::Rejected;
    // Publish only once, before installation. A concurrent newer Bind can
    // replace this record; completing the old install must never overwrite it.
    const auto installed = binding->FinishInstall(Install(entries));
    if (installed == BindResult::Rejected) return installed;
    LOG_INFO("Daniel native swapchain creation queue association {}: swapchain {:X}, queue {:X}",
             installed == BindResult::Bound ? "published" : "pending",
             reinterpret_cast<std::uintptr_t>(created), reinterpret_cast<std::uintptr_t>(queue.Get()));
    return installed;
}

bool Bind(IDXGISwapChain* created, IUnknown* creationDevice)
{
    return TryBind(created, creationDevice) == BindResult::Bound;
}

BindResult RetryPending(IDXGISwapChain* created)
{
    if (!created || !Wanted() ||
        !lookupSafe.load(std::memory_order_acquire)) return BindResult::Rejected;
    ComPtr<IQueueBinding> binding;
    return SUCCEEDED(ReadBinding(created, binding)) ? binding->Retry(created) : BindResult::Rejected;
}

void CancelPending(IDXGISwapChain* created)
{
    if (!created) return;
    ComPtr<IQueueBinding> binding;
    const auto known = ReadBinding(created, binding);
    if (binding) binding->CancelPending();
    else if (known != DXGI_ERROR_NOT_FOUND && known != E_NOINTERFACE)
    {
        // The wrapper knows a real explicit-queue resize succeeded, including
        // before our native resize hook existed. An unreadable record must not
        // later revive its old queue after that transient metadata error ends.
        [[maybe_unused]] const auto cleared = created->SetPrivateData(BindingId, 0, nullptr);
        // Clearing the key retires future reads only. A reader or retry may
        // already own the unreadable record, so close even if clearing worked.
        if (lookupSafe.exchange(false, std::memory_order_acq_rel))
            LOG_WARN("Daniel queue lookup closed: pending resize read {:X}, clear {:X}; restart required",
                     static_cast<unsigned>(known), static_cast<unsigned>(cleared));
    }
}
} // namespace DanielSwapchainInterop
