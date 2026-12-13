// GPL-3.0. A session-only experiment for the colour-only bridge.
#pragma once
#include <cstdint>
#include <optional>

namespace LemmyMotion
{
// Low bit is the existing enable gate. Any menu change advances the generation
// so a queued guide cannot cross an option change. Epoch 1 is the old H1 fixture.
constexpr unsigned Camera = 16u;
constexpr unsigned Expand = 2u;
constexpr unsigned Background = 4u;
constexpr unsigned ReverseCheck = 8u;
constexpr unsigned OptionMask = 30u;

inline unsigned Options(uint64_t epoch)
{
    if (!(epoch & 1))
        return 0;
    const unsigned flags = unsigned(epoch) & OptionMask;
    return flags ? flags : Camera;
}

inline uint64_t NextSession(uint64_t epoch, unsigned flags)
{
    return ((epoch | uint64_t(31)) + 1) | (flags & OptionMask) | unsigned((flags & OptionMask) != 0);
}

inline bool FixedCount(unsigned n, bool edge)
{
    return edge ? n >= 1 && n <= 5 : n == 2 || n == 3;
}

struct Request
{
    unsigned generated = 0;
    uint64_t number = 0, ms = 0, epoch = 0;
    const void* chain = nullptr;
    bool menu = false;
    bool edge = false;

    bool Allowed() const { return FixedCount(generated, edge) && (epoch & 1) && chain; }
};

inline bool Eligible(bool enabled, bool bridge, bool xe, bool active, bool dynamic, unsigned current, int requested,
                     bool edge = false)
{
    return enabled && bridge && xe && active && !dynamic && FixedCount(current, edge) &&
           requested == static_cast<int>(current);
}

// Auto has no requested count. XeFG resolves it on the swapchain, including the
// two-interpolation default on the legacy presenter. An explicit count still has to match.
inline bool EligibleEdge(bool xe, bool active, bool dynamic, unsigned current, const std::optional<int>& configured)
{
    return Eligible(true, true, xe, active, dynamic, current, configured.value_or(static_cast<int>(current)), true);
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
