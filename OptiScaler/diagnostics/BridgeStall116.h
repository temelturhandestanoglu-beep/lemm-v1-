#pragma once
// Lemmylevni 1.1.6 G4: D3D11 -> D3D12 bridge state for the STALL line, and why the D3D11 copy failed.
// Diagnostics only. The bridge's present thread writes these atomics; the STALL watchdog only reads them and never
// touches the swapchain object. Step names are the bridge's string literals (static storage).
#include <atomic>
#include <cstdint>
#include <format>
#include <string>
#include <string_view>

namespace Lemmylevni::BridgeStall
{
enum class CopyFailure : std::uint8_t
{
    None,
    NoSharedCopy,   // no shadow texture for the current fake back buffer
    NoDevice,       // D3D11 context, real swapchain or copy fence missing
    CopyPoisoned,   // the copy timeline is quarantined after an unconfirmed submission
    SourceBusy,     // D3D12 still reads the shadow texture and the frame's wait budget ran out
    GetBuffer,      // the real D3D11 back buffer could not be taken
};

constexpr std::string_view CopyFailureName(CopyFailure reason)
{
    switch (reason)
    {
    case CopyFailure::None: return "None";
    case CopyFailure::NoSharedCopy: return "NoSharedCopy";
    case CopyFailure::NoDevice: return "NoDevice";
    case CopyFailure::CopyPoisoned: return "CopyPoisoned";
    case CopyFailure::SourceBusy: return "SourceBusy";
    case CopyFailure::GetBuffer: return "GetBuffer";
    }
    return "Unknown";
}

inline constexpr std::string_view CopyStep = "D3D11 copy";

// Why this thread's last D3D11 copy returned false. Written and read on the bridge's present thread.
inline thread_local CopyFailure copyFailure = CopyFailure::None;
// Returns false so a failing branch can be written as `return CopyFailed(reason);`.
inline bool CopyFailed(CopyFailure reason) noexcept
{
    copyFailure = reason;
    return false;
}

inline std::atomic<std::uint32_t> bridges { 0 }, fallbacks { 0 };
inline std::atomic<const char*> lastStep { nullptr };
inline std::atomic<CopyFailure> lastCopy { CopyFailure::None };
inline std::atomic<bool> copyPoisoned { false };

inline void BridgeCreated() noexcept { bridges.fetch_add(1, std::memory_order_acq_rel); }
inline void BridgeDestroyed() noexcept
{
    auto value = bridges.load(std::memory_order_acquire);
    while (value && !bridges.compare_exchange_weak(value, value - 1, std::memory_order_acq_rel))
    {
    }
}

// From _BridgeFailure: publish the snapshot, return the step text for its log line.
inline std::string Failed(const char* step, std::uint32_t consecutive, bool poisoned)
{
    const std::string_view name = step ? std::string_view(step) : std::string_view("unknown");
    const auto copy = name == CopyStep ? copyFailure : CopyFailure::None;
    lastStep.store(step, std::memory_order_release);
    lastCopy.store(copy, std::memory_order_release);
    fallbacks.store(consecutive, std::memory_order_release);
    copyPoisoned.store(poisoned, std::memory_order_release);
    return copy == CopyFailure::None ? std::string(name) : std::format("{} ({})", name, CopyFailureName(copy));
}

// From a visible present that succeeded on the bridge.
inline void Succeeded(bool poisoned) noexcept
{
    fallbacks.store(0, std::memory_order_release);
    copyPoisoned.store(poisoned, std::memory_order_release);
}

// " bridgeFallbacks=N lastBridgeStep=<step> copyPoisoned=0|1", or nothing when no D3D11 bridge exists.
inline std::string Suffix()
{
    if (!bridges.load(std::memory_order_acquire))
        return {};
    const char* step = lastStep.load(std::memory_order_acquire);
    const auto copy = lastCopy.load(std::memory_order_acquire);
    std::string stepText = step ? std::string(step) : std::string("none");
    if (copy != CopyFailure::None)
        stepText += std::format(" ({})", CopyFailureName(copy));
    return std::format(" bridgeFallbacks={} lastBridgeStep={} copyPoisoned={}", fallbacks.load(std::memory_order_acquire),
                       stepText, copyPoisoned.load(std::memory_order_acquire) ? 1 : 0);
}
} // namespace Lemmylevni::BridgeStall
