// GPL-3.0. Lemmylevni 2.1.3: the blind in-game trial (2.1.3 test packages) is removed from the product.
// The opaque HUD layer in framegen/xefg/XeFG_Dx12.cpp is a locked file (tests/lemmylevni2/fg-korunan.txt,
// smooth_lock.py) whose LEMMY_HUD213 blocks still call these measurement hooks. They stay as an interface that is
// always off, so the locked file and its approved hash do not change: On() is false, nothing is counted or logged.
#pragma once
#include <cstdint>

namespace Game213
{
struct Phase
{
    unsigned late = 0;
    void Hud(bool, unsigned, unsigned, unsigned, double, uint64_t) {}
};

struct Session
{
    unsigned part = 0;
    bool sampling = false, turning = false;
    Phase stats;
    constexpr bool On() const { return false; }
};

inline Session trial;
inline bool tagged = false;
} // namespace Game213
