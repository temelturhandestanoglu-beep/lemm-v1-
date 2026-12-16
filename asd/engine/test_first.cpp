#include "first.h"
#include <atomic>
#include <cassert>
#include <cstdio>
#include <memory>
#include <thread>

using Obj = std::shared_ptr<unsigned>;
using Batch = EngineLab::First<Obj,12>;
int main() {
    Batch b;
    auto one = [&](unsigned id) { return std::make_shared<unsigned>(id); };
    assert(b.prepare(5,one));
    assert(!b.prepare(5,one));
    assert(!b.prepare(12,one));
    assert(!b.prepare(3,[](unsigned){ return Obj{}; }));
    assert(!b.prepare(3,one));
    assert(b.take(3) == nullptr);
    assert(b.prepare(2,one));
    assert(!b.take(10));
    assert(!b.prepare(10,one));
    b.close();
    assert(!b.prepare(4,one));
    auto obj = b.take(5);
    assert(obj && *obj == 5 && !b.take(5));
    // Force a late result. An in-progress job must not stall a first request.
    Batch busy;
    std::atomic<bool> entered{false}, resume{false};
    std::thread worker([&] {
        bool published = busy.prepare(7,[&](unsigned id) {
            entered.store(true);
            while (!resume.load()) std::this_thread::yield();
            return one(id);
        });
        assert(!published);
    });
    while (!entered.load()) std::this_thread::yield();
    busy.close();
    assert(!busy.take(7));
    resume.store(true);
    worker.join();
    assert(!busy.take(7));
    assert(!busy.prepare(7,one));
    // Competing producers, concurrent first requests and cancellation.
    unsigned hits=0;
    for (unsigned n=0; n<500; ++n) {
        Batch scene;
        std::atomic<unsigned> created[12]{};
        auto push = [&] {
            for (unsigned j=0; j<12; ++j)
                scene.prepare(j,[&](unsigned i) { ++created[i]; return one(i); });
        };
        std::thread a(push), c(push);
        if (n % 3 == 1) scene.close();
        if (n % 3 == 2) { a.join(); c.join(); }
        for (unsigned j=0; j<12; ++j) {
            auto s=scene.take(j);
            if (s) { ++hits; assert(*s==j); }
            assert(!scene.take(j));
        }
        scene.close();
        if (a.joinable()) a.join();
        if (c.joinable()) c.join();
        for (unsigned j=0; j<12; ++j) assert(created[j] <= 1 && !scene.take(j));
    }
    assert(hits >= 166*12);
    std::puts("FIRST CPU PASS scenes=500 requests=6000 forcedLate=1 duplicateProducers=0 wrong=0");
}
