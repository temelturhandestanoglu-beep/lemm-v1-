#pragma once
#include <algorithm>
#include <chrono>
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
    const char* reason = "tracking";
    double intervalMs = 0, limitMs = 0;
};

// Count NR evaluations only, not generated frames or screen presentations.
// A flip-flopping allocation must not write a log entry every other frame.
class TransitionTrace
{
    uint64_t start = 0, last = 0;

  public:
    bool Begin(bool enabled, bool changed, uint64_t call)
    {
        if (!enabled)
        {
            start = last = 0;
            return false;
        }
        if (!changed || start || !call || (last && call - last < 300))
            return false;
        start = last = call;
        return true;
    }
    bool Result(uint64_t call, uint64_t& skipped)
    {
        if (!start || call < start)
            return false;
        skipped = call - start;
        start = 0;
        return true;
    }
};

inline uint64_t StampUs()
{
    return static_cast<uint64_t>(
        std::chrono::duration_cast<std::chrono::microseconds>(std::chrono::steady_clock::now().time_since_epoch())
            .count());
}

// A one-shot observation of synchronous SR setup. Neither the game's delta nor the
// clock used by FG is modified. No GPU wait and no frame or queue reference.
struct ContextSetup
{
    uint64_t begin = 0, end = 0;
    double gameMs = 0;

    bool Explains(uint64_t last, uint64_t now, double limit) const
    {
        return begin && begin >= last && end > begin && end <= now && std::isfinite(gameMs) && gameMs >= 2. &&
               gameMs <= limit && double((begin - last) + (now - end)) <= limit * 1000.;
    }
};

class SetupScope
{
    inline static thread_local SetupScope* current = nullptr;
    SetupScope* previous;
    const void* params;
    ContextSetup timing;

  public:
    SetupScope(const void* key, ContextSetup value) : previous(current), params(key), timing(value) { current = this; }
    ~SetupScope() { current = previous; }
    SetupScope(const SetupScope&) = delete;
    SetupScope& operator=(const SetupScope&) = delete;
    static ContextSetup Take(const void* key)
    {
        if (!current || !key || key != current->params)
            return {};
        current->params = nullptr;
        return current->timing;
    }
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
    Action Begin(Surface now, uint32_t w, uint32_t h, uint64_t n, uint64_t us, double nrMs, Check ready,
                 ContextSetup setup = {})
    {
        const auto previousTick = tick;
        const auto serialBefore = serial;
        const bool deliveredBefore = delivered;
        const double dt = us > tick ? double(us - tick) / 1000. : 0;
        const double limit = samples >= 32 ? period * 1.08 + .5 : 0.;
        const bool wasCut = cut != 0;
        delivered = false;
        serial = n;
        tick = us;
        auto start = [&](const char* reason) -> Action
        {
            surface = now;
            width = w;
            height = h;
            cut = samples = slow = 0;
            period = cost = 0;
            cursor = 0;
            return { false, wasCut, 0, reason, dt, limit };
        };
        if (!deliveredBefore)
            return start("no-previous-result");
        if (surface != now)
            return start("surface-changed");
        if (serialBefore + 1 != n)
            return start("sequence-gap");
        if (w != width)
            return start("width-changed");
        if (!std::isfinite(nrMs) || nrMs <= .1)
            return start("no-gpu-time");
        if (dt < 2 || dt > 100)
            return start("clock-gap");
        if (h == height)
        {
            if (wasCut)
                return start("restored");
            samples = (std::min) (samples + 1, 32u);
            const double k = 1. / samples;
            period += (dt - period) * k;
            cost += (nrMs - cost) * k;
            recent[cursor] = nrMs;
            cursor = (cursor + 1) % 32;
            return {};
        }
        if (samples < 32 || !Fits(w, h, width, height) || (wasCut && h != cut))
            return start(samples < 32 ? "warmup" : "geometry");
        // The newest sample arrives with the first smaller frame. Include it and the preceding
        // 31 samples without decaying a recent spike. Only scan the window when entering a cut.
        const double margin = (std::max) (.5, period * .05);
        if (nrMs + margin >= period)
            return start("gpu-load");
        // The old 32-sample window must be intact. On entry only, remove *measured*
        // context creation time if both clocks still fit the original cadence.
        const bool setupOnly = !wasCut && dt > limit && setup.Explains(previousTick, us, limit);
        if (!setupOnly && dt > period * 2)
            return start("frame-gap");
        if (!wasCut)
        {
            if (!setupOnly && dt > limit)
                return start("cadence");
            for (uint32_t i = 0; i < 32; ++i)
                if (i != cursor && recent[i] + margin >= period)
                    return start("recent-gpu-load");
        }
        // Abandon this cut on a large spike or repeated pressure. A failed cut can only be
        // re-armed after the normal path has settled at a new shape and delivered 32 frames.
        if (wasCut)
        {
            const bool over = dt > period * 1.08 + .5 || nrMs > cost * 1.10 + .35;
            slow = over ? slow + 1 : 0;
            if (slow >= 3)
                return start("sustained-load");
        }
        if (!ready(height, !wasCut))
            return start("grid-or-network-not-ready");
        cut = h;
        return { true, !wasCut, height, setupOnly ? "measured-ffx-setup" : "compatible", dt, limit };
    }
};
} // namespace DlssNr::Continuity
