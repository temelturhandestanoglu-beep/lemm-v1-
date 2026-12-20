#pragma once
#include <algorithm>
#include <chrono>
#include <cmath>
#include <cstdint>

// Admission uses recent frame intervals and measured NR work. It never changes presentation timing.
// Never promote a system to a calibrated profile from the NR pass timer alone.
namespace DlssNr::Continuity
{
inline constexpr char RetryNormal[] = "continuity: session, capacity or memory budget changed";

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

// The wider pre-SR path is explicit. Keep the original one-axis limits for a crop.
// For a resize keep at least the same area fraction as the deepest single-axis crop.
// Both axes must move by at least 3%, with at most one percentage point between
// their scale factors. One-pixel oscillation alone must never arm a transition.
inline bool FitsExtent(uint32_t w, uint32_t h, uint32_t capacityW, uint32_t capacityH)
{
    if (w == capacityW)
        return Fits(w, h, capacityW, capacityH);
    if (h == capacityH)
        return Fits(h, w, capacityH, capacityW);
    if (!w || !h || capacityW > 16384 || capacityH > 16384 || uint64_t(w) * 100 > uint64_t(capacityW) * 97 ||
        uint64_t(h) * 100 > uint64_t(capacityH) * 97)
        return false;
    const uint64_t pixels = uint64_t(capacityW) * capacityH;
    const uint64_t x = uint64_t(w) * capacityH, y = uint64_t(h) * capacityW;
    return uint64_t(w) * h * 3 >= pixels * 2 && (x > y ? x - y : y - x) * 100 <= pixels;
}

template <class Grid> inline bool CompatibleExtentGrid(const Grid& view, const Grid& anchor)
{
    return view.Active() && anchor.Active() &&
           FitsExtent(view.workWidth, view.workHeight, anchor.workWidth, anchor.workHeight);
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
    bool displayMotion = false;
    uint32_t reuse = 0;
    bool interleavedPair = false;
    bool operator==(const Surface&) const = default;
};

struct Action
{
    bool keep = false, reset = false;
    uint32_t capacityHeight = 0;
    const char* reason = "tracking";
    double intervalMs = 0, limitMs = 0;
    uint32_t capacityWidth = 0;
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

// Count consecutive pre-SR calls with no replacement after the first delivered
// result. Report a start/recovery pair at most once per 300 calls. An unobserved
// call (e.g. another placement or device) ends the series without claiming recovery.
class GapTrace
{
    uint64_t previous = 0, first = 0, reported = 0;
    bool armed = false, announced = false;

  public:
    enum class Event
    {
        Quiet,
        Missing,
        Recovered
    };
    Event Observe(uint64_t call, bool delivered, uint64_t& skipped)
    {
        skipped = 0;
        if (previous + 1 != call)
        {
            first = 0;
            armed = announced = false;
        }
        previous = call;
        if (delivered)
        {
            armed = true;
            if (!first)
                return Event::Quiet;
            skipped = call - first;
            first = 0;
            if (!announced)
                return Event::Quiet;
            announced = false;
            return Event::Recovered;
        }
        if (!armed || announced)
            return Event::Quiet;
        if (!first)
            first = call;
        if (reported && call - reported < 300)
            return Event::Quiet;
        reported = call;
        skipped = call - first + 1;
        announced = true;
        return Event::Missing;
    }
};

// Bridge calls measure recorded NR answers, not presentations. Settling and warmup
// are intentional waits. Never let them count towards a failed model attempt.
class OutputWatch
{
    GapTrace gaps;
    uint64_t previous = 0, previousMs = 0, first = 0, since = 0, failedSince = 0, failures = 0;
    bool notified = false, held = false, fresh = false;

