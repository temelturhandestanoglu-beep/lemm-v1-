#pragma once
#include <array>
#include <atomic>
#include <cstdint>

namespace LemmyAmd22
{
// Private ABI shared with tools/amd-mfg/mfg_stats222.h. Events have separate clocks:
// requests/queueing on the dispatch thread, DXGI returns on the presenter thread.
enum Field222 : unsigned
{
    Groups,
    RequestedGen,
    QueuedGen,
    DispatchFailed,
    PairedOk,
    FirstOk,
    ExtraOk,
    Failed,
    Occluded,
    OtherStatus,
    Skipped,
    ProxyOk,
    ProxyNotOk,
    ProxyTicks,
    ProxyTimed,
    SingleOk,
    Count222
};

using Read222 = unsigned (*)(uint64_t*, unsigned);
using Counts222 = std::array<uint64_t, Count222>;
enum class Sample222
{
    Start,
    Periodic,
    End
};

struct Report222
{
    Counts222 delta {};
    uint64_t elapsedMs = 0;
    uint64_t Originals() const { return delta[PairedOk] + delta[SingleOk]; }
    uint64_t Generated() const { return delta[FirstOk] + delta[ExtraOk]; }
    double Rate(uint64_t count) const { return elapsedMs ? 1000.0 * count / elapsedMs : 0.0; }
    double ProxyMs(uint64_t frequency) const
    {
        return frequency && delta[ProxyTimed] ? 1000.0 * delta[ProxyTicks] / frequency / delta[ProxyTimed] : 0.0;
    }
};

class Window222
{
    std::atomic_flag busy = ATOMIC_FLAG_INIT;
    std::atomic<uint64_t> next { 0 };
    Counts222 previous {};
    uint64_t since = 0;
    bool valid = false;

  public:
    bool Due(uint64_t now, Sample222 phase) const
    {
        return phase != Sample222::Periodic || now >= next.load(std::memory_order_relaxed);
    }

    bool Poll(Read222 read, uint64_t now, Sample222 phase, Report222& report)
    {
        if (!read || !Due(now, phase) || busy.test_and_set(std::memory_order_acquire))
            return false;
        struct Unlock
        {
            std::atomic_flag& flag;
            ~Unlock() { flag.clear(std::memory_order_release); }
        } unlock { busy };
        if (!Due(now, phase))
            return false;

        Counts222 current {};
        if (read(current.data(), Count222) != Count222)
        {
            if (phase != Sample222::Periodic)
                valid = false;
            next.store(now + 100, std::memory_order_relaxed);
            return false;
        }

        bool publish = valid && phase != Sample222::Start && now > since;
        report.elapsedMs = publish ? now - since : 0;
        for (unsigned i = 0; i < Count222; ++i)
        {
            if (current[i] < previous[i])
                publish = false;
            report.delta[i] = current[i] - previous[i];
        }
        previous = current;
        since = now;
        valid = phase != Sample222::End;
        next.store(valid ? now + 5000 : 0, std::memory_order_relaxed);
        return publish;
    }
};
} // namespace LemmyAmd22
