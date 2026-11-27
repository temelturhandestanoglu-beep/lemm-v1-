#pragma once
#include "nr_gpu_completion.hpp"
#include <map>

namespace mochi::native {
// One successful NR output recording counts only after its queue submission has
// a real receipt. A submitted output is not a claim that presentation completed.
class OutputEvidence {
    struct Entry {
        std::weak_ptr<nr::gpu::Recording> seen;
        nr::gpu::Ticket pending;
    };
    std::mutex mutex_;
    uint64_t epoch_ = 0, count_ = 0;
    std::map<const nr::gpu::Recording*, Entry> entries_;
    void poll() {
        for (auto it = entries_.begin(); it != entries_.end();) {
            auto& entry = it->second;
            if (entry.pending) {
                bool submitted = false, discarded = false;
                {
                    std::lock_guard<std::mutex> lock(entry.pending->mutex);
                    submitted = entry.pending->ever_submitted && !entry.pending->unknown_submit;
                    discarded = entry.pending->sealed && !entry.pending->ever_submitted;
                }
                if (submitted) { ++count_; entry.pending.reset(); }
                else if (discarded) entry.pending.reset();
            }
            if (entry.seen.expired()) it = entries_.erase(it);
            else ++it;
        }
    }
public:
    void record(uint64_t epoch, const nr::gpu::Ticket& ticket) {
        if (!epoch || !ticket) return;
        std::lock_guard<std::mutex> lock(mutex_);
        if (epoch < epoch_) return;
        if (epoch != epoch_) { entries_.clear(); count_ = 0; epoch_ = epoch; }
        poll();
        entries_.try_emplace(ticket.get(), Entry{ticket, ticket});
    }
    uint64_t submitted(uint64_t epoch) {
        std::lock_guard<std::mutex> lock(mutex_);
        if (epoch != epoch_) return 0;
        poll(); return count_;
    }
};
} // namespace mochi::native
