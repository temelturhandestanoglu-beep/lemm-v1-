#pragma once
#include <array>
#include <cmath>
#include <cstdint>

namespace DlssNr
{
// Optional diagnostics on the existing four-slot Vulkan query ring. After
// record number N, nr_runtime.cpp advances timing_slot and reads the next
// slot, which belongs to N-3. The protocol is checked by olcum217.py.
// Each completed submission owns its original interval of timed record IDs.
// Never use a changed sample id alone as evidence of the owning job.
struct JobTimes217
{
    static constexpr unsigned Slots = 4;
    enum Mode : unsigned
    {
        Single,
        Pair,
        Interleaved,
        Spatial,
        Modes
    };
    struct Group
    {
        std::uint64_t submitted = 0, complete = 0, calls = 0;
        double sum = 0;
    };
    struct Pending
    {
        std::uint64_t first = 0, fence = 0;
        unsigned group = 0, count = 0, got = 0;
        double sum = 0;
    };
    std::array<Group, 2 * Modes> groups {};
    std::array<Pending, Slots> pending {};
    unsigned prior = Modes;
    unsigned observed = 0;
    std::uint64_t start = 0, previous = 0, sample = 0, completed = 0;

    void Begin(std::uint64_t timed, std::uint64_t id, std::uint64_t finished) noexcept
    {
        start = previous = timed;
        observed = 0;
        sample = id;
        completed = finished;
    }

    // Called once per actual network invocation, not once per displayed frame.
    void Observe(std::uint64_t timed, std::uint64_t id, float ms) noexcept
    {
        ++observed;
        const bool fresh = timed == previous + 1 && timed > Slots && id && id != sample;
        previous = timed;
        sample = id;
        if (!fresh || !(ms > 0) || !std::isfinite(ms) || completed == UINT64_MAX)
            return;
        const auto record = timed - (Slots - 1);
        for (auto& job : pending)
        {
            // Incomplete pairs expire naturally. A late, duplicate, stale or
            // skipped query cannot be backfilled by a different recording.
            if (job.got >= job.count || job.first + job.got != record || completed < job.fence)
                continue;
            job.sum += ms;
            if (++job.got == job.count)
            {
                auto& group = groups[job.group];
                group.sum += job.sum;
                ++group.complete;
                group.calls += job.count;
            }
            break;
        }
    }

    // Only after vkQueueSubmit succeeds. Path 4 (reuse, including split
    // command lists), unknown modes and partially timed jobs are excluded.
    void Submitted(std::uint64_t finished, unsigned path, bool legacy, unsigned passes, bool reset) noexcept
    {
        const auto count = previous - start;
        unsigned mode = Modes;
        if (path == 1 && legacy && (passes == 1 || passes == 2) && count == passes)
            mode = passes == 1 ? Single : Pair;
        else if (path == 2 && (count == 1 || count == 2))
            mode = Interleaved;
        else if (path == 3 && count == 1)
            mode = Spatial;
        const bool transition = reset || mode != prior || (mode == Interleaved && count == 2);
        prior = mode;
        if (!finished || mode == Modes || count != observed)
            return;
        const unsigned index = mode + (transition ? Modes : 0u);
        ++groups[index].submitted;
        pending[start % Slots] = { start + 1, finished, index, static_cast<unsigned>(count), 0, 0 };
    }
};
} // namespace DlssNr
