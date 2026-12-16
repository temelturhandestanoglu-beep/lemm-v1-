// Use the previous lab's WARP-only queues, compute shader and descriptor helpers.
#define main heap_experiment_unused
#include "heap_warp.cpp"
#undef main
#include "budget.h"

namespace {
namespace b = EngineBudget;
using Scratch = b::Pool<ComPtr<ID3D12Resource>>;
constexpr UINT Capacity = 6 * b::Unit;

U64 allocation(ID3D12Device* dev, const D3D12_RESOURCE_DESC& d) {
    auto size = dev->GetResourceAllocationInfo(0, 1, &d).SizeInBytes;
    check(size >= d.Width && size != UINT64_MAX, "allocation size");
    return size;
}
ComPtr<ID3D12Resource> createBuffer(ID3D12Device* dev, const D3D12_RESOURCE_DESC& d, bool read = false) {
    D3D12_HEAP_PROPERTIES hp{};
    hp.Type = read ? D3D12_HEAP_TYPE_READBACK : D3D12_HEAP_TYPE_DEFAULT;
    hp.CreationNodeMask = hp.VisibleNodeMask = 1;
    ComPtr<ID3D12Resource> r;
    hr(dev->CreateCommittedResource(&hp, D3D12_HEAP_FLAG_NONE, &d,
        read ? D3D12_RESOURCE_STATE_COPY_DEST : D3D12_RESOURCE_STATE_COMMON, nullptr, IID_PPV_ARGS(&r)));
    return r;
}

struct Result {
    b::Counters counters;
    U64 verified = 0, hash = 14695981039346656037ull;
    UINT overlaps = 0;
};

// Independent direct/copy queue pairs. Entry ownership remains outstanding
// until both fences AND the readback of that batch have been acknowledged.
struct Flight {
    Queue direct, copy;
    ComPtr<ID3D12Resource> readback;
    UINT batch = 0, used = 0, salt = 0;
    U64 pending = 0;
    explicit Flight(ID3D12Device* dev) : direct(dev, D3D12_COMMAND_LIST_TYPE_DIRECT),
        copy(dev, D3D12_COMMAND_LIST_TYPE_COPY),
        readback(createBuffer(dev, buffer(Capacity, D3D12_RESOURCE_FLAG_NONE), true)) {}
    ~Flight() {
        if (pending && copy.fence->GetCompletedValue() < pending)
            copy.fence->SetEventOnCompletion(pending, nullptr);
    }

    void issue(ID3D12Device* dev, const Writer& writer, Scratch& pool, b::Mode mode, UINT n, UINT repeat) {
        check(!pending, "busy command allocator");
        const U64 ticket = n / 2 + 1;
        batch = n;
        salt = (repeat + 1) * 100000u + n * 100;
        used = 0;
        direct.begin();
        copy.begin();
        auto* cmd = direct.list.Get();
        cmd->SetComputeRootSignature(writer.root.Get());
        cmd->SetPipelineState(writer.pso.Get());
        b::requests(mode, n, [&](UINT width, UINT start, UINT end) {
            auto d = buffer(width, D3D12_RESOURCE_FLAG_ALLOW_UNORDERED_ACCESS);
            auto r = pool.acquire(n % 2, ticket, width, allocation(dev, d), n,
                                  [&] { return createBuffer(dev, d); });
            D3D12_RESOURCE_BARRIER barrier{};
            barrier.Type = D3D12_RESOURCE_BARRIER_TYPE_TRANSITION;
            barrier.Transition = {r.Get(), 0, D3D12_RESOURCE_STATE_COMMON, D3D12_RESOURCE_STATE_UNORDERED_ACCESS};
            cmd->ResourceBarrier(1, &barrier);
            UINT offset = 0;
            for (UINT i = start; i < end; ++i) {
                UINT bytes = b::length(n, i);
                check(bytes && bytes % 256 == 0 && offset + bytes <= width, "invalid raw view");
                // This shader overwrites exactly [offset, offset + bytes). No aliases,
                // counters, input data or accesses to unused capacity.
                cmd->SetComputeRootUnorderedAccessView(0, r->GetGPUVirtualAddress() + offset);
                cmd->SetComputeRoot32BitConstant(1, salt + i, 0);
                cmd->Dispatch(bytes / 256, 1, 1);
                offset += bytes;
            }
            std::swap(barrier.Transition.StateBefore, barrier.Transition.StateAfter);
            cmd->ResourceBarrier(1, &barrier);
            check(used + offset <= Capacity, "readback capacity");
            copy.list->CopyBufferRegion(readback.Get(), used, r.Get(), 0, offset);
            used += offset;
        });
        direct.submit(ticket);
        hr(copy.q->Wait(direct.fence.Get(), ticket));
        copy.submit(ticket);
        pending = ticket;
    }

    void verify(Scratch& pool, Result& out) {
        check(pending != 0, "empty batch");
        // Identical two-slot readback schedule for all modes. Allocation never waits.
        if (copy.fence->GetCompletedValue() < pending)
            hr(copy.fence->SetEventOnCompletion(pending, nullptr));
        U64 graphics = direct.fence->GetCompletedValue(), copies = copy.fence->GetCompletedValue();
        if (graphics == UINT64_MAX || copies == UINT64_MAX) {
            pool.complete(batch % 2, graphics, copies);
            throw std::runtime_error("device removed");
        }
        check(graphics >= pending && copies >= pending, "incomplete transfer");
        void* raw = nullptr;
        D3D12_RANGE read{0, used};
        hr(readback->Map(0, &read, &raw));
        auto* words = static_cast<const UINT*>(raw);
        UINT count = 0;
        bool equal = true;
        for (UINT i = 0; i < b::Jobs; ++i) {
            for (UINT j = 0; j < b::length(batch, i) / 4; ++j) {
                UINT v = (j * 2654435761u) ^ (salt + i);
                UINT got = words[count++];
                equal &= got == (v ^ (v >> 16u));
                out.hash = (out.hash ^ got) * 1099511628211ull;
            }
        }
        D3D12_RANGE noWrite{};
        readback->Unmap(0, &noWrite);
        check(equal && count * 4 == used, "wrong scratch data");
        out.verified += used;
        pool.complete(batch % 2, graphics, copies);
        pending = 0;
    }
};

Result trial(ID3D12Device* dev, const Writer& writer, b::Mode mode, UINT repeat, U64 cap) {
    Scratch pool(mode, cap);
    Flight first(dev), second(dev);
    Flight* ring[] = {&first, &second};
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
    const U64 cap = 2 * allocation(dev.Get(), buffer(Capacity, D3D12_RESOURCE_FLAG_ALLOW_UNORDERED_ACCESS));
    const U64 staging = 2 * allocation(dev.Get(), buffer(Capacity, D3D12_RESOURCE_FLAG_NONE));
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
