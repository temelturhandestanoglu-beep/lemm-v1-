// Standalone WARP experiment. Every object is local to this device. No game hooks.
// Eight independent region tests per run, each ending in an identical readback.
// The reuse arm alone retains its six default buffers between those tests.
#define WIN32_LEAN_AND_MEAN
#include <windows.h>
#include <d3d12.h>
#include <d3dcompiler.h>
#include <dxgi1_4.h>
#include <wrl/client.h>
#include <algorithm>
#include <array>
#include <cstdint>
#include <cstdio>
#include <stdexcept>

namespace {
using Microsoft::WRL::ComPtr;
using U64 = std::uint64_t;
static_assert(sizeof(void*) == 8);
constexpr UINT Regions = 8, Count = 6;
constexpr UINT Sizes[Count] = {65536, 131072, 65536, 262144, 131072, 98304};
constexpr UINT ReadbackBytes = 1024 * 1024;

void check(bool ok, const char* msg) {
    if (!ok) throw std::runtime_error(msg);
}
void hr(HRESULT v) {
    if (FAILED(v)) {
        std::printf("HEAP HRESULT=0x%08lX\n", static_cast<unsigned long>(v));
        throw std::runtime_error("D3D12");
    }
}

D3D12_RESOURCE_DESC buffer(UINT bytes, D3D12_RESOURCE_FLAGS flags) {
    D3D12_RESOURCE_DESC d{};
    d.Dimension = D3D12_RESOURCE_DIMENSION_BUFFER;
    d.Width = bytes;
    d.Height = d.DepthOrArraySize = d.MipLevels = 1;
    d.SampleDesc.Count = 1;
    d.Layout = D3D12_TEXTURE_LAYOUT_ROW_MAJOR;
    d.Flags = flags;
    return d;
}

bool same(const D3D12_RESOURCE_DESC& a, const D3D12_RESOURCE_DESC& b) {
    return a.Dimension == b.Dimension && a.Alignment == b.Alignment && a.Width == b.Width &&
           a.Height == b.Height && a.DepthOrArraySize == b.DepthOrArraySize &&
           a.MipLevels == b.MipLevels && a.Format == b.Format &&
           a.SampleDesc.Count == b.SampleDesc.Count && a.SampleDesc.Quality == b.SampleDesc.Quality &&
           a.Layout == b.Layout && a.Flags == b.Flags;
}

struct Progress {
    U64 direct, copy;
    bool covers(Progress use) const { return direct >= use.direct && copy >= use.copy; }
};
struct Slot {
    ComPtr<ID3D12Resource> data;
    D3D12_RESOURCE_DESC desc{};
    Progress last{};
    U64 bytes = 0;
    bool ready(const D3D12_RESOURCE_DESC& want, Progress done) const {
        return data && done.covers(last) && same(desc, want);
    }
};
struct Stats {
    UINT created = 0, hits = 0, pendingMiss = 0, replaced = 0;
    U64 requested = 0, createdBytes = 0, peak = 0, verified = 0, digest = 0;
};

// All six requests are live together. Repeated sizes within a region must occupy
// distinct resources. Only the last request changes size halfway through the run.
struct Arena {
    std::array<Slot, Count> slots{};
    Stats stats;
    ID3D12Resource* acquire(ID3D12Device* dev, bool reuse, UINT bytes, Progress done, Progress use) {
        const auto want = buffer(bytes, D3D12_RESOURCE_FLAG_ALLOW_UNORDERED_ACCESS);
        bool pending = false;
        stats.requested += bytes;
        for (auto& s : slots) {
            if (reuse && s.ready(want, done)) {
                ++stats.hits;
                s.last = use;
                return s.data.Get();
            }
            if (s.data && same(s.desc, want) && !done.covers(s.last)) pending = true;
        }
        // The experiment has exactly Count simultaneous requests. A busy slot
        // cannot be overwritten, even on a miss. No wait inside acquisition.
        for (auto& s : slots) {
            if (!done.covers(s.last)) continue;
            if (s.data) ++stats.replaced;
            s.data.Reset();
            const auto info = dev->GetResourceAllocationInfo(0, 1, &want);
            check(info.SizeInBytes >= bytes && info.SizeInBytes != UINT64_MAX, "allocation info");
            D3D12_HEAP_PROPERTIES hp{};
            hp.Type = D3D12_HEAP_TYPE_DEFAULT;
            hp.CreationNodeMask = hp.VisibleNodeMask = 1;
            hr(dev->CreateCommittedResource(&hp, D3D12_HEAP_FLAG_NONE, &want,
                D3D12_RESOURCE_STATE_COMMON, nullptr, IID_PPV_ARGS(&s.data)));
            s.desc = want;
            s.last = use;
            s.bytes = info.SizeInBytes;
            ++stats.created;
            stats.createdBytes += s.bytes;
            stats.pendingMiss += pending;
            U64 live = 0;
            for (auto& item : slots) live += item.bytes;
            stats.peak = std::max(stats.peak, live);
            return s.data.Get();
        }
        throw std::runtime_error("too many simultaneous requests");
    }
};

struct Queue {
    ComPtr<ID3D12CommandQueue> q;
    ComPtr<ID3D12Fence> fence;
    ComPtr<ID3D12CommandAllocator> allocator;
    ComPtr<ID3D12GraphicsCommandList> list;
    Queue(ID3D12Device* dev, D3D12_COMMAND_LIST_TYPE type) {
        D3D12_COMMAND_QUEUE_DESC d{};
        d.Type = type;
        hr(dev->CreateCommandQueue(&d, IID_PPV_ARGS(&q)));
        hr(dev->CreateFence(0, D3D12_FENCE_FLAG_NONE, IID_PPV_ARGS(&fence)));
        hr(dev->CreateCommandAllocator(type, IID_PPV_ARGS(&allocator)));
        hr(dev->CreateCommandList(0, type, allocator.Get(), nullptr, IID_PPV_ARGS(&list)));
        hr(list->Close());
    }
    U64 done() const {
        U64 v = fence->GetCompletedValue();
        check(v != UINT64_MAX, "device removed");
        return v;
    }
    void begin() {
        hr(allocator->Reset());
        hr(list->Reset(allocator.Get(), nullptr));
    }
    void submit(U64 ticket) {
        hr(list->Close());
        ID3D12CommandList* lists[] = {list.Get()};
        q->ExecuteCommandLists(1, lists);
        hr(q->Signal(fence.Get(), ticket));
    }
};

struct Writer {
    ComPtr<ID3D12RootSignature> root;
    ComPtr<ID3D12PipelineState> pso;
    explicit Writer(ID3D12Device* dev) {
        const char code[] = R"(
            RWByteAddressBuffer dst : register(u0);
            cbuffer Params : register(b0) { uint seed; };
            [numthreads(64,1,1)]
            void fill(uint3 id : SV_DispatchThreadID) {
                uint x = (id.x * 2654435761u) ^ seed;
                dst.Store(id.x * 4u, x ^ (x >> 16u));
            })";
        D3D12_ROOT_PARAMETER params[2]{};
        params[0].ParameterType = D3D12_ROOT_PARAMETER_TYPE_UAV;
        params[1].ParameterType = D3D12_ROOT_PARAMETER_TYPE_32BIT_CONSTANTS;
        params[1].Constants = {0, 0, 1};
        D3D12_ROOT_SIGNATURE_DESC sig{};
        sig.NumParameters = 2;
        sig.pParameters = params;
        ComPtr<ID3DBlob> bytes, cs;
        hr(D3D12SerializeRootSignature(&sig, D3D_ROOT_SIGNATURE_VERSION_1, &bytes, nullptr));
        hr(dev->CreateRootSignature(0, bytes->GetBufferPointer(), bytes->GetBufferSize(), IID_PPV_ARGS(&root)));
        hr(D3DCompile(code, sizeof(code)-1, nullptr, nullptr, nullptr, "fill", "cs_5_0",
                      D3DCOMPILE_ENABLE_STRICTNESS, 0, &cs, nullptr));
        D3D12_COMPUTE_PIPELINE_STATE_DESC desc{};
        desc.pRootSignature = root.Get();
        desc.CS = {cs->GetBufferPointer(), cs->GetBufferSize()};
        hr(dev->CreateComputePipelineState(&desc, IID_PPV_ARGS(&pso)));
    }
    void write(ID3D12GraphicsCommandList* cmd, ID3D12Resource* data, UINT size, UINT seed) const {
        check(size % 256 == 0, "full overwrite");
        D3D12_RESOURCE_BARRIER b{};
        b.Type = D3D12_RESOURCE_BARRIER_TYPE_TRANSITION;
        b.Transition = {data, 0, D3D12_RESOURCE_STATE_COMMON, D3D12_RESOURCE_STATE_UNORDERED_ACCESS};
        cmd->ResourceBarrier(1, &b);
        cmd->SetComputeRootSignature(root.Get());
        cmd->SetPipelineState(pso.Get());
        cmd->SetComputeRootUnorderedAccessView(0, data->GetGPUVirtualAddress());
        cmd->SetComputeRoot32BitConstant(1, seed, 0);
        cmd->Dispatch(size / 256, 1, 1);
        std::swap(b.Transition.StateBefore, b.Transition.StateAfter);
        cmd->ResourceBarrier(1, &b);
    }
};