  public:
    enum class State
    {
        Answer,
        Waiting,
        Unavailable,
        Stopped
    };
    struct Report
    {
        bool began = false, delayed = false, noOutput = false, resumed = false;
        uint64_t calls = 0, elapsedMs = 0, failedMs = 0;
    };
    Report Observe(uint64_t call, uint64_t ms, State state)
    {
        if (state == State::Stopped || call != previous + 1 || ms < previousMs)
            *this = {};
        if (state == State::Stopped)
            return {};
        previous = call;
        previousMs = ms;
        const bool ok = state == State::Answer;
        uint64_t skipped = 0;
        const auto edge = gaps.Observe(call, ok, skipped);
        if (!first && ok)
            return {};
        if (!first)
        {
            first = call;
            since = ms;
        }
        Report result;
        result.began = edge == GapTrace::Event::Missing;
        result.calls = call - first + !ok;
        result.elapsedMs = ms - since;
        if (failures)
            result.failedMs = ms - failedSince;
        if (ok)
        {
            result.resumed = edge == GapTrace::Event::Recovered || notified || held;
            first = failures = 0;
            fresh = notified = held = false;
        }
        else if (state == State::Waiting)
        {
            failures = 0;
            if (!held && result.elapsedMs >= 1500)
                result.delayed = held = true;
        }
        else
        {
            if (!failures++)
                failedSince = ms;
            // Confirm actual attempts even when the first answer never arrived.
            if (!notified && failures >= 4 && result.failedMs >= 250)
                result.noOutput = notified = fresh = true;
        }
        return result;
    }
    // Consumed once, only by a regular eligible Record. Never requests another
    // submission, session rebuild, forced retry, or a user-setting change.
    bool TakeReset(uint64_t call)
    {
        const bool value = fresh && call == previous + 1;
        fresh = false;
        return value;
    }
};

// Ignore changing colour resource addresses and ordinary DRS subrects. Changing
// the render path, display or queue invalidates both temporal and cadence history.
struct Source
{
    uintptr_t swapchain, queue;
    uint32_t width, height, displayFormat, colourFormat, upscaler;
    bool post;
    bool operator==(const Source&) const = default;
};
class SourceWatch
{
    Source last {};
    uint64_t previousMs = 0;
    bool seen = false;

