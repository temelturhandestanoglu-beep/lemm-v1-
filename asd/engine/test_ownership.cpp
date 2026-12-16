#include "ownership.h"
#include <atomic>
#include <barrier>
#include <cassert>
#include <cstdio>
#include <memory>
#include <semaphore>
#include <thread>

struct Key {
    unsigned build, device, generation, root, vs, ps, format, samples;
    bool operator==(const Key&) const = default;
};
using Value = std::shared_ptr<unsigned>;
using Table = EngineLab::Ownership<Key,Value,2>;
using Source = EngineLab::Source;
using Decision = EngineLab::Decision;
constexpr Key first{3,42,7,2,11,17,28,1}, second{3,42,7,2,11,17,87,1};
constexpr std::array<Key,2> catalog{first,second};
static Value make(const Key& k) { return std::make_shared<unsigned>(k.format); }

int main() {
    bool threw=false;
    try { Table invalid({first,first}); }
    catch(const std::invalid_argument&) { threw=true; }
    assert(threw);
    Table t(catalog);
    auto queued=t.claim(first,Source::Engine);
    assert(queued.granted());
    assert(t.claim(first,Source::Helper).decision()==Decision::EnginePending);
    for (auto field:{&Key::build,&Key::device,&Key::generation,&Key::root,
                     &Key::vs,&Key::ps,&Key::format,&Key::samples}) {
        auto changed=first;
        ++(changed.*field);
        assert(t.claim(changed,Source::Helper).decision()==Decision::Unknown);
        assert(!t.take(changed));
    }
    Table another(catalog);
    assert(!another.complete(queued,make) && !another.cancel(queued));
    assert(t.cancel(queued) && !t.cancel(queued));
    auto next=t.claim(first,Source::Engine);
    assert(next.granted() && !t.complete(queued,make) && !t.cancel(queued));
    assert(t.complete(next,make) && !t.complete(next,make));
    assert(t.claim(first,Source::Helper).decision()==Decision::EngineReady);
    auto ready=t.take(first);
    assert(ready && *ready==28 && !t.take(first));
    assert(t.claim(first,Source::Helper).decision()==Decision::Closed);
    auto null=t.claim(second,Source::Helper);
    assert(null.granted() && !t.complete(null,[](const Key&){ return Value{}; }));
    auto fail=t.claim(second,Source::Engine);
    try { t.complete(fail,[](const Key&)->Value{throw 1;}); assert(false); }
    catch(int n) { assert(n==1); }
    auto retry=t.claim(second,Source::Helper);
    assert(t.complete(retry,make));
    assert(t.claim(second,Source::Helper).decision()==Decision::HelperReady);
    t.retire();
    assert(*ready==28 && !t.take(second) && !t.complete(next,make));

    // Demand overtakes queued, in-progress, and invalidated work. The worker
    // cannot continue until after the attempted nonblocking take.
    for (auto owner:{Source::Engine,Source::Helper}) {
        Table canceled(catalog);
        auto ticket=canceled.claim(first,owner);
        assert(!canceled.take(first) && !canceled.complete(ticket,make));
        for (bool retire:{false,true}) {
            Table delayed(catalog);
            auto claim=delayed.claim(second,owner);
            std::binary_semaphore begin{0},resume{0};
            std::weak_ptr<unsigned> discarded;
            std::jthread producer([&]{
                assert(!delayed.complete(claim,[&](const Key& k){
                    auto v=make(k);
                    discarded=v;
                    begin.release();
                    resume.acquire();
                    return v;
                }));
            });
            begin.acquire();
            assert(!delayed.cancel(claim));
            assert(delayed.claim(second,Source::Helper).decision()==
                (owner==Source::Engine?Decision::EnginePending:Decision::HelperPending));
            if (retire) delayed.retire();
            assert(!delayed.take(second));
            resume.release();
            producer.join();
            assert(discarded.expired() && !delayed.take(second));
        }
    }
    // Two reserved jobs and two helper submissions compete for the same
    // recipe. Publish exactly once, never release a different recipe.
    constexpr unsigned Rounds=3000;
    std::barrier sync(5);
    std::atomic<unsigned> produced=0;
    std::unique_ptr<Table> shared;
    auto race=[&](Source owner) {
        for (unsigned i=0;i<Rounds;++i) {
            sync.arrive_and_wait();
            const auto p=shared->claim(first,owner);
            if(p.granted()) {
                assert(shared->complete(p,[&](const Key& k){ ++produced; return make(k); }));
            }
            sync.arrive_and_wait();
        }
    };
    std::jthread e1(race,Source::Engine), e2(race,Source::Engine),
                 h1(race,Source::Helper), h2(race,Source::Helper);
    for(unsigned i=0;i<Rounds;++i) {
        shared=std::make_unique<Table>(catalog);
        sync.arrive_and_wait();
        sync.arrive_and_wait();
        auto obj=shared->take(first);
        assert(obj && *obj==28 && !shared->take(first) && produced==i+1);
    }
    std::puts("OWNERSHIP CPU PASS claims=12000 published=3000 late=4 stale=0 wrong=0");
}
