#include "cpu.h"
#include <cassert>
#include <cstdio>
#include <limits>

using namespace EngineLab::Cpu;
namespace {
// More kernel work than just idle time. These are accumulated 100 ns ticks.
void advance(Reading& s, unsigned busy, unsigned process=10, unsigned ms=100) {
    s.ms+=ms;
    const Tick scale=Tick(ms)*100*s.cores;
    s.idle+=(100-busy)*scale;
    s.kernel+=(100-busy+busy/4)*scale;
    s.user+=(busy-busy/4)*scale;
    s.process+=process*scale;
}
void step(Governor& g,Reading& s,unsigned busy,unsigned expected,unsigned process=10) {
    advance(s,busy,process);
    assert(g.due(s.ms));
    g.update(s);
    assert(g.quota(s.ms)==expected && !g.due(s.ms));
    assert(g.busy()==busy && g.process()==process);
}
Reading base() { return Reading{100,0,0,0,0,4}; }
}
int main() {
    auto s=base();
    Governor g;
    assert(g.due(s.ms) && !g.quota(s.ms));
    g.update(s);
    assert(!g.due(s.ms+99) && !g.quota(s.ms));
    step(g,s,20,0);
    step(g,s,20,6);
    assert(g.quota(s.ms+99)==6 && g.quota(s.ms+101)==0);
    step(g,s,50,3);
    step(g,s,70,1);
    step(g,s,85,0);
    step(g,s,65,0);
    step(g,s,91,0);
    step(g,s,40,0);
    step(g,s,52,3);
    step(g,s,40,3);
    step(g,s,40,6);
    step(g,s,78,0,76);
    step(g,s,22,0);
    step(g,s,22,6);
    advance(s,5,2,501);
    g.update(s);
    assert(!g.quota(s.ms));
    step(g,s,20,0);
    step(g,s,20,6);
    // A failed sample, broken counter or changed CPU set erases the old quota.
    for(unsigned fault=0;fault<12;++fault) {
        Governor p=g;
        Reading t=s;
        advance(t,40);
        switch (fault) {
        case 0: t.cores=0;break;
        case 1: t.cores=65;break;
        case 2: t.cores=1;break;
        case 3: t.cores=3;break;
        case 4: t.kernel=s.kernel-1;break;
        case 5: t.user=s.user-1;break;
        case 6: t.idle=t.kernel+1;break;
        case 7: t.process=s.process-1;break;
        case 8: t.ms=s.ms-1;break;
        case 9: t.kernel=std::numeric_limits<Tick>::max();break;
        case 10:t.process=std::numeric_limits<Tick>::max();break;
        default:t.user=s.user; t.kernel=s.kernel; t.idle=s.idle; break;
        }
        p.update(t);
        assert(!p.quota(t.ms));
    }
    const unsigned mask=0xfffu;
    Window w;
    assert(w.plan(6,mask,0,0,true)==0);
    w.observe(2000,200);
    w.observe(3000,100);
    assert(w.plan(6,mask,0,0,true)==0);
    w.observe(3000,150);
    assert(w.plan(6,mask,0,0,true)==6);
    assert(w.plan(6,mask,0,0,false)==0);
    assert(w.plan(6,mask,mask,0,true)==0);
    assert(w.plan(6,mask,0,mask,true)==0);
    assert(w.plan(6,mask,0x00f,0x0ff,true)==4);
    assert(w.plan(3,mask,0,0,true)==3);
    assert(w.plan(6,mask,0,0,true,1100)==2);
    assert(w.plan(6,mask,0,0,true,1500)==0);
    assert(w.plan(6,mask,0,0,true,std::numeric_limits<Tick>::max())==0);
    w.observe(250,60);
    assert(w.plan(6,mask,0,0,true)==0);
    w.observe(0,0);
    assert(w.plan(6,mask,0,0,true)==0);
    for(unsigned i=0;i<5;++i) w.observe(2500,200);
    assert(w.plan(6,mask,0,0,true)==6);
    // Simulate a saturated workload and verify immediate suppression over time.
    unsigned state=16;
    for(unsigned i=0;i<100000;++i) {
        state=state*1664525u+1013904223u;
        const unsigned busy=(state>>8)%101;
        advance(s,busy,busy/2);
        g.update(s);
        auto quota=g.quota(s.ms);
        auto n=w.plan(quota,mask,state&mask,(state>>12)&mask,true);
        assert(n<=quota && quota<=6 && (busy<85 || !quota));
        assert(n<=eligible(mask,state&mask,(state>>12)&mask));
    }
    std::puts("CPU TEST PASS windows=100000 invalid=12 hysteresis=1 saturation=1 deadline=1 ownership=1");
}
