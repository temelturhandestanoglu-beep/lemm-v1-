#pragma once
// Person protection (NrPersonPartition), from TheAutomatic/dlss-5-amd-project (GPL-3.0), dlssnr/person/.
#include <algorithm>
#include <bit>
#include <cmath>
#include <cstdint>

namespace DlssNr::Person
{
// Host-owned output controls. They never change the backend's network settings.
struct Settings
{
    float strength = 1.f;
    float detail = 1.f;
    bool debugMask = false;
    Settings Bounded() const
    {
        auto clamp = [](float value) { return std::isfinite(value) ? std::clamp(value, 0.f, 1.f) : 1.f; };
        return { clamp(strength), clamp(detail), debugMask };
    }
    bool ChangesSinglePass() const
    {
        auto s = Bounded();
        return s.strength != 1.f || s.detail != 1.f || s.debugMask;
    }
    bool operator==(const Settings&) const = default;
};

template<class Config> unsigned PassCount(const Config& cfg)
{
    return cfg.MochizukiRenoPassesMode.value_or_default() != 0u ? 1u :
           std::clamp(cfg.MochizukiRenoPasses.value_or_default(), 1u,
                      cfg.MochizukiRenoUnlockPasses.value_or_default() ? 30u : 4u);
}

inline bool Wanted(bool enabled, bool afterUpscale, unsigned passes, const Settings& settings)
{
    return enabled && !afterUpscale && (passes > 1 || settings.ChangesSinglePass());
}

// Preserves negative vector scales. Test bits so /fp:fast cannot erase the NaN/Inf rejection.
template<class Frame> bool ReliableGuides(const Frame& f)
{
    const auto magnitude = [](float v) { return std::bit_cast<uint32_t>(v) & 0x7fffffffu; };
    const auto scale = [&](float v) { return magnitude(v) != 0 && magnitude(v) < 0x7f800000u; };
    return !f.afterUpscale && f.width && f.height && f.colour && f.depth && f.motion &&
           f.depth != f.colour && f.depth != f.motion && f.motion != f.colour && f.fastMotionAvailable &&
           (bool(f.motionWidth) == bool(f.motionHeight)) && scale(f.motionScaleX) && scale(f.motionScaleY) &&
           magnitude(f.jitterX) < 0x7f800000u && magnitude(f.jitterY) < 0x7f800000u;
}

// Fade only the last 50 ms of an already valid result. Invalid/expired masks
// still bypass immediately; this never extends their accepted lifetime.
inline float MaskFreshness(uint64_t ageMs)
{
    if (ageMs <= 200)
        return 1.f;
    if (ageMs >= 250)
        return 0.f;
    const float t = float(ageMs - 200) / 50.f;
    return 1.f - t * t * (3.f - 2.f * t);
}
// The exact weight used for composition. Accepted history with zero weight does not prove application.
inline float MaskWeight(uint64_t ageMs, unsigned age)
{
    return (std::min)(MaskFreshness(ageMs), age <= 20 ? 1.f : age < 24 ? float(24 - age) / 4.f : 0.f);
}

template<class Mask, class Lookup>
bool AcceptMask(const Mask* mask, unsigned count, uint64_t epoch, unsigned width, unsigned height, uint64_t now,
                uint64_t frame, unsigned history, Lookup hasGuide)
{
    if (!mask || mask->values.size() != count || mask->epoch != epoch || mask->width != width ||
        mask->height != height || mask->tick > now || now - mask->tick > 250 || mask->frame > frame ||
        frame - mask->frame > history)
        return false;
    for (unsigned i = 1; i <= frame - mask->frame; ++i)
        if (!hasGuide(frame - i)) return false;
    return true;
}
} // namespace DlssNr::Person
