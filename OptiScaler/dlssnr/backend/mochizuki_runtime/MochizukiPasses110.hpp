#pragma once
#include "MochizukiFast110.hpp"

namespace mochi110 {
// The custom stack's colour operations stay outside the v0.1.0 inference
// runtime. These are the original programs and bindings; each real network
// call retains its own feature/history in nr::Runtime.
class Passes {
    nrvk::Context& ctx_;
    uint32_t w_, h_;
    int32_t radius_;
    nrvk::Context::Image shown_, first_, answer_, feed_, gain_, ratio_, temp_, low_;
    nrvk::Kernel dehalo_, predict_gain_, predict_apply_, lograt_, blur_h_, blur_v_, feed_kernel_;
    void release() {
        for (auto* k : {&dehalo_, &predict_gain_, &predict_apply_, &lograt_, &blur_h_, &blur_v_, &feed_kernel_})
            if (k->device) k->destroy();
        for (auto* im : {&shown_, &first_, &answer_, &feed_, &gain_, &ratio_, &temp_, &low_}) ctx_.destroy(*im);
    }
public:
    Passes(nrvk::Context& ctx, const std::string& shaders, uint32_t w, uint32_t h, uint32_t maximum, bool cascade)
        : ctx_(ctx), w_(w), h_(h), radius_(std::max(4, int(h / 60))) {
        try {
            shown_ = ctx.image(w, h, VK_FORMAT_R32G32B32A32_SFLOAT, true);
            first_ = ctx.image(w, h, VK_FORMAT_R32G32B32A32_SFLOAT, false);
            answer_ = ctx.image(w, h, VK_FORMAT_R32G32B32A32_SFLOAT, false);
            for (auto* im : {&shown_, &first_, &answer_}) ctx.transition(*im, VK_IMAGE_LAYOUT_GENERAL);
            dehalo_.create(ctx, shaders + "/runtime_dehalo.spv", {}, 12, {&answer_, &first_});
            if (maximum >= 3) {
                gain_ = ctx.image((w + 15) / 16, (h + 15) / 16, VK_FORMAT_R32_SFLOAT, false);
                ctx.transition(gain_, VK_IMAGE_LAYOUT_GENERAL);
                predict_gain_.create(ctx, shaders + "/runtime_predict_gain.spv", {}, 8,
                                      {&shown_, &first_, &answer_, &gain_});
                predict_apply_.create(ctx, shaders + "/runtime_predict_apply.spv", {}, 8, {&first_, &answer_, &gain_});
            }
            if (cascade) {
                feed_ = ctx.image(w, h, VK_FORMAT_R32G32B32A32_SFLOAT, false);
                ctx.transition(feed_, VK_IMAGE_LAYOUT_GENERAL);
                for (auto* im : {&ratio_, &temp_, &low_}) {
                    *im = ctx.image(w, h, VK_FORMAT_R32_SFLOAT, false);
                    ctx.transition(*im, VK_IMAGE_LAYOUT_GENERAL);
                }
                lograt_.create(ctx, shaders + "/cascade_lograt.spv", {}, 12, {&answer_, &shown_, &ratio_});
                blur_h_.create(ctx, shaders + "/cascade_blur.spv", {}, 16, {&ratio_, &temp_, &shown_});
                blur_v_.create(ctx, shaders + "/cascade_blur.spv", {}, 16, {&temp_, &low_, &shown_});
                feed_kernel_.create(ctx, shaders + "/cascade_feed.spv", {}, 12, {&shown_, &ratio_, &low_, &feed_});
            }
        } catch (...) { release(); throw; }
    }
    ~Passes() { release(); }
    // The first input is immutable. Later calls receive the previous full
    // float answer, or only its detail on that original input. The official
    // flow's intermediate clamp does not replace this custom contract.
    nr::ColourFrame input(VkCommandBuffer cmd, uint32_t pass, const nr::ColourFrame& incoming, bool cascade) {
        if (!pass) { copy(cmd, incoming, frame(shown_)); return incoming; }
        if (!cascade) return frame(answer_);
        if (!feed_kernel_.device) throw std::logic_error("detail cascade was not built for this runtime");
        struct { uint32_t w, h; float floor; } lp{w_, h_, 1.f / 512.f};
        dispatch(cmd, lograt_, (w_ + 7) / 8, (h_ + 7) / 8, &lp, sizeof lp);
        struct { uint32_t w, h; int32_t radius; uint32_t direction; } bp{w_, h_, radius_, 0};
        dispatch(cmd, blur_h_, (w_ + 7) / 8, (h_ + 7) / 8, &bp, sizeof bp);
        bp.direction = 1;
        dispatch(cmd, blur_v_, (w_ + 7) / 8, (h_ + 7) / 8, &bp, sizeof bp);
        struct { uint32_t w, h; float guard; } fp{w_, h_, 2.f};
        dispatch(cmd, feed_kernel_, (w_ + 7) / 8, (h_ + 7) / 8, &fp, sizeof fp);
        return frame(feed_);
    }
    void finish(VkCommandBuffer cmd, const nr::ColourFrame& output, bool anti_halo, float margin) {
        if (anti_halo) {
            struct { uint32_t w, h; float margin; } p{w_, h_, std::clamp(margin, 0.f, .5f)};
            dispatch(cmd, dehalo_, (w_ + 7) / 8, (h_ + 7) / 8, &p, sizeof p);
        }
        copy(cmd, frame(answer_), output);
    }
    void captured(VkCommandBuffer cmd, uint32_t pass, const nr::ColourFrame& output,
                  bool last, bool anti_halo, float margin) {
        copy(cmd, output, frame(answer_));
        if (!pass) copy(cmd, output, frame(first_));
        if (last && anti_halo) finish(cmd, output, true, margin);
    }
    void estimate(VkCommandBuffer cmd, const nr::ColourFrame& output, bool anti_halo, float margin) {
        if (!predict_apply_.device) throw std::logic_error("third-pass estimate was not built for this runtime");
        const uint32_t extent[] = {w_, h_};
        dispatch(cmd, predict_gain_, (w_ + 15) / 16, (h_ + 15) / 16, extent, sizeof extent);
        dispatch(cmd, predict_apply_, (w_ + 7) / 8, (h_ + 7) / 8, extent, sizeof extent);
        finish(cmd, output, anti_halo, margin);
    }
};
} // namespace mochi110
