#pragma once
#include <atomic>
#include <cstdint>

namespace dlssnr::crashsnap
{
// A fixed, single-use snapshot. Stop shares the same atomic word as the phase so
// a handler cannot claim new work after stop has won. Capturing/Writing never
// authorizes teardown; a timeout at the caller does not change ownership.
template<class Snapshot> class SnapshotHandoff
{
    enum Phase : std::uint32_t { Dormant, Starting, Armed, Capturing, Queued, Writing, Finished, Failed };
    static constexpr std::uint32_t Stop = 0x100;
    std::atomic<std::uint32_t> state_ { Dormant };
    Snapshot snapshot_ {};

    void Finish(Phase phase) noexcept
    {
        auto observed = state_.load(std::memory_order_relaxed);
        while (!state_.compare_exchange_strong(observed, phase | (observed & Stop),
                                               std::memory_order_release, std::memory_order_relaxed)) {}
        // Only RequestStop can race a phase owner, and its bit changes once.
    }

public:
    static_assert(std::atomic<std::uint32_t>::is_always_lock_free,
                  "The exception handoff must not take a runtime lock");
    enum class CaptureResult { Ignored, Queued, Discarded };

    bool BeginInitialization() noexcept
    {
        std::uint32_t expected = Dormant;
        return state_.compare_exchange_strong(expected, Starting, std::memory_order_acq_rel);
    }

    bool Arm() noexcept
    {
        std::uint32_t expected = Starting;
        return state_.compare_exchange_strong(expected, Armed, std::memory_order_release,
                                             std::memory_order_relaxed);
    }

    void FailInitialization() noexcept { Finish(Failed); }
    void RequestStop() noexcept { state_.fetch_or(Stop, std::memory_order_acq_rel); }

    template<class Capture> CaptureResult TryCapture(Capture&& capture) noexcept
    {
        std::uint32_t expected = Armed;
        if (!state_.compare_exchange_strong(expected, Capturing, std::memory_order_acquire,
                                            std::memory_order_relaxed))
            return CaptureResult::Ignored;

        const bool valid = capture(snapshot_);
        auto observed = state_.load(std::memory_order_relaxed);
        for (;;)
        {
            const auto phase = valid && !(observed & Stop) ? Queued : Finished;
            if (state_.compare_exchange_strong(observed, phase | (observed & Stop),
                                               std::memory_order_release, std::memory_order_relaxed))
                return phase == Queued ? CaptureResult::Queued : CaptureResult::Discarded;
            // RequestStop is the only competing writer during capture. At most
            // one retry is needed; no waiting for a crashed thread or worker.
        }
    }

    template<class Write> bool TryWrite(Write&& write) noexcept
    {
        std::uint32_t expected = Queued;
        if (!state_.compare_exchange_strong(expected, Writing, std::memory_order_acquire,
                                            std::memory_order_relaxed))
            return false;
        write(snapshot_);
        Finish(Finished);
        return true;
    }

    bool ShouldExit() const noexcept
    {
        const auto state = state_.load(std::memory_order_acquire);
        const auto phase = state & ~Stop;
        return phase == Finished || phase == Failed ||
               ((state & Stop) && phase != Capturing && phase != Writing);
    }
};
}
