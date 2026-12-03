#pragma once

#include <algorithm>
#include <cstdint>

// 1.1.7.2: recovery after a failed XeFG SetEnabled on the admission path.
//
// Until 1.1.7.1 one failed SetEnabled while suppressing or re-arming admission
// (a frame without guides, Dynamic MFG 1X) set _admissionFailed and
// _interpolationFailed. Both were cleared only by a new swapchain, so XeMFG
// stayed off for the rest of the session (or until Alt+Enter / a resolution
// change) while the menu still showed frame generation on.
//
// Recovery never re-enables directly from an uncertain state: it first asks for
// an acknowledged Off (the SDK's own safe base for real-only presents), then the
// ordinary FG-change path pauses and activates again. Failures that cannot be
// cured by an Off/On (device, memory, unsupported, invalid context, library)
// are not retried. Attempts back off and are limited per swapchain.
namespace xefg::AdmissionRecovery
{
// xefg_swapchain_result_t values (external/xess/inc/xess_fg/xefg_swapchain.h).
enum Result : int
{
    Success = 0,
    Uninitialized = -3,
    OperationInProgress = -9,
    MismatchInputResources = -12,
    IncorrectInputResources = -14,
    HresultFailure = -17,
    DxgiInvalidCall = -18,
};

constexpr bool Recoverable(int result)
{
    switch (result)
    {
    case Uninitialized:
    case OperationInProgress:
    case MismatchInputResources:
    case IncorrectInputResources:
    case HresultFailure:
    case DxgiInvalidCall:
        return true;
    default:
        return false;
    }
}

constexpr unsigned MaxAttempts = 8;

// 30, 60, 120, 240 then 480 frames between attempts.
constexpr std::uint64_t Backoff(unsigned attempt) { return std::uint64_t(30) << (std::min)(attempt, 4u); }

constexpr bool Due(std::uint64_t frame, std::uint64_t failedAt, unsigned attempts)
{
    return attempts < MaxAttempts && frame >= failedAt + Backoff(attempts);
}

// Per SDK swapchain context: a new context starts with a clean record.
struct Tracker
{
    std::uint64_t context = 0, failedAt = 0;
    unsigned attempts = 0;
    int result = Success;
    bool recoverable = false, countChangeBlocked = false;
    void Follow(std::uint64_t generation)
    {
        if (generation != context)
            *this = Tracker { generation };
    }
    void Failed(int code, std::uint64_t frame)
    {
        result = code;
        failedAt = frame;
        recoverable = Recoverable(code) && !countChangeBlocked;
    }
    void BlockCountChange() { countChangeBlocked = true; recoverable = false; }
    void Attempted() { ++attempts; }
    bool Retryable() const { return recoverable && attempts < MaxAttempts; }
    bool Due(std::uint64_t frame) const
    {
        return recoverable && !countChangeBlocked && AdmissionRecovery::Due(frame, failedAt, attempts);
    }
};
} // namespace xefg::AdmissionRecovery
