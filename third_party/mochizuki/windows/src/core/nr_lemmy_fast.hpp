#pragma once
// Passes (fast) on the Windows runtime: one network pass, its answer strengthened after it as the network run that many
// more times would change it - the Linux 0.0.8 feature (linux/src/core/nr_fast_passes.hpp, shaders
// linux/shaders/renodx-fast/st_*.comp; here windows/shaders/passes/st_*.comp with this runtime's binding convention:
// the arithmetic, the table and the push blocks are those). Extrapolation and Edit strength (neither needs motion
// vectors or history); the settings and their defaults are the wilsjo2 flow's (linux/src/core/nr_wilsjo2.hpp).
//
// Halo guard is this port's own (st_guard.comp, st_apply.comp's guard): a second pass - OptiScaler-NR's, or
// Extrapolation's imitation of it - may not make a pixel lighter than the lightest pixel of the one-pass answer around
// it (3x3, OKLab L), `halo_guard` of the excess taken off. On the CPU reference a real second pass adds 3.4-3.8 times
// the one pass's white overshoot at edges; the guard takes 40-45 % of it and keeps 92-94 % of the second pass's edit.
// (A halo reduction from Extrapolation's own halo band, dL - B - F, was tried there first: it barely touches the white
// overshoot, which sits in the smooth part and in the network's own answer.)
//
// Glow guard is ours too (same shaders): the other white halo is not an overshoot but the bright side seeping 1-4 px
// into the dark side of a strong edge (sky into foliage, light around a figure). The network does it in one pass
// (NVIDIA's look); a real second pass adds 60 % to it, Extrapolation 2 nearly doubles it, and the halo guard does not
// touch it (nothing there is above the local maximum). On the dark side of a strong edge of the one-pass answer (its
// 5x5 maximum lightness above its own by 0.10..0.25) a later pass may not lift the answer above the one-pass answer;
// `glow_guard` of the lift is taken off. CPU reference: Tomb Raider's glow 2.06 -> 1.17 (one pass 1.29), 98.7 % of the
// second pass's edit kept, 15 % of pixels touched; a dark Witcher 3 scene, 2 % touched.
//
// Match real passes is ours as well: Extrapolation's shape values (not the gain table) fitted on the CPU reference to
// a real second pass (expnet/fit.py: coordinate search, mean squared 8-bit error, Tomb Raider 1080p and Witcher 3 1080p;
// checked on Tomb Raider 1440p, not fitted on). Strength 2 against a real second pass: Tomb Raider 1080p 40.55 -> 42.21
// dB, 1440p 39.14 -> 40.59 dB, Witcher 3 38.78 -> 39.22 dB (strength 2 with fine detail 1 before); 98 % of the second
// pass's edit instead of 95 %. Same arithmetic, other numbers: no cost. Fitted at strength 2 only. The fine detail
// value is part of it (Fast Fine is not used then).
//
// OptiScaler-NR runs its passes itself (one NGX feature each); this is for its Passes = 1: the one network run, made
// to look like `passes` passes. With OptiScaler at 2 passes as well, both apply.
#include <algorithm>
#include <cmath>
#include <cstdint>
#include <cstring>

