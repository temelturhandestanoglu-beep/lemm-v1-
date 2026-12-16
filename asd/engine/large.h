#pragma once
#include "budget.h"
#include <bit>

namespace LargeScratch {
namespace b = EngineBudget;
// Synthetic streamed scratch. The requested length varies by seed, and the
// 64 KiB envelope follows a fixed sequence so savings are replayable.
inline constexpr unsigned units[] = {
    256,251,246,248,256,251,130,124,103,108,108,112,
    7,5,4,6,3,3,4,6,42,98,120,112,121,112,39,9
};
constexpr unsigned Batches=sizeof units/sizeof *units;
static_assert(Batches%2==0);
constexpr bool pressure(unsigned n) { return n==15 || n==27; }
inline constexpr b::Mode modes[] = {b::Fresh,b::Packed,b::Budget,b::Budget};
inline constexpr const char* names[] = {"fresh","packed","exact","bounded"};

struct Layout {
    static constexpr unsigned Capacity=256*b::Unit, MaxJobs=40;
    struct Plan {
        unsigned count=0, total=0, width=0;
        std::array<unsigned,MaxJobs> lengths{};
    };
    std::array<Plan,Batches> plans{};
    bool quantize;

    Layout(unsigned seed, bool classes) : quantize(classes) {
        unsigned rng=seed+1;
        auto draw=[&]() { rng=1664525u*rng+1013904223u; return rng; };
        for (unsigned n=0;n<Batches;++n) {
            auto& p=plans[n];
            p.count=8+draw()%(MaxJobs-7);
            unsigned groups=units[n]*256-draw()%256;
            p.total=groups*256;
            // One large output, followed by a variable number of small ones.
            const unsigned first=groups*(40+draw()%41)/100;
            p.lengths[0]=first*256;
            groups-=first;
            for (unsigned i=1;i<p.count;++i) {
                unsigned remaining=p.count-i;
                unsigned want=remaining==1 ? groups : 1+draw()%(2*groups/remaining);
                unsigned take=std::min(want,groups-(remaining-1));
                p.lengths[i]=256*take;
                groups-=take;
            }
            // Width is rounded up to 64 KiB, then optionally to one of eight
            // classes per octave. Avoid a 2x reservation for a small increase.
            const unsigned blocks=b::roundUp(p.total)/b::Unit;
            const unsigned step=classes ? std::max(1u,std::bit_floor(blocks)/8) : 1;
            p.width=((blocks+step-1)/step)*step*b::Unit;
        }
    }
    unsigned jobs(unsigned n) const { return plans[n].count; }
    unsigned payload(unsigned n) const { return plans[n].total; }
    unsigned length(unsigned n, unsigned i) const { return plans[n].lengths[i]; }
    bool shrink(unsigned n, b::Bytes live) const {
        // The previous batch may still be in flight. Only trim idle entries.
        return quantize && n && live>2ull*(plans[n].width+plans[n-1].width);
    }
    template<class F> void requests(b::Mode mode,unsigned n,F fn) const {
        if (mode==b::Fresh) {
            for (unsigned i=0;i<jobs(n);++i) fn(length(n,i),i,i+1);
        } else fn(plans[n].width,0,jobs(n));
    }
};
} // namespace LargeScratch
