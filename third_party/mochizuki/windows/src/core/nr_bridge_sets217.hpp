#pragma once
#include "nr_gpu_completion.hpp"
#include <array>
#include <cstdint>
#include <map>
#include <vulkan/vulkan.h>

namespace nr::renodx {
// Only the bridge has generation IDs for its own images. Reusing an arbitrary game's
// VkImage by numerical handle would be incorrect once that image has been destroyed.
struct BridgeSets217 {
    using Views = std::map<uint32_t, VkImageView>;
    using Buffers = std::map<uint32_t, VkBuffer>;
    using Owners = std::array<uint64_t, 3>;
    static constexpr uint32_t limit = 32;
    struct Entry {
        Owners owners{};
        uint64_t revision{};
        VkDescriptorSetLayout layout{};
        Views images;
        Buffers buffers;
        VkDescriptorSet set{};
        uint64_t created{};
    };
    std::array<Entry, limit> entries{};
    Owners current{};
    // The stage retires its own work images separately from the bridge's resources.
    // Never reuse a set from a prior generation, even if every numerical handle matches.
    uint64_t revision = 1;
    uint32_t count = 0;
    VkDescriptorPool pool{};
    VkDescriptorPool fallback{}; // the ordinary per-recording pool, only on overflow
    uint64_t blocked_at = 0;
    nr::gpu::Uses pending;

    bool begin(VkDevice device, uint64_t frame, const Owners& owners) {
        fallback = VK_NULL_HANDLE;
        if (blocked_at) {
            if (frame - blocked_at < 64 || !pending.ready()) return false;
            if (pool && vkResetDescriptorPool(device, pool, 0) != VK_SUCCESS) {
                blocked_at = frame;
                return false;
            }
            for (uint32_t i = 0; i < count; ++i) entries[i] = {};
            count = 0;
            pending = {};
            blocked_at = 0;
        }
        if (!pool) {
            // Isolated from the pre-existing descriptor budget. Failure always leaves
            // the normal per-recording path available. No pool growth or GPU waits.
            const VkDescriptorPoolSize sizes[] = {{VK_DESCRIPTOR_TYPE_SAMPLED_IMAGE, 27 * limit},
                {VK_DESCRIPTOR_TYPE_STORAGE_IMAGE, 18 * limit}, {VK_DESCRIPTOR_TYPE_STORAGE_BUFFER, 4 * limit}};
            VkDescriptorPoolCreateInfo ci{VK_STRUCTURE_TYPE_DESCRIPTOR_POOL_CREATE_INFO};
            ci.maxSets = limit; ci.poolSizeCount = 3; ci.pPoolSizes = sizes;
            VkDescriptorPool candidate{};
            if (vkCreateDescriptorPool(device, &ci, nullptr, &candidate) != VK_SUCCESS || !candidate) {
                blocked_at = frame;
                return false;
            }
            pool = candidate;
        }
        current = owners;
        return true;
    }

    template<class Make>
    VkDescriptorSet get(VkDescriptorSetLayout layout, const Views& views, const Buffers& buffers,
                        uint64_t frame, const nr::gpu::Uses& used, uint32_t& hits, Make make) {
        if (blocked_at) return VK_NULL_HANDLE;
        for (uint32_t i = 0; i < count; ++i) {
            const Entry& e = entries[i];
            if (e.layout == layout && e.revision == revision && e.owners == current &&
                e.images == views && e.buffers == buffers) {
                if (e.created != frame) ++hits; // reuse across recordings, not across steps of this recording
                return e.set;
            }
        }
        if (count < limit) {
            if (auto set = make()) {
                entries[count++] = {current, revision, layout, views, buffers, set, frame};
                return set;
            }
        }
        // Snapshot all tickets including this recording before reverting. Never update
        // or recycle a descriptor that an outstanding command buffer can still use.
        pending = used;
        blocked_at = frame;
        return VK_NULL_HANDLE;
    }

    void destroy(VkDevice device) {
        if (pool) vkDestroyDescriptorPool(device, pool, nullptr);
        pool = VK_NULL_HANDLE;
    }
};
} // namespace nr::renodx
