#pragma once
#include "nr_gpu_completion.hpp"
#include <map>
#include <optional>
#include <tuple>

namespace mochi::native {
// A native-owned until-Present tag becomes an ONLY_NOW provider copy after the
// Present layers write its final picture. Exact context/frame/type identity is
// preserved; accepting/removing a queued tag is never GPU completion evidence.
template<class Payload> class DeferredProvider {
public:
    struct Entry { uint64_t frame, epoch; uint32_t type; Payload payload; nr::gpu::Ticket accepted; };
private:
    using Key = std::tuple<uintptr_t, uint64_t, uint32_t>;
    mutable std::mutex mutex_;
    std::map<Key, Entry> queued_;
    std::map<uintptr_t, uint64_t> selected_;
public:
    bool queue(const void* context, uint64_t frame, uint32_t type, uint64_t epoch, Payload payload,
               nr::gpu::Ticket accepted) {
        if (!context || !epoch || !accepted) return false;
        std::lock_guard lock(mutex_);
        const Key key{reinterpret_cast<uintptr_t>(context), frame, type};
        auto previous = queued_.find(key);
        if (previous == queued_.end() && queued_.size() >= 256) return false;
        auto old = previous != queued_.end() ? previous->second.accepted : nr::gpu::Ticket{};
        queued_.insert_or_assign(key, Entry{frame, epoch, type, std::move(payload), std::move(accepted)});
        if (old) old->seal(); // replacement committed; the old entry was never given to the provider
        return true;
    }
    void select(const void* context, uint64_t frame) {
        std::lock_guard lock(mutex_); selected_[reinterpret_cast<uintptr_t>(context)] = frame;
    }
    std::optional<uint64_t> selected_frame(const void* context) const {
        std::lock_guard lock(mutex_);
        const auto it = selected_.find(reinterpret_cast<uintptr_t>(context));
        if (it == selected_.end()) return std::nullopt;
        return it->second;
    }
    std::vector<Entry> take(const void* context) {
        std::lock_guard lock(mutex_);
        std::vector<Entry> result;
        const auto ctx = reinterpret_cast<uintptr_t>(context);
        auto selected = selected_.find(ctx);
        if (selected == selected_.end()) return result;
        for (auto it = queued_.begin(); it != queued_.end();) {
            if (std::get<0>(it->first) == ctx && std::get<1>(it->first) == selected->second) {
                result.push_back(std::move(it->second)); it = queued_.erase(it);
            } else ++it;
        }
        return result;
    }
    void cancel_unhanded(const void* context) {
        std::lock_guard lock(mutex_);
        const auto ctx = reinterpret_cast<uintptr_t>(context);
        for (auto it = queued_.begin(); it != queued_.end();) {
            if (std::get<0>(it->first) == ctx) { it->second.accepted->seal(); it = queued_.erase(it); }
            else ++it;
        }
        selected_.erase(ctx);
    }
    size_t pending(const void* context = nullptr) const {
        std::lock_guard lock(mutex_);
        if (!context) return queued_.size();
        return std::count_if(queued_.begin(), queued_.end(), [&](const auto& p) {
            return std::get<0>(p.first) == reinterpret_cast<uintptr_t>(context);
        });
    }
    uint64_t epoch(const void* context) const {
        std::lock_guard lock(mutex_);
        for (const auto& [key, entry] : queued_)
            if (std::get<0>(key) == reinterpret_cast<uintptr_t>(context)) return entry.epoch;
        return 0;
    }
};
} // namespace mochi::native
