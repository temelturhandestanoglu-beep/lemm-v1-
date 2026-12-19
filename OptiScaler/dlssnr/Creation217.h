#pragma once

// Only the creation calls already observed by OptiScaler. No new detours, allocation,
// thread synchronization waits, logging from a driver callback, or resource references.
#include <array>
#include <atomic>
#include <cstdint>
#ifdef _WIN32
#include <windows.h>
#endif

namespace DlssNr::Creation217
{
using Tick = std::uint64_t;
enum class Api : unsigned
{
    Committed,
    Placed
};

struct Range
{
    std::uintptr_t base = 0, size = 0;
    bool Contains(std::uintptr_t pc) const noexcept { return pc >= base && pc - base < size; }
};
struct Bucket
{
    Tick calls = 0, failed = 0, over = 0, total = 0, start = 0, end = 0;
};
using Snapshot = std::array<Bucket, 6>;
struct Meter
{
    Tick frequency = 0, last = 0;
    Range exe, mod;
    std::atomic_flag busy = ATOMIC_FLAG_INIT;
    std::atomic<unsigned> drops { 0 };
    Snapshot rows {};

    unsigned Classify(std::uintptr_t pc) const noexcept { return exe.Contains(pc) ? 0u : (mod.Contains(pc) ? 1u : 2u); }
    void Add(Api api, std::uintptr_t caller, Tick start, Tick end, bool failed) noexcept
    {
        if (!start || end < start || busy.test_and_set(std::memory_order_acquire))
        {
            drops.fetch_add(1, std::memory_order_relaxed);
            return;
        }
        auto& b = rows[3 * static_cast<unsigned>(api) + Classify(caller)];
        const auto elapsed = end - start;
        ++b.calls;
        b.failed += failed;
        b.over += elapsed > frequency / 500;
        b.total += elapsed;
        if (b.calls == 1 || elapsed > b.end - b.start)
        {
            b.start = start;
            b.end = end;
        }
        busy.clear(std::memory_order_release);
    }
    bool Take(Tick now, Snapshot& out) noexcept
    {
        if (busy.test_and_set(std::memory_order_acquire))
            return false;
        const bool due = now > last && now - last >= frequency * 5;
        if (due)
        {
            out = rows;
            rows = {};
            last = now;
        }
        busy.clear(std::memory_order_release);
        return due;
    }
};

inline Meter meter {};
inline std::atomic<bool> enabled { false };

inline Tick Clock() noexcept
{
#ifdef _WIN32
    LARGE_INTEGER qpc;
    if (QueryPerformanceCounter(&qpc) && qpc.QuadPart > 0)
        return static_cast<Tick>(qpc.QuadPart);
#endif
    return 0;
}

inline Tick Begin() noexcept { return enabled.load(std::memory_order_acquire) ? Clock() : 0; }

inline void End(Api api, const void* caller, Tick start, bool failed) noexcept
{
    if (start)
        meter.Add(api, reinterpret_cast<std::uintptr_t>(caller), start, Clock(), failed);
}

inline void Poll() noexcept
{
#if defined(_WIN32) && defined(LOG_INFO)
    if (!enabled.load(std::memory_order_acquire))
        return;
    Snapshot batch;
    if (!meter.Take(Clock(), batch))
        return;
    const auto drops = meter.drops.load(std::memory_order_relaxed);
    const char* const origins[] = { "exe", "mod", "other" };
    try
    {
        for (unsigned i = 0; i < batch.size(); ++i)
        {
            const auto& row = batch[i];
            if (row.calls)
                LOG_INFO("LemmyCreate217 pid={} api={} origin={} n={} failed={} over2ms={} ticks={} peak_start={} "
                         "peak_end={} qpc_freq={} dropped_total={}",
                         GetCurrentProcessId(), i < 3 ? "committed" : "placed", origins[i % 3], row.calls, row.failed,
                         row.over, row.total, row.start, row.end, meter.frequency, drops);
        }
    }
    catch (...)
    {
        meter.drops.fetch_add(1, std::memory_order_relaxed);
    }
#endif
}
} // namespace DlssNr::Creation217
