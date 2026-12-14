// GPL-3.0. Observe SR availability, independent of frame generation and final-image NR.
#pragma once
#include <atomic>

namespace LemmySR
{
// DX12 requests since process start. FFX can itself call NGX, so these are not game menu choices.
inline std::atomic<bool> ngxSrRequested { false };
inline std::atomic<bool> ffxSrRequested { false };
inline std::atomic<bool> fsr2Requested { false };
inline std::atomic<bool> fsr3Requested { false };

enum class Event
{
    Quiet,
    Missing,
    Recovered
};

struct Watch
{
    double since = -1.0;
    bool missing = false;

    Event Update(double now, bool eligible, bool active)
    {
        if (!eligible || active)
        {
            const bool recovered = eligible && missing;
            since = -1.0;
            missing = false;
            return recovered ? Event::Recovered : Event::Quiet;
        }
        if (since < 0.0 || now < since)
        {
            since = now;
            missing = false;
        }
        if (missing || now - since < 30000.0)
            return Event::Quiet;
        missing = true;
        return Event::Missing;
    }
};
} // namespace LemmySR
