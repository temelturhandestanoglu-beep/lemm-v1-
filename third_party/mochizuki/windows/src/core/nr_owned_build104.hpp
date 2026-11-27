#pragma once
// Admission/cancellation ownership for the adapter's asynchronous constructor.
// Synchronous setup submissions, including native constructors, retain their
// entire calling stack until actual GPU completion. The adapter additionally
// keeps one build admission and its module reference for the worker's lifetime.
#include "nr_log.hpp"
#include <vulkan/vulkan.h>
#include <atomic>
#include <chrono>
#include <stdexcept>
#include <thread>
#include <utility>

namespace nr {

// A synchronous setup call cannot unwind resources that an accepted submit still
// references. Native and adapter workers both retain their originating stack;
// only this fence's completion or device loss ends the ownership obligation.
inline void RetainSubmitted104(VkDevice device, VkFence fence, VkResult initial,
                              const std::atomic<bool>* cancelled = nullptr,
                              bool* deviceLost = nullptr) noexcept {
    if (initial == VK_SUCCESS) return;
    VkResult settled = initial;
    if (settled != VK_ERROR_DEVICE_LOST) {
        try { nr::logf("[mochizuki] async build submission returned VkResult=%d; retaining its owner until "
                       "this fence completes or reports device loss (no resubmit)", int(initial)); } catch (...) {}
        bool cancelNoted = false;
        do {
            if (!cancelNoted && (cancelled && cancelled->load())) {
                cancelNoted = true;
                try { nr::logf("[mochizuki] async build cancelled with a pending submission; its resources "
                               "remain owned until the same fence settles"); } catch (...) {}
            }
            settled = vkWaitForFences(device, 1, &fence, VK_TRUE, 250000000ull);
            if (settled != VK_SUCCESS && settled != VK_ERROR_DEVICE_LOST) {
                // A host-memory/driver error may return immediately. It is
                // not completion and must not spin a retained worker.
                try { std::this_thread::sleep_for(std::chrono::milliseconds(10)); } catch (...) {}
            }
        } while (settled != VK_SUCCESS && settled != VK_ERROR_DEVICE_LOST);
    }
    if (settled == VK_ERROR_DEVICE_LOST && deviceLost) *deviceLost = true;
    try { nr::logf("[mochizuki] retained async build fence settled with VkResult=%d; original VkResult=%d "
                   "still fails this build", int(settled), int(initial)); } catch (...) {}
}

class OwnedBuildLease104 {
    bool held_ = false;
    static std::atomic<bool>& Gate() {
        // A detached builder can remain pending until process exit.
        static auto* gate = new std::atomic<bool>(false);
        return *gate;
    }
    explicit OwnedBuildLease104(bool held) noexcept : held_(held) {}
public:
    OwnedBuildLease104() = default;
    OwnedBuildLease104(const OwnedBuildLease104&) = delete;
    OwnedBuildLease104& operator=(const OwnedBuildLease104&) = delete;
    OwnedBuildLease104(OwnedBuildLease104&& other) noexcept : held_(std::exchange(other.held_, false)) {}
    OwnedBuildLease104& operator=(OwnedBuildLease104&& other) noexcept {
        if (this != &other) {
            if (held_) Gate().store(false, std::memory_order_release);
            held_ = std::exchange(other.held_, false);
        }
        return *this;
    }
    ~OwnedBuildLease104() { if (held_) Gate().store(false, std::memory_order_release); }
    explicit operator bool() const noexcept { return held_; }
    static OwnedBuildLease104 TryAcquire() {
        bool empty = false;
        return OwnedBuildLease104(Gate().compare_exchange_strong(empty, true, std::memory_order_acq_rel));
    }
};

class OwnedBuildScope104 {
    inline static thread_local const OwnedBuildScope104* current_ = nullptr;
    const OwnedBuildScope104* previous_;
    const std::atomic<bool>* cancelled_;
    bool* deviceLost_;
public:
    OwnedBuildScope104(const OwnedBuildLease104& lease, const std::atomic<bool>* cancelled,
                       bool* deviceLost)
        : previous_(current_), cancelled_(cancelled), deviceLost_(deviceLost) {
        if (!lease) throw std::invalid_argument("asynchronous build has no admission owner");
        current_ = this;
    }
    ~OwnedBuildScope104() { current_ = previous_; }
    OwnedBuildScope104(const OwnedBuildScope104&) = delete;
    OwnedBuildScope104& operator=(const OwnedBuildScope104&) = delete;
    static const OwnedBuildScope104* Current() noexcept { return current_; }
    bool Cancelled() const noexcept { return cancelled_ && cancelled_->load(); }

    // Called only after a successful submit. Returning permits stack cleanup,
    // never build success after `initial` failed. The caller rethrows `initial`.
    // VK_ERROR_DEVICE_LOST is a resource-in-use termination under Vulkan's
    // Lost Device rules; its contents are not a valid completed result.
    void RetainSubmitted(VkDevice device, VkFence fence, VkResult initial) const noexcept {
        RetainSubmitted104(device, fence, initial, cancelled_, deviceLost_);
    }
};
} // namespace nr