namespace nr::lemmy_fast {

// The table: k the extrapolation's gain for 1..8 legacy passes (nr_fast_passes.hpp strength()).
inline float gain(float passes) {
    const float n = std::clamp(passes, 1.f, 8.f);
    const uint32_t segment = std::min(uint32_t(n), 3u) - 1u;
    const float kt[] = {1.f, 1.77f, 2.36f, 2.94f};
    const float part = n - float(segment + 1u);
    return n > 4.f ? 2.94f + 0.58f * (n - 4.f) : kt[segment] + part * (kt[segment + 1] - kt[segment]);
}

inline uint32_t groups(uint32_t n) { return (n + 15) / 16; }
inline uint32_t low(uint32_t n) { return (n + 3) / 4; }

struct PrepPush { uint32_t size[2], low[2], src; };
struct BoxPush { uint32_t low[2], radius, coef; float eps; };
struct ApplyPush {
    uint32_t size[2], low[2]; float k; uint32_t mode; float halo, chroma; uint32_t satkeep;
    float fine, base, rho, lam, dcol, cfloor, ring, ccap, nohalo; uint32_t restored; float ocap, darkcol;
    float guard, glow;   // Windows: the halo and glow guards on Extrapolation's answer
};
static_assert(sizeof(ApplyPush) == 92, "st_apply.comp's push block");
struct DetailPush { uint32_t size[2]; float strength, guard, glow; };
static_assert(sizeof(DetailPush) == 20);
struct GuardPush { uint32_t size[2]; float strength, glow; };

enum Method : uint32_t { kExtrapolation = 0, kEditStrength = 3, kNeuralDetail = 4 };

// [Network] Fast * in dlssnr-amd.ini (nr_pe_config.cpp poll_fast_passes); NR Control writes them.
struct Settings {
    bool on = false;            // Fast Passes
    uint32_t method = kExtrapolation;   // Fast Method: extrapolation | edit strength
    float passes = 2.f;         // Fast Strength: the legacy passes Extrapolation imitates, 1..8 (1: none)
    float fine = 0.f;           // Fast Fine: the fine detail change added, 0 none (mochi's default), 1 as made, 2 twice
    bool halo_limit = false;    // Fast Halo Limit: the halo band left out of the strengthening (mochi's)
    bool match = true;          // Fast Match Passes: Extrapolation's values fitted to a real second pass (ours)
    float halo_guard = 0.f;     // Halo Guard: 0..1, later passes no lighter than the one-pass answer around them (ours)
    float glow_guard = 0.f;     // Glow Guard: 0..1, later passes do not lift the dark side of strong edges (ours)
    float detail_strength = .25f; // Method4 only; one actual network result, 0..1
    float edit_strength = 2.f;  // Fast Edit Strength: the network's edit in stops times this, 0..4 (1 as made)
};

// Whether the fast work changes anything.
inline bool active(const Settings& s) {
    if (!s.on) return false;
    if (s.method == kNeuralDetail) return std::isfinite(s.detail_strength) && s.detail_strength > 0.f;
    return s.method == kEditStrength ? s.edit_strength != 1.f : s.passes > 1.f;
}
inline bool single_result(const Settings& s) { return s.on && s.method == kNeuralDetail; }
// Whether a later pass is guarded.
inline bool guarded(const Settings& s) { return s.halo_guard > 0.f || s.glow_guard > 0.f; }
// Edit strength is the apply alone (no fine part, no guided filter).
inline bool filtered(const Settings& s) { return s.method != kEditStrength; }

// st_apply's push block for these settings (nr_fast_passes.hpp apply(), feedback off).
inline ApplyPush apply_push(uint32_t w, uint32_t h, const Settings& s) {
    const float k = gain(s.passes);
    ApplyPush ap{{w, h}, {low(w), low(h)}, k, 9u, s.halo_limit ? 0.f : 1.f, 0.3f, 0u,
                 2.f, 1.f, 0.3f, 0.f, 0.5f, 0.6f, 2.f, 2.5f, 0.f, 0u, 0.f, 0.f, 0.f, 0.f};
    const float half = 0.5f;
    std::memcpy(&ap.satkeep, &half, sizeof half);   // the slot holds 0.5's bits
    if (s.fine != 1.f) ap.fine *= std::clamp(s.fine, 0.f, 2.f);
    if (s.match && s.method != kEditStrength) {   // fit.json (see above); the gain stays the table's
        if (!s.halo_limit) ap.halo = 1.3375f;
        ap.chroma = 2.f;
        const float keep = 0.1875f;
        std::memcpy(&ap.satkeep, &keep, sizeof keep);
        ap.fine = 1.3125f;
        ap.base = 1.075f;
        ap.rho = 0.225f;
        ap.ccap = 1.8125f;
    }
    if (s.method == kEditStrength) {
        ap.mode = 10u;
        ap.k = std::clamp(s.edit_strength, 0.f, 4.f);
        return ap;
    }
    ap.guard = std::clamp(s.halo_guard, 0.f, 1.f);
    ap.glow = std::clamp(s.glow_guard, 0.f, 1.f);
    return ap;
}

}  // namespace nr::lemmy_fast
