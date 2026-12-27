#include "misc/FrameAudit221.h"
#include <cassert>
#include <cstdio>
using namespace Fg221;
struct Texture {
    static inline int live;
    Texture() { ++live; }
    void Release() { --live; delete this; }
};
int main()
{
    bool applied=false;
    unsigned calls=0;
    auto accept=[&](bool) { ++calls; return true; };
    for (int i=0;i<2000;++i) {
        assert(!Transition(applied,true,false,accept));
        assert(!Transition(applied,true,true,[](bool){return false;}));
        assert(!applied);
        assert(Transition(applied,true,true,accept));
        assert(!Transition(applied,true,false,accept));
        assert(!Transition(applied,false,false,[](bool){return false;}));
        assert(applied && Transition(applied,false,false,accept) && !applied);
    }
    assert(calls==4000);
    int a,b,c;
    assert(DirectIntel(&a,&a,&b) && DirectIntel(&b,&a,&b));
    assert(!DirectIntel(&c,&a,&b) && !DirectIntel(nullptr,nullptr,&b));
    Texture* sets[6][5]{};
    unsigned cases=0;
    for (unsigned round=0; round<100; ++round) {
        for (unsigned start=0;start<5;++start) {
            for (unsigned bad=0; bad<6*(5-start); ++bad) {
                unsigned n=0;
                assert(!Allocate(sets,start,5,[&](Texture** p){
                    if (n++==bad) return false;
                    *p=new Texture; return true;
                }));
                assert(Texture::live==int(start)*6);
                for (auto& row:sets) for(unsigned j=0;j<5;++j) assert((row[j]!=nullptr)==(j<start));
                ++cases;
            }
            assert(Allocate(sets,start,start+1,[](Texture** p){*p=new Texture;return true;}));
        }
        assert(!Allocate(sets,4,7,[](Texture**){return true;}));
        for(auto& row:sets) for(auto& p:row) {p->Release(); p=nullptr;}
    }
    assert(!Texture::live);
    Window w;
    Summary s{};
    for(int i=0;i<=120;++i) {
        assert(w.Sample(&a,10000LL*i,2, s)==(i==120));
    }
    assert(s.micros==1200000 && s.real==120 && s.generated==240 && !s.unknown && s.p99==10000);
    assert(!w.Sample(&a,1210000,1,s));
    assert(!w.Sample(&b,1230000,1,s)); // another chain
    for(int i=1;i<=120;++i) assert(w.Sample(&b,1230000LL+5000*i,i==10?-1:0,s)==(i==120));
    assert(s.real==120 && s.generated==0 && s.unknown==1 && s.micros==600000);
    assert(!w.Sample(&b,5000000,2,s)); // pause
    assert(!w.Sample(&b,1000,1,s)); // clock reset
    assert(!w.Sample(nullptr,2000,1,s));
    for(int i=0;i<80;++i) assert(!w.Sample(&a,3000LL+i*5000,3,s,3,4));
    for(int i=0;i<=120;++i)
        assert(w.Sample(&a,403000LL+i*5000, i%2, s,2,3)==(i==120));
    assert(s.queued==240 && s.generated==60 && s.real==120 && s.micros==600000);
    std::printf("PASS 2000 HUD cycles, %u partial allocations, 0 remaining, mixed FPS windows and invalid owners\n",cases);
}
