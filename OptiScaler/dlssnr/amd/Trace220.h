#pragma once
// GPL-3.0. Local, opt-in metadata. No images, file IO, allocation or synchronization in the collector.
#include <cstdint>
#include <cstdlib>

namespace DlssNr::Trace220
{
constexpr unsigned Mode(const char* s)
{
    return s && (s[0] == '1' || s[0] == '2') && !s[1] ? unsigned(s[0] - '0') : 0;
}
inline unsigned Level()
{
    static const unsigned level = Mode(std::getenv("LEMMY_220_TRACE"));
    return level;
}

enum class Result : char
{
    Guides = 'G', NoRecord = 'R', Consumer = 'C', Unconfirmed = 'U', Current = 'N'
};

// Scene is the decision used here, from the preceding flow result. A history reset need not lose output.
constexpr unsigned Flags(bool flow, bool scene, bool warm, bool grid, bool resumed, bool f5, bool warped, bool fgGuides)
{
    return (flow ? 1u : 0u) | (scene ? 2u : 0u) | (warm ? 4u : 0u) | (grid ? 8u : 0u) |
           (resumed ? 16u : 0u) | (f5 ? 32u : 0u) | (warped ? 64u : 0u) | (fgGuides ? 128u : 0u);
}

struct Window
{
    unsigned count = 0, lowRoom = 0, current = 0, missing = 0, unconfirmed = 0;
    uint64_t us = 0, low = 0, high = 0;
    uint64_t lastFrame = 0, lastTicket = 0;
    unsigned width = 0, height = 0;
    bool Boundary(uint64_t frame, unsigned w, unsigned h) const noexcept
    {
        return count && (width != w || height != h || frame != lastFrame + 1);
    }
    void Stamp(uint64_t frame, uint64_t ticket, unsigned w, unsigned h) noexcept
    {
        lastFrame = frame;
        lastTicket = ticket;
        width = w;
        height = h;
    }
    char line[64 * 3 + 1] {};

    bool Add(unsigned flags, Result result, uint64_t readyUs) noexcept
    {
        if (count == 64)
            return true;
        constexpr char hex[] = "0123456789abcdef";
        line[3 * count] = hex[(flags >> 4) & 15];
        line[3 * count + 1] = hex[flags & 15];
        line[3 * count + 2] = static_cast<char>(result);
        if (!count || readyUs < low)
            low = readyUs;
        if (readyUs > high)
            high = readyUs;
        us += readyUs;
        lowRoom += readyUs < 300;
        current += result == Result::Current;
        missing += result == Result::NoRecord || result == Result::Consumer;
        unconfirmed += result == Result::Unconfirmed;
        return ++count == 64;
    }
    void Clear() noexcept { *this = {}; }
};
}
