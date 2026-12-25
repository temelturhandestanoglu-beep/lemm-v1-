#pragma once
// 2.1.19: NR's beat, for a 32-bit game that begins its frames by it (tools/dx9-x86/Latency219.h): when the card was free for the
// last frame, and how long that frame had lain ready by then. Written where a frame waits for the one before it, read once a frame
// by the 64-bit host (OptiScalerFrameBeat), which also hears of the moment as it comes (OptiScalerOnFrameBeat). Ticks of the
// performance counter.
#include <atomic>
#include <cstdint>
#include <windows.h>

namespace DlssNr::Beat219
{
inline std::atomic<int64_t> freed { 0 }, lay { 0 };
inline std::atomic<void (*)(int64_t)> heard { nullptr };

inline int64_t Now()
{
    LARGE_INTEGER now {};
    QueryPerformanceCounter(&now);
    return now.QuadPart;
}
inline void Tell(int64_t ready)
{
    const int64_t now = Now();
    lay = now - ready;
    freed = now;
    if (const auto tell = heard.load())
        tell(now);
}
// Once a frame: a frame NR did not take tells nothing.
inline void Take(int64_t* at, int64_t* ready)
{
    *ready = lay;
    *at = freed.exchange(0);
}
} // namespace DlssNr::Beat219
