#pragma once
#include <array>
#include <bit>
#include <cstdint>

namespace Lemmylevni::Telemetry
{
inline bool TimingFinite(double value)
{
    return (std::bit_cast<std::uint64_t>(value) & 0x7ff0000000000000ull) != 0x7ff0000000000000ull;
}
struct StageRange
{
    std::uintptr_t begin = 0, end = 0;
    bool beginDiscarded = false, endDiscarded = false;
};
struct SubmissionPlan
{
    bool safe = false;
    unsigned samples = 0;
};
inline bool HasRecordedWork(const std::array<StageRange, 2>& ranges)
{
    for (const auto& r : ranges) if (r.begin || r.end) return true;
    return false;
}
inline bool AnyDiscarded(const std::array<StageRange, 2>& ranges)
{
    for (const auto& r : ranges) if (r.beginDiscarded || r.endDiscarded) return true;
    return false;
}
inline void MarkDiscarded(std::array<StageRange, 2>& ranges, std::uintptr_t list, bool succeeded)
{
    if (!list || !succeeded) return;
    for (auto& r : ranges)
    {
        if (r.begin == list) r.beginDiscarded = true;
        if (r.end == list) r.endDiscarded = true;
    }
}
inline bool AllDiscarded(const std::array<StageRange, 2>& ranges)
{
    for (const auto& r : ranges)
        if ((r.begin && !r.beginDiscarded) || (r.end && !r.endDiscarded)) return false;
    return true;
}
// A partial BEGIN has no duration, but still needs an actual submission fence.
inline SubmissionPlan ValidateSubmission(const std::array<StageRange, 2>& ranges,
                                         const std::uintptr_t* lists, unsigned count)
{
    SubmissionPlan result;
    if (!lists || !count || count > 64 || !HasRecordedWork(ranges) || AnyDiscarded(ranges)) return result;
    auto index = [&](std::uintptr_t id)
    {
        int at = -1;
        for (unsigned i = 0; i < count; ++i)
            if (lists[i] == id) {if (at != -1) return -1; at = int(i);}
        return at;
    };
    for (unsigned stage = 0; stage < ranges.size(); ++stage)
    {
        const auto& r = ranges[stage];
        if (!r.begin) {if (r.end) return {}; continue;}
        const int begin = index(r.begin);
        if (begin < 0) return {};
        if (!r.end) continue;
        const int end = index(r.end);
        if (end < begin) return {};
        result.samples |= 1u << stage;
    }
    result.safe = true;
    return result;
}
} // namespace Lemmylevni::Telemetry
