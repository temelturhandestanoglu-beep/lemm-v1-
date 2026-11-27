#pragma once
// The Lemmylevni post-network extensions. The inference graph is the pinned
// 0.1.0 Runtime; these programs only shape its answer before composition.
#include "nr_lemmy_fast.hpp"
#include "nrvk.hpp"

namespace mochi110 {
// A missing optional kernel can leave the original network usable. A lost
// device, exhausted memory or cancelled owner must reach the host's recovery
// state machine instead of being published as a successful reduced build.
inline bool optional_fast_failure(const std::exception& e) {
    if (dynamic_cast<const std::bad_alloc*>(&e)) return false;
    if (const auto* v = dynamic_cast<const nr::binary::VkFailure*>(&e))
        if (v->result == VK_ERROR_DEVICE_LOST || v->result == VK_ERROR_OUT_OF_DEVICE_MEMORY ||
            v->result == VK_ERROR_OUT_OF_HOST_MEMORY) return false;
    const auto* owner = nr::OwnedBuildScope104::Current();
    return !owner || !owner->Cancelled();
}
inline void barrier(VkCommandBuffer cmd) {
    VkMemoryBarrier b{VK_STRUCTURE_TYPE_MEMORY_BARRIER};
    b.srcAccessMask = VK_ACCESS_MEMORY_READ_BIT | VK_ACCESS_MEMORY_WRITE_BIT;
    b.dstAccessMask = b.srcAccessMask;
    vkCmdPipelineBarrier(cmd, VK_PIPELINE_STAGE_ALL_COMMANDS_BIT, VK_PIPELINE_STAGE_ALL_COMMANDS_BIT,
                         0, 1, &b, 0, nullptr, 0, nullptr);
}
inline void dispatch(VkCommandBuffer cmd, const nrvk::Kernel& k, uint32_t x, uint32_t y,
                     const void* push, uint32_t bytes) {
    vkCmdBindPipeline(cmd, VK_PIPELINE_BIND_POINT_COMPUTE, k.pipeline);
    vkCmdBindDescriptorSets(cmd, VK_PIPELINE_BIND_POINT_COMPUTE, k.layout, 0, 1, &k.set, 0, nullptr);
    k.push_constants(cmd, bytes, push);
    vkCmdDispatch(cmd, x, y, 1);
    barrier(cmd);
}
inline nr::ColourFrame frame(const nrvk::Context::Image& im) {
    nr::ColourFrame f;
    f.image = im.handle; f.format = im.format; f.width = im.w; f.height = im.h;
    f.usage = VK_IMAGE_USAGE_SAMPLED_BIT | VK_IMAGE_USAGE_STORAGE_BIT |
              VK_IMAGE_USAGE_TRANSFER_SRC_BIT | VK_IMAGE_USAGE_TRANSFER_DST_BIT;
    return f;
}
inline void copy(VkCommandBuffer cmd, const nr::ColourFrame& from, const nr::ColourFrame& to) {
    barrier(cmd);
    if (from.format == to.format && from.width == to.width && from.height == to.height) {
        VkImageCopy region{};
        region.srcSubresource = region.dstSubresource = {VK_IMAGE_ASPECT_COLOR_BIT, 0, 0, 1};
        region.extent = {from.width, from.height, 1};
        vkCmdCopyImage(cmd, from.image, VK_IMAGE_LAYOUT_GENERAL, to.image, VK_IMAGE_LAYOUT_GENERAL, 1, &region);
    } else {
        VkImageBlit region{};
        region.srcSubresource = region.dstSubresource = {VK_IMAGE_ASPECT_COLOR_BIT, 0, 0, 1};
        region.srcOffsets[1] = {int32_t(from.width), int32_t(from.height), 1};
        region.dstOffsets[1] = {int32_t(to.width), int32_t(to.height), 1};
        vkCmdBlitImage(cmd, from.image, VK_IMAGE_LAYOUT_GENERAL, to.image, VK_IMAGE_LAYOUT_GENERAL,
                       1, &region, VK_FILTER_NEAREST);
    }
    barrier(cmd);
}

class Fast {
    nrvk::Context& ctx_;
    nrvk::Context::Image input_, output_, fine_, d0_, d1_, t0_, t1_, g0_, g1_;
    nrvk::Kernel prep_, box1_, box2_, apply_, guard_, detail_;
    bool built_ = false, detail_built_ = false;
    uint32_t w_, h_;
    void release() {
        for (auto* k : {&prep_, &box1_, &box2_, &apply_, &guard_, &detail_})
            if (k->device) { k->destroy(); k->device = VK_NULL_HANDLE; }
        for (auto* im : {&input_, &output_, &fine_, &d0_, &d1_, &t0_, &t1_, &g0_, &g1_}) ctx_.destroy(*im);
        built_ = detail_built_ = false;
    }
public:
    Fast(nrvk::Context& ctx, const std::string& shaders, uint32_t w, uint32_t h) : ctx_(ctx), w_(w), h_(h) {
        namespace f = nr::lemmy_fast;
        try {
            input_ = ctx_.image(w, h, VK_FORMAT_R16G16B16A16_SFLOAT, true);
            output_ = ctx_.image(w, h, VK_FORMAT_R16G16B16A16_SFLOAT, false);
            fine_ = ctx_.image(w, h, VK_FORMAT_R16G16_SFLOAT, true);
            for (auto* im : {&d0_, &d1_, &t0_, &t1_, &g0_, &g1_})
                *im = ctx_.image(f::low(w), f::low(h), VK_FORMAT_R32G32B32A32_SFLOAT, true);
            for (auto* im : {&input_, &output_, &fine_, &d0_, &d1_, &t0_, &t1_, &g0_, &g1_})
                ctx_.transition(*im, VK_IMAGE_LAYOUT_GENERAL);
            const auto storage = [](auto im) { im.sampler = VK_NULL_HANDLE; return im; };
            auto fw = storage(fine_), d0w = storage(d0_), d1w = storage(d1_), t0w = storage(t0_),
                 t1w = storage(t1_), g0w = storage(g0_), g1w = storage(g1_);
            prep_.create(ctx_, shaders + "/st_prep_direct16.spv", {}, sizeof(f::PrepPush),
                         {&input_, &output_, &fw, &d0w, &d1w});
            box1_.create(ctx_, shaders + "/st_box.spv", {}, sizeof(f::BoxPush), {&d0_, &d1_, &t0w, &t1w});
            box2_.create(ctx_, shaders + "/st_box.spv", {}, sizeof(f::BoxPush), {&t0_, &t1_, &g0w, &g1w});
            apply_.create(ctx_, shaders + "/st_apply_direct16.spv", {}, sizeof(f::ApplyPush),
                          {&input_, &fine_, &g0_, &g1_, &output_, &fine_, &d0w, &d1w});
            guard_.create(ctx_, shaders + "/st_guard16.spv", {}, sizeof(f::GuardPush), {&input_, &output_});
            built_ = true;
            try {
                detail_.create(ctx_, shaders + "/st_detail16.spv", {}, sizeof(f::DetailPush), {&input_, &fine_, &output_});
                detail_built_ = true;
            } catch (const std::exception& e) {
                if (!optional_fast_failure(e)) throw;
                if (detail_.device) { detail_.destroy(); detail_.device = VK_NULL_HANDLE; }
                nr::logf("[mochi110] Neural detail unavailable: %s", e.what());
            }
        } catch (const std::exception& e) {
            release();
            if (!optional_fast_failure(e)) throw;
            nr::logf("[mochi110] custom Fast unavailable: %s", e.what());
        } catch (...) { release(); throw; }
    }
    ~Fast() { release(); }
    bool available(uint32_t method) const { return built_ && (method != nr::lemmy_fast::kNeuralDetail || detail_built_); }
    bool record(VkCommandBuffer cmd, const nr::ColourFrame& input, const nr::ColourFrame& output,
                const nr::lemmy_fast::Settings& settings, bool later_pass) {
        namespace f = nr::lemmy_fast;
        const bool fast = f::active(settings), guard = !fast && later_pass && f::guarded(settings);
        if ((!fast && !guard) || !available(settings.method)) return false;
        copy(cmd, input, frame(input_)); copy(cmd, output, frame(output_));
        const uint32_t gx = f::groups(w_), gy = f::groups(h_);
        if (guard) {
            const f::GuardPush p{{w_, h_}, settings.halo_guard, settings.glow_guard};
            dispatch(cmd, guard_, gx, gy, &p, sizeof p);
        } else {
            if (settings.method == f::kNeuralDetail || f::filtered(settings)) {
                const f::PrepPush p{{w_, h_}, {f::low(w_), f::low(h_)}, 0};
                dispatch(cmd, prep_, gx, gy, &p, sizeof p);
                if (settings.method != f::kNeuralDetail) {
                    f::BoxPush b{{f::low(w_), f::low(h_)}, 4, 1, 1e-3f};
                    dispatch(cmd, box1_, f::groups(f::low(w_)), f::groups(f::low(h_)), &b, sizeof b);
                    b.coef = 0;
                    dispatch(cmd, box2_, f::groups(f::low(w_)), f::groups(f::low(h_)), &b, sizeof b);
                }
            }
            if (settings.method == f::kNeuralDetail) {
                const f::DetailPush p{{w_, h_}, settings.detail_strength, settings.halo_guard, settings.glow_guard};
                dispatch(cmd, detail_, gx, gy, &p, sizeof p);
            } else {
                const auto p = f::apply_push(w_, h_, settings);
                dispatch(cmd, apply_, gx, gy, &p, sizeof p);
            }
        }
        copy(cmd, frame(output_), output);
        return fast;
    }
};
} // namespace mochi110
