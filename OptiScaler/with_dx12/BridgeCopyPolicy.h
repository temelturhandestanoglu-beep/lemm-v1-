#pragma once
#include <cstdint>
#include <cstddef>
#include <limits>

// The callbacks are the real fence read and bounded Win32 event wait. Keeping
// the decisions here makes the allocator/source lifetime rules executable on
// non-Windows builders without replacing the production scheduling algorithm.
namespace BridgeCopy {
constexpr size_t InvalidSlot = static_cast<size_t>(-1);
constexpr uint32_t PresentWaitBudgetMs = 5;
inline uint32_t RemainingBudget(uint64_t started, uint64_t now)
{
    return now < started || now - started >= PresentWaitBudgetMs
               ? 0 : PresentWaitBudgetMs - static_cast<uint32_t>(now - started);
}

template<class A, class L, class V, class Read, class Wait>
size_t AcquireAllocator(const A& allocators, const L& lists, const V& submitted,
                        size_t preferred, bool poisoned, uint32_t budget, Read read, Wait wait)
{
    const auto count = allocators.size();
    if (poisoned || !count || lists.size() != count || submitted.size() != count)
        return InvalidSlot;
    const auto completed = read();
    if (completed == UINT64_MAX) return InvalidSlot;
    size_t oldest = InvalidSlot;
    for (size_t offset = 0; offset < count; ++offset)
    {
        const auto slot = (preferred % count + offset) % count;
        if (!allocators[slot] || !lists[slot]) continue;
        const auto target = submitted[slot];
        if (target == UINT64_MAX) continue; // reserved, never a submission
        if (!target || completed >= target) return slot;
        if (oldest == InvalidSlot || target < submitted[oldest]) oldest = slot;
    }
    if (oldest == InvalidSlot || !budget || !wait(submitted[oldest], budget)) return InvalidSlot;
    const auto after = read();
    return after != UINT64_MAX && after >= submitted[oldest] ? oldest : InvalidSlot;
}

template<class V, class Read, class Wait>
bool SourceWritable(const V& reads, size_t source, bool poisoned, uint32_t budget, Read read, Wait wait)
{
    if (poisoned || source >= reads.size() || reads[source] == UINT64_MAX) return false;
    const auto completed = read();
    if (completed == UINT64_MAX) return false;
    if (!reads[source] || completed >= reads[source]) return true;
    if (!budget || !wait(reads[source], budget)) return false;
    const auto after = read();
    return after != UINT64_MAX && after >= reads[source];
}

// Dedicated copy queue/fence contract: every fence writer uses the same queue
// and monotonically increasing serial, which is never reset while reusing the
// fence. Except for UINT64_MAX device removal, completion cannot exceed that
// submitted serial. Recover relies on this ownership when choosing ++serial.
class Timeline {
    bool poisoned = false;
    uint64_t recoveryTarget = 0;
  public:
    bool Poisoned() const { return poisoned; }
    template<class Read> bool Proven(Read read)
    {
        if (!poisoned) return true;
        if (!recoveryTarget) return false;
        const auto completed = read();
        if (completed == UINT64_MAX || completed < recoveryTarget) return false;
        poisoned = false;
        recoveryTarget = 0;
        return true;
    }
    template<class V, class Serial, class Signal>
    bool Submitted(V& sourceReads, V& allocatorReads, size_t source, size_t allocator,
                   Serial& serial, Signal signal)
    {
        // The caller has checked all bounds and serial exhaustion before Execute.
        const auto target = ++serial;
        sourceReads[source] = target;
        allocatorReads[allocator] = target;
        poisoned = true; // Execute already happened; a failed Signal is not unused memory.
        recoveryTarget = 0;
        if (!signal(target)) return false;
        poisoned = false;
        return true;
    }
    template<class Serial, class Signal, class Read>
    bool Recover(Serial& serial, Signal signal, Read read)
    {
        if (Proven(read)) return true;
        if (recoveryTarget || serial >= UINT64_MAX - 1 || read() == UINT64_MAX) return false;
        // A new marker on the SAME copy queue covers the unconfirmed Execute.
        // Only observing this successfully signalled marker can restore reuse.
        const auto target = ++serial;
        if (!signal(target)) return false;
        recoveryTarget = target;
        return Proven(read);
    }
};

// Attempts are time-bounded, one per eligible Present, with no sleep/catch-up
// loop. Success is a visible Present, never the hidden swapchain's receipt.
class Recovery {
    uint64_t next = 0;
    unsigned failures = 0;
  public:
    bool Ready(uint64_t now) const { return !failures || (next != UINT64_MAX && now >= next); }
    bool Fail(uint64_t now)
    {
        constexpr uint64_t delays[] = {500, 1000, 2000, 4000, 8000};
        const auto delay = delays[failures < 5 ? failures : 4];
        if (failures < 5) ++failures;
        next = now > UINT64_MAX - delay ? UINT64_MAX : now + delay;
        return true; // only an attempted failure is logged, never a cooldown frame
    }
    void Succeeded() { failures = 0; next = 0; }
};
}
