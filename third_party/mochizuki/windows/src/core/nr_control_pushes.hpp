#pragma once

#include <algorithm>
#include <cstddef>
#include <cstdint>
#include <cstring>
#include <limits>
#include <string_view>
#include <utility>
#include <vector>

// Included after nr_graph.cpp, which defines Disp and the shader push layouts.
namespace nr {

class ControlPushes {
public:
    // The graph's dispatch order and push sizes stay fixed after lowering. Make
    // a complete replacement before publishing any indices or blob storage.
    void rebuild(const std::vector<Disp>& disp, uint32_t passes) {
        ControlPushes next;
        if (passes > 1) next.offsets_.resize(disp.size(), kNoControl);
        for (size_t i = 0; i < disp.size(); ++i) {
            const Kind kind = classify(disp[i].kern);
            if (kind == Kind::None) continue;
            next.entries_.push_back({i, next.stride_, kind});
            if (passes > 1) next.offsets_[i] = next.stride_;
            next.stride_ += disp[i].push.size();
        }
        next.blobs_.resize(next.stride_ * (passes - 1));
        next.passes_ = passes;
        *this = std::move(next);
    }

    void update(std::vector<Disp>& disp, const Controls& c, bool cascade_detail,
                bool post_alpha, bool round_u8, bool style_grade) {
        if (entries_.empty()) return;
        const uint32_t last = std::min<uint32_t>(std::max(c.passes, 1), passes_) - 1;
        const Resolved first = resolve_pass(c, 0, last, cascade_detail);
        // Runner steps point into these vectors. Update the bytes in place.
        for (const Entry& entry : entries_)
            patch_push(disp[entry.dispatch].push.data(), entry.kind, first, post_alpha, round_u8, style_grade);
        for (uint32_t pass = 1; pass < passes_; ++pass) {
            const Resolved r = resolve_pass(c, pass, last, cascade_detail);
            uint8_t* row = blobs_.data() + (pass - 1) * stride_;
            for (const Entry& entry : entries_) {
                const auto& base = disp[entry.dispatch].push;
                uint8_t* blob = row + entry.offset;
                std::memcpy(blob, base.data(), base.size());
                patch_push(blob, entry.kind, r, post_alpha, round_u8, style_grade);
            }
        }
    }

    const void* push(uint32_t pass, size_t dispatch, const void* base) const {
        if (!pass || pass >= passes_ || dispatch >= offsets_.size()) return base;
        const size_t offset = offsets_[dispatch];
        if (offset == kNoControl) return base;
        return blobs_.data() + (pass - 1) * stride_ + offset;
    }

private:
    enum class Kind { None, Pre, ImageIn, Post, ImageOut };
    struct Entry { size_t dispatch, offset; Kind kind; };
    static constexpr size_t kNoControl = std::numeric_limits<size_t>::max();

    uint32_t passes_ = 0;  // No valid topology until a rebuild succeeds.
    size_t stride_ = 0;
    std::vector<Entry> entries_;
    std::vector<size_t> offsets_;  // Indexed by dispatch, for later passes only.
    std::vector<uint8_t> blobs_;    // Only control-carrying push bytes, for passes 2..N.

    static Kind classify(std::string_view kern) {
        if (kern.starts_with("fswinimagepreds32")) return Kind::Pre;
        if (kern.starts_with("imgin")) return Kind::ImageIn;
        if (kern == "fswinimagepost32") return Kind::Post;
        if (kern.starts_with("imgout")) return Kind::ImageOut;
        return Kind::None;
    }

    // One pass's resolved model controls. A later pass inherits pass 1 with the
    // tone zeroed - that is what the original's own hosts do, and re-applying
    // the tone control every pass compounds it (x1.052 -> x1.102 -> x1.136 over
    // three) - unless the caller gave that pass its own set.
    struct Resolved { int style; float intensity, tone, structure, skin_in; bool mask; };

