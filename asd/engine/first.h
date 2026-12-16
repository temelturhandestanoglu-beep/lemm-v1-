#pragma once
#include <array>
#include <atomic>
#include <cstddef>
#include <utility>

namespace EngineLab {
// One immutable device + one load window. A slot can be consumed at most once.
// Close is advisory for already-admitted calls. A late result cannot replace a
// foreground result. Join producers only at teardown, before destroying First.
template<class Object, std::size_t Count> class First {
    enum Phase : unsigned { Empty, Working, Ready, Taken, Failed };
    struct Cell {
        std::atomic<Phase> phase{Empty};
        Object object{};
    };
    std::array<Cell, Count> entries{};
    std::atomic<bool> closed{false};
public:
    void close() noexcept { closed.store(true, std::memory_order_release); }

    template<class Build> bool prepare(unsigned id, Build build) {
        if (id >= Count || closed.load(std::memory_order_acquire)) return false;
        auto& e = entries[id];
        Phase old = Empty;
        if (!e.phase.compare_exchange_strong(old, Working)) return false;
        old = Working;
        if (closed.load(std::memory_order_acquire)) {
            e.phase.compare_exchange_strong(old, Failed);
            return false;
        }
        try {
            e.object = build(id);
            if (e.object && e.phase.compare_exchange_strong(old, Ready)) return true;
        } catch (...) {
            e.phase.compare_exchange_strong(old, Failed);
            throw;
        }
        // The render thread neither waits on a producer nor touches its
        // result unless it acquired Ready. Release late objects on this thread.
        e.object = Object{};
        old = Working;
        e.phase.compare_exchange_strong(old, Failed);
        return false;
    }

    Object take(unsigned id) {
        if (id >= Count) return {};
        auto& e = entries[id];
        if (e.phase.exchange(Taken, std::memory_order_acquire) == Ready)
            return std::move(e.object);
        return {};
    }
};
} // namespace EngineLab
