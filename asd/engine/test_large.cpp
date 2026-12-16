#include "large.h"
#include <array>
#include <cassert>
#include <cstdio>
#include <set>

namespace l = LargeScratch;
namespace b = EngineBudget;
using U64 = std::uint64_t;

int main() {
    for (unsigned seed=0; seed<64; ++seed) {
        std::array<b::Counters,4> counts{};
        U64 referenceBytes = 0;
        for (unsigned strategy=0; strategy<4; ++strategy) {
            l::Layout layout(seed, strategy==3);
            const auto mode = l::modes[strategy];
            unsigned serial=0;
            b::Pool<unsigned> pool(mode,2*l::Layout::Capacity);
            std::array<std::set<unsigned>,2> held;
            U64 total=0;
            for (unsigned n=0; n<l::Batches; ++n) {
                const unsigned lane=n%2;
                const unsigned ticket=n/2+1;
                // First notification alone must not release any pending work.
                const auto before=pool.stats.live;
                auto copy=pool;
                copy.complete(lane,ticket-1,0);
                auto baseline=pool;
                baseline.collect(n,true);
                copy.collect(n,true);
                assert(copy.stats.live==baseline.stats.live && before>=copy.stats.live);
                held[lane].clear();
                pool.complete(lane,ticket-1,ticket-1);
                const bool shrink=layout.shrink(n,pool.stats.live);
                pool.collect(n,l::pressure(n)||shrink);
                unsigned next=0, bytes=0;
                layout.requests(mode,n,[&](unsigned width,unsigned start,unsigned end){
                    assert(next==start && start<end && end<=layout.jobs(n));
                    next=end;
                    const unsigned slot=pool.acquire(lane,ticket,width,b::roundUp(width),n,
                                                     [&]{return ++serial;});
                    assert(!held[1-lane].contains(slot));
                    assert(held[lane].insert(slot).second);
                    unsigned used=0;
                    for (unsigned i=start;i<end;++i) {
                        auto len=layout.length(n,i);
                        assert(len && !(len%256) && len/256<=65535);
                        used+=len;
                    }
                    assert(used<=width && width<=l::Layout::Capacity);
                    bytes+=used;
                });
                assert(next==layout.jobs(n) && bytes==layout.payload(n));
                total+=bytes;
                if (strategy==3 && n==13) assert(pool.stats.live<l::Layout::Capacity/8);
            }
            for (unsigned j=0;j<2;++j) pool.complete(j,l::Batches/2,l::Batches/2);
            pool.collect(l::Batches,false,true);
            const auto& s=counts[strategy]=pool.stats;
            assert(!s.live && serial==s.created);
            if (!strategy) referenceBytes=total;
            assert(total==referenceBytes);
            if (!seed) std::printf("LARGE CPU mode=%s created=%u hits=%u peak=%llu allocated=%llu bytes=%llu\n",
                l::names[strategy],s.created,s.hits,(unsigned long long)s.peak,(unsigned long long)s.allocated,
                (unsigned long long)total);
        }
        const auto& best=counts[3];
        assert(best.peak<=2*l::Layout::Capacity && best.pressure && best.hits);
        assert(best.created<counts[2].created && best.allocated<counts[2].allocated);
        assert(counts[2].hits && counts[2].created<counts[1].created);
        assert(counts[1].created==l::Batches && counts[0].created>counts[1].created);
    }
    std::puts("LARGE CPU PASS seeds=64 identities=4 lanes=2 delayed_fence=1");
}
