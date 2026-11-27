#pragma once
#include "nr_gpu_completion.hpp"
#include <map>
#include <tuple>

namespace mochi::native {
enum class ProviderUse { FfxDispatch, FfxUiCopy };
// Configure hands an owned image to a future provider call. It remains executable
// until the exact context/frame dispatch or the provider's internal UI copy is seen.
// Binding establishes a dependency on the actual consumer recording, not an age.
class ProviderHandoffs {
    using Key = std::tuple<ProviderUse, uintptr_t, uint64_t, uintptr_t>;
    mutable std::mutex mutex_;
    std::map<Key, nr::gpu::Ticket> pending_;
    std::vector<nr::gpu::Ticket> consumers_;
    void prune_consumers() {
        consumers_.erase(std::remove_if(consumers_.begin(), consumers_.end(), [](const auto& t) {
            return t->strict_ready();
        }), consumers_.end());
    }
    void keep_consumer(const nr::gpu::Ticket& consumer) {
        prune_consumers();
        if (std::find(consumers_.begin(), consumers_.end(), consumer) == consumers_.end()) consumers_.push_back(consumer);
    }
    static void bind_ticket(const nr::gpu::Ticket& handoff, const nr::gpu::Ticket& consumer) {
        std::scoped_lock lock(handoff->mutex, consumer->mutex);
        handoff->parents.push_back(consumer);
        consumer->children.push_back(handoff);
        handoff->sealed = true;
    }
public:
    nr::gpu::Ticket prepare(ProviderUse use, const void* context, uint64_t frame, const void* resource) {
        if (!context || !resource) return {};
        std::lock_guard lock(mutex_);
        prune_consumers();
        const Key key{use, reinterpret_cast<uintptr_t>(context), frame, reinterpret_cast<uintptr_t>(resource)};
        auto& ticket = pending_[key];
        if (!ticket) { ticket = std::make_shared<nr::gpu::Recording>(); ticket->allow_fallback = false; }
        return ticket;
    }
    size_t dispatch(const void* context, uint64_t frame, const nr::gpu::Ticket& consumer) {
        if (!consumer) return 0;
        std::lock_guard lock(mutex_);
        size_t bound = 0;
        for (auto it = pending_.begin(); it != pending_.end();) {
            const auto& [kind, key, id, resource] = it->first;
            if (kind != ProviderUse::FfxDispatch || key != reinterpret_cast<uintptr_t>(context) || id != frame) { ++it; continue; }
            keep_consumer(consumer);
            bind_ticket(it->second, consumer); it = pending_.erase(it); ++bound;
        }
        return bound;
    }
    size_t copied(const void* resource, const nr::gpu::Ticket& consumer) {
        if (!consumer) return 0;
        std::lock_guard lock(mutex_);
        size_t bound = 0;
        for (auto it = pending_.begin(); it != pending_.end();) {
            if (std::get<0>(it->first) != ProviderUse::FfxUiCopy || std::get<3>(it->first) != reinterpret_cast<uintptr_t>(resource)) {
                ++it; continue;
            }
            keep_consumer(consumer);
            bind_ticket(it->second, consumer); it = pending_.erase(it); ++bound;
        }
        return bound;
    }
    size_t pending() { std::lock_guard lock(mutex_); prune_consumers(); return pending_.size(); }
};
} // namespace mochi::native
