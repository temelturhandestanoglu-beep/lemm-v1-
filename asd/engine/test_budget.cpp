#include "budget.h"
#include <array>
#include <cassert>
#include <cstdio>

namespace b = EngineBudget;

int main() {
    unsigned serial = 0;
    auto create = [&] { return ++serial; };
    b::Pool<unsigned> p(b::Budget, 128);
    const unsigned a = p.acquire(0, 1, 64, 64, 0, create);
    unsigned c = p.acquire(1, 1, 64, 64, 1, create);
    assert(c != a);
    p.complete(0, 1, 0);
    p.complete(1, 0, 1);
    p.collect(20, true);
    assert(p.stats.live == 128);
    try {
        p.acquire(0, 2, 64, 64, 2, create);
        assert(false);
    } catch (const std::runtime_error&) {}
    assert(serial == 2 && p.stats.live == 128);
    p.complete(0, 1, 1);
    assert(p.acquire(1, 2, 64, 64, 2, create) == a);
    p.complete(1, 1, 1);
    p.collect(3, true);
    assert(p.stats.live == 64 && p.stats.pressure == 64);
    p.complete(1, 2, 2);
    assert(p.acquire(0, 2, 32, 64, 3, create) != a);
    p.collect(20, false);
    assert(p.stats.live == 64 && p.stats.cold == 64);
    for (unsigned i : {0u, 1u}) {
        auto q = p;
        q.complete(0, i ? 2 : UINT64_MAX, i ? UINT64_MAX : 2);
        assert(q.lost());
        try {
            q.acquire(1, 3, 32, 64, 4, create);
            assert(false);
        } catch (const std::runtime_error&) {}
        assert(q.stats.live == 64 && serial == 3);
    }
    std::array<b::Counters, 4> results{};
    for (auto mode : {b::Fresh, b::Keep, b::Packed, b::Budget}) {
        b::Pool<unsigned> pool(mode, 12 * b::Unit);
        for (unsigned n = 0; n < b::Batches; ++n) {
            unsigned lane = n % 2, ticket = n / 2 + 1;
            pool.complete(lane, ticket - 1, ticket - 1);
            pool.collect(n, b::pressure(n));
            b::requests(mode, n, [&](unsigned capacity, unsigned, unsigned) {
                pool.acquire(lane, ticket, capacity, b::roundUp(capacity), n, create);
            });
        }
        for (unsigned lane : {0u, 1u}) pool.complete(lane, b::Batches / 2, b::Batches / 2);
        pool.collect(b::Batches, false, true);
        const auto& s = results[mode] = pool.stats;
        assert(!s.live && s.peak && s.created);
        std::printf("CPU mode=%u created=%u hits=%u peak=%llu cold=%llu pressure=%llu cap=%llu\n",
                    unsigned(mode), s.created, s.hits, (unsigned long long)s.peak, (unsigned long long)s.cold,
                    (unsigned long long)s.pressure, (unsigned long long)s.evicted);
    }
    const auto& best = results[b::Budget];
    assert(best.cold && best.pressure && best.evicted && best.peak == results[b::Packed].peak);
    for (auto m : {b::Fresh, b::Keep, b::Packed}) {
        assert(best.created < results[m].created && best.allocated < results[m].allocated);
        if (m != b::Packed) assert(best.peak < results[m].peak);
    }
    std::puts("BUDGET CPU PASS two lanes, independent fences, device loss, full cap, idle and pressure");
}
