#pragma once
#include <nvsdk_ngx.h>
#include <atomic>
#include <optional>

// The pinned Daniel host has process-long state. A native Evaluate failure is
// terminal for interpolation until process restart, even if an in-flight call
// later returns success. Publishing never enters Streamline or takes a provider
// lock; the owning presenter applies eOff at its next public Present boundary.
namespace DanielEvaluationHealth
{
inline std::atomic<unsigned> firstFailure { 0 };
inline std::atomic<bool> acceptedEvaluation { false };

inline void Observe(NVSDK_NGX_Result result)
{
    if (result == NVSDK_NGX_Result_Success)
        acceptedEvaluation.store(true, std::memory_order_release);
    else
    {
        unsigned empty = 0;
        firstFailure.compare_exchange_strong(empty, static_cast<unsigned>(result),
                                             std::memory_order_release, std::memory_order_relaxed);
    }
}

inline std::optional<NVSDK_NGX_Result> FirstFailure()
{
    const auto result = firstFailure.load(std::memory_order_acquire);
    return result ? std::optional { static_cast<NVSDK_NGX_Result>(result) } : std::nullopt;
}

// An accepted API call is only a prerequisite for reading the SDK's presented
// group counter. It is not proof of a generated GPU frame or physical scanout.
inline bool HasAcceptedEvaluation()
{
    return acceptedEvaluation.load(std::memory_order_acquire) && !FirstFailure();
}
}
