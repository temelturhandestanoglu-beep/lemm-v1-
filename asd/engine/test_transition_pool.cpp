#include "transition_pool.h"
#include <cassert>
#include <cstdio>

namespace t = TransitionScratch;
namespace b = EngineBudget;
namespace l = LargeScratch;
using U64 = unsigned long long;
constexpr unsigned Seeds=4096, Cap=2*l::Layout::Capacity;

struct Total {
    U64 created=0, allocated=0, liveSum=0, payload=0, peak=0;
};

static unsigned replay(t::Layout layout, bool adaptive, Total& stats) {
    b::Pool<unsigned> pool(b::Budget,Cap);
    unsigned pending[2]{}, serial=0;
    for (unsigned n=0;n<l::Batches;++n) {
        unsigned lane=n%2, ticket=n/2+1;
        pool.complete(lane,ticket-1,ticket-1);
        const bool trim=l::pressure(n) || layout.shrink(n,pool.stats.live);
        const unsigned retired=layout.prior[lane];
        layout.prepare(pool,n,adaptive);
        layout.requests(b::Budget,n,[&](unsigned width,unsigned start,unsigned end) {
            assert(start==0 && end==layout.jobs(n));
            unsigned bytes=0;
            for (unsigned i=start;i<end;++i) {
                auto size=layout.length(n,i);
                assert(size && size%256==0 && size/256<=65535);
                bytes+=size;
            }
            assert(bytes==layout.payload(n) && bytes<=width && width<=l::Layout::Capacity);
            const auto before=serial;
            auto id=pool.acquire(lane,ticket,width,b::roundUp(width),n,[&]{return ++serial;});
            assert(id!=pending[1-lane]);
            if (width!=layout.plans[n].width) {
                assert(adaptive && !trim && width==retired && width*4ull<=b::roundUp(bytes)*5ull);
                assert(before==serial); // a hint may only reuse an existing allocation
            }
            if (trim) assert(serial==before+1);
            pending[lane]=id;
            stats.payload+=bytes;
        });
        layout.submitted(pool,n);
        const unsigned held=layout.prior[0]+layout.prior[1];
        assert(held<=pool.stats.live && pool.stats.live<=Cap);
        if (layout.width!=layout.plans[n].width) {
            // The post-acquisition trim must keep both pending allocations,
            // even when either queue separately signals completion early.
            assert(pool.stats.live==held);
            auto delayed=pool;
            delayed.complete(lane,ticket,ticket-1);
            const unsigned otherTicket=(n-1)/2+1;
            delayed.complete(1-lane,otherTicket-1,otherTicket);
            delayed.collect(n,true);
            assert(delayed.stats.live==held);
        }
        stats.liveSum+=pool.stats.live;
    }
    for (unsigned lane=0;lane<2;++lane) pool.complete(lane,l::Batches/2,l::Batches/2);
    pool.collect(l::Batches,false,true);
    const auto& s=pool.stats;
    assert(!s.live && s.created+s.hits==l::Batches && s.created==serial);
    stats.created+=s.created;
    stats.allocated+=s.allocated;
    stats.peak=std::max<U64>(stats.peak,s.peak);
    return serial;
}

int main() {
    for (auto trace : {t::Original,t::Zones,t::Scatter,t::Rising,t::Cycle}) {
        Total base,adaptive;
        unsigned wins=0,losses=0;
        for (unsigned seed=0;seed<Seeds;++seed) {
            t::Layout layout(seed,trace);
            const unsigned before=replay(layout,false,base);
            const unsigned after=replay(layout,true,adaptive);
            wins+=before>after;
            losses+=before<after;
        }
        std::printf("TRANSITION CPU trace=%s seeds=%u created=%llu/%llu allocated=%llu/%llu "
                    "peak=%llu/%llu liveSum=%llu/%llu wins=%u losses=%u\n",
                    t::names[trace],Seeds,base.created,adaptive.created,base.allocated,adaptive.allocated,
                    base.peak,adaptive.peak,base.liveSum,adaptive.liveSum,wins,losses);
        std::fflush(stdout);
        assert(base.payload==adaptive.payload && adaptive.peak<=Cap);
        if (trace==t::Zones || trace==t::Original || trace==t::Scatter) {
            assert(adaptive.created<base.created && adaptive.allocated<base.allocated);
            assert(adaptive.liveSum<=base.liveSum);
        }
        if (trace==t::Rising || trace==t::Cycle) {
            assert(!wins && !losses && base.allocated==adaptive.allocated);
            assert(base.liveSum==adaptive.liveSum && base.peak==adaptive.peak);
        }
    }
    std::puts("TRANSITION CPU PASS two_lanes=1 hardware=0 game=0");
}
