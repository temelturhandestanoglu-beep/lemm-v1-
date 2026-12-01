#pragma once
#include <atomic>
#include <cstdint>

namespace Lemmylevni::XeFgFallback116
{
// The SDK error belongs to the current factory call. Session publication is
// independent of that thread and of the lifetime of a failed provider object.
inline thread_local std::int32_t attemptError = 0;
inline std::atomic<bool> failed { false };
inline std::atomic<bool> notificationPending { false };

inline void BeginAttempt(std::int32_t fallbackError) { attemptError = fallbackError; }
inline void RecordError(std::int32_t error) { attemptError = error; }
inline std::int32_t Error() { return attemptError; }

inline bool MarkFailed()
{
    if (failed.exchange(true, std::memory_order_acq_rel)) return false;
    notificationPending.store(true, std::memory_order_release);
    return true;
}

inline bool Failed() { return failed.load(std::memory_order_acquire); }
inline bool TakeNotification() { return notificationPending.exchange(false, std::memory_order_acq_rel); }
}
