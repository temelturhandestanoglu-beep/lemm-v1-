// Standalone D3D12 lab. Only these 12 immutable recipes, their device and shaders
// are in scope. No game, injection, driver cache edit, extra preload or simulated delay.
#include <windows.h>
#include <d3d12.h>
#include <d3dcompiler.h>
#include <dxgi1_4.h>
#include <wrl/client.h>
#include "slots.h"
#include <array>
#include <chrono>
#include <cstdio>
#include <cstring>
#include <fcntl.h>
#include <io.h>
#include <stdexcept>
#include <string>
#include <vector>

using Microsoft::WRL::ComPtr;
using State = ComPtr<ID3D12PipelineState>;
using Buffer = ComPtr<ID3D12Resource>;
using Blob = ComPtr<ID3DBlob>;
using Clock = std::chrono::steady_clock;

static void check(HRESULT hr) {
    if (FAILED(hr)) {
        std::printf("HRESULT 0x%08x\n", static_cast<unsigned>(hr));
        throw std::runtime_error("Direct3D call failed");
    }
}
static void require(bool test, const char* reason) {
    if (!test) throw std::runtime_error(reason);
}
static Blob compile(const std::string& code, const char* target) {
    Blob out, log;
    auto hr = D3DCompile(code.data(), code.size(), nullptr, nullptr, nullptr, "main", target, 0, 0, &out, &log);
    if (FAILED(hr) && log) std::puts(static_cast<const char*>(log->GetBufferPointer()));
    check(hr);
    return out;
}
static D3D12_SHADER_BYTECODE bytes(const Blob& b) { return {b->GetBufferPointer(), b->GetBufferSize()}; }

constexpr unsigned Count = 12, W = 8, H = 4, Row = 256, Stride = H * Row;
constexpr unsigned Rounds = 6;
struct Recipe {
    unsigned id;
    bool operator==(const Recipe&) const = default;
    // Only the target format changes between the first and second four draws.
    bool compute() const { return id >= 8; }
    unsigned effect() const { return id % 4; }
    DXGI_FORMAT format() const {
        return id < 4 ? DXGI_FORMAT_R8G8B8A8_UNORM : DXGI_FORMAT_B8G8R8A8_UNORM;
    }
};
struct Stats {
    unsigned creates = 0, loads = 0, stores = 0, hits = 0, pixels = 0, values = 0;
    long long ns = 0, first = 0;
};

struct Lab {
    ComPtr<ID3D12Device1> d;
    ComPtr<ID3D12CommandQueue> queue;
    ComPtr<ID3D12CommandAllocator> allocator;
    ComPtr<ID3D12GraphicsCommandList> list;
    ComPtr<ID3D12Fence> fence;
    ComPtr<ID3D12RootSignature> root;
    ComPtr<ID3D12DescriptorHeap> views;
    D3D12_CPU_DESCRIPTOR_HANDLE rtv[2]{};
    Blob vs, ps[4], cs[4];
    Buffer targets[2], output, readback;
    UINT64 serial = 0;

    Buffer resource(DXGI_FORMAT format, unsigned size, D3D12_HEAP_TYPE type, D3D12_RESOURCE_STATES state,
                    D3D12_RESOURCE_FLAGS flags) {
        D3D12_HEAP_PROPERTIES heap{};
        heap.Type = type;
        heap.CreationNodeMask = heap.VisibleNodeMask = 1;
        D3D12_RESOURCE_DESC desc{};
        const bool buffer = format == DXGI_FORMAT_UNKNOWN;
        desc.Dimension = buffer ? D3D12_RESOURCE_DIMENSION_BUFFER : D3D12_RESOURCE_DIMENSION_TEXTURE2D;
        desc.Width = buffer ? size : W;
        desc.Height = buffer ? 1 : H;
        desc.MipLevels = desc.DepthOrArraySize = desc.SampleDesc.Count = 1;
        desc.Format = format;
        desc.Layout = buffer ? D3D12_TEXTURE_LAYOUT_ROW_MAJOR : D3D12_TEXTURE_LAYOUT_UNKNOWN;
        desc.Flags = flags;
        Buffer result;
        check(d->CreateCommittedResource(&heap, D3D12_HEAP_FLAG_NONE, &desc, state, nullptr,
                                         IID_PPV_ARGS(&result)));
        return result;
    }

