#pragma once

#include "Performance212.h"
#include "Hitch217.h"
#include <atomic>

// Passive diagnostics. Never drive the timing/FG policy with these observations.
// One provider epoch can have several NR passes. Keep the longest, never sum nested
// durations. A late GPU sample is credited only to its original query slot's ticket.
namespace DlssNr::Events213
{
using Tick = std::uint64_t;
constexpr unsigned Delay = 16;
using Stage = Perf212::Stage;
inline Tick Now() noexcept
{
    return std::chrono::duration_cast<std::chrono::microseconds>(Perf212::Clock::now().time_since_epoch()).count();
}
struct Cost
{
    Tick wall, wait, lock, alloc, record, model;
};
struct Event
{
    Tick ticket, stamp, gap, id, fg, gpu;
    Cost cpu;
    const void* owner;
    Tick source = 0; // Nonzero only on an NR call which also belongs to this provider ticket.
};
struct Distribution
{
    // Quarter millisecond ceilings up to 128 ms. Slower gaps are reported by their actual peak.
    std::array<unsigned, 513> bins;
    unsigned count, gaps, joined, late;
    Event high, preceding;
    void Accept(const Event& e) noexcept
    {
        if (!e.gap)
            return;
        ++count;
        ++bins[e.gap > 128000 ? 512 : (e.gap - 1) / 250];
        if (e.gap > 50000)
            ++gaps;
        if (e.source || (e.cpu.wall && e.fg))
            ++joined;
        if (e.gpu)
            ++late;
        if (e.gap > high.gap)
            high = e;
    }
    Tick Percent(unsigned permille) const noexcept
    {
        if (!count)
            return 0;
        const Tick rank = (Tick(count) * permille + 999) / 1000;
        Tick seen = 0;
        for (unsigned i = 0; i < 512; ++i)
            if ((seen += bins[i]) >= rank)
                return Tick(i + 1) * 250;
        return high.gap;
    }
};
struct Track
{
    Tick seq, last, since;
    std::array<Event, Delay> slots;
    Event previous;
    Distribution window;
    Distribution ready;
    bool pending;
};
inline Track tracks[4] {};
inline thread_local Tick current = 0;
inline thread_local Tick active = 0;
inline std::atomic_flag busy = ATOMIC_FLAG_INIT;
inline std::atomic<unsigned> drops { 0 };
struct Try
{
    bool entered = !busy.test_and_set(std::memory_order_acquire);
    ~Try()
    {
        if (entered)
            busy.clear(std::memory_order_release);
        else
            drops.fetch_add(1, std::memory_order_relaxed);
    }
};

// Tag includes the stream. Ring wrap must never credit a new frame with an old result.
inline Event* Get(Tick ticket) noexcept
{
    if (!ticket || (ticket >> 60) >= 4)
        return nullptr;
    auto& e = tracks[ticket >> 60].slots[ticket % Delay];
    return e.ticket == ticket ? &e : nullptr;
}
inline Tick Open(unsigned index, Tick stamp, Tick id, const void* owner) noexcept
{
    auto& t = tracks[index];
    const auto tag = (Tick(index) << 60) | ++t.seq;
    auto& e = t.slots[tag % Delay];
    // A gap ends at the current start. Keep both sides of the interval for comparison.
    if (e.gap > t.window.high.gap)
        t.window.preceding = t.previous;
    Hitch217::Observe(index, t.previous, e);
    t.window.Accept(e);
    t.previous = e;
    if (!t.since || stamp < t.since)
        t.since = stamp;
    if (!t.pending && stamp - t.since >= 30000000 && t.window.count)
    {
        t.ready = t.window;
        t.pending = true;
        t.window = {};
        t.since = stamp;
    }
    const Tick gap = t.last && stamp > t.last ? stamp - t.last : 0;
    t.last = stamp;
    e = { tag, stamp, gap, id, 0, 0, {}, owner };
    return tag;
}
inline void Source(Tick id, const void* owner, Tick stamp = Now()) noexcept
{
    Try g;
    current = 0;
    if (!g.entered || !owner)
        return;
    auto& t = tracks[0];
    if (auto* old = Get(t.seq))
    {
        if (old->owner == owner && old->id == id && stamp >= old->stamp && stamp - old->stamp < 250000)
        {
            current = old->ticket;
            return;
        }
        if (old->owner != owner || old->id >= id)
            t.last = 0;
    }
    current = Open(0, stamp, id, owner);
}
inline void Submitted(std::uint32_t id, const void* owner, Tick stamp = Now()) noexcept
{
    Try g;
    if (!g.entered || !owner)
        return;
    auto& t = tracks[0];
    for (Tick i = 0; i < Delay && i < t.seq; ++i)
    {
        auto& e = t.slots[(t.seq - i) % Delay];
        if (e.owner != owner)
            break;
        if (std::uint32_t(e.id) == id)
        {
            if (!e.fg && stamp > e.stamp)
                e.fg = stamp - e.stamp;
            return;
        }
        if (!e.gap)
            break;
    }
}
// The return value retains provider identity for shared work. Timers need the distinct
// call ticket even if multiple calls share one source, or a result can land on a sibling.
inline Tick Begin(unsigned path, Tick stamp, Tick* call = nullptr) noexcept
{
    if (call)
        *call = 0;
    Try g;
    if (!g.entered || !path || path >= 4)
        return 0;
    // Measure successive calls on this path regardless of whether a provider join succeeds.
    // Skipping a joined call here would merge its two adjacent intervals into a false hitch.
    const auto tag = Open(path, stamp, tracks[path].seq + 1, nullptr);
    if (call)
        *call = tag;
    // Only join work begun on this source thread during its still-open provider frame.
    // Ambiguous visits get their own NR series, never a made-up provider/present count.
    if (current && current == tracks[0].seq)
    {
        auto* e = Get(current);
        if (e && !e->fg && stamp >= e->stamp && stamp - e->stamp < 250000)
        {
            tracks[path].slots[tag % Delay].source = current;
            return current;
        }
    }
    return tag;
}

template <typename F> inline void Attribute(Tick ticket, F update) noexcept
{
    Try g;
    if (!g.entered)
        return;
    if (auto* e = Get(ticket))
    {
        update(*e);
        if (auto* source = Get(e->source))
            update(*source);
    }
}
inline void Cpu(Tick ticket, Cost cost) noexcept
{
    Attribute(ticket,
              [cost](Event& e) noexcept
              {
                  if (cost.wall >= e.cpu.wall)
                      e.cpu = cost;
              });
}
inline void Gpu(Tick ticket, double ms) noexcept
{
    if (!ticket || !(ms > .0 && ms <= 60000.))
        return;
    Attribute(ticket,
              [ms](Event& e) noexcept
              {
                  if (auto us = static_cast<Tick>(ms * 1000. + .5); us > e.gpu)
                      e.gpu = us;
              });
}
inline void Poll() noexcept
{
    Hitch217::Poll(busy, drops);
    // Only the render entry drains summaries. Never write a line from a provider callback.
    Distribution d;
    unsigned index = 0;
    {
        Try g;
        if (!g.entered)
            return;
        while (index < 4 && !tracks[index].pending)
            ++index;
        if (index == 4)
            return;
        auto& t = tracks[index];
        d = t.ready;
        t.pending = false;
    }
    try
    {
        const auto& e = d.high;
        const auto& p = d.preceding;
        const char* const names[] = { "XeFG-input", "NR-SR-call", "NR-present-call", "NR-dispatch-call" };
        LOG_INFO("LemmyFrame213 series={} n={} p99_upper_us={} p999_upper_us={} over50ms={} joined={} gpu_samples={} "
                 "prev_id={} prev_nr_us={} prev_gpu_slot_us={} prev_submit_offset_us={} "
                 "peak_id={} gap_us={} nr_us={} wait_us={} lock_us={} alloc_us={} record_us={} model_us={} "
                 "gpu_slot_us={} xefg_submit_offset_us={} dropped_total={} nr_calls=all",
                 names[index], d.count, d.Percent(990), d.Percent(999), d.gaps, d.joined, d.late, p.id, p.cpu.wall,
                 p.gpu, p.fg, e.id, e.gap, e.cpu.wall, e.cpu.wait, e.cpu.lock, e.cpu.alloc, e.cpu.record, e.cpu.model,
                 e.gpu, e.fg, drops.load(std::memory_order_relaxed));
    }
    catch (...)
    {
    }
}
inline Tick Ticket() noexcept { return active; }
struct Observer
{
    Tick start = 0, before[5] {};
    bool outer = false;
    static Tick Value(Stage s) noexcept { return Perf212::detail::window.values[static_cast<unsigned>(s)].total; }
    explicit Observer(unsigned path) noexcept
    {
        if (active || !path)
            return;
        Poll();
        start = Now();
        Begin(path, start, &active);
        if (!active)
            return;
        outer = true;
        before[0] = Value(Stage::Wait);
        before[1] = Value(Stage::Lock);
        before[2] = Value(Stage::Allocate);
        before[3] = Value(Stage::Record);
        before[4] = Value(Stage::Model);
    }
    Observer(const Observer&) = delete;
    Observer& operator=(const Observer&) = delete;
    ~Observer() noexcept
    {
        if (!outer)
            return;
        const Tick tag = active;
        active = 0;
        auto delta = [&](Stage s, unsigned i)
        {
            const Tick now = Value(s);
            return now >= before[i] ? now - before[i] : now;
        };
        Cpu(tag, { Now() - start, delta(Stage::Wait, 0), delta(Stage::Lock, 1), delta(Stage::Allocate, 2),
                   delta(Stage::Record, 3), delta(Stage::Model, 4) });
    }
};
} // namespace DlssNr::Events213
