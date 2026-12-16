#include "transition_pool.h"
#include <cassert>
#include <cstdio>

namespace t = TransitionScratch;
namespace b = EngineBudget;
namespace l = LargeScratch;
using U64 = unsigned long long;
using enum t::Policy;
constexpr unsigned Seeds=4096, Cap=2*l::Layout::Capacity;

struct Total {
    U64 created=0, allocated=0, liveSum=0, payload=0, peak=0;
    unsigned carries=0, fromOlder=0, carryMisses=0;
};

static unsigned replay(t::Layout layout, t::Policy policy, Total& stats) {
    const bool adaptive=policy!=Bounded;
    b::Pool<unsigned> pool(b::Budget,Cap);
    unsigned pending[2]{}, serial=0;
    for (unsigned n=0;n<l::Batches;++n) {
        unsigned lane=n%2, ticket=n/2+1;
        pool.complete(lane,ticket-1,ticket-1);
        const bool trim=l::pressure(n) || layout.shrink(n,pool.stats.live);
        const unsigned retired=layout.prior[lane];
        const unsigned other=layout.prior[1-lane];
        layout.prepare(pool,n,policy);
        const auto spare=trim ? 0 : pool.stats.live-other-retired;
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
                assert(adaptive && !trim && width*4ull<=b::roundUp(bytes)*5ull);
                assert(width==retired || (policy==Resident && width==spare));
                ++stats.carries;
                stats.fromOlder+=width!=retired;
                stats.carryMisses+=before!=serial;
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
            if (layout.width==retired) assert(pool.stats.live==held);
            else assert(pool.stats.live==held+retired);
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

static void compare(t::Trace trace, unsigned first, unsigned count) {
    Total base,carry,resident;
    unsigned wins=0,losses=0,oldWins=0,oldLosses=0,byteLosses=0;
    unsigned betterThanCarry=0,worseThanCarry=0;
    for (unsigned seed=first;seed<first+count;++seed) {
        t::Layout layout(seed,trace);
        auto b0=base.allocated, r0=resident.allocated;
        const unsigned before=replay(layout,Bounded,base);
        const unsigned old=replay(layout,Carry,carry);
        const unsigned after=replay(layout,Resident,resident);
        wins+=before>after;
        losses+=before<after;
        oldWins+=before>old;
        oldLosses+=before<old;
        betterThanCarry+=old>after;
        worseThanCarry+=old<after;
        byteLosses+=(resident.allocated-r0)>(base.allocated-b0);
    }
    std::printf("TRANSITION CPU trace=%s first=%u seeds=%u bounded/carry/resident "
                "created=%llu/%llu/%llu allocated=%llu/%llu/%llu "
                "peak=%llu/%llu/%llu liveSum=%llu/%llu/%llu "
                "wins=%u losses=%u oldWins=%u oldLosses=%u byteLosses=%u "
                "betterThanCarry=%u worseThanCarry=%u carries=%u older=%u carryMisses=%u\n",
                t::names[trace],first,count,base.created,carry.created,resident.created,
                base.allocated,carry.allocated,resident.allocated,
                base.peak,carry.peak,resident.peak,base.liveSum,carry.liveSum,resident.liveSum,
                wins,losses,oldWins,oldLosses,byteLosses,betterThanCarry,worseThanCarry,
                resident.carries,resident.fromOlder,resident.carryMisses);
    std::fflush(stdout);
    for (const auto& result : {carry,resident}) {
        assert(base.payload==result.payload && result.peak<=Cap && !result.carryMisses);
        if (trace==t::Zones || trace==t::Original || trace==t::Scatter) {
            assert(result.created<base.created && result.allocated<base.allocated);
            assert(result.liveSum<=base.liveSum);
        } else {
            assert(!wins && !losses && !oldLosses && !byteLosses);
            assert(base.created==result.created && base.allocated==result.allocated);
            assert(base.liveSum==result.liveSum && base.peak==result.peak);
        }
    }
    if (trace==t::Zones || trace==t::Scatter) {
        if (!first) {
            assert(oldLosses==(trace==t::Zones ? 6u : 4u));
            assert(!losses);
        }
        assert(resident.fromOlder && betterThanCarry>worseThanCarry);
        assert(losses<oldLosses && resident.created<carry.created && resident.allocated<carry.allocated);
    }
}

// With a padded device allocation, two occupied buffers can cost exactly
// as much as three unpadded ones. An inferred third width would be a miss.
static void paddedDevice(bool padded) {
    t::Layout layout(0,t::Original);
    layout.plans={};
    b::Pool<unsigned> pool(b::Budget,Cap);
    unsigned serial=0;
    const unsigned units[]={80,64,padded ? 80u : 60u,72};
    for (unsigned n=0;n<4;++n) {
        auto& plan=layout.plans[n];
        plan.count=1;
        plan.lengths[0]=plan.total=plan.width=units[n]*b::Unit;
        unsigned lane=n%2, ticket=n/2+1;
        pool.complete(lane,ticket-1,ticket-1);
        if (n==3)
            assert(pool.stats.live==b::Bytes(layout.prior[0])+layout.prior[1]+layout.oldest);
        layout.prepare(pool,n,Resident);
        const auto before=serial;
        if (n==3) assert(layout.width==(padded ? 72u : 80u)*b::Unit);
        pool.acquire(lane,ticket,layout.width,layout.width+(padded?40u*b::Unit:0u),
                     n,[&]{return ++serial;});
        if (n==3) assert(serial==before+unsigned(padded));
        layout.submitted(pool,n);
    }
    for (unsigned lane=0;lane<2;++lane) pool.complete(lane,2,2);
    pool.collect(4,false,true);
    assert(!pool.stats.live);
}

int main() {
    paddedDevice(true);
    paddedDevice(false);
    for (auto trace : {t::Original,t::Zones,t::Scatter,t::Rising,t::Cycle})
        compare(trace,0,Seeds);
    for (auto trace : {t::Zones,t::Scatter})
        compare(trace,1u<<20,32768);
    std::puts("TRANSITION CPU PASS two_lanes=1 hardware=0 game=0");
}
