#pragma once
#include <algorithm>
#include <cstdint>

namespace DlssNr::Stage217
{
// Only the RenoDX stage iterates the one-call model. Preserve all other network
// fields (including future ones) in the comparison. First-pass export has its own images.
template <class Key> constexpr bool SameModel(Key current, const Key& next)
{
    if (!current.renodx || current.firstPass ||
        !((current.maxPasses == 1 && next.maxPasses == 2) || (current.maxPasses == 2 && next.maxPasses == 1)))
        return false;
    current.maxPasses = next.maxPasses;
    return current == next;
}

// Optional allocations fail closed. Never let a configured ceiling raise the physical budget.
constexpr uint64_t Room(uint64_t used, uint64_t total, uint64_t ceiling, uint64_t reserve)
{
    const auto budget = ceiling ? (std::min) (total, ceiling) : total;
    const auto allowed = budget - budget / 10 - (budget % 10 != 0);
    return used && used < allowed && reserve < allowed - used ? allowed - used - reserve : 0;
}

// Internal RenoDX numbering. API method 4 is converted to method 0 on input.
constexpr bool BoostDepth(unsigned mode, unsigned method, unsigned slots, unsigned preset, float strength)
{
    return mode == 1 && method == 0 && slots == 2 && preset == 2 && strength > 2.f && strength <= 3.f;
}
} // namespace DlssNr::Stage217
