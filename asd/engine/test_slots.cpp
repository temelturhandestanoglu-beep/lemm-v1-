// Standalone cache policy checks. No DirectX, game code or shader data.
#include "slots.h"
#include <atomic>
#include <cassert>
#include <cstdio>
#include <memory>
#include <thread>
#include <vector>

using Value = std::shared_ptr<unsigned>;
using Pool = EngineLab::Slots<unsigned, Value, 4>;

int main() {
    Pool p;
    unsigned builds = 0;
    auto get = [&](unsigned key) {
        return p.acquire(key, [&] { ++builds; return std::make_shared<unsigned>(key); });
    };
    auto ref = get(9);
    auto hit = get(9);
    assert(!ref.hit && hit.hit && ref.object == hit.object && builds == 1);
    for (auto i : {2u,3u,4u}) assert(!get(i).hit);
    for (auto i : {9u,2u,3u,4u}) assert(get(i).hit);
    auto overflow = get(5);
    assert(!overflow.hit && *overflow.object == 5 && !get(5).hit);
    p.reset();
    assert(!get(9).hit && ref.object != get(9).object && *ref.object == 9);
    auto missing = p.acquire(11, [] { return Value{}; });
    assert(!missing.hit && !missing.object && !get(11).hit && get(11).hit);
    p.reset();
    // There must be no mutex or wait around a device call. Invalidate mid-build.
    auto old = p.acquire(15, [&] {
        p.reset();
        return std::make_shared<unsigned>(15);
    });
    assert(!old.hit && !get(15).hit && old.object != get(15).object);
    p.reset();
    std::atomic<unsigned> ready{0}, failures{0}, successes{0};
    std::vector<std::thread> workers;
    for (unsigned i = 0; i < 8; ++i) workers.emplace_back([&,i] {
        ++ready;
        while (ready.load() < 8) std::this_thread::yield();
        for (unsigned j = 0; j < 25000; ++j) {
            unsigned key = (i + j) % 7;
            auto value = p.acquire(key, [=] { return std::make_shared<unsigned>(key); });
            if (!value.object || *value.object != key) ++failures;
            if (value.hit) ++successes;
        }
    });
    for (unsigned i = 0; i < 1024; ++i) p.reset();
    for (auto& t : workers) t.join();
    assert(!failures && successes > 0);
    std::printf("SLOTS PASS requests=200000 threads=8 resets=1024 wrong=%u\n", failures.load());
}
