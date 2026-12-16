// WARP validation for bounded carry-over of this lab's packed raw UAVs.
#include "buffer_flight.h"
#include "transition_pool.h"
#include <chrono>

namespace {
namespace t = TransitionScratch;
namespace l = LargeScratch;
using Clock = std::chrono::steady_clock;

Result replay(ID3D12Device* dev, const Writer& writer, t::Trace trace, UINT seed,
              U64 cap, t::Policy policy) {
    t::Layout layout(seed,trace);
    Scratch pool(b::Budget,cap);
    Flight<t::Layout> first(dev,layout),second(dev,layout);
    Flight<t::Layout>* ring[]={&first,&second};
    Result out;
    U64 liveSum=0, submitNs=0, payload=0;
    UINT carried=0, older=0;
    for (UINT n=0;n<l::Batches;++n) {
        auto& slot=*ring[n%2];
        if (slot.pending) slot.verify(pool,out);
        if (ring[1-n%2]->pending) ++out.overlaps;
        payload+=layout.payload(n);
        const auto start=Clock::now();
        const UINT before=pool.stats.created;
        const UINT retired=layout.prior[n%2];
        layout.prepare(pool,n,policy);
        slot.issue(dev,writer,pool,b::Budget,n,seed);
        layout.submitted(pool,n);
        submitNs+=std::chrono::duration_cast<std::chrono::nanoseconds>(Clock::now()-start).count();
        if (layout.width!=layout.plans[n].width) {
            check(policy!=t::Bounded && before==pool.stats.created,"carried width caused a new allocation");
            check(layout.width*4ull<=b::roundUp(layout.payload(n))*5ull,"carry limit");
            if (layout.width!=retired) {
                check(policy==t::Resident,"unexpected older slot");
                ++older;
            }
            ++carried;
        }
        liveSum+=pool.stats.live;
    }
    for (auto* slot : ring) slot->verify(pool,out);
    pool.collect(l::Batches,false,true);
    const auto& s=out.counters=pool.stats;
    check(!s.live && s.peak<=cap && s.created+s.hits==l::Batches,"scratch accounting");
    check(out.verified==payload && out.overlaps==l::Batches-1,"partial replay");
    if (policy==t::Carry || (policy==t::Resident && trace==t::Zones))
        check(carried,"no carry-over exercised");
    std::printf("TRANSITION WARP trace=%s seed=%u mode=%s created=%u hits=%u carried=%u older=%u peak=%llu "
                "allocated=%llu liveSum=%llu verified=%llu hash=%016llX submit_ns=%llu\n",
                t::names[trace],seed,t::policies[policy],s.created,s.hits,carried,older,s.peak,s.allocated,
                liveSum,out.verified,out.hash,submitNs);
    return out;
}
} // namespace

int main() try {
    ComPtr<IDXGIFactory4> factory;
    ComPtr<IDXGIAdapter1> adapter;
    ComPtr<ID3D12Device> dev;
    hr(CreateDXGIFactory2(0,IID_PPV_ARGS(&factory)));
    hr(factory->EnumWarpAdapter(IID_PPV_ARGS(&adapter)));
    DXGI_ADAPTER_DESC1 info{};
    hr(adapter->GetDesc1(&info));
    check((info.Flags & DXGI_ADAPTER_FLAG_SOFTWARE)!=0,"WARP required");
    hr(D3D12CreateDevice(adapter.Get(),D3D_FEATURE_LEVEL_11_0,IID_PPV_ARGS(&dev)));
    Writer writer(dev.Get());
    const U64 cap=2*allocation(dev.Get(),buffer(t::Layout::Capacity,D3D12_RESOURCE_FLAG_ALLOW_UNORDERED_ACCESS));
    const U64 staging=2*allocation(dev.Get(),buffer(t::Layout::Capacity,D3D12_RESOURCE_FLAG_NONE));
    std::printf("TRANSITION WARP scratchCap=%llu fixedReadbackAllocated=%llu\n",cap,staging);
    // Keep the two original comparisons and replay one old loss of each type.
    struct Case { t::Trace trace; UINT seed; bool regression; };
    constexpr Case cases[]={{t::Zones,0,false},{t::Zones,1,false},
                            {t::Zones,442,true},{t::Scatter,347,true}};
    for (UINT i=0;i<4;++i) {
        const auto test=cases[i];
        Result arms[3]{};
        for (UINT j=0;j<3;++j) {
            const auto policy=static_cast<t::Policy>((i+j)%3);
            arms[policy]=replay(dev.Get(),writer,test.trace,test.seed,cap,policy);
        }
        const auto& base=arms[t::Bounded];
        const auto& carry=arms[t::Carry].counters;
        const auto& resident=arms[t::Resident].counters;
        for (auto& r : arms)
            check(r.hash==base.hash && r.verified==base.verified,"different payloads");
        if (test.regression) {
            check(carry.created>base.counters.created,"old regression not reproduced");
            check(resident.created<=base.counters.created &&
                  resident.allocated<=base.counters.allocated,"old regression remains");
        } else {
            check(carry.created<base.counters.created && carry.allocated<base.counters.allocated,
                  "expected original reuse");
            check(resident.created<=carry.created && resident.allocated<=carry.allocated,
                  "resident policy regression");
        }
    }
    std::puts("TRANSITION PASS WARP seeds=4 modes=3 hardware=0 game=0");
    return 0;
} catch (const std::exception& e) {
    std::fprintf(stderr,"TRANSITION FAIL %s\n",e.what());
    return 1;
}
