#pragma once
// GPL-3.0. The settle period, slowest 1% definition and copyable summary follow
// MatheusFerreiraS/OpenNR-OptiScaler 4865ca7, OptiScaler/menu/Benchmark.h.
// Different source: completed real batches from FrameAudit221; never multiply by a requested target.
#include <algorithm>
#include <array>
#include <atomic>
#include <chrono>
#include <cstdint>
#include <functional>
#include <numeric>
#include <vector>

namespace LemmyBench222
{
using Tick = std::int64_t;
inline constexpr Tick Settle = 3000000, Duration = 90000000, Break = 3000000;
inline Tick Now() noexcept
{
    return std::chrono::duration_cast<std::chrono::microseconds>(
               std::chrono::steady_clock::now().time_since_epoch()).count();
}

enum class Source { Off, Xe, Open, Base, Unavailable };
struct Gap
{
    unsigned us = 0;
    Tick end = 0;
};
struct Report
{
    unsigned count = 0, generated = 0, unknown = 0, dropped = 0, breaks = 0, gaps = 0;
    unsigned p99 = 0, longest = 0;
    bool changed = false;
    Tick elapsed = 0;
    double fps = 0, totalFps = 0, low = 0;
    std::array<Gap, 3> worst {};
};

class Meter
{
    std::atomic<Source> source { Source::Off };
    std::atomic_flag writing = ATOMIC_FLAG_INIT;
    std::atomic<unsigned> busy { 0 };
    static constexpr unsigned Capacity = 131072;
    std::vector<unsigned> times;
    Report run {};
    const void* owner = nullptr;
    unsigned mode = 0;
    Tick start = 0, last = 0;

  public:
    Report result {};
    bool Active() const noexcept { return source.load(std::memory_order_relaxed) != Source::Off; }

    // Only the menu begins and ends runs. A late presenter never waits, and never allocates.
    bool Begin(Source selected, Tick now)
    {
        if (selected == Source::Off || Active())
            return false;
        times.reserve(Capacity);
        if (writing.test_and_set(std::memory_order_acquire))
            return false;
        times.clear();
        run = {};
        owner = nullptr;
        last = 0;
        start = now + Settle;
        busy.store(0, std::memory_order_relaxed);
        source.store(selected, std::memory_order_release);
        writing.clear(std::memory_order_release);
        return true;
    }

    void Add(Source kind, const void* producer, Tick now, int extra, unsigned target) noexcept
    {
        if (kind == Source::Off || source.load(std::memory_order_acquire) != kind)
            return;
        if (writing.test_and_set(std::memory_order_acquire))
        {
            busy.fetch_add(1, std::memory_order_relaxed);
            return;
        }
        if (source.load(std::memory_order_relaxed) == kind && now >= start && now <= start + Duration)
        {
            const auto dt = now - last;
            if (!producer || (last && dt <= 0) || times.size() >= Capacity)
            {
                ++run.dropped;
                last = 0;
            }
            else
            {
                if (owner && (owner != producer || mode != target))
                    run.changed = true;
                else if (last && dt > Break)
                    ++run.breaks;
                else if (last)
                {
                    const auto us = static_cast<unsigned>(dt);
                    times.push_back(us);
                    ++run.count;
                    run.elapsed += dt;
                    if (extra < 0 || extra > 32)
                        ++run.unknown;
                    else
                        run.generated += static_cast<unsigned>(extra);
                    if (us > 50000)
                    {
                        ++run.gaps;
                        Gap g { us, now - start };
                        for (auto& high : run.worst)
                            if (g.us > high.us)
                                std::swap(g, high);
                    }
                }
                owner = producer;
                mode = target;
                last = now;
            }
        }
        writing.clear(std::memory_order_release);
    }

    // Called on the menu thread only. Retry on the next tick if a present is recording.
    bool Finish()
    {
        if (writing.test_and_set(std::memory_order_acquire))
            return false;
        source.store(Source::Off, std::memory_order_release);
        result = run;
        result.dropped += busy.load(std::memory_order_relaxed);
        writing.clear(std::memory_order_release);
        if (result.count)
        {
            const auto n = (result.count + 99u) / 100u;
            // Sort just the slow tail plus the 99th percentile (nearest rank).
            const auto p = result.count / 100u;
            std::partial_sort(times.begin(), times.begin() + p + 1, times.end(), std::greater<>());
            result.p99 = times[p];
            result.longest = times.front();
            result.low = 1e6 * n / std::accumulate(times.begin(), times.begin() + n, 0.0);
            result.fps = 1e6 * result.count / result.elapsed;
            if (!result.unknown)
                result.totalFps = 1e6 * (result.generated + result.count) / result.elapsed;
        }
        return true;
    }
};
inline Meter meter;
inline void Feed(const void* producer, const char* provider, int extra, unsigned target) noexcept
{
    if (meter.Active())
        meter.Add(provider[0] == 'X' ? Source::Xe : Source::Open, producer, Now(), extra, target);
}
} // namespace LemmyBench222
