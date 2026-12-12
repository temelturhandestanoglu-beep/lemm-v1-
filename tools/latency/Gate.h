#pragma once
#include <cstdint>
#include <algorithm>
#include <cmath>

namespace latency
{
// Only spend already observed slack, never impose a target FPS.
struct Gate
{
    // A short history cannot predict an isolated CPU+NR stall. Require 30 ms
    // from post to acknowledgement and 20 ms of spare time before budgeting a poll.
    // This targets slow source cadences, not any specific display or multiplier.
    static constexpr double minPeriod = 30.0, reserve = 20.0;
    int stable = 0, cooldown = 0, outputs = 0;
    double period = 0, floor = 0, budget = 0;
    void reset(int frames = 90)
    {
        stable = outputs = 0;
        period = floor = budget = 0;
        cooldown = frames;
    }
    void observe(bool safe, int count, double elapsed, double slack, double spent)
    {
        if (!safe || !std::isfinite(elapsed) || !std::isfinite(slack) || !std::isfinite(spent) || spent < 0 ||
            count < 2 || count > 8 || elapsed < minPeriod || elapsed > 100 ||
            slack < reserve || slack > elapsed || spent > 1.2 ||
            (outputs && count != outputs) || (period && std::abs(period - elapsed) > std::min(1.0, period * .06)))
        {
            reset();
            return;
        }
        outputs = count;
        period = period ? period * .94 + elapsed * .06 : elapsed;
        floor = floor ? std::min(slack, floor + .015) : slack;
        if (cooldown > 0) { --cooldown; return; }
        if (stable < 90) { ++stable; return; }
        budget = std::min({budget + .025, .8, (floor - reserve) * .125, period * .05});
    }
};
}
