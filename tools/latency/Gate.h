#pragma once
#include <cstdint>
#include <algorithm>
#include <cmath>

namespace latency
{
// Only spend already observed slack, never impose a target FPS.
struct Gate
{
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
        if (!safe || count < 2 || count > 8 || elapsed < 4 || elapsed > 100 ||
            slack < 2.5 || slack > elapsed || spent > 1.2 ||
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
        budget = std::min({budget + .025, .8, (floor - 2.5) * .25, period * .05});
    }
};
}
