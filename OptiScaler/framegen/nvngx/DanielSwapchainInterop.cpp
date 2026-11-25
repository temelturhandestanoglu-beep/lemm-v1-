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
#include <memory>
#include <utility>

namespace DanielSwapchainInterop
{
struct ResizeReceiptAccess
{
    static void Set(ResizeReceipt&, IUnknown*, std::uint64_t, IUnknown*);
};
bool Wanted()
{
    // Native creation can precede asynchronous host load and a live Daniel
    // request. Preserve its verified queue proof while it is still available;
    // only an identified host caller can resolve it, regardless of selection.
    return true;
}

namespace
{
using Microsoft::WRL::ComPtr;
// If an explicit-queue resize cannot read its prior association, clearing the
// key cannot invalidate readers that already retained it. Close our host
// compatibility endpoint for the process; native calls keep their results.
std::atomic<bool> lookupSafe { true };
// Used only when private metadata was unreadable and lookup was closed. It
// prevents a stale outer fallback from overwriting a newer callback's metadata.
std::atomic<std::uint64_t> acceptedResizes { 0 };
// Private association interface/key. Never interpret arbitrary private data as
// our object: size, HRESULT and this interface's QueryInterface must all agree.
constexpr GUID BindingId { 0x3d81fe6e, 0xa501, 0x4af6, { 0x9e, 0xab, 0x43, 0x71, 0xbd, 0x20, 0xdf, 0x67 } };
struct IQueueBinding : IUnknown
{
    virtual HRESULT STDMETHODCALLTYPE Resolve(void** queue) = 0;
    virtual void STDMETHODCALLTYPE Invalidate() = 0;
    virtual BindResult STDMETHODCALLTYPE Retry(IDXGISwapChain* object) = 0;
    virtual void STDMETHODCALLTYPE CancelPending() = 0;
    virtual std::uint64_t STDMETHODCALLTYPE AcceptResize() = 0;
    virtual bool STDMETHODCALLTYPE Current(std::uint64_t generation) = 0;
    virtual void STDMETHODCALLTYPE Discard(std::uint64_t generation) = 0;
    virtual BindResult STDMETHODCALLTYPE ResizeQueue(IDXGISwapChain*, IUnknown*, std::uint64_t) = 0;
    virtual BindResult STDMETHODCALLTYPE Rebind(IDXGISwapChain*, IUnknown*) = 0;
};

class QueueBinding final : public IQueueBinding
{
    std::atomic<ULONG> references { 1 };
    enum class Phase { Pending, Installing, Bound, Invalid };
    struct QueueOwner
    {
        ID3D12CommandQueue* value;
        explicit QueueOwner(ID3D12CommandQueue* queue) : value(queue) { value->AddRef(); }
        ~QueueOwner() { value->Release(); }
    };
    struct Record
    {
        std::shared_ptr<QueueOwner> queue;
        Phase phase;
        std::uint64_t generation;
    };
    std::atomic<std::uint64_t> generation { 0 };
    std::atomic<std::shared_ptr<const Record>> record;
    // Identity only: an owning reference here would form a private-data cycle.
    // Retry is admitted at the exact endpoint retained by the outer owner.
    IDXGISwapChain* const owner;
    void ClearAt(std::uint64_t accepted)
    {
        auto previous = record.load();
        // Retirement must also work under allocation pressure. A null snapshot
        // is invalid; the separate generation still owns the accepted outcome.
        while (generation.load() == accepted && !record.compare_exchange_weak(previous, {})) {}
    }
    BindResult InstallQueue(IDXGISwapChain*, IUnknown*, std::uint64_t);
  public:
    QueueBinding(ID3D12CommandQueue* value, IDXGISwapChain* object) : owner(object)
    {
        if (value) record.store(std::make_shared<const Record>(Record {
            std::make_shared<QueueOwner>(value), Phase::Installing, 0 }));
    }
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
        const auto snapshot = record.load();
        if (!snapshot || snapshot->phase != Phase::Bound || !Current(snapshot->generation) || !lookupSafe.load())
            return E_NOINTERFACE;
        // The immutable snapshot pins this queue through callbacks and a newer
        // resize. Its last reader releases it outside the atomic publication.
        const auto result = snapshot->queue->value->QueryInterface(IID_ID3D12CommandQueue, value);
        if (record.load() != snapshot || !Current(snapshot->generation) || !lookupSafe.load())
        {
            if (SUCCEEDED(result) && *value) static_cast<IUnknown*>(*value)->Release();
            *value = nullptr;
            return E_NOINTERFACE;
        }
        return result;
    }
    void STDMETHODCALLTYPE Invalidate() override
    {
        AcceptResize();
    }
    std::uint64_t STDMETHODCALLTYPE AcceptResize() override
    {
        const auto accepted = generation.fetch_add(1) + 1;
        ClearAt(accepted);
        return accepted;
    }
    bool STDMETHODCALLTYPE Current(std::uint64_t accepted) override
    {
        return generation.load() == accepted;
    }
    void STDMETHODCALLTYPE Discard(std::uint64_t accepted) override { ClearAt(accepted); }
    BindResult FinishInstall(BindResult result, std::uint64_t accepted = 0)
    {
        if (!lookupSafe.load(std::memory_order_acquire)) result = BindResult::Rejected;
        const auto next = result == BindResult::Bound ? Phase::Bound :
                          result == BindResult::RetryLater ? Phase::Pending : Phase::Invalid;
        auto expected = record.load();
        if (!Current(accepted) || !expected || expected->generation != accepted || expected->phase != Phase::Installing)
            return BindResult::Rejected;
        if (result == BindResult::Rejected) { ClearAt(accepted); return result; }
        auto settled = std::make_shared<const Record>(Record {
            expected->queue, next, accepted });
        if (!record.compare_exchange_strong(expected, settled) || !Current(accepted)) return BindResult::Rejected;
        return result;
    }
    BindResult STDMETHODCALLTYPE Retry(IDXGISwapChain* object) override;
    void STDMETHODCALLTYPE CancelPending() override
    {
        // An explicit retirement also expires any in-flight installation.
        Invalidate();
    }
    BindResult STDMETHODCALLTYPE ResizeQueue(IDXGISwapChain* object, IUnknown* queue,
                                             std::uint64_t accepted) override
    {
        return InstallQueue(object, queue, accepted);
    }
    BindResult STDMETHODCALLTYPE Rebind(IDXGISwapChain*, IUnknown*) override;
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

struct ForwardedResize
{
    IDXGISwapChain3* object;
    ResizeBuffers1Fn target;
    ResizeReceipt* receipt;
    bool claimed = false;
    ForwardedResize* previous;
};
thread_local ForwardedResize* forwardedResize = nullptr;

struct ResizeInputs
{
    std::array<ComPtr<IUnknown>, 16> queues;
    std::array<IUnknown*, 16> addresses {};
    UINT size = 0;
    bool valid = false;
    void Capture(IDXGISwapChain* object, UINT count, IUnknown* const* values)
    {
        if (!values) return;
        if (!count)
        {
            DXGI_SWAP_CHAIN_DESC desc {};
            if (FAILED(object->GetDesc(&desc))) return;
            count = desc.BufferCount;
        }
        // Discovery is optional; unsupported input sizes still reach native DXGI.
        if (!count || count > addresses.size()) return;
        for (UINT i = 0; i < count; ++i) addresses[i] = values[i];
        for (UINT i = 0; i < count; ++i) if (!addresses[i]) return;
        size = count;
        for (UINT i = 0; i < count; ++i) { addresses[i]->AddRef(); queues[i].Attach(addresses[i]); }
        valid = true;
    }
    bool Unchanged(IUnknown* const* values) const
    {
        if (!valid) return false;
        for (UINT i = 0; i < size; ++i) if (addresses[i] != values[i]) return false;
        return true;
    }
};

bool ResizeQueueProof(IDXGISwapChain* object, const ResizeInputs& inputs, ComPtr<ID3D12CommandQueue>& selected)
{
    ComPtr<ID3D12Device> device;
    ComPtr<IUnknown> deviceIdentity, queueIdentity;
    if (FAILED(object->GetDevice(IID_ID3D12Device, reinterpret_cast<void**>(device.GetAddressOf()))) || !device ||
        FAILED(device->QueryInterface(IID_IUnknown, reinterpret_cast<void**>(deviceIdentity.GetAddressOf()))) || !deviceIdentity)
        return false;
    for (UINT i = 0; i < inputs.size; ++i)
    {
        const auto& input = inputs.queues[i];
        ComPtr<ID3D12CommandQueue> queue;
        ComPtr<ID3D12Device> ownerDevice;
        ComPtr<IUnknown> ownerIdentity, identity;
        if (FAILED(input->QueryInterface(IID_ID3D12CommandQueue, reinterpret_cast<void**>(queue.GetAddressOf()))) || !queue ||
            queue->GetDesc().Type != D3D12_COMMAND_LIST_TYPE_DIRECT ||
            FAILED(queue->GetDevice(IID_ID3D12Device, reinterpret_cast<void**>(ownerDevice.GetAddressOf()))) || !ownerDevice ||
            FAILED(ownerDevice->QueryInterface(IID_IUnknown, reinterpret_cast<void**>(ownerIdentity.GetAddressOf()))) ||
            ownerIdentity.Get() != deviceIdentity.Get() ||
            FAILED(queue->QueryInterface(IID_IUnknown, reinterpret_cast<void**>(identity.GetAddressOf()))) || !identity)
            return false;
        if (!queueIdentity) { queueIdentity.Attach(identity.Detach()); selected.Attach(queue.Detach()); }
        else if (queueIdentity.Get() != identity.Get()) return false;
    }
    return bool(selected);
}

HRESULT ObserveResize(ResizeBuffers1Fn original, IDXGISwapChain3* object, UINT count, UINT width, UINT height,
                      DXGI_FORMAT format, UINT flags, const UINT* nodeMasks, IUnknown* const* presentQueues,
                      ResizeReceipt* receipt)
{
    if (!object || !presentQueues) return original(object, count, width, height, format, flags, nodeMasks, presentQueues);
    ComPtr<IQueueBinding> binding;
    auto known = E_OUTOFMEMORY;
    ResizeInputs inputs;
    bool stableBefore = false;
    try
    {
        known = ReadBinding(object, binding);
        if (known == DXGI_ERROR_NOT_FOUND || known == E_NOINTERFACE)
        {
            ComPtr<QueueBinding> empty;
            empty.Attach(new (std::nothrow) QueueBinding(nullptr, object));
            if (empty && SUCCEEDED(object->SetPrivateDataInterface(BindingId, empty.Get()))) known = ReadBinding(object, binding);
            else known = E_OUTOFMEMORY;
        }
        inputs.Capture(object, count, presentQueues);
        stableBefore = inputs.Unchanged(presentQueues);
    }
    catch (const std::bad_alloc&) { known = E_OUTOFMEMORY; }
    // Optional association work may fail, but the exact native call always
    // executes once and its HRESULT remains the public result.
    const auto result = original(object, count, width, height, format, flags, nodeMasks, presentQueues);
    if (FAILED(result)) return result;
    const auto fallback = acceptedResizes.fetch_add(1) + 1;
    const bool stable = stableBefore && inputs.Unchanged(presentQueues);
    const auto accepted = binding ? binding->AcceptResize() : fallback;
    ComPtr<ID3D12CommandQueue> queue;
    if (binding)
    {
        try
        {
            if (stable && ResizeQueueProof(object, inputs, queue) && binding->Current(accepted))
                binding->ResizeQueue(object, queue.Get(), accepted);
            else queue.Attach(nullptr);
        }
        catch (const std::bad_alloc&)
        {
            // Do not advance the epoch here: callbacks may already have
            // accepted a newer native success on this same chain.
            binding->Discard(accepted);
            queue.Attach(nullptr);
        }
    }
    else if (known != DXGI_ERROR_NOT_FOUND && known != E_NOINTERFACE)
    {
        lookupSafe.store(false, std::memory_order_release);
        [[maybe_unused]] const auto cleared = object->SetPrivateData(BindingId, 0, nullptr);
    }
    if (receipt) ResizeReceiptAccess::Set(*receipt, binding.Get(), accepted, queue.Detach());
    return result;
}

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
                LOG_INFO("Daniel native swapchain accepted queue resolved for host");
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
    ResizeReceipt* receipt = nullptr;
    if (forwardedResize && !forwardedResize->claimed && forwardedResize->object == object &&
        forwardedResize->target == &ResizeBuffers1<Index>)
    {
        forwardedResize->claimed = true;
        receipt = forwardedResize->receipt;
    }
    return ObserveResize(original, object, count, width, height, format, flags, nodeMasks, presentQueues, receipt);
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
    auto expected = record.load();
    if (!expected || !Current(expected->generation)) return BindResult::Rejected;
    if (expected->phase != Phase::Pending)
        return expected->phase == Phase::Bound ? BindResult::Bound :
               expected->phase == Phase::Installing ? BindResult::RetryLater : BindResult::Rejected;
    const auto accepted = expected->generation;
    std::shared_ptr<const Record> active;
    try { active = std::make_shared<const Record>(Record { expected->queue, Phase::Installing, accepted }); }
    catch (const std::bad_alloc&)
    {
        // Nothing was published: the unchanged pending proof can retry later.
        return Current(accepted) && record.load() == expected ? BindResult::RetryLater : BindResult::Rejected;
    }
    if (!record.compare_exchange_strong(expected, active)) return BindResult::RetryLater;
    try
    {
        ComPtr<ID3D12CommandQueue> retained;
        HookEntries entries;
        const auto result = PrepareBinding(object, active->queue->value, retained, entries) ?
                            Install(entries) : BindResult::Rejected;
        // Resize may invalidate this very record while native hooks are installed.
        // Never replace private data here: a newer explicit Bind owns its own record.
        return FinishInstall(result, accepted);
    }
    catch (const std::bad_alloc&) { ClearAt(accepted); return BindResult::Rejected; }
}

BindResult QueueBinding::InstallQueue(IDXGISwapChain* object, IUnknown* candidate, std::uint64_t accepted)
{
    ComPtr<ID3D12CommandQueue> queue;
    HookEntries entries;
    if (!Current(accepted) || !PrepareBinding(object, candidate, queue, entries)) return BindResult::Rejected;
    auto active = std::make_shared<const Record>(Record { std::make_shared<QueueOwner>(queue.Get()), Phase::Installing, accepted });
    auto expected = record.load();
    if (!Current(accepted) || !record.compare_exchange_strong(expected, active)) return BindResult::Rejected;
    return FinishInstall(Install(entries), accepted);
}

BindResult QueueBinding::Rebind(IDXGISwapChain* object, IUnknown* candidate)
{
    const auto before = generation.load();
    bool accepted = false;
    try
    {
        ComPtr<ID3D12CommandQueue> queue;
        HookEntries entries;
        if (!PrepareBinding(object, candidate, queue, entries)) return BindResult::Rejected;
        auto expected = before;
        if (!generation.compare_exchange_strong(expected, before + 1)) return BindResult::Rejected;
        accepted = true;
        ClearAt(before + 1);
        return InstallQueue(object, candidate, before + 1);
    }
    catch (const std::bad_alloc&)
    {
        if (accepted) ClearAt(before + 1);
        return BindResult::Rejected;
    }
}
} // namespace