Stats run(ID3D12Device* dev, const Writer& writer, bool reuse, UINT repeat) {
    Queue direct(dev, D3D12_COMMAND_LIST_TYPE_DIRECT), copy(dev, D3D12_COMMAND_LIST_TYPE_COPY);
    Arena arena;
    D3D12_HEAP_PROPERTIES hp{};
    hp.Type = D3D12_HEAP_TYPE_READBACK;
    hp.CreationNodeMask = hp.VisibleNodeMask = 1;
    auto rd = buffer(ReadbackBytes, D3D12_RESOURCE_FLAG_NONE);
    ComPtr<ID3D12Resource> readback;
    hr(dev->CreateCommittedResource(&hp, D3D12_HEAP_FLAG_NONE, &rd,
        D3D12_RESOURCE_STATE_COPY_DEST, nullptr, IID_PPV_ARGS(&readback)));
    for (UINT region = 0; region < Regions; ++region) {
        const Progress done{direct.done(), copy.done()};
        const Progress use{region + 1u, region + 1u};
        const auto length = [&](UINT i) {
            return Sizes[i] + (region >= Regions / 2 && i == Count - 1 ? 256u : 0u);
        };
        const auto seed = [&](UINT i) { return 0x75300000u + repeat * 10000u + region * 100u + i; };
        direct.begin();
        copy.begin();
        UINT at = 0;
        for (UINT i = 0; i < Count; ++i) {
            UINT size = length(i);
            check(at + size <= ReadbackBytes, "readback capacity");
            auto* r = arena.acquire(dev, reuse, size, done, use);
            writer.write(direct.list.Get(), r, size, seed(i));
            // COMMON promotes to COPY_SOURCE and decays on completion of this copy list.
            copy.list->CopyBufferRegion(readback.Get(), at, r, 0, size);
            at += size;
        }
        auto& first = arena.slots.front();
        check(!first.ready(first.desc, done), "reserved resource reused");
        direct.submit(use.direct);
        // The only queue dependency is the actual producer -> readback consumer.
        hr(copy.q->Wait(direct.fence.Get(), use.direct));
        copy.submit(use.copy);
        // End of this independent region test. Both arms need CPU access to verify every word.
        hr(copy.fence->SetEventOnCompletion(use.copy, nullptr));
        Progress complete{direct.done(), copy.done()};
        check(complete.covers(use), "unfinished readback");
        check(!first.ready(first.desc, {done.direct, complete.copy}) &&
              !first.ready(first.desc, {complete.direct, done.copy}), "partial fence guard");
        auto changed = first.desc;
        changed.Flags = D3D12_RESOURCE_FLAG_NONE;
        check(!first.ready(changed, complete) && first.ready(first.desc, complete), "flags guard");
        D3D12_RANGE range{0, at};
        void* raw = nullptr;
        hr(readback->Map(0, &range, &raw));
        auto* words = static_cast<const UINT*>(raw);
        for (UINT i = 0; i < Count; ++i) {
            for (UINT j = 0; j < length(i)/4; ++j) {
                UINT x = (j * 2654435761u) ^ seed(i);
                UINT value = *words++;
                check(value == (x ^ (x >> 16u)), "readback mismatch");
                arena.stats.digest = (arena.stats.digest ^ value) * 1099511628211ull;
            }
        }
        D3D12_RANGE noWrite{};
        readback->Unmap(0, &noWrite);
        arena.stats.verified += at;
        if (!reuse) for (auto& s : arena.slots) s = Slot{};
    }
    const auto& s = arena.stats;
    check(s.verified == s.requested && s.created + s.hits == Count * Regions, "accounting");
    std::printf("HEAP WARP run=%u reuse=%u creates=%u hits=%u pendingMiss=%u replacements=%u "
                "verifiedBytes=%llu scratchAllocatedBytes=%llu peakScratchBytes=%llu hash=%016llX\n",
                repeat, unsigned(reuse), s.created, s.hits, s.pendingMiss, s.replaced,
                s.verified, s.createdBytes, s.peak, s.digest);
    return s;
}
} // namespace

