#pragma once
#include <cstdint>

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
    { return cookie && apiAccepted && sourceSubstituted && copyRecorded && !mustDiscard; }
};
} // namespace DlssNr::Backend
