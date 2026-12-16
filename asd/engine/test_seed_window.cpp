#include "seed_window.h"
#include <cassert>
#include <cstdio>
#include <iostream>
#include <stdexcept>

using namespace EngineLab::Cpu;
namespace {
void step(SeedWindow& w,Reading& r,unsigned load,unsigned app=10) {
    r.ms+=100;
    const auto scale=10000ull*r.cores;
    r.idle+=(100-load)*scale;
    r.kernel+=(100-load+load/4)*scale;
    r.user+=(load-load/4)*scale;
    r.process+=app*scale;
    w.update(r);
}
void tests() {
    SeedWindow w;
    Reading r{0,0,0,0,0,8};
    w.update(r);
    constexpr unsigned mask=0xffffffff;
    assert(!w.claim(0,mask,0,0,true));
    step(w,r,30);
    assert(!w.claim(100,mask,0,0,true));
    step(w,r,30);
    assert(!w.claim(200,mask,0,0,false));
    assert(!w.claim(200,0,0,0,true));
    for(unsigned i=2;i<8;++i)
        assert(w.claim(200+i,mask,1,2,true)==(1u<<i));
    assert(!w.claim(299,mask,1,2,true));
    assert(!w.claim(300,mask,1,2,true)); // stale
    step(w,r,72);
    assert(w.claim(300,mask,1,2,true)==256);
    assert(!w.claim(301,mask,1,2,true));
    step(w,r,85);
    assert(!w.claim(400,mask,1,2,true));
    step(w,r,76,75);
    assert(!w.claim(500,mask,1,2,true));
    step(w,r,30);
    assert(!w.claim(600,mask,1,2,true));
    step(w,r,30);
    assert(w.claim(700,mask,0,0,true)==1);
    assert(w.claim(701,mask,0,0,true)==2);
    assert(w.claim(702,mask,0,0,true)==512);
    assert(!w.claim(690,mask,0,0,true));
    assert(w.claim(710,0x80000000,0,0,true)==0x80000000);
    assert(!w.claim(711,0x80000000,0,0,true));
}

// Replay synthetic load with real first-use ordinals only. No descriptors
// or game bytes. Each input row is a start window with 1..32 ordered slots.
// A bit observed at the same time a job finishes is already late.
void replay() {
    unsigned count,lead,fps,cost,load,deadline,horizon;
    while(std::cin>>count>>lead>>fps>>cost>>load>>deadline>>horizon) {
        assert(count>=1 && count<=32 && lead<=2000 && fps>=1 && fps<=240 &&
               cost>=1 && cost<=100 && load<=100 && deadline>=1 && deadline<=60 &&
               (horizon==60 || horizon==300));
        const unsigned eligibleMask=count==32?~0u:(1u<<count)-1;
        unsigned first[32]{};
        for (unsigned i=0;i<count;++i) {
            if (!(std::cin>>first[i]) || first[i]>horizon+1) throw std::runtime_error("bad arrival");
        }
        SeedWindow w;
        Reading r{0,0,0,0,0,8};
        w.update(r);
        unsigned issued=0,ready=0,late=0,consumed=0,seen=0,worker=0,end=0;
        for(unsigned ms=0;ms<=lead+1000*horizon/fps;++ms) {
            if(ms && ms%100==0) step(w,r,load);
            unsigned arrived=0;
            for(unsigned i=0;i<count;++i) {
                if(first[i]<=horizon && lead+1000*first[i]/fps==ms) arrived|=1u<<i;
            }
            consumed|=ready&arrived;
            seen|=arrived;
            if(worker && ms==end) {
                if(worker&seen) late|=worker;
                else ready|=worker;
                worker=0;
            }
            // Stop speculation when the preselected launch window closes.
            if(!worker && ms+cost<lead+1000*deadline/fps) {
                worker=w.claim(ms,eligibleMask,seen,0,true);
                assert(!(worker&(seen|issued)));
                if(worker) {
                    issued|=worker;
                    end=ms+cost;
                }
            }
        }
        assert(!worker && (ready|late)==issued);
        std::printf("%u %u %u\n",issued,consumed,late);
    }
}
} // namespace

int main(int argc,char**) {
    tests();
    if(argc>1) replay();
    else std::puts("SEED_WINDOW PASS load=synthetic tests=1 hardware=0 game=0");
}
