#pragma once

#include <Logger.h>
#include <array>
#include <chrono>
#include <cstddef>
#include <cstdint>

// CPU figures are inclusive wall times. Record, locks, allocations and waits can fall inside a
// larger scope, so adding them would double count. GPU results arrive asynchronously from timers
// that were already read by the caller. They need not describe the same frame as a CPU peak.
namespace DlssNr::Perf212
{
using Clock = std::chrono::steady_clock;

enum class Stage
{
    Bridge,
    Record,
    Present,
    Dispatch,
    Wait,
    Lock,
    Allocate,
    Model,
    Gpu,
    Count // A disabled scope, e.g. a visit solely for FG guides.
};

namespace detail
{
struct Bucket
{
    std::uint64_t calls = 0, total = 0, peak = 0, slow = 0;
    std::uint64_t Average() const noexcept { return calls ? total / calls : 0; }
};

using Buckets = std::array<Bucket, static_cast<std::size_t>(Stage::Count)>;

// Render and present may run on different threads. Keep their windows independent and avoid
// interlocked writes, dynamic storage, thread-exit callbacks or work on an extra thread.
struct Window
{
    Buckets values {};
    Clock::time_point start {};
    bool started = false;
};
inline thread_local Window window {};

inline void Add(Stage stage, std::uint64_t us) noexcept
{
    Bucket& b = window.values[static_cast<std::size_t>(stage)];
    ++b.calls;
    b.total += us;
    if (us > b.peak)
        b.peak = us;
    if (us >= (stage == Stage::Gpu ? 8000u : 2000u))
        ++b.slow;
}

inline void Report(const Buckets& values) noexcept
{
    const auto& [b, r, p, d, w, l, a, m, g] = values;
    // The menu and FG guides can take the same locks when NR is off.
    if (!b.calls && !p.calls && !d.calls && !g.calls)
        return;
    try
    {
        LOG_INFO("NR perf per thread (n/avg_us/max_us/slow, CPU wall >=2ms, GPU >=8ms): "
                 "bridge={}/{}/{}/{} record={}/{}/{}/{} present={}/{}/{}/{} dispatch={}/{}/{}/{} "
                 "wait={}/{}/{}/{} lock={}/{}/{}/{} alloc={}/{}/{}/{} model={}/{}/{}/{} gpu={}/{}/{}/{}",
                 b.calls, b.Average(), b.peak, b.slow, r.calls, r.Average(), r.peak, r.slow, p.calls, p.Average(),
                 p.peak, p.slow, d.calls, d.Average(), d.peak, d.slow, w.calls, w.Average(), w.peak, w.slow, l.calls,
                 l.Average(), l.peak, l.slow, a.calls, a.Average(), a.peak, a.slow, m.calls, m.Average(), m.peak,
                 m.slow, g.calls, g.Average(), g.peak, g.slow);
    }
    catch (...)
    {
        // An unavailable log sink must never interrupt rendering.
    }
}
} // namespace detail

// Call before timing or taking NR locks. Summaries are consumed before invoking the logger so
// a re-entrant or throwing sink cannot make the next frame retry the same report.
inline void Poll(Clock::time_point now = Clock::now()) noexcept
{
    auto& w = detail::window;
    if (!w.started)
    {
        w.started = true;
        w.start = now;
        return;
    }
    if (now - w.start < std::chrono::seconds(15))
        return;
    w.start = now;
    const auto completed = w.values;
    w.values = {};
    detail::Report(completed);
}

inline void Gpu(double ms) noexcept
{
    // Some backends can return invalid or uninitialised timestamp pairs.
    if (ms > 0.0 && ms <= 60000.0)
        detail::Add(Stage::Gpu, static_cast<std::uint64_t>(ms * 1000.0 + 0.5));
}

class Scope
{
    Stage stage;
    Clock::time_point start;

  public:
    explicit Scope(Stage s) noexcept : Scope(s, s == Stage::Count ? Clock::time_point {} : Clock::now()) {}
    Scope(Stage s, Clock::time_point now) noexcept : stage(s), start(now) {}
    Scope(const Scope&) = delete;
    Scope& operator=(const Scope&) = delete;

    void Stop(Clock::time_point now = Clock::now()) noexcept
    {
        if (stage == Stage::Count)
            return;
        const auto us = std::chrono::duration_cast<std::chrono::microseconds>(now - start).count();
        if (us >= 0)
            detail::Add(stage, static_cast<std::uint64_t>(us));
        stage = Stage::Count;
    }

    ~Scope() noexcept
    {
        if (stage != Stage::Count)
            Stop();
    }
};
} // namespace DlssNr::Perf212
