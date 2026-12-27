#pragma once

#include "mochizuki_runtime/MochizukiNrControls.h"
#include <algorithm>
#include <cmath>
#include <cstddef>

namespace DlssNr::Profile221
{
// ShapeEdit in look_common.hlsli multiplies both halo corrections by Detail, then applies the
// direction, zone and overall gains. A manual zero can mute both corrections even with the two sliders on.
inline bool HaloHasGain(const MochizukiNrControls& c)
{
    return c.reno_look_strength > 0.f && c.reno_look_detail > 0.f &&
           (c.reno_look_brighten > 0.f || c.reno_look_darken > 0.f) &&
           (c.reno_look_shadows > 0.f || c.reno_look_midtones > 0.f || c.reno_look_highlights > 0.f);
}

// Only the copy sent to the runtime is adjusted. The manual look remains the starting point on every frame.
inline void Apply(MochizukiNrControls& c, uint32_t profile, float strength, bool dualHalo, bool skinGuard)
{
    const float weight = (profile == 1 || profile == 2) && std::isfinite(strength)
                             ? std::clamp(strength, 0.f, 1.f)
                             : 0.f;
    if (weight == 0.f && !dualHalo && !skinGuard)
        return;

    // In the runtime zero means unlimited. Never loosen a tighter manual cap.
    auto cap = [](float& v, float limit) { v = v > 0.f ? std::min(v, limit) : limit; };
    if (skinGuard)
    {
        auto protect = [](uint32_t& mask, float& structure)
        {
            mask = 1u;
            structure = structure < 0.f ? .8f : std::min(structure, .8f);
        };
        protect(c.reno_auto_mask, c.reno_skin_structure);
        if (!c.reno_pass_follow_0)
            protect(c.reno_pass_auto_mask_0, c.reno_pass_skin_structure_0);
        if (!c.reno_pass_follow_1)
            protect(c.reno_pass_auto_mask_1, c.reno_pass_skin_structure_1);
        if (!c.reno_pass_follow_2)
            protect(c.reno_pass_auto_mask_2, c.reno_pass_skin_structure_2);
        cap(c.reno_style_highlight_guard, .4f);
    }

    if (!c.reno_look_mode)
    {
        // Mirror look::snapshot's identity. Enabling one option must not wake dormant edits or temporal smoothing.
        c.reno_look_mode = 1;
        c.reno_look_strength = c.reno_look_brighten = c.reno_look_darken = c.reno_look_colour = c.reno_look_hue = 1.f;
        c.reno_look_shadows = c.reno_look_midtones = c.reno_look_highlights = 1.f;
        c.reno_look_tone = c.reno_look_detail = c.reno_look_detail_radius = 1.f;
        c.reno_look_max_brighten = c.reno_look_max_darken = c.reno_look_max_colour = 0.f;
        c.reno_look_halo = c.reno_look_halo_bright = 0.f;
        c.reno_look_stabilize = c.reno_look_stabilize_detail = 0;
        c.reno_look_stabilize_ms = 60.f;
    }
    if (weight > 0.f)
    {
        // Balanced Cinema reduces both contrast extremes. Full N allows a larger texture edit, with separate
        // chroma and hue limits. Both presets bound the model's delta, not the game's scene luminance.
        const bool full = profile == 2;
        auto blend = [weight](float from, float to) { return from + weight * (to - from); };
        c.reno_look_brighten = blend(c.reno_look_brighten, full ? .98f : .89f);
        c.reno_look_darken = blend(c.reno_look_darken, full ? .94f : .86f);
        c.reno_look_shadows = blend(c.reno_look_shadows, full ? .94f : .84f);
        c.reno_look_midtones = blend(c.reno_look_midtones, full ? 1.07f : 1.02f);
        c.reno_look_highlights = blend(c.reno_look_highlights, full ? .78f : .72f);
        c.reno_look_colour = blend(c.reno_look_colour, full ? 1.08f : .95f);
        c.reno_look_hue = blend(c.reno_look_hue, full ? .65f : .80f);
        c.reno_look_detail = blend(c.reno_look_detail, full ? 1.10f : 1.f);
        cap(c.reno_look_max_colour, blend(2.f, full ? .30f : .24f));
        cap(c.reno_look_max_brighten, blend(4.f, full ? 1.25f : 1.f));
        cap(c.reno_look_max_darken, blend(4.f, full ? 1.10f : .90f));
    }
    if (skinGuard)
        c.reno_look_highlights = std::min(c.reno_look_highlights, .70f);
    if (dualHalo && HaloHasGain(c))
    {
        c.reno_look_halo = std::max(c.reno_look_halo, .55f);
        c.reno_look_halo_bright = std::max(c.reno_look_halo_bright, .45f);
    }
}

// Return whether this controls snapshot can take over the old bright-edge pass. A short ABI, a hidden
// model edit or a dormant manual halo setting must not suppress the old guard.
template <class Config> inline bool Apply(MochizukiNrControls& c, const Config& cfg)
{
    const bool dualHalo = cfg.LemmyDualHalo.value_or_default();
    Apply(c, cfg.LemmyLookProfile.value_or_default(), cfg.LemmyLookStrength.value_or_default(), dualHalo,
          cfg.LemmySkinGuard.value_or_default());
    return dualHalo && c.apply_model && c.renodx && c.reno_nr_enabled && HaloHasGain(c) &&
           c.struct_size >= offsetof(MochizukiNrControls, reno_look_halo_bright) + sizeof(c.reno_look_halo_bright);
}
} // namespace DlssNr::Profile221
