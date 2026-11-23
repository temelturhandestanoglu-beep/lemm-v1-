#pragma once
#include <cstdint>
#include <limits>

namespace DlssNr::Backend
{
// Public transport observations. None of these fields measures neural work,
// model passes, or generated/presented frames.
struct NrFrameReceipt
{
    std::uint64_t cookie = 0, contextGeneration = 0;
    std::uintptr_t listIdentity = 0, queueIdentity = 0;
    std::uint32_t apiResult = 0;
    bool apiAccepted = false, sourceSubstituted = false, copyRecorded = false;
    bool queueSubmitted = false, fenceCompleted = false, mustDiscard = false;
    std::uint64_t fenceValue = 0;

    bool HasPublicOutput() const
    {
        return cookie && contextGeneration && listIdentity && queueIdentity && apiAccepted &&
               sourceSubstituted && copyRecorded && !mustDiscard;
    }
    bool Matches(std::uint64_t frame, std::uint64_t context, std::uintptr_t list, std::uintptr_t queue) const
    {
        return cookie && cookie == frame && contextGeneration == context && listIdentity == list && queueIdentity == queue;
    }
    bool CoveredBy(std::uint64_t completed) const
    {
        return queueSubmitted && fenceValue && completed != std::numeric_limits<std::uint64_t>::max() &&
               completed >= fenceValue;
    }
};
} // namespace DlssNr::Backend