ResizeReceipt::~ResizeReceipt()
{
    if (queue_) queue_->Release();
    if (binding_) binding_->Release();
}
bool ResizeReceipt::Current() const
{
    return accepted_ && (binding_ ? static_cast<IQueueBinding*>(binding_)->Current(generation_) :
                                   acceptedResizes.load() == generation_);
}
void ResizeReceiptAccess::Set(ResizeReceipt& receipt, IUnknown* binding, std::uint64_t generation, IUnknown* queue)
{
    if (binding) binding->AddRef();
    receipt.binding_ = binding;
    receipt.queue_ = queue;
    receipt.generation_ = generation;
    receipt.accepted_ = true;
}

HRESULT ForwardResizeBuffers1(IDXGISwapChain* created, UINT count, UINT width, UINT height,
                             DXGI_FORMAT format, UINT flags, const UINT* nodeMasks,
                             IUnknown* const* presentQueues, ResizeReceipt& receipt)
{
    auto* object = static_cast<IDXGISwapChain3*>(created);
    const auto entry = &(*reinterpret_cast<PVOID**>(object))[39];
    const auto target = reinterpret_cast<ResizeBuffers1Fn>(ReadPointerAcquire(entry));
    ForwardedResize scope { object, target, &receipt, false, forwardedResize };
    forwardedResize = &scope;
    struct Restore { ForwardedResize* previous; ~Restore() { forwardedResize = previous; } } restore { scope.previous };
    for (const auto detour : resizeDetours)
        if (target == detour) return target(object, count, width, height, format, flags, nodeMasks, presentQueues);
    // Capture the exact target once: a hook installed during this call cannot
    // retrospectively observe its result or cancel the accepted replacement.
    return ObserveResize(target, object, count, width, height, format, flags, nodeMasks, presentQueues, &receipt);
}

BindResult TryBind(IDXGISwapChain* created, IUnknown* creationDevice)
{
    ComPtr<QueueBinding> binding;
    try
    {
        if (created)
        {
            ComPtr<IQueueBinding> existing;
            if (SUCCEEDED(ReadBinding(created, existing))) return existing->Rebind(created, creationDevice);
        }
        ComPtr<ID3D12CommandQueue> queue;
        HookEntries entries;
        if (!PrepareBinding(created, creationDevice, queue, entries)) return BindResult::Rejected;

        // All COM callbacks and reference releases occur outside the install gate.
        // DXGI owns the association, and releases its queue when the SC dies or is
        // rebound. No global current-queue guess or process-long SC registry exists.
        // nothrow covers allocation only; constructors may still throw.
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
    catch (const std::bad_alloc&)
    {
        if (binding) binding->Discard(0);
        return BindResult::Rejected;
    }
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