    static Resolved resolve_pass(const Controls& c, uint32_t pass, uint32_t last, bool cascade_detail) {
        Resolved r{c.style, c.intensity, c.local_tone, c.local_structure, c.skin_structure,
                   c.automatic_mask};
        if (pass > 0) {
            if (!cascade_detail) r.tone = 0.0f;
            const size_t k = size_t(pass) - 1;
            if (k < c.per_pass.size() && c.per_pass[k].used) {
                const PassControls& o = c.per_pass[k];
                r.style = o.style; r.intensity = o.intensity; r.tone = o.local_tone;
                r.structure = o.local_structure; r.skin_in = o.skin_structure; r.mask = o.automatic_mask;
            }
        }
        // Only the last pass extrapolates. Above one, applying intensity in
        // several passes compounds their luminance ratios.
        if (pass != last) r.intensity = std::min(r.intensity, 1.0f);
        return r;
    }

    static void patch_push(uint8_t* blob, Kind kind, const Resolved& r,
                           bool post_alpha, bool round_u8, bool style_grade) {
        const float skin = r.mask ? (r.skin_in < 0 ? r.structure : r.skin_in) : -1.0f;
        const float background = r.mask ? r.structure : -1.0f;
        switch (kind) {
        case Kind::Pre: {
            PushPreImage p{};
            std::memcpy(&p, blob + sizeof(PushFSwin), sizeof p);
            p.style = float(r.style) / 128; p.tone = r.tone;
            p.structure = r.mask ? 1 : r.structure;
            p.skin = skin; p.other = background;
            std::memcpy(blob + sizeof(PushFSwin), &p, sizeof p);
            break;
        }
        case Kind::ImageIn: {
            PushImgIn p{}; std::memcpy(&p, blob, sizeof p);
            p.s434 = float(r.style) / 128; p.aux0 = r.tone;
            p.aux1 = r.mask ? 1 : r.structure;
            p.gate0 = skin; p.gate1 = background;
            std::memcpy(blob, &p, sizeof p);
            break;
        }
        case Kind::Post: {
            constexpr size_t offset = sizeof(PushFSwin) + sizeof(PushUps);
            PushImageTail p{}; std::memcpy(&p, blob + offset, sizeof p);
            // Native compose (the OptiScaler and ReShade routes): the fused
            // tail's own blend IS the DLL's post-block Intensity. **Not clamped
            // to 1**: that clamp came from one post variant's `sat(Intensity)`
            // in the PTX, which governs that variant's lerp and not the
            // control - the DLL copies Intensity out of its settings
            // unsaturated (18001cf07) and the Toolkit documents 0..2. The tail
            // takes 0..1 as the lerp and past it as a luminance-ratio power;
            // see windows/shaders/rdna4/fswin_t.comp.
            // Every route, every pass: each pass carries its own Intensity
            // into this blend, as each OptiScaler DLSS-NR pass is its own DLL
            // feature with its own Intensity.
            p.intensity = std::clamp(r.intensity, 0.0f, 2.0f);
            // Bits 28-29: the Style. For Natural and Cinematic the DLL grades the composed answer after the post
            // block (cg2r_post_process_kernel); the *_grade post pipelines do the same
            // (windows/shaders/rdna4/include/nr_style_grade.glsl). Non-zero bits select that pipeline at dispatch;
            // they stay 0 without it. Controls are checked to 0..2 before they get here; the DLL clamps to its
            // style count, 3.
            p.w_off = (p.w_off & 0x0FFFFFFFu) |
                      (post_alpha ? 0x80000000u | (round_u8 ? 0x40000000u : 0u) : 0u) |
                      (style_grade ? uint32_t(std::clamp(r.style, 0, 2)) << 28 : 0u);
            std::memcpy(blob + offset, &p, sizeof p);
            break;
        }
        case Kind::ImageOut: {
            PushImgOut p{}; std::memcpy(&p, blob, sizeof p);
            p.nr_intensity = std::clamp(r.intensity, 0.0f, 2.0f);
            std::memcpy(blob, &p, sizeof p);
            break;
        }
        case Kind::None: break;
        }
    }
};

} // namespace nr
