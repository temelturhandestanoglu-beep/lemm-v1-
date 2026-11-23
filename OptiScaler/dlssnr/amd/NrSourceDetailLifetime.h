#pragma once
#include <bit>
#include <cstdint>

namespace AmdPreSr::NrSourceDetail
{
// Inspect the IEEE exponent explicitly: production builds may use fast-math.
inline bool ValidStrength(float strength)
{
    return (std::bit_cast<std::uint32_t>(strength) & 0x7f800000u) != 0x7f800000u &&
           strength > 0.f && strength <= 1.f;
}
inline bool Eligible(bool enabled, float strength, bool nativeDx12, bool knownSdr,
                     bool colourSpaceValid, bool colourSpaceSdr)
{
    return enabled && ValidStrength(strength) && nativeDx12 &&
           (knownSdr || (colourSpaceValid && colourSpaceSdr)) && (!colourSpaceValid || colourSpaceSdr);
}

// Owned Present uses only this frame's source transfer decision. The legacy
// six-argument overload remains for separate pre-SR callers.
inline bool Eligible(bool enabled, float strength, bool supported, bool sourceSdr)
{
    return enabled && ValidStrength(strength) && supported && sourceSdr;
}

// Identity is captured from the prepared runtime job. Later settings/model/resize
// changes never relabel an executable recording. No previous image is sampled.
struct FrameIdentity
{
    std::uintptr_t context = 0;
    std::uint64_t contextGeneration = 0, modelGeneration = 0, settingsGeneration = 0, frame = 0;
    bool operator==(const FrameIdentity&) const = default;
    bool Valid(std::uintptr_t owner) const
    {
        return owner && context == owner && contextGeneration && modelGeneration && settingsGeneration && frame;
    }
};

// The owned Present consumer list must be reset AND its last real queue Signal
// completed before resources/descriptors may be reused. An unsubmitted recording
// is discarded only by a successful native Reset. Submission uncertainty is
// sticky; frame counts, event wakes and device-removal sentinels are not proof.
struct Lease
{
    FrameIdentity identity{};
    std::uintptr_t recording = 0, queue = 0, fence = 0;
    std::uint64_t target = 0;
    bool recorded = false, reset = false, submissionPossible = false, poisoned = false;

    bool CanReuse(std::uint64_t completed) const
    {
        if (poisoned || submissionPossible) return false;
        if (!recorded) return true;
        return reset && (!target || (completed != UINT64_MAX && completed >= target));
    }
    bool Record(std::uintptr_t owner, std::uintptr_t list, const FrameIdentity& stamp, std::uint64_t completed)
    {
        if (!list || !stamp.Valid(owner) || !CanReuse(completed)) return false;
        *this = {};
        recorded = true;
        recording = list;
        identity = stamp;
        return true;
    }
    void Reset(std::uintptr_t owner, std::uintptr_t list, bool succeeded)
    {
        if (recorded && identity.context == owner && recording == list && succeeded) reset = true;
    }
    // Only the owner may call this after proving that its native list was
    // never forwarded. A completed/submitted Signal can never be erased here.
    bool DiscardUnsubmitted(std::uintptr_t owner, std::uintptr_t list)
    {
        if(!recorded || identity.context!=owner || recording!=list || target) return false;
        *this={};
        return true;
    }
    void Poison() { poisoned = true; }
    bool BeginSubmit(std::uintptr_t owner, std::uintptr_t list, std::uintptr_t actualQueue,
                     std::uintptr_t actualFence)
    {
        if (poisoned || !recorded || reset || submissionPossible || identity.context != owner ||
            recording != list || !actualQueue || !actualFence ||
            (queue && queue != actualQueue) || (fence && fence != actualFence))
        {
            Poison();
            return false;
        }
        queue = actualQueue;
        fence = actualFence;
        submissionPossible = true;
        return true;
    }
    bool Signal(std::uintptr_t owner, std::uintptr_t actualQueue, std::uintptr_t actualFence,
                std::uint64_t value, bool succeeded)
    {
        if (poisoned || !submissionPossible || identity.context != owner || queue != actualQueue ||
            fence != actualFence || !succeeded || !value || value == UINT64_MAX || value <= target)
        {
            Poison();
            return false;
        }
        target = value;
        submissionPossible = false;
        return true;
    }
};
} // namespace AmdPreSr::NrSourceDetail
