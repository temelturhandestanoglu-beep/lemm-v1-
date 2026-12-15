#pragma once
#include <algorithm>
#include <cmath>
#include <cstdint>

// Manual experiment only. These measurements are a trip wire, not a GPU benchmark.
// Never promote a system to a calibrated profile from the NR pass timer alone.
namespace DlssNr::Continuity
{
inline bool Fits(uint32_t w, uint32_t h, uint32_t capacityW, uint32_t capacityH)
{
    return w && h && w <= 16384 && capacityH <= 16384 && w == capacityW && h < capacityH &&
           uint64_t(h) * 3 >= uint64_t(capacityH) * 2 && uint64_t(h) * 100 <= uint64_t(capacityH) * 97;
}

// A vertical source crop can change both working axes after foveation and alignment.
template <class Grid> inline bool CompatibleGrid(const Grid& view, const Grid& anchor)
{
    return view.Active() && anchor.Active() &&
           Fits(view.workWidth, view.workHeight, anchor.workWidth, anchor.workHeight);
}

inline bool Budget(uint64_t used, uint64_t total, uint64_t userLimit)
{
    if (!used || !total)
        return false;
    const auto budget = userLimit ? (std::min) (total, userLimit) : total;
    const auto limit = budget - budget / 10 - (budget % 10 != 0);
    return used <= limit && limit - used >= (64ull << 20);
}

struct Surface
{
    uintptr_t swapchain, queue;
    uint32_t width, height, format, motion, foveation;
    bool operator==(const Surface&) const = default;
};

struct Action
{
    bool keep = false, reset = false;
    uint32_t capacityHeight = 0;
};

class Monitor
{
    Surface surface {};
    uint32_t width = 0, height = 0, cut = 0, samples = 0, slow = 0;
    uint64_t serial = 0, tick = 0;
    double period = 0, cost = 0;
    // Store timings only. Do not retain any image or allocate GPU resources for the window.
    double recent[32] {};
    uint32_t cursor = 0;
    bool delivered = false;

  public:
    // Called under the bridge's frame lock. An early return without Finish disarms the next frame.
    void Finish(bool ok) { delivered = ok; }
    template <class Check>
    Action Begin(Surface now, uint32_t w, uint32_t h, uint64_t n, uint64_t us, double nrMs, Check ready)
    {
        const bool restart = !delivered || surface != now || serial + 1 != n || us <= tick || us - tick >= 250000 ||
                             w != width || !std::isfinite(nrMs) || nrMs <= .1;
        const double dt = us > tick ? double(us - tick) / 1000. : 0;
        const bool wasCut = cut != 0;
        delivered = false;
        serial = n;
        tick = us;
        auto start = [&]() -> Action
        {
            surface = now;
            width = w;
            height = h;
            cut = samples = slow = 0;
            period = cost = 0;
            cursor = 0;
            return { false, wasCut, 0 };
        };
        if (restart || dt < 2 || dt > 100)
            return start();
        if (h == height)
        {
            if (wasCut)
                return start();
            samples = (std::min) (samples + 1, 32u);
            const double k = 1. / samples;
            period += (dt - period) * k;
            cost += (nrMs - cost) * k;
            recent[cursor] = nrMs;
            cursor = (cursor + 1) % 32;
            return {};
        }
        if (samples < 32 || !Fits(w, h, width, height) || (wasCut && h != cut))
            return start();
        // The newest sample arrives with the first smaller frame. Include it and the preceding
        // 31 samples without decaying a recent spike. Only scan the window when entering a cut.
        const double margin = (std::max) (.5, period * .05);
        if (nrMs + margin >= period || dt > period * 2)
            return start();
        if (!wasCut)
        {
            if (dt > period * 1.08 + .5)
                return start();
            for (uint32_t i = 0; i < 32; ++i)
                if (i != cursor && recent[i] + margin >= period)
                    return start();
        }
        // Abandon this cut on a large spike or repeated pressure. A failed cut can only be
        // re-armed after the normal path has settled at a new shape and delivered 32 frames.
        if (wasCut)
        {
            const bool over = dt > period * 1.08 + .5 || nrMs > cost * 1.10 + .35;
            slow = over ? slow + 1 : 0;
            if (slow >= 3)
                return start();
        }
        if (!ready(height, !wasCut))
            return start();
        cut = h;
        return { true, !wasCut, height };
    }
};
} // namespace DlssNr::Continuity
