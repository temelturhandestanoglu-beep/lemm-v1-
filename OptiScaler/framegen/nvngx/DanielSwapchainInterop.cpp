#include "pch.h"
#include "DanielSwapchainInterop.h"
#include "DanielRuntime.h"
#include <State.h>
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
namespace
{
using Microsoft::WRL::ComPtr;
// If an explicit-queue resize cannot read or clear its prior association,
// nothing may safely infer that old queue again. This closes only our host
// compatibility endpoint for the process; native calls keep their results.
std::atomic<bool> lookupSafe { true };
// Private association interface/key. Never interpret arbitrary private data as
// our object: size, HRESULT and this interface's QueryInterface must all agree.
constexpr GUID BindingId { 0x3d81fe6e, 0xa501, 0x4af6, { 0x9e, 0xab, 0x43, 0x71, 0xbd, 0x20, 0xdf, 0x67 } };
struct IQueueBinding : IUnknown
{
    virtual HRESULT STDMETHODCALLTYPE Resolve(void** queue) = 0;
    virtual void STDMETHODCALLTYPE Invalidate() = 0;
};

class QueueBinding final : public IQueueBinding
{
    std::atomic<ULONG> references { 1 };
    std::atomic<bool> valid { true };
    ID3D12CommandQueue* const queue;
    ~QueueBinding() { queue->Release(); }
  public:
    explicit QueueBinding(ID3D12CommandQueue* value) : queue(value) { queue->AddRef(); }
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
        if (!valid.load(std::memory_order_acquire) || !lookupSafe.load(std::memory_order_acquire)) return E_NOINTERFACE;
        const auto result = queue->QueryInterface(IID_ID3D12CommandQueue, value);
        if (!valid.load(std::memory_order_acquire) || !lookupSafe.load(std::memory_order_acquire))
        {
            if (SUCCEEDED(result) && *value) static_cast<IUnknown*>(*value)->Release();
            *value = nullptr;
            return E_NOINTERFACE;
        }
        return result;
    }
    void STDMETHODCALLTYPE Invalidate() override { valid.store(false, std::memory_order_release); }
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
        const auto cleared = object->SetPrivateDataInterface(BindingId, nullptr);
        if (!binding && known != DXGI_ERROR_NOT_FOUND && known != E_NOINTERFACE && FAILED(cleared))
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

bool Install(const HookEntries& entries)
{
    // This gate never waits, suspends another thread, or surrounds COM calls.
    // Partly installed entries remain valid passthroughs; a retry can complete
    // the missing endpoints without recycling an original or publishing early.
    if (installing.test_and_set(std::memory_order_acquire))
    {
        LOG_WARN("Daniel queue compatibility: concurrent native vtable installation; association not published");
        return false;
    }
    struct ReleaseGate { ~ReleaseGate() { installing.clear(std::memory_order_release); } } release;
    for (std::size_t i = 0; i < entries.deviceCount; ++i)
        if (!InstallEntry(entries.device[i], deviceSlots, deviceDetours)) return false;
    for (std::size_t i = 0; i < entries.resizeCount; ++i)
        if (!InstallEntry(entries.resize[i], resizeSlots, resizeDetours)) return false;
    return true;
}
} // namespace

bool Bind(IDXGISwapChain* created, IUnknown* creationDevice)
{
    if (State::Instance().activeFgNvngx != FGNvngxReplacement::Daniel ||
        !created || !creationDevice || !lookupSafe.load(std::memory_order_acquire)) return false;
    ComPtr<ID3D12CommandQueue> queue;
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

    HookEntries entries;
    AddEntry(entries.device, entries.deviceCount, created, 7);
    // The host can QueryInterface before presenting/resolving. COM does not
    // require all supported swapchain interfaces to share an address/vtable.
    constexpr std::array<const GUID*, 6> aliasIds { &IID_IDXGISwapChain, &IID_IDXGISwapChain1,
        &IID_IDXGISwapChain2, &IID_IDXGISwapChain3, &IID_IDXGISwapChain4, &IID_IDXGIDeviceSubObject };
    std::array<ComPtr<IDXGIDeviceSubObject>, aliasIds.size()> aliases;
    for (std::size_t i = 0; i < aliases.size(); ++i)
    {
        const auto result = created->QueryInterface(*aliasIds[i], reinterpret_cast<void**>(aliases[i].GetAddressOf()));
        if (result == E_NOINTERFACE) continue;
        if (FAILED(result) || !aliases[i]) return false;
        AddEntry(entries.device, entries.deviceCount, aliases[i].Get(), 7);
        if (i == 3 || i == 4) AddEntry(entries.resize, entries.resizeCount, aliases[i].Get(), 39);
    }
    if (!Install(entries)) return false;

    // All COM callbacks and reference releases occur outside the install gate.
    // DXGI owns the association, and releases its queue when the SC dies or is
    // rebound. No global current-queue guess or process-long SC registry exists.
    ComPtr<IQueueBinding> binding;
    binding.Attach(new (std::nothrow) QueueBinding(queue.Get()));
    if (!binding || !lookupSafe.load(std::memory_order_acquire)) return false;
    const auto result = created->SetPrivateDataInterface(BindingId, binding.Get());
    if (FAILED(result)) return false;
    if (!lookupSafe.load(std::memory_order_acquire))
    {
        binding->Invalidate();
        created->SetPrivateDataInterface(BindingId, nullptr);
        return false;
    }
    LOG_INFO("Daniel native swapchain creation queue association published: swapchain {:X}, queue {:X}",
             reinterpret_cast<std::uintptr_t>(created), reinterpret_cast<std::uintptr_t>(queue.Get()));
    return true;
}
} // namespace DanielSwapchainInterop
