#pragma once
#include <map>
#include <cstddef>

namespace mochi::native {
// Metadata only. The caller serializes this map. Ending a command lifetime
// prevents re-execution; it does not make any GPU receipt complete.
template<class Command, class Pool, class Device> class CommandLifetimes {
    struct Entry { Pool pool{}; Device device{}; };
    std::map<Command, Entry> entries_;
public:
    void allocated(Command command, Pool pool, Device device) { entries_[command] = {pool, device}; }
    void observed(Command command, Device device) { entries_[command].device = device; }
    void freed(Command command) { entries_.erase(command); }
    std::size_t size() const { return entries_.size(); }
    template<class Reset> void reset_pool(Device device, Pool pool, bool destroy, Reset reset) {
        for (auto i = entries_.begin(); i != entries_.end();) {
            if (i->second.device != device || i->second.pool != pool) { ++i; continue; }
            reset(i->first);
            if (destroy) i = entries_.erase(i); else ++i;
        }
    }
    template<class Reset> void end_device(Device device, Reset reset) {
        for (auto i = entries_.begin(); i != entries_.end();) {
            if (i->second.device != device) { ++i; continue; }
            reset(i->first); i = entries_.erase(i);
        }
    }
};
} // namespace mochi::native
