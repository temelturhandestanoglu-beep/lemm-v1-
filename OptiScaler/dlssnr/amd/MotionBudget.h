// GPL-3.0. Limit the experimental pass, never the game's frame rate.
#pragma once
#include <cstdint>

namespace LemmyMotion
{
struct Budget
{
    bool over = false;
    bool suspended = false;

    bool Accept(uint64_t begin, uint64_t end, uint64_t frequency)
    {
        if (!frequency || end <= begin)
            suspended = true;
        else
        {
            const double us = 1000000. * static_cast<double>(end - begin) / static_cast<double>(frequency);
            if (us >= 1000. || (over && us >= 500.))
                suspended = true;
            over = us >= 500.;
        }
        return !suspended;
    }
};
} // namespace LemmyMotion
