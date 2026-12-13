// GPL-3.0. A session-only experiment for the colour-only bridge.
#pragma once
#include <cstdint>

namespace LemmyMotion
{
struct Request
{
    unsigned generated = 0;
    uint64_t number = 0, ms = 0, epoch = 0;
    const void* chain = nullptr;
    bool menu = false;
    bool edge = false;

    bool Allowed() const { return (edge ? generated >= 1 && generated <= 5 : (generated == 2 || generated == 3)) && (epoch & 1) && chain; }
};

inline bool Eligible(bool enabled, bool bridge, bool xe, bool active, bool dynamic, unsigned current, int requested, bool edge = false)
{
    return enabled && bridge && xe && active && !dynamic && (edge ? current >= 1 && current <= 5 : (current == 2 || current == 3)) &&
           requested == static_cast<int>(current);
}

struct Window
{
    Request last {};
    void Clear() { last = {}; }

    bool Advance(Request next)
    {
        if (!next.Allowed() || next.menu)
        {
            Clear();
            return false;
        }
        const bool paired = next.chain == last.chain && next.epoch == last.epoch && next.generated == last.generated &&
                            next.number > last.number && next.number - last.number == 1 && next.ms >= last.ms &&
                            next.ms - last.ms < 100;
        last = next;
        return paired;
    }
};
} // namespace LemmyMotion
