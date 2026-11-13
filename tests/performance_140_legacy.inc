// Frozen reference from nr_runtime.cpp at 3b7d0941c79e881a055eded194a2aaa591cd66fb.
struct LegacyControlPushes {
    struct { std::vector<Disp>& disp; } session;
    std::vector<std::vector<std::vector<uint8_t>>> pass_push;
    uint32_t max_passes{1};
    bool cascade_detail{}, post_alpha{}, round_u8{}, style_grade{}, style_grade_on{};

    // One pass's resolved model controls. A later pass inherits pass 1 with the
    // tone zeroed - that is what the original's own hosts do, and re-applying
    // the tone control every pass compounds it (x1.052 -> x1.102 -> x1.136 over
    // three) - unless the caller gave that pass its own set.
    struct Resolved { int style; float intensity, tone, structure, skin_in; bool mask; };

    Resolved resolve_pass(const Controls& c, uint32_t pass) const {
        Resolved r{c.style, c.intensity, c.local_tone, c.local_structure, c.skin_structure,
                   c.automatic_mask};
        if (pass == 0) return r;
        if (!cascade_detail) r.tone = 0.0f;
        const size_t k = size_t(pass) - 1;
        if (k < c.per_pass.size() && c.per_pass[k].used) {
            const PassControls& o = c.per_pass[k];
            r.style = o.style; r.intensity = o.intensity; r.tone = o.local_tone;
            r.structure = o.local_structure; r.skin_in = o.skin_structure; r.mask = o.automatic_mask;
        }
        return r;
    }

    // Which dispatches carry a control at all. Everything else uses pass 1's
    // push, so a later pass costs four small blobs rather than a copy of the
    // whole table.
    static bool carries_controls(const std::string& kern) {
        return kern.rfind("fswinimagepreds32", 0) == 0 || kern.rfind("imgin", 0) == 0 ||
               kern == "fswinimagepost32" || kern.rfind("imgout", 0) == 0;
    }

    void patch_push(std::vector<uint8_t>& blob, const std::string& kern, const Resolved& r) const {
        const float skin = r.mask ? (r.skin_in < 0 ? r.structure : r.skin_in) : -1.0f;
        const float background = r.mask ? r.structure : -1.0f;
        if (kern.rfind("fswinimagepreds32", 0) == 0) {
            PushPreImage p{};
            std::memcpy(&p, blob.data() + sizeof(PushFSwin), sizeof p);
            p.style = float(r.style) / 128; p.tone = r.tone;
            p.structure = r.mask ? 1 : r.structure;
            p.skin = skin; p.other = background;
            std::memcpy(blob.data() + sizeof(PushFSwin), &p, sizeof p);
        } else if (kern.rfind("imgin", 0) == 0) {
            PushImgIn p{}; std::memcpy(&p, blob.data(), sizeof p);
            p.s434 = float(r.style) / 128; p.aux0 = r.tone;
            p.aux1 = r.mask ? 1 : r.structure;
            p.gate0 = skin; p.gate1 = background;
            std::memcpy(blob.data(), &p, sizeof p);
        } else if (kern == "fswinimagepost32") {
            constexpr size_t offset = sizeof(PushFSwin) + sizeof(PushUps);
            PushImageTail p{}; std::memcpy(&p, blob.data() + offset, sizeof p);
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
                      (style_grade && style_grade_on ? uint32_t(std::clamp(r.style, 0, 2)) << 28 : 0u);
            std::memcpy(blob.data() + offset, &p, sizeof p);
        } else if (kern.rfind("imgout", 0) == 0) {
            PushImgOut p{}; std::memcpy(&p, blob.data(), sizeof p);
            p.nr_intensity = std::clamp(r.intensity, 0.0f, 2.0f);
            std::memcpy(blob.data(), &p, sizeof p);
        }
    }

    // Intensity past 1 raises each pass's luminance ratio to its power, so every pass that carried it compounded
    // it (2 over three passes came out near ratio^8, blotchy). Only the frame's last pass extrapolates; the ones
    // before stop at 1.
    Resolved resolve_frame_pass(const Controls& c, uint32_t pass) const {
        Resolved r = resolve_pass(c, pass);
        const uint32_t last = std::min<uint32_t>(std::max(c.passes, 1), std::max<uint32_t>(max_passes, 1u)) - 1;
        if (pass != last) r.intensity = std::min(r.intensity, 1.0f);
        return r;
    }

    void controls(const Controls& c) {
        const uint32_t npass = std::max<uint32_t>(max_passes, 1u);
        pass_push.assign(npass, {});
        for (auto& d : session.disp) patch_push(d.push, d.kern, resolve_frame_pass(c, 0));
        for (uint32_t p = 1; p < npass; ++p) {
            const Resolved r = resolve_frame_pass(c, p);
            pass_push[p].assign(session.disp.size(), {});
            for (size_t i = 0; i < session.disp.size(); ++i) {
                if (!carries_controls(session.disp[i].kern)) continue;
                pass_push[p][i] = session.disp[i].push;
                patch_push(pass_push[p][i], session.disp[i].kern, r);
            }
        }
    }

    const void* push(uint32_t pass, size_t index, const void* base) const {
        if (pass > 0 && pass < pass_push.size() &&
            index < pass_push[pass].size() && !pass_push[pass][index].empty())
            return pass_push[pass][index].data();
        return base;
    }
};
