#pragma once
#include "nr_gpu_completion.hpp"
#include <memory>
#include <mutex>
#include <unordered_map>
#include <vector>

namespace mochi::native {
// A resource offered to another GPU consumer remains owned until every covering recording is sealed and complete.
// A hand-over with no receipt is deliberately retained; a Present count or timeout cannot release or overwrite it.
class RetentionLedger {
    struct Use {
        std::shared_ptr<void> owner;
        std::vector<nr::gpu::Ticket> tickets;
        bool unknown = false;
        bool ready() const {
            return !unknown && std::all_of(tickets.begin(), tickets.end(), [](const auto& t) { return t->strict_ready(); });
        }
    };
    std::mutex mutex_;
    std::unordered_map<const void*, Use> uses_;
public:
    struct Counts { uint64_t pending = 0, unknown = 0; };
    void record(const void* key, std::shared_ptr<void> owner, const nr::gpu::Ticket& ticket) {
        if (!key || !owner) return;
        if (ticket) { std::lock_guard<std::mutex> lock(ticket->mutex); ticket->allow_fallback = false; }
        std::lock_guard<std::mutex> lock(mutex_);
        for (auto i = uses_.begin(); i != uses_.end();)
            if (i->second.ready()) i = uses_.erase(i); else ++i;
        auto& use = uses_[key];
        use.tickets.erase(std::remove_if(use.tickets.begin(), use.tickets.end(), [](const auto& t) {
            return t->strict_ready();
        }), use.tickets.end());
        if (!use.owner) use.owner = std::move(owner);
        if (!ticket) use.unknown = true;
        else if (std::find(use.tickets.begin(), use.tickets.end(), ticket) == use.tickets.end()) use.tickets.push_back(ticket);
    }
    bool can_write(const void* key) {
        std::lock_guard<std::mutex> lock(mutex_);
        const auto i = uses_.find(key);
        return i == uses_.end() || i->second.ready();
    }
    Counts poll() {
        std::lock_guard<std::mutex> lock(mutex_);
        Counts c;
        for (auto i = uses_.begin(); i != uses_.end();) {
            if (i->second.ready()) i = uses_.erase(i);
            else {
                ++c.pending;
                bool unknown = i->second.unknown;
                for (const auto& ticket : i->second.tickets) {
                    std::lock_guard<std::mutex> lock(ticket->mutex); unknown |= ticket->unknown_submit;
                }
                c.unknown += unknown ? 1 : 0; ++i;
            }
        }
        return c;
    }
};
}
