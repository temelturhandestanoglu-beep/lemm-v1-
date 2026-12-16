// Four independent WARP comparisons with identical logical writes and readback.
// All layouts are generated before timing. No game or driver settings changed.
#include "buffer_flight.h"
#include "large.h"
#include <chrono>

namespace {
namespace l = LargeScratch;
using Clock = std::chrono::steady_clock;

U64 elapsed(Clock::time_point start) {
    return std::chrono::duration_cast<std::chrono::nanoseconds>(Clock::now()-start).count();
}

struct Sample {
    Result result;
    U64 totalNs = 0, submitNs = 0, worstNs = 0;
    U64 atDrop = 0, trimmed = 0, liveSum = 0;
};

Sample measure(ID3D12Device* dev, const Writer& writer, UINT strategy, UINT seed, U64 cap) {
    const auto mode = l::modes[strategy];
    const l::Layout layout(seed,strategy==3);
    Scratch pool(mode,cap);
    Flight<l::Layout> first(dev,layout), second(dev,layout);
    Flight<l::Layout>* ring[] = {&first,&second};
    Sample sample;
    auto& out = sample.result;
    UINT jobs = 0;
    const auto start = Clock::now();
    for (UINT n=0;n<l::Batches;++n) {
        auto& slot = *ring[n%2];
        if (slot.pending) slot.verify(pool,out);
        if (ring[1-n%2]->pending) ++out.overlaps;
        jobs += layout.jobs(n);

        // Time retirement, creation/reuse, command recording, and submit
        // together. CPU verification and readback waits are excluded here.
        const auto begin = Clock::now();
        const bool trim = layout.shrink(n,pool.stats.live);
        const U64 previous = pool.stats.pressure;
        pool.collect(n,l::pressure(n)||trim);
        if (trim && !l::pressure(n)) sample.trimmed += pool.stats.pressure-previous;
        slot.issue(dev,writer,pool,mode,n,seed);
        const auto dt = elapsed(begin);
        sample.submitNs += dt;
        sample.worstNs = std::max(sample.worstNs,dt);
        sample.liveSum += pool.stats.live;
        if (n==13) sample.atDrop = pool.stats.live;
    }
    for (auto* slot : ring) slot->verify(pool,out);
    pool.collect(l::Batches,false,true);
    sample.totalNs = elapsed(start);
    const auto& s = out.counters = pool.stats;
    check(!s.live && out.overlaps==l::Batches-1, "leaked or missing buffer");
    check(s.created+s.hits==(mode==b::Fresh ? jobs : l::Batches), "acquisitions");
    check(mode!=b::Budget || s.peak<=cap, "cap violation");
    std::printf("LARGE WARP seed=%u mode=%s jobs=%u created=%u hits=%u peak=%llu allocated=%llu "
                "liveSum=%llu afterDrop=%llu trimmed=%llu pressure=%llu cold=%llu evicted=%llu "
                "verified=%llu hash=%016llX submit_ns=%llu worst_ns=%llu full_ns=%llu\n",
                seed,l::names[strategy],jobs,s.created,s.hits,s.peak,s.allocated,
                sample.liveSum,sample.atDrop,sample.trimmed,s.pressure-sample.trimmed,s.cold,s.evicted,
                out.verified,out.hash,sample.submitNs,sample.worstNs,sample.totalNs);
    return sample;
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
    const U64 cap = 2*allocation(dev.Get(),buffer(l::Layout::Capacity,D3D12_RESOURCE_FLAG_ALLOW_UNORDERED_ACCESS));
    const U64 staging = 2*allocation(dev.Get(),buffer(l::Layout::Capacity,D3D12_RESOURCE_FLAG_NONE));
    std::printf("LARGE scratchCap=%llu fixedReadbackAllocated=%llu batches=%u\n",cap,staging,l::Batches);
    // Each mode appears once in each position and follows each other once.
    constexpr UINT order[][4] = {{0,1,3,2},{1,2,0,3},{2,3,1,0},{3,0,2,1}};
    for (UINT seed=0;seed<4;++seed) {
        Sample rows[4]{};
        for (auto strategy : order[seed]) rows[strategy] = measure(dev.Get(),writer,strategy,seed,cap);
        const auto& ref = rows[0].result;
        for (auto& r : rows) {
            check(r.result.hash==ref.hash && r.result.verified==ref.verified, "unequal data");
        }
        const auto& exact = rows[2].result.counters;
        const auto& bounded = rows[3].result.counters;
        check(exact.hits && bounded.hits && rows[3].trimmed && bounded.pressure>rows[3].trimmed,
              "expected reuse and pressure");
        check(bounded.created<exact.created && bounded.allocated<exact.allocated &&
              rows[3].atDrop<rows[2].atDrop, "size class regression");
    }
    std::puts("LARGE PASS WARP seeds=4 modes=4 outstanding=2 acquireWaits=0 hardware=0 game=0");
    return 0;
} catch (const std::exception& e) {
    std::fprintf(stderr,"LARGE FAIL %s\n",e.what());
    return 1;
}