    Lab() {
        ComPtr<IDXGIFactory4> factory;
        ComPtr<IDXGIAdapter1> warp;
        check(CreateDXGIFactory1(IID_PPV_ARGS(&factory)));
        check(factory->EnumWarpAdapter(IID_PPV_ARGS(&warp)));
        check(D3D12CreateDevice(warp.Get(), D3D_FEATURE_LEVEL_11_0, IID_PPV_ARGS(&d)));
        D3D12_COMMAND_QUEUE_DESC q{};
        check(d->CreateCommandQueue(&q, IID_PPV_ARGS(&queue)));
        check(d->CreateCommandAllocator(q.Type, IID_PPV_ARGS(&allocator)));
        check(d->CreateCommandList(0, q.Type, allocator.Get(), nullptr, IID_PPV_ARGS(&list)));
        check(list->Close());
        check(d->CreateFence(0, D3D12_FENCE_FLAG_NONE, IID_PPV_ARGS(&fence)));
        D3D12_ROOT_PARAMETER p{};
        p.ParameterType = D3D12_ROOT_PARAMETER_TYPE_UAV;
        p.ShaderVisibility = D3D12_SHADER_VISIBILITY_ALL;
        D3D12_ROOT_SIGNATURE_DESC sig{};
        sig.pParameters = &p;
        sig.NumParameters = 1;
        Blob signature;
        check(D3D12SerializeRootSignature(&sig, D3D_ROOT_SIGNATURE_VERSION_1, &signature, nullptr));
        check(d->CreateRootSignature(0, signature->GetBufferPointer(), signature->GetBufferSize(),
                                     IID_PPV_ARGS(&root)));
        vs = compile("float4 main(uint i:SV_VertexID):SV_Position {"
                     "return float4(i==1?3.0:-1.0, i==2?3.0:-1.0,0.0,1.0);}", "vs_5_0");
        for (unsigned i = 0; i < 4; ++i) {
            ps[i] = compile("float4 main():SV_Target {return float4(" + std::to_string(40+i) +
                            ",99,201,255)/255.0;}", "ps_5_0");
            cs[i] = compile("RWByteAddressBuffer a:register(u0); [numthreads(1,1,1)] void main(){a.Store(0," +
                            std::to_string(30400+i) + "u);}", "cs_5_0");
        }
        D3D12_DESCRIPTOR_HEAP_DESC desc{};
        desc.Type = D3D12_DESCRIPTOR_HEAP_TYPE_RTV;
        desc.NumDescriptors = 2;
        check(d->CreateDescriptorHeap(&desc, IID_PPV_ARGS(&views)));
        for (unsigned i = 0; i < 2; ++i) {
            targets[i] = resource(Recipe{4*i}.format(), 0, D3D12_HEAP_TYPE_DEFAULT,
                                  D3D12_RESOURCE_STATE_RENDER_TARGET, D3D12_RESOURCE_FLAG_ALLOW_RENDER_TARGET);
            rtv[i] = views->GetCPUDescriptorHandleForHeapStart();
            rtv[i].ptr += i*d->GetDescriptorHandleIncrementSize(desc.Type);
            d->CreateRenderTargetView(targets[i].Get(), nullptr, rtv[i]);
        }
        output = resource(DXGI_FORMAT_UNKNOWN, 256, D3D12_HEAP_TYPE_DEFAULT,
                          D3D12_RESOURCE_STATE_UNORDERED_ACCESS, D3D12_RESOURCE_FLAG_ALLOW_UNORDERED_ACCESS);
        readback = resource(DXGI_FORMAT_UNKNOWN, Count*Stride, D3D12_HEAP_TYPE_READBACK,
                            D3D12_RESOURCE_STATE_COPY_DEST, D3D12_RESOURCE_FLAG_NONE);
    }