  public:
    bool Changed(Source source, uint64_t now)
    {
        const bool changed = seen && (source != last || now < previousMs || now - previousMs >= 250);
        last = source;
        previousMs = now;
        seen = true;
        return changed;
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
    double recent[32] {}, intervals[32] {};
    uint32_t cursor = 0;
    bool delivered = false, extended = false;
    uint32_t cutWidth = 0, restoredWidth = 0;
    // One short return to the original extent may split a cut in two. Keep timing
    // evidence, never colour or motion history. A second cut consumes this allowance.
    uint64_t entered = 0, enteredUs = 0;
    uint32_t restoredFrom = 0;
    double savedPeriod = 0, savedCost = 0;
    // A cinematic can change the source cap exactly as the picture shrinks. Require
    // three matching engine deltas and bridge intervals, never infer it from a stall.
    // Only the cadence threshold changes. GPU admission always uses the tighter budget.
    double cutPeriod = 0;
    unsigned confirmations = 0;

    bool ConfirmRate(double dt, ContextSetup setup, uint64_t previous, uint64_t now)
    {
        constexpr double fast = 1000. / 60., slowRate = 1000. / 30.;
        const double original = period < 25. ? fast : slowRate;
        const double target = period < 25. ? slowRate : fast;
        if (!std::isfinite(setup.gameMs) || std::abs(setup.gameMs - target) > 1. ||
            std::abs(period - original) > 1.)
            return false;
        if (setup.begin || setup.end)
        {
            if (!setup.Explains(previous, now, target + 1.))
                return false;
            dt -= double(setup.end - setup.begin) / 1000.;
        }
        if (std::abs(dt - target) > 1. || std::abs(dt - setup.gameMs) > 1.)
            return false;
        if (!confirmations)
            for (double measured : intervals)
                if (std::abs(measured - original) > 1.)
                    return false;
        cutPeriod = target;
        ++confirmations;
        return true;
    }

    void Observe(double ms)
    {
        recent[cursor] = ms;
        cursor = (cursor + 1) % 32;
    }

    // A long-running 60 Hz average still trails a 30 Hz cap after 32 frames.
    // Rebase only on entry, after a complete, consistent full-size window.
    // Never infer a new cap from the first cut, a stall or a single slow frame.
    void RefreshPeriod()
    {
        double mean = 0;
        for (double interval : intervals)
            mean += interval / 32.;
        if (mean <= period * 1.08 + .5 && mean >= period * .92 - .5)
            return;
        for (double interval : intervals)
            if (interval < mean * .92 - .5 || interval > mean * 1.08 + .5)
                return;
        period = mean;
    }

  public:
    // Called under the bridge's frame lock. An early return without Finish disarms the next frame.
    void Finish(bool ok) { delivered = ok; }
    // A RetryNormal during Record clears this monitor, even if the ordinary frame succeeds.
    bool Keeping() const { return cut != 0; }
    bool NeedsRateSample() const { return !cut || (confirmations && confirmations < 3); }
    template <class Check>
    Action Begin(Surface now, uint32_t w, uint32_t h, uint64_t n, uint64_t us, double nrMs, Check ready,
                 ContextSetup setup = {})
    {
        return Evaluate<false>(now, w, h, n, us, nrMs, ready, setup);
    }
    template <class Check>
    Action BeginExtent(Surface now, uint32_t w, uint32_t h, uint64_t n, uint64_t us, double nrMs, Check ready,
                       ContextSetup setup = {})
    {
        return Evaluate<true>(now, w, h, n, us, nrMs, ready, setup);
    }

  private:
    template <bool extent, class Check>
    Action Evaluate(Surface now, uint32_t w, uint32_t h, uint64_t n, uint64_t us, double nrMs, Check& ready,
                    ContextSetup setup)
    {
        const bool same = (!extent || w == width) && h == height;
        const auto previousTick = tick;
        const auto serialBefore = serial;
        const bool deliveredBefore = delivered;
        const double dt = us > tick ? double(us - tick) / 1000. : 0;
        if (samples == 32 && !cut && !same)
            RefreshPeriod();
        const double reference = restoredFrom ? savedPeriod : period;
        const double limit = samples >= 32 || restoredFrom ? reference * 1.08 + .5 : 0.;
        const bool wasCut = cut != 0;
        delivered = false;
        serial = n;
        tick = us;
        auto start = [&](const char* reason) -> Action
        {
            surface = now;
            width = w;
            height = h;
            cutWidth = restoredWidth = cut = samples = slow = 0;
            extended = extent;
            entered = enteredUs = restoredFrom = 0;
            period = cost = cutPeriod = 0;
            confirmations = 0;
            cursor = 0;
            return { false, wasCut, 0, reason, dt, limit };
        };
        if (!deliveredBefore)
            return start("no-previous-result");
        if (extended != extent)
            return start("policy-changed");
        if (surface != now)
            return start("surface-changed");
        if (serialBefore + 1 != n)
            return start("sequence-gap");
        if (!extent && w != width)
            return start("width-changed");
        if (!std::isfinite(nrMs) || nrMs <= .1)
            return start("no-gpu-time");
        if (dt < 2 || dt > 100)
            return start("clock-gap");
        const double margin = (std::max) (.5, reference * .05);
        // Only a measured, in-scope setup can explain a long edge interval. During a cut
        // or on an ordinary full-size frame the actual interval always counts.
        const bool transition = wasCut ? same : !same;
        const bool setupOnly = transition && dt > limit && setup.Explains(previousTick, us, limit);
        const double cadence = setupOnly ? dt - double(setup.end - setup.begin) / 1000. : dt;
        const bool clean = cadence >= reference * .92 - .5 && cadence <= limit && nrMs + margin < reference &&
                           nrMs <= (restoredFrom ? savedCost : cost) * 1.10 + .35;
        if (same)
        {
            if (wasCut)
            {
                if (confirmations || !entered || n - entered > 8 || us - enteredUs > 500000 || !clean)
                    return start("restored");
                restoredWidth = cutWidth;
                restoredFrom = cut;
                savedPeriod = period;
                savedCost = cost;
                period = cost = 0;
                cut = samples = slow = 0;
                Observe(nrMs);
                return { false, true, 0, "restored", dt, limit };
            }
            // Rebuild the ordinary full-size baseline in parallel. Even a late or
            // rejected re-entry must never delay normal re-arming.
            if (restoredFrom && (!clean || n - entered >= 12 || us - enteredUs >= 500000))
                restoredFrom = 0;
            samples = (std::min) (samples + 1, 32u);
            const double k = 1. / samples;
            period += (dt - period) * k;
            cost += (nrMs - cost) * k;
            intervals[cursor] = dt;
            Observe(nrMs);
            return {};
        }
        const bool resume = restoredFrom && w == restoredWidth && h == restoredFrom && clean && n - entered <= 12 &&
                            us - enteredUs <= 500000;
        const bool fits = extent ? FitsExtent(w, h, width, height) : Fits(w, h, width, height);
        if ((samples < 32 && !resume) || !fits || (wasCut && (w != cutWidth || h != cut)))
            return start(samples < 32 ? "warmup" : "geometry");
        // A sustained resize belongs to normal DRS. Without a hand-off, PrepareFrame skips
        // DrsExtent indefinitely and its shrink timer cannot run. Preserve one-axis scene cuts.
        if (extent && wasCut && w < width && h < height && us - enteredUs >= 30'000'000ull)
            return start("sustained-resize");
        if (resume)
        {
            period = savedPeriod;
            cost = savedCost;
        }
        // Only for native pre-SR cuts, never Present or a short re-entry. If either
        // clock disagrees during confirmation, hand back to the normal path immediately.
        if (extent && !resume && !wasCut && (setup.begin || dt > limit || dt < period * .92 - .5))
            ConfirmRate(dt, setup, previousTick, us);
        else if (wasCut && confirmations && confirmations < 3 && !ConfirmRate(dt, setup, previousTick, us))
            return start("unconfirmed-source-rate");
        const double cadencePeriod = confirmations ? cutPeriod : period;
        const double gpuPeriod = (std::min)(period, cadencePeriod);
        const double guard = (std::max)(.5, gpuPeriod * .05);
        // The newest sample arrives with the first smaller frame. Include it and the preceding
        // 31 samples without decaying a recent spike. Only scan the window when entering a cut.
        // A fresh Interleaved frame computes both slots. Reserve two measured passes
        // when entering, including short re-entry. Never charge steady frames twice.
        const double resetScale = now.interleavedPair && !wasCut ? 2. : 1.;
        if (nrMs * resetScale + guard >= gpuPeriod)
            return start("gpu-load");
        // The old 32-sample window must be intact. On entry only, remove *measured*
        // context creation time if both clocks still fit the original cadence.
        if (!setupOnly && !confirmations && dt > period * 2)
            return start("frame-gap");
        if (!wasCut)
        {
            if (!confirmations && ((!setupOnly && dt > limit) || cadence < period * .92 - .5))
                return start("cadence");
            for (uint32_t i = 0; i < 32; ++i)
                if (i != cursor && recent[i] * resetScale + guard >= gpuPeriod)
                    return start("recent-gpu-load");
        }
        // Abandon this cut on a large spike or repeated pressure. A failed cut can only be
        // re-armed after the normal path has settled at a new shape and delivered 32 frames.
        if (wasCut)
        {
            if (confirmations && dt > cadencePeriod * 2.)
                return start("frame-gap");
            const bool over = dt > cadencePeriod * 1.08 + .5 || nrMs > cost * 1.10 + .35;
            slow = over ? slow + 1 : 0;
            if (slow >= 3)
                return start("sustained-load");
        }
        bool permitted;
        if constexpr (extent)
            permitted = ready(width, height, !wasCut);
        else
            permitted = ready(height, !wasCut);
        if (!permitted)
            return start("grid-or-network-not-ready");
        if (!wasCut)
        {
            entered = clean && !resume ? n : 0;
            enteredUs = us;
            restoredFrom = 0;
            samples = 32;
        }
        else if (!clean)
            entered = 0;
        Observe(nrMs);
        cutWidth = w;
        cut = h;
        const char* reason = confirmations ? (confirmations < 3 ? "checking-source-rate" : "source-rate")
                             : resume       ? "short-reentry"
                             : setupOnly    ? "measured-ffx-setup"
                                            : "compatible";
        return { true, !wasCut, height, reason, dt, confirmations ? cadencePeriod * 1.08 + .5 : limit, width };
    }
};
} // namespace DlssNr::Continuity
