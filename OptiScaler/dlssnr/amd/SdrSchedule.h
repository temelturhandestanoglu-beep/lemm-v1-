// GPL-3.0. Lemmylevni 2.1.4: when the passive colour measurement (PassiveSdr.h) takes its next sample.
#pragma once
#include <cstdint>

namespace LemmySdr
{
struct Schedule
{
    // The first sample 15 s after NR starts, then one every 30 s of NR frames.
    static constexpr uint64_t kFirstMs = 15000, kIntervalMs = 30000;

    bool enabled = false;
    uint64_t deadline = 0;
    bool pending = false;

    void Start(uint64_t now)
    {
        enabled = true;
        pending = false;
        deadline = now + kFirstMs;
    }

    bool Due(uint64_t now, bool valid) const { return enabled && valid && !pending && now >= deadline; }

    // A sample went into a command list: nothing new until it is read, and the next one an interval later.
    void Recorded(uint64_t now)
    {
        pending = true;
        deadline = now + kIntervalMs;
    }

    // The frame could not be sampled (a format or size the meter does not read): try again an interval later.
    void Skipped(uint64_t now) { deadline = now + kIntervalMs; }
};
} // namespace LemmySdr
