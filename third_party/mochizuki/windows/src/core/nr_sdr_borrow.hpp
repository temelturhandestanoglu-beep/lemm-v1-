#pragma once
// Owned SDR input views never enter Stage's persistent descriptor cache.
#include "nr_renodx.hpp"
#include "nr_gpu_completion.hpp"
#include "nr_fast_frame_plan.hpp"
#include <array>

namespace nr::renodx::sdr {
inline bool eligible(const StageConfig& c, const StageFrame& f, uint8_t hdr, VkFormat original,
                     uint32_t family, bool shaped, bool active) {
    const auto& in = f.colour;
    const auto& out = f.output;
    // Unknown/new Fast methods must separately prove their original-source read lifetime.
    const bool known_fast = !in.fast_plan || in.fast_plan->requested.method == fast::kExtrapolation ||
                            in.fast_plan->requested.method == fast::kEditStrength;
    return f.owned_sdr_input && f.owned_queue_family != VK_QUEUE_FAMILY_IGNORED &&
           f.owned_queue_family == family && active && !c.present && !hdr && !shaped && known_fast &&
           in.image && in.image == out.image && c.width && c.height &&
           c.nr_width == c.width && c.nr_height == c.height &&
           in.width == c.width && in.height == c.height && out.width == c.width && out.height == c.height &&
           (in.format == VK_FORMAT_R8G8B8A8_UNORM || in.format == VK_FORMAT_B8G8R8A8_UNORM) &&
           in.format == original && out.format == in.format &&
           in.before == VK_IMAGE_LAYOUT_GENERAL && in.after == VK_IMAGE_LAYOUT_GENERAL &&
           out.before == VK_IMAGE_LAYOUT_GENERAL && out.after == VK_IMAGE_LAYOUT_GENERAL &&
           (in.usage & VK_IMAGE_USAGE_SAMPLED_BIT) && (out.usage & VK_IMAGE_USAGE_TRANSFER_DST_BIT) &&
           f.first != in.image && f.motion.image != in.image && f.exposure.image != in.image;
}
inline bool strict_recording(const gpu::Ticket& ticket) {
    if (!ticket) return false;
    std::lock_guard<std::mutex> guard(ticket->mutex);
    return !ticket->allow_fallback && !ticket->sealed && !ticket->unknown_submit && !ticket->waits.empty();
}
struct Borrow {
    VkDevice device{};
    VkImageView view{};
    VkDescriptorPool pool{};
    // encode, decode, optional reduce, optional apply; all prepared before selection.
    std::array<VkDescriptorSet, 4> sets{};
    gpu::Ticket gpu;
    ~Borrow() {
        if (pool) vkDestroyDescriptorPool(device, pool, nullptr);
        if (view) vkDestroyImageView(device, view, nullptr);
    }
    template<class Prepare> static std::unique_ptr<Borrow> prepare(VkDevice device, const ColourFrame& image,
                                                                  const gpu::Ticket& proof, Prepare fill) {
        if (!strict_recording(proof)) return {};
        try {
            auto b = std::make_unique<Borrow>();
            b->device = device;
            b->gpu = proof;
            VkImageViewCreateInfo vi{VK_STRUCTURE_TYPE_IMAGE_VIEW_CREATE_INFO};
            vi.image = image.image; vi.viewType = VK_IMAGE_VIEW_TYPE_2D; vi.format = image.format;
            vi.subresourceRange = {VK_IMAGE_ASPECT_COLOR_BIT, 0, 1, 0, 1};
            // Zero component mapping is IDENTITY. No mutable-format reinterpretation.
            if (vkCreateImageView(device, &vi, nullptr, &b->view) != VK_SUCCESS) return {};
            VkDescriptorPoolSize sizes[] = {{VK_DESCRIPTOR_TYPE_SAMPLED_IMAGE, 4 * 8},
                                            {VK_DESCRIPTOR_TYPE_STORAGE_IMAGE, 4 * 12}};
            VkDescriptorPoolCreateInfo pi{VK_STRUCTURE_TYPE_DESCRIPTOR_POOL_CREATE_INFO};
            pi.maxSets = 4; pi.poolSizeCount = 2; pi.pPoolSizes = sizes;
            if (vkCreateDescriptorPool(device, &pi, nullptr, &b->pool) != VK_SUCCESS) return {};
            fill(*b);
            return b;
        } catch (...) {
            // No command references these optional objects yet. Preserve exact copy fallback.
            return {};
        }
    }
};
using Borrows = std::vector<std::unique_ptr<Borrow>>;
inline void collect(Borrows& pending) {
    pending.erase(std::remove_if(pending.begin(), pending.end(), [](const auto& b) { return b->gpu->ready(); }),
                  pending.end());
}
// Owner destruction requires its existing external GPU retirement proof, like all Stage images.
// In native Runtime, ReleaseLater's finished-value fence can prove completion independently
// of a slot atom that was never polled again. Lost/unresolved runtimes are retained by Session.
} // namespace nr::renodx::sdr
