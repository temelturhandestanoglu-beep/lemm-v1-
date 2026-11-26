#pragma once
#include <framegen/lifecycle/FrameLifecycleDx12.h>
#include <array>
#include <mutex>
#include <optional>

// One provider's successful tags, frozen before its actual native Present.
// Losing attribution never turns the SDK's private input work into completion:
// the bounded global registry keeps every exposed unresolved use alive.
class DLSSGInputUses103
{
  public:
    using Use = FrameLifecycle::Dx12::VendorUse103;
    struct Key
    {
        std::uintptr_t source = 0;
        std::uint64_t generation = 0, frame = 0;
        std::uint32_t viewport = 0;
        bool SameOwner(const Key& other) const
        { return source == other.source && generation == other.generation && viewport == other.viewport; }
        bool operator==(const Key&) const = default;
    };
  private:
    static constexpr std::size_t TagCapacity = 128, PresentCapacity = 8;
    struct Tag { Key key; Use use; bool accepted = false; };
    struct Present
    {
        std::uint64_t id = 0;
        Key key;
        std::array<Use, TagCapacity> uses{};
        std::size_t count = 0;
        Microsoft::WRL::ComPtr<ID3D12Fence> fence;
        std::uint64_t value = 0;
    };
    mutable std::mutex mutex;
    std::array<Tag, TagCapacity> tags{};
    std::array<Present, PresentCapacity> presents{};
    std::optional<Key> prepared;
  public:
    Use ReserveTag(const Key& key, IUnknown* resource)
    {
        if (!key.source || !key.generation || !resource) return {};
        auto use = FrameLifecycle::Dx12::Uses().ReserveVendor({ resource });
        if (!use) return {};
        {
            std::lock_guard lock(mutex);
            for (auto& tag : tags) if (!tag.use)
            {
                tag = { key, use, false };
                return use;
            }
        }
        // No SDK has received this reservation yet.
        FrameLifecycle::Dx12::Uses().CancelVendorUnexposed(use);
        return {};
    }
    void Accepted(const Use& use)
    {
        std::lock_guard lock(mutex);
        for (auto& tag : tags) if (tag.use == use) { tag.accepted = true; return; }
    }
    void Forget(const Use& use)
    {
        std::lock_guard lock(mutex);
        for (auto& tag : tags) if (tag.use == use) { tag = {}; return; }
    }
    void ClearPrepared()
    {
        std::lock_guard lock(mutex);
        prepared.reset();
    }
    void Prepared(const Key& key)
    {
        std::lock_guard lock(mutex);
        prepared = key;
        // Older unpresented/failed tags cannot inherit this later frame's fence.
        // Their global unresolved lease remains; only local attribution is dropped.
        for (auto& tag : tags)
            if (tag.use && (!tag.key.SameOwner(key) || tag.key.frame < key.frame)) tag = {};
    }
    void Begin(std::uint64_t id, const Key& current)
    {
        // A newer interval makes an abandoned earlier snapshot unattributable;
        // overlapping intervals are also invalidated by PresentedRate. Dispose
        // its borrowed fence outside this lock while unresolved uses stay global.
        std::array<Present, PresentCapacity> abandoned;
        std::lock_guard lock(mutex);
        presents.swap(abandoned);
        const auto frame = std::exchange(prepared, std::nullopt);
        if (!id || !frame || !frame->SameOwner(current)) return;
        for (auto& present : presents) if (!present.id)
        {
            present.id = id;
            present.key = *frame;
            for (auto& tag : tags) if (tag.use && tag.accepted && tag.key == *frame)
            {
                present.uses[present.count++] = std::move(tag.use);
                tag = {};
            }
            if (!present.count) present.id = 0;
            return;
        }
    }
    bool NeedsQuery(std::uint64_t id) const
    {
        std::lock_guard lock(mutex);
        for (const auto& present : presents) if (present.id == id && id) return true;
        return false;
    }
    void Capture(std::uint64_t id, ID3D12Fence* fence, std::uint64_t value)
    {
        if (!id || !fence || !value || value == UINT64_MAX) return;
        // The SDK pointer is borrowed. Retain immediately, before any next query.
        Microsoft::WRL::ComPtr<ID3D12Fence> held = fence;
        std::lock_guard lock(mutex);
        for (auto& present : presents) if (present.id == id && !present.fence)
        {
            present.fence = std::move(held);
            present.value = value;
            return;
        }
    }
    void End(std::uint64_t id, const Key& current, bool attributable)
    {
        Present finished;
        {
            std::lock_guard lock(mutex);
            for (auto& present : presents) if (present.id == id && id)
            {
                finished = std::move(present);
                present = {};
                break;
            }
        }
        if (!finished.id || !attributable || !finished.key.SameOwner(current) || !finished.fence) return;
        for (std::size_t i = 0; i < finished.count; ++i)
            FrameLifecycle::Dx12::Uses().CompleteVendor(finished.uses[i], finished.fence.Get(), finished.value);
        // COM release and registry collection occur outside this book's mutex.
    }
};