    // Describe the same state for Create and Load. No external user-supplied descriptors.
    D3D12_GRAPHICS_PIPELINE_STATE_DESC graphics(Recipe r) const {
        D3D12_GRAPHICS_PIPELINE_STATE_DESC g{};
        g.pRootSignature = root.Get();
        g.VS = bytes(vs);
        g.PS = bytes(ps[r.effect()]);
        g.RasterizerState.FillMode = D3D12_FILL_MODE_SOLID;
        g.RasterizerState.CullMode = D3D12_CULL_MODE_NONE;
        g.RasterizerState.DepthClipEnable = TRUE;
        auto& t = g.BlendState.RenderTarget[0];
        t.SrcBlend = t.SrcBlendAlpha = D3D12_BLEND_ONE;
        t.DestBlend = t.DestBlendAlpha = D3D12_BLEND_ZERO;
        t.BlendOp = t.BlendOpAlpha = D3D12_BLEND_OP_ADD;
        t.LogicOp = D3D12_LOGIC_OP_NOOP;
        t.RenderTargetWriteMask = D3D12_COLOR_WRITE_ENABLE_ALL;
        g.DepthStencilState.DepthFunc = D3D12_COMPARISON_FUNC_ALWAYS;
        g.DepthStencilState.FrontFace = {D3D12_STENCIL_OP_KEEP,D3D12_STENCIL_OP_KEEP,
                                         D3D12_STENCIL_OP_KEEP,D3D12_COMPARISON_FUNC_ALWAYS};
        g.DepthStencilState.BackFace = g.DepthStencilState.FrontFace;
        g.PrimitiveTopologyType = D3D12_PRIMITIVE_TOPOLOGY_TYPE_TRIANGLE;
        g.SampleMask = UINT_MAX;
        g.SampleDesc.Count = g.NumRenderTargets = 1;
        g.RTVFormats[0] = r.format();
        return g;
    }
    D3D12_COMPUTE_PIPELINE_STATE_DESC compute(Recipe r) const {
        D3D12_COMPUTE_PIPELINE_STATE_DESC c{};
        c.pRootSignature = root.Get();
        c.CS = bytes(cs[r.effect()]);
        return c;
    }
    State make(Recipe r, Stats& stats) {
        State state;
        if (r.compute()) {
            auto c = compute(r);
            check(d->CreateComputePipelineState(&c, IID_PPV_ARGS(&state)));
        } else {
            auto g = graphics(r);
            check(d->CreateGraphicsPipelineState(&g, IID_PPV_ARGS(&state)));
        }
        ++stats.creates;
        return state;
    }

    void barrier(ID3D12Resource* target, D3D12_RESOURCE_STATES from, D3D12_RESOURCE_STATES to) {
        D3D12_RESOURCE_BARRIER b{};
        b.Type = D3D12_RESOURCE_BARRIER_TYPE_TRANSITION;
        b.Transition = {target, D3D12_RESOURCE_BARRIER_ALL_SUBRESOURCES, from, to};
        list->ResourceBarrier(1, &b);
    }
    void issue(Recipe r, const State& ready) {
        constexpr auto copy = D3D12_RESOURCE_STATE_COPY_SOURCE;
        list->SetPipelineState(ready.Get());
        if (r.compute()) {
            list->SetComputeRootSignature(root.Get());
            list->SetComputeRootUnorderedAccessView(0, output->GetGPUVirtualAddress());
            list->Dispatch(1,1,1);
            barrier(output.Get(), D3D12_RESOURCE_STATE_UNORDERED_ACCESS, copy);
            list->CopyBufferRegion(readback.Get(), r.id*Stride, output.Get(), 0, 4);
            barrier(output.Get(), copy, D3D12_RESOURCE_STATE_UNORDERED_ACCESS);
            return;
        }
        unsigned i = r.id / 4;
        const D3D12_VIEWPORT view{0, 0, float(W), float(H), 0, 1};
        const D3D12_RECT rect{0,0,W,H};
        const float black[4]{};
        list->ClearRenderTargetView(rtv[i], black, 0, nullptr);
        list->SetGraphicsRootSignature(root.Get());
        list->RSSetViewports(1, &view);
        list->RSSetScissorRects(1, &rect);
        list->IASetPrimitiveTopology(D3D_PRIMITIVE_TOPOLOGY_TRIANGLELIST);
        list->OMSetRenderTargets(1, &rtv[i], FALSE, nullptr);
        list->DrawInstanced(3,1,0,0);
        barrier(targets[i].Get(), D3D12_RESOURCE_STATE_RENDER_TARGET, copy);
        D3D12_TEXTURE_COPY_LOCATION src{}, dst{};
        src.pResource = targets[i].Get();
        src.Type = D3D12_TEXTURE_COPY_TYPE_SUBRESOURCE_INDEX;
        dst.pResource = readback.Get();
        dst.Type = D3D12_TEXTURE_COPY_TYPE_PLACED_FOOTPRINT;
        dst.PlacedFootprint = {r.id*Stride, {r.format(), W,H,1,Row}};
        list->CopyTextureRegion(&dst,0,0,0,&src,nullptr);
        barrier(targets[i].Get(), copy, D3D12_RESOURCE_STATE_RENDER_TARGET);
    }

