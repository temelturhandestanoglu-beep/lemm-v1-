// WARP validation for bounded carry-over of this lab's packed raw UAVs.
#include "buffer_flight.h"
#include "transition_pool.h"
#include <chrono>

namespace {
namespace t = TransitionScratch;
namespace l = LargeScratch;
using Clock = std::chrono::steady_clock;

Result replay(ID3D12Device* dev, const Writer& writer, UINT seed, U64 cap, bool adaptive) {
    t::Layout layout(seed,t::Zones);
    Scratch pool(b::Budget,cap);
    Flight<t::Layout> first(dev,layout),second(dev,layout);
    Flight<t::Layout>* ring[]={&first,&second};
    Result out;
    U64 liveSum=0, submitNs=0, payload=0;
    UINT carried=0;
    for (UINT n=0;n<l::Batches;++n) {
        auto& slot=*ring[n%2];
        if (slot.pending) slot.verify(pool,out);
        if (ring[1-n%2]->pending) ++out.overlaps;
        payload+=layout.payload(n);
        const auto start=Clock::now();
        const UINT before=pool.stats.created;
        layout.prepare(pool,n,adaptive);
        slot.issue(dev,writer,pool,b::Budget,n,seed);
        layout.submitted(pool,n);
        submitNs+=std::chrono::duration_cast<std::chrono::nanoseconds>(Clock::now()-start).count();
        if (layout.width!=layout.plans[n].width) {
            check(adaptive && before==pool.stats.created,"carried width caused a new allocation");
            ++carried;
        }
        liveSum+=pool.stats.live;
    }
    for (auto* slot : ring) slot->verify(pool,out);
    pool.collect(l::Batches,false,true);
    const auto& s=out.counters=pool.stats;
    check(!s.live && s.peak<=cap && s.created+s.hits==l::Batches,"scratch accounting");
    check(out.verified==payload && out.overlaps==l::Batches-1,"partial replay");
    check(!adaptive || carried,"no carry-over exercised");
    std::printf("TRANSITION WARP seed=%u mode=%s created=%u hits=%u carried=%u peak=%llu "
                "allocated=%llu liveSum=%llu verified=%llu hash=%016llX submit_ns=%llu\n",
                seed,adaptive?"carry":"bounded",s.created,s.hits,carried,s.peak,s.allocated,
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
    for (UINT seed=0;seed<2;++seed) {
        Result arms[2]{};
        for (UINT j=0;j<2;++j) {
            const UINT arm=j^seed;
            arms[arm]=replay(dev.Get(),writer,seed,cap,arm!=0);
        }
        const auto& base=arms[0];
        const auto& carry=arms[1];
        check(base.hash==carry.hash && base.verified==carry.verified,"different payloads");
        check(carry.counters.created<base.counters.created &&
              carry.counters.allocated<base.counters.allocated,"expected reuse");
    }
    std::puts("TRANSITION PASS WARP seeds=2 modes=2 hardware=0 game=0");
    return 0;
} catch (const std::exception& e) {
    std::fprintf(stderr,"TRANSITION FAIL %s\n",e.what());
    return 1;
}
