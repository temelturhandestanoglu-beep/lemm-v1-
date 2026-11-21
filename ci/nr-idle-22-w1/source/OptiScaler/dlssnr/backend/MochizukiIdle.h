#pragma once
#include "mochizuki_runtime/MochizukiNrControls.h"
#include <atomic>
#include <cstdint>

namespace DlssNr::Idle {
enum class Route { PreSr, FinalImage };
enum class State { NoSession, Warm, Grace, Pending, Released, Reloading, Retained, Unsupported, OptedOut };
enum class Reason : int32_t { None, Job, Builder, Queue, Vulkan, Device, Untracked, Worker, Runtime };
struct Snapshot {
    State state = State::NoSession;
    Reason reason = Reason::None;
    uint64_t since = 0, releases = 0, owner = 0;
};
struct Policy {
    // Bits 0/1 are enabled and release-on-idle. While enabled the timestamp
    // is the last enable transition; while disabled it starts the idle grace.
    uint64_t word = 3;
    bool Enabled() const { return (word & 1) != 0; }
    bool AutoRelease() const { return (word & 2) != 0; }
    uint64_t Since() const { return word >> 2; }
    void Set(bool enabled, bool release, uint64_t now) {
        const uint64_t flags = unsigned(enabled) | (unsigned(release) << 1);
        if ((word & 3) != flags) {
            const auto since = enabled && Enabled() ? Since() : now;
            word = (since << 2) | flags;
        }
    }
    bool Due(uint64_t now) const {
        return !Enabled() && AutoRelease() && now >= Since() && now - Since() >= 10000;
    }
};
inline bool Supported(uint32_t features, bool exported) {
    return (features & MOCHIZUKI_NR_FEATURE_IDLE_RELEASE) && exported;
}
inline bool FenceComplete(uint64_t completed, uint64_t required) {
    return completed != UINT64_MAX && completed >= required;
}
template<class Queues, class CheckQueue, class CheckVk, class Healthy, class Release>
Reason ProveAndRelease(bool builderReady, bool tracked, const Queues& queues, CheckQueue checkQueue,
                      CheckVk checkVk, Healthy healthy, Release release) {
    if (!healthy()) return Reason::Device;
    if (!tracked) return Reason::Untracked;
    if (!builderReady) return Reason::Builder;
    for (auto queue : queues)
        if (!checkQueue(queue)) return healthy() ? Reason::Queue : Reason::Device;
    if (!checkVk()) return healthy() ? Reason::Vulkan : Reason::Device;
    if (!healthy()) return Reason::Device;
    release();
    return Reason::None;
}
inline constinit std::atomic<bool> processTerminating{false};
void Publish(bool enabled, bool release);
bool TrySnapshot(Route route, Snapshot& out);
}
