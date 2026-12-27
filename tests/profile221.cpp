// Exercise the effective NR controls without loading either DLL.
#include "backend/Profile221.h"
#include <cassert>
#include <cmath>
#include <cstring>

static MochizukiNrControls original()
{
    MochizukiNrControls c {};
#define MZR_F(name, def, lo, hi, group, label, member, help) c.member = def;
#define MZR_U MZR_F
#define MZR_B MZR_F
#define MZR_RUNTIME_FIELDS_ONLY
#include "backend/MochizukiRenoKeys.inc"
#undef MZR_RUNTIME_FIELDS_ONLY
#undef MZR_B
#undef MZR_U
#undef MZR_F
    c.reno_fast_method = 4;
    c.reno_fast_strength = 2.f;
    c.reno_fast_sade = 3;
    c.reno_look_stabilize = 1; // Dormant manual values.
    c.reno_look_detail = 1.8f;
    c.reno_look_halo_bright = 1.f;
    c.reno_look_upsample = 2;
    return c;
}

int main()
{
    using DlssNr::Profile221::Apply;
    const auto ref = original();
    auto c = ref;
    Apply(c, 0, 1.f, false, false);
    Apply(c, 3, 1.f, false, false);
    Apply(c, 1, 0.f, false, false);
    Apply(c, 2, NAN, false, false);
    Apply(c, 2, -1.f, false, false);
    assert(std::memcmp(&c, &ref, sizeof c) == 0);
    // A zero-weight profile must be identical to Original even when independent guards or a manual look are active.
    for (bool manual : { false, true })
        for (bool halo : { false, true })
            for (bool skin : { false, true })
            {
                auto base = ref;
                base.reno_look_mode = manual;
                auto expected = base;
                Apply(expected, 0, 1.f, halo, skin);
                for (unsigned profile : { 1u, 2u })
                {
                    auto actual = base;
                    Apply(actual, profile, 0.f, halo, skin);
                    assert(std::memcmp(&actual, &expected, sizeof actual) == 0);
                }
            }
    for (unsigned profile : {1u, 2u})
    {
        float highlights = 1.f;
        for (int step = 1; step <= 100; ++step)
        {
            c = ref;
            Apply(c, profile, step / 100.f, false, false);
            assert(c.reno_look_mode && c.reno_look_highlights < highlights);
            highlights = c.reno_look_highlights;
            assert(c.reno_look_max_colour > 0 && c.reno_look_max_colour <= 2.f);
            assert(!c.reno_look_stabilize && !c.reno_look_halo_bright && !c.reno_look_halo);
            assert(!c.reno_auto_mask && c.reno_look_upsample == 2);
            assert(c.reno_fast_strength == 2.f && c.reno_fast_method == 4 && c.reno_fast_sade == 3);
            assert(c.reno_detail_stability == ref.reno_detail_stability);
        }
        auto over = ref;
        Apply(over, profile, 2.f, false, false);
        assert(std::memcmp(&c, &over, sizeof c) == 0);
        if (profile == 1)
            assert(c.reno_look_brighten < 1.f && c.reno_look_darken < 1.f);
        else
            assert(c.reno_look_detail > 1.f && c.reno_look_colour > 1.f && c.reno_look_hue < 1.f);
    }
    c = ref;
    Apply(c, 0, 0.f, true, false);
    assert(c.reno_look_mode && c.reno_look_halo > 0.f && c.reno_look_halo_bright > 0.f);
    assert(c.reno_look_halo_bright < 1.f && c.reno_look_detail == 1.f && !c.reno_look_stabilize);
    assert(c.reno_look_highlights == 1 && !c.reno_auto_mask);
    c = ref;
    c.reno_pass_follow_0 = c.reno_pass_follow_1 = c.reno_pass_follow_2 = 0;
    c.reno_pass_skin_structure_1 = .1f;
    Apply(c, 0, 1.f, false, true);
    assert(c.reno_auto_mask && c.reno_skin_structure < 1.f && c.reno_style_highlight_guard > 0.f);
    assert(c.reno_pass_auto_mask_0 && c.reno_pass_auto_mask_1 && c.reno_pass_auto_mask_2);
    assert(c.reno_pass_skin_structure_1 == .1f);
    c = ref;
    c.reno_look_mode = 1;
    c.reno_style_highlight_guard = c.reno_look_max_colour = c.reno_look_max_brighten = .05f;
    c.reno_look_stabilize = 2;
    c.reno_look_halo = .99f;
    c.reno_fast_strength = 3.f;
    Apply(c, 2, .5f, true, true);
    assert(c.reno_look_stabilize == 2 && c.reno_fast_strength == 3.f);
    assert(c.reno_look_halo == .99f && c.reno_look_halo_bright == 1.f);
    assert(c.reno_style_highlight_guard == .05f && c.reno_look_max_colour == .05f &&
           c.reno_look_max_brighten == .05f && c.reno_look_detail > 1.35f && c.reno_look_detail < 1.8f);
}
