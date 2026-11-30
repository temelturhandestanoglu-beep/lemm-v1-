#pragma once
#include <cstdint>

namespace Lemmylevni::F5Auto {
constexpr std::uint32_t Window = 240;
struct State {
    std::uint32_t percentSeen = 0, engineSeen = 0, frames = 0, rejected = 0;
    bool ffx = false;
};
inline void Follow(State& s, std::uint32_t percent, std::uint32_t engine)
{
    if (percent != s.percentSeen || engine != s.engineSeen) {
        s = {};
        s.percentSeen = percent;
        s.engineSeen = engine;
    }
}
// Before the provider is chosen. A changed option or engine clears the switch.
inline bool UseFfx(State& s, std::uint32_t percent, std::uint32_t engine)
{
    Follow(s, percent, engine);
    return percent != 0 && engine == 1 && s.ffx;
}
// Once per F5 guide decision. True only on the decision that switches to FidelityFX.
inline bool Observe(State& s, std::uint32_t percent, std::uint32_t engine, bool counted, bool eligible)
{
    Follow(s, percent, engine);
    if (percent == 0 || engine != 1 || s.ffx || !counted) return false;
    ++s.frames;
    if (!eligible) ++s.rejected;
    if (s.frames < Window) return false;
    const bool switchNow = std::uint64_t(s.rejected) * 100u >= std::uint64_t(s.frames) * percent;
    s.frames = s.rejected = 0;
    s.ffx = switchNow;
    return switchNow;
}
}