    void submit() {
        check(list->Close());
        ID3D12CommandList* commands[] = {list.Get()};
        queue->ExecuteCommandLists(1, commands);
        check(queue->Signal(fence.Get(), ++serial));
    }
    void verify(Stats& stats, unsigned issued = (1u << Count) - 1u, bool submitted = false) {
        if (!submitted) submit();
        // Synchronization is for the test harness to inspect a complete batch only.
        HANDLE event = CreateEventW(nullptr, FALSE, FALSE, nullptr);
        require(event != nullptr, "no fence event");
        auto hr = fence->SetEventOnCompletion(serial, event);
        DWORD waited = SUCCEEDED(hr) ? WaitForSingleObject(event, 15000) : WAIT_FAILED;
        CloseHandle(event);
        check(hr);
        require(waited == WAIT_OBJECT_0 && fence->GetCompletedValue() == serial, "readback timeout");
        check(d->GetDeviceRemovedReason());
        D3D12_RANGE range{0,Count*Stride}, none{};
        void* mapped = nullptr;
        check(readback->Map(0,&range,&mapped));
        bool match = true;
        for (unsigned i = 0; i < Count; ++i) {
            if (!(issued & (1u << i))) continue;
            const auto* pixel = static_cast<const unsigned char*>(mapped) + i*Stride;
            if (i >= 8) {
                unsigned got;
                std::memcpy(&got, pixel, 4);
                match &= got == 30400 + i%4;
                ++stats.values;
            } else {
                for (unsigned y=0; y<H; ++y) for (unsigned x=0; x<W; ++x) {
                    const auto* p = pixel + y*Row + x*4;
                    match &= p[i<4?0:2] == 40+i%4 && p[1] == 99 && p[i<4?2:0] == 201 && p[3] == 255;
                    ++stats.pixels;
                }
            }
        }
        readback->Unmap(0,&none);
        require(match,"wrong shader output or format");
    }
    template<class Fetch> Stats run(const char* name, unsigned rounds, Fetch fetch) {
        Stats s;
        for (unsigned round=0; round<rounds; ++round) {
            check(allocator->Reset());
            check(list->Reset(allocator.Get(),nullptr));
            std::array<State, Count> live;
            for (unsigned k=0; k<Count; ++k) {
                Recipe r{(round*7+k*5)%Count};
                const auto t = Clock::now();
                live[k] = fetch(r,s);
                s.ns += std::chrono::duration_cast<std::chrono::nanoseconds>(Clock::now()-t).count();
                require(bool(live[k]),"missing PSO");
                issue(r, live[k]);
            }
            verify(s);
            if (!round) {
                require(s.hits == 0,"unexpected first pass hit");
                s.first = s.ns;
            }
        }
        require(s.pixels == rounds*8*W*H && s.values == rounds*4, "incomplete output");
        std::printf("PSO %s requests=%u creates=%u retained=%u stores=%u loads=%u pixels=%u values=%u first_ns=%lld lookup_ns=%lld\n",
                    name, rounds*Count, s.creates, s.hits, s.stores, s.loads, s.pixels, s.values, s.first, s.ns);
        return s;
    }

