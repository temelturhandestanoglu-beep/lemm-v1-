#pragma once

#include <array>
#include <cstddef>
#include <cstdint>
#include <mutex>
#include <utility>

namespace EngineLab {
// Only for objects and immutable recipes controlled by this application.
// Never share a game's COM identity or mutate a descriptor. One owner per device.
// Capacity bounds object count, not driver bytes. Reset at a controlled boundary.
template<class Key, class Object, std::size_t N> class Slots {
    struct Entry {
        Key key{};
        Object object{};
    };
    std::array<Entry, N> entries{};
    std::mutex guard;
    std::uint64_t epoch = 0;
public:
    struct Result { Object object; bool hit; };
    template<class Create> Result acquire(Key key, Create make) {
        std::uint64_t seen = 0;
        bool publish = false;
        {
            std::unique_lock lock(guard, std::try_to_lock);
            if (lock.owns_lock()) {
                seen = epoch;
                for (auto& e : entries) {
                    if (e.object && e.key == key) return {e.object, true};
                    if (!e.object) publish = true;
                }
            }
        }
        // Contention and saturation take the original path exactly once. No
        // device work inside the critical section, no waits for another job.
        auto result = make();
        if (result && publish) {
            std::unique_lock lock(guard, std::try_to_lock);
            if (lock.owns_lock() && epoch == seen) {
                Entry* freeSlot = nullptr;
                for (auto& e : entries) {
                    if (e.object && e.key == key) { freeSlot = nullptr; break; }
                    if (!e.object && !freeSlot) freeSlot = &e;
                }
                if (freeSlot) *freeSlot = Entry{key, result};
            }
        }
        return {std::move(result), false};
    }

    void reset() {
        std::array<Entry, N> retired{};
        {
            std::lock_guard lock(guard);
            ++epoch;
            retired.swap(entries);
        }
        // Let device objects release after unlocking. Callers retain their references.
    }
};
} // namespace EngineLab
