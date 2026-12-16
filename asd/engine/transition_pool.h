#pragma once
#include "large.h"

namespace TransitionScratch {
namespace l = LargeScratch;
namespace b = EngineBudget;
enum Policy : unsigned { Bounded, Carry, Resident };
inline constexpr const char* policies[] = {"bounded","carry","resident"};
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
    unsigned oldest=0;
    b::Bytes allocatedBefore=0;
    bool unitMatched=true, discardIdle=false;
    template<class Pool> void prepare(Pool& pool, unsigned n, Policy policy) {
        const bool trim=l::pressure(n) || shrink(n,pool.stats.live);
        pool.collect(n,trim);
        allocatedBefore=pool.stats.allocated;
        width=plans[n].width;
        const unsigned retired=prior[n%2];
        unsigned ready=retired;
        const auto fits=[&](unsigned size) {
            return size>=width && 4ull*size<=5ull*b::roundUp(payload(n));
        };
        if (!trim && n>=3 && policy!=Bounded) {
            if (policy==Carry) {
                // Original heuristic retained as the comparison arm.
                if (plans[n-3].width==width) ready=width;
            } else {
                // A pressure event could not evict the other in-flight lane.
                // Avoid extending that oversized lease on the next retirement.
                if (l::pressure(n-1)) ready=width;
                // Age four is evicted above. Only n-1, n-2 and possibly n-3
                // remain. A prior request does not imply an idle resource:
                // prove the third buffer is still charged at its issued width.
                // Fall back to the newly retired buffer on padded allocations.
                else if (retired!=width && unitMatched && fits(oldest) &&
                         pool.stats.live==b::Bytes(prior[0])+prior[1]+oldest)
                    ready=oldest;
            }
            if (fits(ready)) width=ready;
        }
        // If the older buffer won, keep the newly retired buffer for the one
        // other batch that can still reuse it. Pool checks both queue fences.
        discardIdle=width!=plans[n].width && width==retired;
        oldest=retired;
        prior[n%2]=width;
    }
    template<class Pool> void submitted(Pool& pool,unsigned n) {
        const b::Bytes charged=pool.stats.allocated-allocatedBefore;
        if (charged && charged!=width) unitMatched=false;
        if (discardIdle) pool.collect(n,true);
    }
    template<class F> void requests(b::Mode mode,unsigned n,F fn) const {
        if (mode!=b::Budget) throw std::runtime_error("budget mode required");
        fn(width,0,jobs(n));
    }
};
} // namespace TransitionScratch
