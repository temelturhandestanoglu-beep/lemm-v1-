#include "recurrence.h"
#include <cassert>
#include <cstdio>

int main(){
    using EngineLab::Recurrence;
    constexpr unsigned a=0x3f,b=0xfc0,c=0x1c7;
    Recurrence history;
    assert(history.predict(a)==a);
    for(unsigned i=0;i<20000;++i){
        unsigned current=i%2?b:a;
        if(i>=4) assert(history.predict(a)==current);
        history.observe(current);
    }
    history.observe(c);
    assert(history.predict(a)==0);
    assert(history.predict(a,true)==a);
    history.observe(c);
    assert(history.predict(a)==c);
    assert(history.predict(a,true)==c);
    Recurrence fallback;
    for(unsigned x: {b,c,b,c}) fallback.observe(x);
    assert(fallback.predict(a,true)==b);
    fallback.observe(a);
    assert(fallback.predict(b,true)==b);
    for(unsigned p=2;p<=6;++p){
        Recurrence h;
        for(unsigned i=0;i<20000;++i){
            unsigned now=1u<<(i%p);
            if(i>=2*p) assert(h.predict(a)==now);
            h.observe(now);
        }
    }
    Recurrence g;
    for(unsigned i=0;i<2;++i){
        assert(g.allowed());
        g.end(6,0,0);
    }
    for(int i=0;i<3;++i) assert(!g.allowed());
    assert(g.allowed());
    g.end(3,1,1);
    for(int i=0;i<3;++i) assert(!g.allowed());
    assert(g.allowed());
    std::puts("RECURRENCE CPU PASS periods=2..6 visits=120000 break=1 cooldown=1");
}
