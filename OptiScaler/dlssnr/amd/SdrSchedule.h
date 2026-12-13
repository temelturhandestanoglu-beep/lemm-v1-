// GPL-3.0. A trial slot is already scheduled against active gameplay time.
#pragma once
#include <cstdint>

namespace LemmySdr
{
struct Schedule
{
    bool enabled = false;
    uint64_t deadline = 0;
    bool pending = false;

    bool Due(uint64_t now, bool valid, bool trialSlot = false) const
    {
        return enabled && valid && !pending && (trialSlot || now >= deadline);
    }

    void Recorded(uint64_t now)
    {
        pending = true;
        deadline = now + 180000;
    }
};
} // namespace LemmySdr
