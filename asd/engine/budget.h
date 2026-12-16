#pragma once
#include <algorithm>
#include <array>
#include <cstdint>
#include <stdexcept>
#include <utility>
#include <vector>

namespace EngineBudget {
using Bytes = std::uint64_t;
enum Mode : unsigned { Fresh, Keep, Packed, Budget };
constexpr unsigned Jobs = 12, Batches = 32, Unit = 65536;
constexpr unsigned roundUp(unsigned n) { return (n + Unit - 1) / Unit * Unit; }
constexpr bool pressure(unsigned n) { return n == 12 || n == 27; }

// Paired lengths vary independently of the total. Every logical output gets
// whole 256-byte thread groups. Only this lab's raw buffers support packing.
constexpr unsigned length(unsigned n, unsigned job) {
    constexpr unsigned center[Batches] = {
        116,123,110,121, 74,79,30,38, 29,25,13,14, 11,19,16,14,
         97,102, 92,99, 65,77,68,83, 51,55,24,35, 97,90,118,119};
    const unsigned v = center[n];
    unsigned d = ((n + 3) * 43 + (job / 2 + 1) * 71) % v;
    return 256u * (job % 2 ? v + d : v - d);
}
template<class F> void requests(Mode mode, unsigned n, F fn) {
    if (mode == Fresh || mode == Keep) {
        for (unsigned i = 0; i < Jobs; ++i) fn(length(n, i), i, i + 1);
    } else {
        unsigned bytes = 0;
        for (unsigned i = 0; i < Jobs; ++i) bytes += length(n, i);
        fn(roundUp(bytes), 0, Jobs);
    }
}

struct Counters {
    unsigned created = 0, hits = 0;
    Bytes live = 0, peak = 0, allocated = 0, cold = 0, pressure = 0, evicted = 0;
};

// One device and one immutable resource class per pool. The width is the
// only varying creation parameter. Each buffer belongs to one batch at a time.
template<class Object> class Pool {
    struct Entry {
        unsigned lane, width, stamp;
        Bytes ticket, bytes;
        Object object;
    };
    std::vector<Entry> entries;
    std::array<Bytes, 2> completed{};
    bool removed = false;
    const Mode mode;
    const Bytes cap;
    bool idle(const Entry& e) const { return !removed && completed[e.lane] >= e.ticket; }
public:
    Counters stats;
    Pool(Mode m, Bytes limit) : mode(m), cap(limit) {}
    bool lost() const { return removed; }
    void complete(unsigned lane, Bytes direct, Bytes copy) {
        if (direct == UINT64_MAX || copy == UINT64_MAX) removed = true;
        if (!removed) completed.at(lane) = std::max(completed.at(lane), std::min(direct, copy));
    }
    void collect(unsigned now, bool pressure, bool drain = false) {
        for (auto it = entries.begin(); it != entries.end();) {
            const bool evict = mode == Budget && (pressure || now - it->stamp >= 4);
            if (idle(*it) && (drain || mode == Fresh || mode == Packed || evict)) {
                if (!drain && evict) (pressure ? stats.pressure : stats.cold) += it->bytes;
                stats.live -= it->bytes;
                it = entries.erase(it);
            } else ++it;
        }
    }
    template<class Make> Object acquire(unsigned lane, Bytes ticket, unsigned width, Bytes bytes,
                                        unsigned now, Make make) {
        if (removed || ticket <= completed.at(lane) || ticket == UINT64_MAX || !width || bytes < width)
            throw std::runtime_error("invalid ticket, device or allocation");
        if (mode == Keep || mode == Budget) {
            for (auto& e : entries) {
                if (!idle(e) || e.width != width || e.bytes != bytes) continue;
                e.lane = lane;
                e.ticket = ticket;
                e.stamp = now;
                ++stats.hits;
                return e.object;
            }
        }
        if (mode == Budget) {
            // Never shrink an active job or recycle pending memory to meet a limit.
            if (bytes > cap) throw std::runtime_error("oversized batch");
            while (stats.live > cap - bytes) {
                auto oldest = entries.end();
                for (auto it = entries.begin(); it != entries.end(); ++it)
                    if (idle(*it) && (oldest == entries.end() || it->stamp < oldest->stamp)) oldest = it;
                if (oldest == entries.end()) throw std::runtime_error("live batches exceed budget");
                stats.evicted += oldest->bytes;
                stats.live -= oldest->bytes;
                entries.erase(oldest);
            }
        }
        auto obj = make();
        if (!obj) throw std::runtime_error("scratch allocation failed");
        entries.push_back({lane, width, now, ticket, bytes, obj});
        ++stats.created;
        stats.allocated += bytes;
        stats.live += bytes;
        stats.peak = std::max(stats.live, stats.peak);
        return obj;
    }
};
} // namespace EngineBudget
