#include "spans.h"
#include <cassert>
#include <thread>
#include <vector>
#include <cstdio>

using namespace LemmyHitch::Spans;
int main() {
    using A=Api;
    constexpr unsigned tid=11;
    Journal<8> log;
    Tracker t;
    int a{},b{};
    auto tick=[&](uint64_t now){return t.advance(log,&a,now,tid,30);};
    assert(!tick(1000));
    log.push({1000,1249,tid,A::Gfx,true}); // below threshold
    assert(!tick(51000)); // exactly 50 ms at 30 Hz
    log.push({52000,52500,tid,A::Gfx,true});
    log.push({52000,52600,12,A::Stream,true});
    log.push({52000,52500,12,A::Alloc,true});
    log.push({53000,53500,tid,A::Alloc,false});
    assert(!tick(102000));
    log.push({80000,112000,12,A::Compute,true}); // spans two frames, count once at completion
    assert(!tick(122000));
    log.push({122000,122250,tid,A::Alloc,true});
    assert(tick(10001000));
    auto r=t.done;
    report(r,tid,30,[](const char* line){std::puts(line);});
    assert(r.n==4 && r.slow==2 && r.us==10000000 && r.failed==1 && !r.lost && !r.stale);
    assert(r.gfx==1 && r.compute==1 && r.stream==1 && r.alloc==2);
    assert(r.localPso==1 && r.workerPso==1 && r.localAlloc==1 && r.workerAlloc==1);
    assert(r.buckets[0]==1 && r.buckets[7]==1 && r.buckets[1]==1 && r.buckets[6]==1);
    log.push({1000,2000,12,A::Alloc,true});
    assert(tick(20001000) && t.done.stale==1 && !t.done.alloc);
    for (unsigned i=0;i<12;++i) log.push({20001001,20002000,tid,A::Gfx,true});
    assert(tick(30001000) && t.done.lost==4 && t.done.gfx==8);
    assert(!t.advance(log,&b,30002000,tid,30));
    assert(!t.advance(log,&b,30002000,tid,30));
    assert(!t.advance(log,&b,30002500,tid,60));
    assert(!t.advance(log,&b,30002600,12,60));
    assert(!t.advance(log,&a,10,tid,30));
    for (unsigned i=1;i<=512;++i) assert(tick(10+1000*i)==(i==512));
    assert(t.done.n==512 && !t.done.slow && t.done.buckets[0]==512);
    // Independent consumers cannot steal completed events from one another.
    Tracker x,y;
    assert(!x.advance(log,&a,10,1,30) && !y.advance(log,&b,10,2,30));
    log.push({15,500,1,A::Gfx,true});
    assert(x.advance(log,&a,10000010,1,30) && y.advance(log,&b,10000010,2,30));
    assert(x.done.localPso==1 && y.done.workerPso==1 && y.done.gfx==1);
    // Under contention every ticket must either be intact or explicitly lost.
    Journal<64> busy;
    Tracker observer;
    assert(!observer.advance(busy,&a,1,1,30));
    std::vector<std::thread> producers;
    for(unsigned i=0;i<8;++i)
        producers.emplace_back([&,i]{
            for(unsigned j=0;j<20000;++j) busy.push({5,500,1+i,A::Stream,true});
        });
    for(auto& p:producers) p.join();
    assert(observer.advance(busy,&a,10000001,1,30));
    assert(observer.done.lost+observer.done.stream==160000 && observer.done.stream<=64);
    std::printf("SPANS PASS events=160000 retained=%llu lost=%llu\n",
        (unsigned long long)observer.done.stream,(unsigned long long)observer.done.lost);
}
