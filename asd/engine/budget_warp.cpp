#include "buffer_flight.h"

namespace {
struct Small {
    static constexpr UINT Capacity = 6 * b::Unit;
    UINT jobs(UINT) const { return b::Jobs; }
    UINT length(UINT n, UINT i) const { return b::length(n,i); }
    template<class F> void requests(b::Mode mode, UINT n, F f) const { b::requests(mode,n,f); }
};

Result trial(ID3D12Device* dev, const Writer& writer, b::Mode mode, UINT repeat, U64 cap) {
    Scratch pool(mode, cap);
    const Small layout;
    Flight<Small> first(dev,layout), second(dev,layout);
    Flight<Small>* ring[] = {&first, &second};
    Result out;
    for (UINT n = 0; n < b::Batches; ++n) {
        auto& f = *ring[n % 2];
        if (f.pending) f.verify(pool, out);
        pool.collect(n, b::pressure(n));
        if (ring[1 - n % 2]->pending) ++out.overlaps;
        f.issue(dev, writer, pool, mode, n, repeat);
    }
    for (UINT n = b::Batches - 2; n < b::Batches; ++n) ring[n % 2]->verify(pool, out);
    pool.collect(b::Batches, false, true);
    out.counters = pool.stats;
    const auto& s = out.counters;
    check(s.live == 0 && out.overlaps == b::Batches - 1, "lifetime");
    check(s.created + s.hits == b::Batches * (mode <= b::Keep ? b::Jobs : 1), "accounting");
    const char* names[] = {"fresh", "keep", "packed", "budget"};
    std::printf("BUDGET WARP run=%u mode=%s created=%u hits=%u allocated=%llu peak=%llu "
                "cold=%llu pressure=%llu evicted=%llu verified=%llu hash=%016llX overlaps=%u\n",
                repeat, names[mode], s.created, s.hits, s.allocated, s.peak, s.cold, s.pressure,
                s.evicted, out.verified, out.hash, out.overlaps);
    return out;
}
} // namespace

int main() try {
    ComPtr<IDXGIFactory4> factory;
    ComPtr<IDXGIAdapter1> adapter;
    ComPtr<ID3D12Device> dev;
    hr(CreateDXGIFactory2(0, IID_PPV_ARGS(&factory)));
    hr(factory->EnumWarpAdapter(IID_PPV_ARGS(&adapter)));
    DXGI_ADAPTER_DESC1 info{};
    hr(adapter->GetDesc1(&info));
    check((info.Flags & DXGI_ADAPTER_FLAG_SOFTWARE) != 0, "software adapter required");
    hr(D3D12CreateDevice(adapter.Get(), D3D_FEATURE_LEVEL_11_0, IID_PPV_ARGS(&dev)));
    Writer writer(dev.Get());
    const U64 cap = 2 * allocation(dev.Get(), buffer(Small::Capacity, D3D12_RESOURCE_FLAG_ALLOW_UNORDERED_ACCESS));
    const U64 staging = 2 * allocation(dev.Get(), buffer(Small::Capacity, D3D12_RESOURCE_FLAG_NONE));
    std::printf("BUDGET scratchCap=%llu fixedReadbackAllocated=%llu\n", cap, staging);
    for (UINT r = 0; r < 3; ++r) {
        Result rows[4];
        for (UINT i = 0; i < 4; ++i) {
            auto mode = b::Mode((r + i) % 4);
            rows[mode] = trial(dev.Get(), writer, mode, r, cap);
        }
        const auto& ref = rows[b::Budget];
        const auto& best = ref.counters;
        check(best.peak <= cap && best.peak == rows[b::Packed].counters.peak &&
              best.hits && best.cold && best.pressure && best.evicted, "budget controls");
        for (auto mode : {b::Fresh, b::Keep, b::Packed}) {
            const auto& row = rows[mode];
            check(row.hash == ref.hash && row.verified == ref.verified, "work changed");
            check(best.created < row.counters.created && best.allocated < row.counters.allocated &&
                  (mode == b::Packed || best.peak < row.counters.peak), "allocation comparison");
        }
    }
    std::puts("BUDGET PASS WARP runs=3 modes=4 batches=32 outstanding=2 acquireWaits=0");
    return 0;
} catch (const std::exception& e) {
    std::fprintf(stderr, "BUDGET FAIL %s\n", e.what());
    return 1;
}