    // Single producer. Don't issue concurrent loads for the same PSO.
    void library(bool exportOnly=false, bool restoreOnly=false) {
        D3D12_FEATURE_DATA_SHADER_CACHE feature{};
        HRESULT hr = d->CheckFeatureSupport(D3D12_FEATURE_SHADER_CACHE,&feature,sizeof(feature));
        std::printf("PSO WARP shader_cache_hr=0x%08x flags=0x%x\n", unsigned(hr), unsigned(feature.SupportFlags));
        if (hr == E_INVALIDARG || (SUCCEEDED(hr) && !(feature.SupportFlags & D3D12_SHADER_CACHE_SUPPORT_LIBRARY))) {
            std::puts("PSO LIBRARY UNSUPPORTED no library result");
            return;
        }
        check(hr);
        // The CI harness can pass its own bytes between isolated processes over a pipe.
        // No external files. Storage must remain alive until after library release.
        std::vector<unsigned char> storage;
        ComPtr<ID3D12PipelineLibrary> lib;
        auto key = [](Recipe r) { return L"fixture_1_" + std::to_wstring(r.id); };
        if (!restoreOnly) {
            check(d->CreatePipelineLibrary(nullptr, 0, IID_PPV_ARGS(&lib)));
            auto initial = run("library_seed", 1, [&](Recipe r, Stats& stats) {
                auto state = make(r,stats);
                check(lib->StorePipeline(key(r).c_str(),state.Get()));
                ++stats.stores;
                return state;
            });
            require(initial.stores == Count, "store");
            auto size = lib->GetSerializedSize();
            require(size && size < 8*1024*1024, "library size");
            storage.resize(size);
            check(lib->Serialize(storage.data(),size));
            lib.Reset();
            if (exportOnly) {
                require(std::fflush(stdout) == 0, "flush header");
                require(_setmode(_fileno(stdout), _O_BINARY) != -1, "binary output");
                std::printf("WARP_DATA %zu\n", size);
                require(std::fwrite(storage.data(),1,size,stdout)==size, "pipe write");
                return;
            }
        } else {
            require(_setmode(_fileno(stdin), _O_BINARY) != -1, "binary input");
            unsigned length = 0;
            require(std::fread(&length,4,1,stdin)==1 && length && length<8*1024*1024, "pipe size");
            storage.resize(length);
            require(std::fread(storage.data(),1,length,stdin)==length && std::fgetc(stdin)==EOF, "pipe read");
        }
        const auto t = Clock::now();
        check(d->CreatePipelineLibrary(storage.data(),storage.size(),IID_PPV_ARGS(&lib)));
        const auto init = std::chrono::duration_cast<std::chrono::nanoseconds>(Clock::now()-t).count();
        std::printf("PSO library_init_ns=%lld\n", static_cast<long long>(init));
        auto load = [&](Recipe r, Recipe name, State& pso) {
            if (r.compute()) {
                auto c = compute(r);
                return lib->LoadComputePipeline(key(name).c_str(), &c, IID_PPV_ARGS(&pso));
            }
            auto g = graphics(r);
            return lib->LoadGraphicsPipeline(key(name).c_str(), &g, IID_PPV_ARGS(&pso));
        };
        auto restored = run("library_restored", Rounds, [&](Recipe r, Stats& stats) {
            State state;
            check(load(r,r,state));
            ++stats.loads;
            return state;
        });
        require(restored.loads == Rounds*Count && !restored.creates, "reload");
        if (restoreOnly) return;
        // Simulate a stale name. Change only the render target or compute shader.
        auto stale = run("library_stale", 1, [&](Recipe r, Stats& stats) {
            State state;
            Recipe other{r.compute() ? r.id^1u : r.id^4u};
            auto result = load(r,other,state);
            require(result == E_INVALIDARG && !state, "stale state not rejected");
            return make(r,stats);
        });
        require(stale.creates == Count, "fallback");
        std::printf("PSO LIBRARY PASS serialized=%zu stale_refused=%u\n", storage.size(), stale.creates);
    }
};

#ifndef ENGINE_SCENE_FIXTURE
int main(int argc, char** argv) try {
    const std::string mode = argc == 2 ? argv[1] : "";
    require(argc == 1 || (argc == 2 && (mode=="seed" || mode=="restore" || mode=="direct" || mode=="hold")), "bad mode");
    Lab lab;
    if (mode=="seed" || mode=="restore") {
        lab.library(mode=="seed",mode=="restore");
        return 0;
    }
    if (mode != "hold") {
        auto reference = lab.run("direct", Rounds, [&](Recipe r, Stats& s) { return lab.make(r,s); });
        require(reference.creates == Rounds*Count, "baseline");
        if (mode=="direct") return 0;
    }
    auto trial = [&]<size_t N>(const char* name) {
        EngineLab::Slots<Recipe,State,N> cache;
        auto s = lab.run(name, Rounds, [&](Recipe r, Stats& stats) {
            auto result = cache.acquire(r,[&] { return lab.make(r,stats); });
            stats.hits += result.hit;
            return result.object;
        });
        require(s.hits == N*(Rounds-1) && s.creates+s.hits == Rounds*Count, "cache counts");
        cache.reset();
    };
    if (mode.empty()) trial.operator()<4>("slots4");
    trial.operator()<12>("slots12");
    if (mode=="hold") return 0;
    lab.library();
    std::puts("PSO PASS adapter=WARP hardware=0 game=0");
    return 0;
} catch (const std::exception& e) {
    std::printf("PSO FAIL %s\n", e.what());
    return 1;
}
#endif
