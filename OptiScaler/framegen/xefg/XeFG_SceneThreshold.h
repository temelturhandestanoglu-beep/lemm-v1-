#pragma once

#include <atomic>
#include <bit>
#include <cstdint>

namespace XeFGScene
{
enum class Status { Automatic, Applied, Unsupported, Rejected };

struct Snapshot
{
    Status status = Status::Automatic;
    float value = 0.0f; // Requested value, ignored in Automatic. Only Applied confirms an SDK override.
};

// One active XeFG swapchain. The menu can read its result without touching the context or DLL.
inline std::atomic<Snapshot> current { Snapshot {} };

inline Snapshot Current() noexcept { return current.load(std::memory_order_relaxed); }
inline void Publish(Snapshot state = {}) noexcept { current.store(state, std::memory_order_relaxed); }

inline constexpr bool Valid(float value) noexcept
{
    // IEEE 754 [0,1] including negative zero. Also reject NaN and infinity under /fp:fast.
    const auto bits = std::bit_cast<std::uint32_t>(value);
    return bits <= 0x3f800000u || bits == 0x80000000u;
}
} // namespace XeFGScene