int main() try {
    ComPtr<IDXGIFactory4> factory;
    ComPtr<IDXGIAdapter1> adapter;
    ComPtr<ID3D12Device> device;
    hr(CreateDXGIFactory2(0, IID_PPV_ARGS(&factory)));
    hr(factory->EnumWarpAdapter(IID_PPV_ARGS(&adapter)));
    DXGI_ADAPTER_DESC1 info{};
    hr(adapter->GetDesc1(&info));
    check((info.Flags & DXGI_ADAPTER_FLAG_SOFTWARE) != 0, "software adapter required");
    hr(D3D12CreateDevice(adapter.Get(), D3D_FEATURE_LEVEL_11_0, IID_PPV_ARGS(&device)));
    Writer writer(device.Get());
    for (UINT repeat = 0; repeat < 3; ++repeat) {
        Stats results[2];
        for (UINT k = 0; k < 2; ++k) {
            UINT mode = (k + repeat) % 2;
            results[mode] = run(device.Get(), writer, mode != 0, repeat);
        }
        const auto& a = results[0];
        const auto& b = results[1];
        check(a.created == Regions * Count && b.created == Count + 1 && b.replaced == 1 &&
              b.pendingMiss == 2 && b.createdBytes < a.createdBytes && b.peak == a.peak &&
              a.verified == b.verified && a.digest == b.digest, "paired comparison");
    }
    std::puts("HEAP PASS WARP pairs=3 regionsPerRun=8 direct+copy fullOverwrite=1 acquireWaits=0");
    return 0;
} catch (const std::exception& e) {
    std::fprintf(stderr, "HEAP FAIL %s\n", e.what());
    return 1;
}
