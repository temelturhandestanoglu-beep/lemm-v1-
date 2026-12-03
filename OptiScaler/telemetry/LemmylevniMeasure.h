#pragma once
#include <array>
#include <atomic>
#include <cstdint>
#include <mutex>
#include <string>
#include <vector>
namespace Lemmylevni::Measure {
enum class Counter : unsigned { NrQueueBusy, NrCapSkip, NrTimedOut, F5CutReady, F5CutLate,
    F5Pending, F5Delayed, F5Withheld, Stall, F5AutoFfx, GlInputWait, GlInputLate,
    XefgAdmissionFailed, XefgAdmissionRecovered, AnrGuidePause, GuideGapReset, Count };
inline std::array<std::atomic<std::uint64_t>, static_cast<std::size_t>(Counter::Count)> Totals{};
inline void Count(Counter c, std::uint64_t n = 1) {
    Totals[static_cast<std::size_t>(c)].fetch_add(n, std::memory_order_relaxed); }
inline std::atomic<bool> Active{false};
// Start/Present/Finish are implemented in LemmylevniMeasure.cpp.
void Start(double nowMs);          // menu thread; no-op if Active
void Present(double nowMs);        // MenuCommon::Present; one atomic load when inactive
void RecordFgGpuNeural(double sampleAtMs, double durationMs); // completed DX9-host NR timing
std::string LastSummary();         // last finished summary text, empty if none
}
