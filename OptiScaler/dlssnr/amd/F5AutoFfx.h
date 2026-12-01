#pragma once
#include <cstdint>

namespace Lemmylevni::F5Auto {
constexpr std::uint32_t Window = 240;
constexpr std::uint32_t SettleDecisions = 120;
constexpr std::uint32_t WindowsRequired = 3;
struct State {
    std::uint32_t percentSeen = 0, engineSeen = 0, frames = 0, rejected = 0;
    bool ffx = false;
    std::uint32_t settle = 0, windowsOver = 0;
};
inline void NoteReset(State& s)
{
    s.settle = SettleDecisions;
    s.frames = s.rejected = 0;
    s.windowsOver = 0;
}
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
inline bool Observe(State& s, std::uint32_t percent, std::uint32_t engine, bool counted, bool rejectedNow)
{
    Follow(s, percent, engine);
    if (percent == 0 || engine != 1 || s.ffx || !counted) return false;
    if (s.settle) { --s.settle; return false; }
    ++s.frames;
    if (rejectedNow) ++s.rejected;
    if (s.frames < Window) return false;
    const bool over = std::uint64_t(s.rejected) * 100u >= std::uint64_t(s.frames) * percent;
    s.frames = s.rejected = 0;
    s.windowsOver = over ? s.windowsOver + 1 : 0;
    s.ffx = s.windowsOver >= WindowsRequired;
    return s.ffx;
}
}
