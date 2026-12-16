#pragma once
#include "large.h"

namespace TransitionScratch {
namespace l = LargeScratch;
namespace b = EngineBudget;
enum Trace : unsigned { Original, Zones, Scatter, Rising, Cycle };
constexpr const char* names[] = {"original","zones","scatter","rising","cycle"};

// Vary the aggregate working set as well as the number and sizes of the
// individual outputs. Both strategies receive identical logical requests.
struct Layout : l::Layout {
    explicit Layout(unsigned seed, Trace trace) : l::Layout(seed,true) {
        if (trace==Original) return;
        unsigned state=seed^0x348123feu;
        auto draw=[&]() {
            state^=state<<13;
            state^=state>>17;
            state^=state<<5;
            return state;
        };
        unsigned center=0;
        for (unsigned n=0;n<l::Batches;++n) {
            // Seven batches per zone. Jitter varies independently between visits.
            if (n%7==0) center=(n/7)%2 ? 12+draw()%60 : 120+draw()%104;
            // A repeating three-size set can benefit from keeping an idle
            // third buffer. This also tests the downside of trimming early.
            constexpr unsigned cycle[]={80,96,64};
            const unsigned blocks=trace==Cycle ? cycle[n%3] :
                                  trace==Rising ? 10+9*n :
                                  trace==Scatter ? 4+draw()%253 :
                                  center*(85+draw()%31)/100;
            auto& p=plans[n];
            unsigned groups=std::min(256u,blocks)*256-draw()%256;
            p.total=groups*256;
            for (unsigned i=0;i<p.count;++i) {
                unsigned left=p.count-i;
                unsigned take=left==1 ? groups : i==0 ? groups*(40+draw()%41)/100 :
                               1+draw()%(2*groups/left);
                take=std::min(take,groups-(left-1));
                p.lengths[i]=256*take;
                groups-=take;
            }
            unsigned units=b::roundUp(p.total)/b::Unit;
            unsigned step=std::max(1u,std::bit_floor(units)/8);
            p.width=((units+step-1)/step)*step*b::Unit;
        }
    }

    // Called in submission order after retiring this lane, before Flight::issue.
    // Keep the original plan intact for the same trim decision and payload.
    unsigned width=0;
    std::array<unsigned,2> prior{};
    template<class Pool> void prepare(Pool& pool, unsigned n, bool adaptive) {
        const bool trim=l::pressure(n) || shrink(n,pool.stats.live);
        pool.collect(n,trim);
        width=plans[n].width;
        // The previous submission on this lane stayed in flight until now.
        // Age two is below the eviction age. Never grow a new allocation to
        // anticipate demand. A trim invalidates the released width immediately.
        const unsigned ready=prior[n%2];
        // With a four-batch eviction age, only one older idle slot can
        // survive. Prefer its normal size on three-way cycles. Wait for a
        // full history before making the first speculative choice.
        const bool preferExact=n<3 || plans[n-3].width==width;
        if (adaptive && !trim && !preferExact && ready>width &&
            4ull*ready<=5ull*b::roundUp(payload(n)))
            width=ready;
        prior[n%2]=width;
    }
    // When we carry an oversized buffer forward, release other idle buffers
    // after reacquisition. Both in-flight submissions are protected by Pool.
    template<class Pool> void submitted(Pool& pool,unsigned n) const {
        if (width!=plans[n].width) pool.collect(n,true);
    }
    template<class F> void requests(b::Mode mode,unsigned n,F fn) const {
        if (mode!=b::Budget) throw std::runtime_error("budget mode required");
        fn(width,0,jobs(n));
    }
};
} // namespace TransitionScratch
