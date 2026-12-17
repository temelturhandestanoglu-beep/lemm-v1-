// Lemmylevni 2.1.14: the two facts the Present optimizations rest on, on D3D12 WARP with the product's own programs
// (PresentShaders212.h, compiled with D3DCompile cs_5_0 exactly as Context does without LEMMY_GUARD_DXBC).
//  1. PresentDensify writes every motion pixel and never reads the old motion: a cleared buffer and one full of
//     garbage (NaN and infinity bits included) give the same motion and the same held motion, bit for bit, so the
//     per-frame clear in front of a valid Optical Flow frame changed nothing.
//  2. PresentCompose stores exactly the UNORM codes it loads for R8G8B8A8_UNORM and R10G10B10A2_UNORM: the shader into
//     `output` plus CopyResource(back, output) equals CopyTextureRegion(back, result, frame box), also when the result
//     texture is larger than the frame, and equals the source bytes. This covers every 8-bit and 10-bit code in every
//     channel, and all four 2-bit alpha codes.
//  3. B3 (Optical Flow reads the frame itself): for R8G8B8A8_UNORM and B8G8R8A8_UNORM frames, a view of the frame in its
//     own format (as FidelityFX's RegisterResourceDX12 makes it) loads exactly the float4 that a view of flowInput (the
//     PresentCompose copy RecordFlow made before) loads, for every 8-bit code in every channel; flowInput holds the
//     frame's codes in RGBA order. For R10G10B10A2_UNORM the copy rounds to 8 bits and the loads differ (the control
//     that the probe sees a difference), which is why those frames are still converted.
// Exit code 0 only if every case is equal; the first difference is printed with its position and both values.
#include <windows.h>
#include <d3d12.h>
#include <d3dcompiler.h>
#include <dxgi1_4.h>
#include <wrl/client.h>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <random>
#include <vector>
#include "../OptiScaler/dlssnr/amd/PresentShaders212.h"
#pragma comment(lib, "d3d12.lib")
#pragma comment(lib, "dxgi.lib")
#pragma comment(lib, "d3dcompiler.lib")
using Microsoft::WRL::ComPtr;

static void Check(HRESULT hr, const char* what)
{
    if (FAILED(hr))
    {
        std::fprintf(stderr, "FAIL %s: 0x%08lx\n", what, static_cast<unsigned long>(hr));
        std::exit(2);
    }
}

struct Gpu
{
    ComPtr<ID3D12Device> device;
    ComPtr<ID3D12CommandQueue> queue;
    ComPtr<ID3D12CommandAllocator> allocator;
    ComPtr<ID3D12GraphicsCommandList> cmd;
    ComPtr<ID3D12Fence> fence;
    UINT64 value = 0;
    ComPtr<ID3D12DescriptorHeap> heap;
    UINT stride = 0;

    void Init()
    {
        ComPtr<IDXGIFactory4> factory;
        Check(CreateDXGIFactory1(IID_PPV_ARGS(&factory)), "CreateDXGIFactory1");
        ComPtr<IDXGIAdapter> warp;
        Check(factory->EnumWarpAdapter(IID_PPV_ARGS(&warp)), "EnumWarpAdapter");
        Check(D3D12CreateDevice(warp.Get(), D3D_FEATURE_LEVEL_11_0, IID_PPV_ARGS(&device)), "D3D12CreateDevice (WARP)");
        D3D12_COMMAND_QUEUE_DESC qd {};
        qd.Type = D3D12_COMMAND_LIST_TYPE_DIRECT;
        Check(device->CreateCommandQueue(&qd, IID_PPV_ARGS(&queue)), "queue");
        Check(device->CreateCommandAllocator(D3D12_COMMAND_LIST_TYPE_DIRECT, IID_PPV_ARGS(&allocator)), "allocator");
        Check(device->CreateCommandList(0, D3D12_COMMAND_LIST_TYPE_DIRECT, allocator.Get(), nullptr,
                                        IID_PPV_ARGS(&cmd)),
              "list");
        Check(device->CreateFence(0, D3D12_FENCE_FLAG_NONE, IID_PPV_ARGS(&fence)), "fence");
        D3D12_DESCRIPTOR_HEAP_DESC hd {};
        hd.Type = D3D12_DESCRIPTOR_HEAP_TYPE_CBV_SRV_UAV;
        hd.NumDescriptors = 16;
        hd.Flags = D3D12_DESCRIPTOR_HEAP_FLAG_SHADER_VISIBLE;
        Check(device->CreateDescriptorHeap(&hd, IID_PPV_ARGS(&heap)), "heap");
        stride = device->GetDescriptorHandleIncrementSize(D3D12_DESCRIPTOR_HEAP_TYPE_CBV_SRV_UAV);
    }
    void Run()
    {
        Check(cmd->Close(), "Close");
        ID3D12CommandList* lists[] = { cmd.Get() };
        queue->ExecuteCommandLists(1, lists);
        Check(queue->Signal(fence.Get(), ++value), "Signal");
        HANDLE e = CreateEventW(nullptr, FALSE, FALSE, nullptr);
        Check(fence->SetEventOnCompletion(value, e), "SetEventOnCompletion");
        WaitForSingleObject(e, INFINITE);
        CloseHandle(e);
        Check(device->GetDeviceRemovedReason(), "device removed");
        Check(allocator->Reset(), "allocator reset");
        Check(cmd->Reset(allocator.Get(), nullptr), "list reset");
    }
    ComPtr<ID3D12Resource> Texture(UINT w, UINT h, DXGI_FORMAT f, D3D12_RESOURCE_FLAGS flags)
    {
        D3D12_HEAP_PROPERTIES hp { D3D12_HEAP_TYPE_DEFAULT };
        D3D12_RESOURCE_DESC rd {};
        rd.Dimension = D3D12_RESOURCE_DIMENSION_TEXTURE2D;
        rd.Width = w;
        rd.Height = h;
        rd.DepthOrArraySize = rd.MipLevels = 1;
        rd.Format = f;
        rd.SampleDesc.Count = 1;
        rd.Flags = flags;
        ComPtr<ID3D12Resource> r;
        Check(device->CreateCommittedResource(&hp, D3D12_HEAP_FLAG_NONE, &rd, D3D12_RESOURCE_STATE_COMMON, nullptr,
                                              IID_PPV_ARGS(&r)),
              "texture");
        return r;
    }
    ComPtr<ID3D12Resource> Buffer(UINT64 bytes, D3D12_HEAP_TYPE type, D3D12_RESOURCE_STATES state)
    {
        D3D12_HEAP_PROPERTIES hp { type };
        D3D12_RESOURCE_DESC rd {};
        rd.Dimension = D3D12_RESOURCE_DIMENSION_BUFFER;
        rd.Width = bytes;
        rd.Height = rd.DepthOrArraySize = rd.MipLevels = 1;
        rd.SampleDesc.Count = 1;
        rd.Layout = D3D12_TEXTURE_LAYOUT_ROW_MAJOR;
        ComPtr<ID3D12Resource> r;
        Check(device->CreateCommittedResource(&hp, D3D12_HEAP_FLAG_NONE, &rd, state, nullptr, IID_PPV_ARGS(&r)),
              "buffer");
        return r;
    }
    void Barrier(ID3D12Resource* r, D3D12_RESOURCE_STATES a, D3D12_RESOURCE_STATES b)
    {
        D3D12_RESOURCE_BARRIER v {};
        v.Type = D3D12_RESOURCE_BARRIER_TYPE_TRANSITION;
        v.Transition = { r, D3D12_RESOURCE_BARRIER_ALL_SUBRESOURCES, a, b };
        cmd->ResourceBarrier(1, &v);
    }
    // Rows of `bpp` bytes per texel, tightly packed, into the texture (COMMON before and after).
    void Upload(ID3D12Resource* t, const std::vector<uint8_t>& data, UINT bpp)
    {
        auto desc = t->GetDesc();
        D3D12_PLACED_SUBRESOURCE_FOOTPRINT fp {};
        UINT64 total = 0;
        device->GetCopyableFootprints(&desc, 0, 1, 0, &fp, nullptr, nullptr, &total);
        auto up = Buffer(total, D3D12_HEAP_TYPE_UPLOAD, D3D12_RESOURCE_STATE_GENERIC_READ);
        uint8_t* map = nullptr;
        Check(up->Map(0, nullptr, reinterpret_cast<void**>(&map)), "map upload");
        const size_t row = size_t(desc.Width) * bpp;
        for (UINT y = 0; y < desc.Height; ++y)
            std::memcpy(map + fp.Offset + size_t(y) * fp.Footprint.RowPitch, data.data() + y * row, row);
        up->Unmap(0, nullptr);
        Barrier(t, D3D12_RESOURCE_STATE_COMMON, D3D12_RESOURCE_STATE_COPY_DEST);
        D3D12_TEXTURE_COPY_LOCATION dst { t, D3D12_TEXTURE_COPY_TYPE_SUBRESOURCE_INDEX, {} };
        D3D12_TEXTURE_COPY_LOCATION src { up.Get(), D3D12_TEXTURE_COPY_TYPE_PLACED_FOOTPRINT, {} };
        src.PlacedFootprint = fp;
        cmd->CopyTextureRegion(&dst, 0, 0, 0, &src, nullptr);
        Barrier(t, D3D12_RESOURCE_STATE_COPY_DEST, D3D12_RESOURCE_STATE_COMMON);
        Run();
    }
    std::vector<uint8_t> Read(ID3D12Resource* t, UINT bpp)
    {
        auto desc = t->GetDesc();
        D3D12_PLACED_SUBRESOURCE_FOOTPRINT fp {};
        UINT64 total = 0;
        device->GetCopyableFootprints(&desc, 0, 1, 0, &fp, nullptr, nullptr, &total);
        auto rb = Buffer(total, D3D12_HEAP_TYPE_READBACK, D3D12_RESOURCE_STATE_COPY_DEST);
        Barrier(t, D3D12_RESOURCE_STATE_COMMON, D3D12_RESOURCE_STATE_COPY_SOURCE);
        D3D12_TEXTURE_COPY_LOCATION dst { rb.Get(), D3D12_TEXTURE_COPY_TYPE_PLACED_FOOTPRINT, {} };
        dst.PlacedFootprint = fp;
        D3D12_TEXTURE_COPY_LOCATION src { t, D3D12_TEXTURE_COPY_TYPE_SUBRESOURCE_INDEX, {} };
        cmd->CopyTextureRegion(&dst, 0, 0, 0, &src, nullptr);
        Barrier(t, D3D12_RESOURCE_STATE_COPY_SOURCE, D3D12_RESOURCE_STATE_COMMON);
        Run();
        const size_t row = size_t(desc.Width) * bpp;
        std::vector<uint8_t> out(row * desc.Height);
        uint8_t* map = nullptr;
        Check(rb->Map(0, nullptr, reinterpret_cast<void**>(&map)), "map readback");
        for (UINT y = 0; y < desc.Height; ++y)
            std::memcpy(out.data() + y * row, map + fp.Offset + size_t(y) * fp.Footprint.RowPitch, row);
        const D3D12_RANGE none { 0, 0 };
        rb->Unmap(0, &none);
        return out;
    }
    D3D12_CPU_DESCRIPTOR_HANDLE Cpu(UINT i)
    {
        auto h = heap->GetCPUDescriptorHandleForHeapStart();
        h.ptr += SIZE_T(i) * stride;
        return h;
    }
    D3D12_GPU_DESCRIPTOR_HANDLE GpuHandle(UINT i)
    {
        auto h = heap->GetGPUDescriptorHandleForHeapStart();
        h.ptr += UINT64(i) * stride;
        return h;
    }
    void Srv(UINT i, ID3D12Resource* r, DXGI_FORMAT f)
    {
        D3D12_SHADER_RESOURCE_VIEW_DESC v {};
        v.Format = f;
        v.ViewDimension = D3D12_SRV_DIMENSION_TEXTURE2D;
        v.Shader4ComponentMapping = D3D12_DEFAULT_SHADER_4_COMPONENT_MAPPING;
        v.Texture2D.MipLevels = 1;
        device->CreateShaderResourceView(r, &v, Cpu(i));
    }
    void Uav(UINT i, ID3D12Resource* r, DXGI_FORMAT f)
    {
        D3D12_UNORDERED_ACCESS_VIEW_DESC v {};
        v.Format = f;
        v.ViewDimension = D3D12_UAV_DIMENSION_TEXTURE2D;
        device->CreateUnorderedAccessView(r, nullptr, &v, Cpu(i));
    }
    ComPtr<ID3D12PipelineState> Program(const char* source, ID3D12RootSignature* root, const char* name)
    {
        ComPtr<ID3DBlob> code, errors;
        if (FAILED(D3DCompile(source, std::strlen(source), name, nullptr, nullptr, "main", "cs_5_0", 0, 0, &code,
                              &errors)))
        {
            std::fprintf(stderr, "FAIL compile %s: %s\n", name,
                         errors ? (const char*) errors->GetBufferPointer() : "?");
            std::exit(2);
        }
        D3D12_COMPUTE_PIPELINE_STATE_DESC pd {};
        pd.pRootSignature = root;
        pd.CS = { code->GetBufferPointer(), code->GetBufferSize() };
        ComPtr<ID3D12PipelineState> p;
        Check(device->CreateComputePipelineState(&pd, IID_PPV_ARGS(&p)), name);
        return p;
    }
    ComPtr<ID3D12RootSignature> Root(const D3D12_DESCRIPTOR_RANGE* ranges, UINT count, UINT constants)
    {
        D3D12_ROOT_PARAMETER params[2] {};
        params[0].ParameterType = D3D12_ROOT_PARAMETER_TYPE_DESCRIPTOR_TABLE;
        params[0].DescriptorTable = { count, ranges };
        params[1].ParameterType = D3D12_ROOT_PARAMETER_TYPE_32BIT_CONSTANTS;
        params[1].Constants = { 0, 0, constants };
        D3D12_ROOT_SIGNATURE_DESC rd {};
        rd.NumParameters = 2;
        rd.pParameters = params;
        ComPtr<ID3DBlob> b, e;
        Check(D3D12SerializeRootSignature(&rd, D3D_ROOT_SIGNATURE_VERSION_1, &b, &e), "serialize root");
        ComPtr<ID3D12RootSignature> r;
        Check(device->CreateRootSignature(0, b->GetBufferPointer(), b->GetBufferSize(), IID_PPV_ARGS(&r)), "root");
        return r;
    }
};

static bool Same(const char* what, const std::vector<uint8_t>& a, const std::vector<uint8_t>& b, UINT w, UINT bpp)
{
    if (a.size() != b.size())
    {
        std::printf("FAIL %s: sizes %zu and %zu\n", what, a.size(), b.size());
        return false;
    }
    for (size_t i = 0; i < a.size(); i += bpp)
        if (std::memcmp(&a[i], &b[i], bpp))
        {
            const size_t texel = i / bpp;
            uint32_t va = 0, vb = 0;
            std::memcpy(&va, &a[i], bpp < 4 ? bpp : 4);
            std::memcpy(&vb, &b[i], bpp < 4 ? bpp : 4);
            std::printf("FAIL %s: first difference at x=%zu y=%zu: 0x%08x vs 0x%08x\n", what, texel % w, texel / w, va,
                        vb);
            return false;
        }
    return true;
}

static int Densify(Gpu& g)
{
    // As FlowReady: t0 vectors, t1 depth, u0 motion, t2 scene change, u1 held motion.
    D3D12_DESCRIPTOR_RANGE ranges[4] {};
    ranges[0] = { D3D12_DESCRIPTOR_RANGE_TYPE_SRV, 2, 0, 0, 0 };
    ranges[1] = { D3D12_DESCRIPTOR_RANGE_TYPE_UAV, 1, 0, 0, 2 };
    ranges[2] = { D3D12_DESCRIPTOR_RANGE_TYPE_SRV, 1, 2, 0, 3 };
    ranges[3] = { D3D12_DESCRIPTOR_RANGE_TYPE_UAV, 1, 1, 0, 4 };
    auto root = g.Root(ranges, 4, 4);
    auto program = g.Program(LemmyPresentSource::PresentDensify, root.Get(), "Optical Flow densify");
    struct Size
    {
        UINT w, h;
    };
    const Size sizes[] = { { 1920, 1080 }, { 2560, 1440 }, { 3840, 2160 }, { 1366, 767 }, { 641, 359 }, { 7, 9 },
                           { 1, 1 } };
    std::mt19937 rng(2114);
    int failures = 0, cases = 0;
    for (auto [w, h] : sizes)
    {
        // FidelityFX's vectors are one per 8x8 block; densify clamps to whatever size it is given.
        const UINT sw = (w + 7) / 8, sh = (h + 7) / 8;
        std::vector<uint8_t> vectors(size_t(sw) * sh * 4), depth(size_t(w) * h * 4), held(size_t(w) * h * 4),
            garbage(size_t(w) * h * 4), zero(size_t(w) * h * 4, 0);
        for (size_t i = 0; i < vectors.size(); i += 4)
        {
            const int16_t x = int16_t(int(rng() % 401) - 200), y = int16_t(int(rng() % 401) - 200);
            std::memcpy(&vectors[i], &x, 2);
            std::memcpy(&vectors[i + 2], &y, 2);
        }
        for (size_t i = 0; i < depth.size(); i += 4)
        {
            const float z = (i / 4) % 5 == 0 ? 0.5f : float(rng() % 100000) / 100000.f;
            std::memcpy(&depth[i], &z, 4);
        }
        for (auto& b : held)
            b = uint8_t(rng());
        // Garbage that a clear would hide: random halves, NaN, infinities and negative zero.
        const uint16_t special[] = { 0x7e00, 0x7c00, 0xfc00, 0x8000, 0x7bff, 0x0001 };
        for (size_t i = 0; i < garbage.size(); i += 2)
        {
            const uint16_t v = (i / 2) % 7 < 6 ? special[(i / 2) % 7] : uint16_t(rng());
            std::memcpy(&garbage[i], &v, 2);
        }
        auto tVectors = g.Texture(sw, sh, DXGI_FORMAT_R16G16_SINT, D3D12_RESOURCE_FLAG_NONE);
        auto tDepth = g.Texture(w, h, DXGI_FORMAT_R32_FLOAT, D3D12_RESOURCE_FLAG_NONE);
        auto tScd = g.Texture(3, 1, DXGI_FORMAT_R32_UINT, D3D12_RESOURCE_FLAG_NONE);
        auto tMotion = g.Texture(w, h, DXGI_FORMAT_R16G16_FLOAT, D3D12_RESOURCE_FLAG_ALLOW_UNORDERED_ACCESS);
        auto tHeld = g.Texture(w, h, DXGI_FORMAT_R32_UINT, D3D12_RESOURCE_FLAG_ALLOW_UNORDERED_ACCESS);
        g.Upload(tVectors.Get(), vectors, 4);
        g.Upload(tDepth.Get(), depth, 4);
        g.Srv(0, tVectors.Get(), DXGI_FORMAT_R16G16_SINT);
        g.Srv(1, tDepth.Get(), DXGI_FORMAT_R32_FLOAT);
        g.Uav(2, tMotion.Get(), DXGI_FORMAT_R16G16_FLOAT);
        g.Srv(3, tScd.Get(), DXGI_FORMAT_R32_UINT);
        g.Uav(4, tHeld.Get(), DXGI_FORMAT_R32_UINT);
        for (UINT useDepth = 0; useDepth < 2; ++useDepth)
            for (UINT hold = 0; hold < 2; ++hold)
                for (UINT cut = 0; cut < 2; ++cut)
                {
                    const uint32_t scd[3] = { 0x12345678u, cut ? 0x3u : 0x2u, 0xdeadbeefu };
                    std::vector<uint8_t> scdBytes(12);
                    std::memcpy(scdBytes.data(), scd, 12);
                    g.Upload(tScd.Get(), scdBytes, 4);
                    std::vector<uint8_t> motionOut[2], heldOut[2];
                    for (int k = 0; k < 2; ++k)
                    {
                        // k 0: the buffer a 2.1.13 frame cleared to zero; k 1: whatever an earlier frame left.
                        g.Upload(tMotion.Get(), k ? garbage : zero, 4);
                        g.Upload(tHeld.Get(), held, 4);
                        ID3D12DescriptorHeap* heaps[] = { g.heap.Get() };
                        g.cmd->SetDescriptorHeaps(1, heaps);
                        g.cmd->SetComputeRootSignature(root.Get());
                        g.cmd->SetPipelineState(program.Get());
                        const UINT constants[] = { w, h, useDepth, hold };
                        g.cmd->SetComputeRoot32BitConstants(1, 4, constants, 0);
                        g.cmd->SetComputeRootDescriptorTable(0, g.GpuHandle(0));
                        g.Barrier(tMotion.Get(), D3D12_RESOURCE_STATE_COMMON, D3D12_RESOURCE_STATE_UNORDERED_ACCESS);
                        g.Barrier(tHeld.Get(), D3D12_RESOURCE_STATE_COMMON, D3D12_RESOURCE_STATE_UNORDERED_ACCESS);
                        g.cmd->Dispatch((w + 7) / 8, (h + 7) / 8, 1);
                        g.Barrier(tMotion.Get(), D3D12_RESOURCE_STATE_UNORDERED_ACCESS, D3D12_RESOURCE_STATE_COMMON);
                        g.Barrier(tHeld.Get(), D3D12_RESOURCE_STATE_UNORDERED_ACCESS, D3D12_RESOURCE_STATE_COMMON);
                        g.Run();
                        motionOut[k] = g.Read(tMotion.Get(), 4);
                        heldOut[k] = g.Read(tHeld.Get(), 4);
                    }
                    char what[128];
                    std::snprintf(what, sizeof what, "densify %ux%u depth=%u hold=%u cut=%u motion", w, h, useDepth,
                                  hold, cut);
                    const bool motionSame = Same(what, motionOut[0], motionOut[1], w, 4);
                    std::snprintf(what, sizeof what, "densify %ux%u depth=%u hold=%u cut=%u held", w, h, useDepth,
                                  hold, cut);
                    const bool heldSame = Same(what, heldOut[0], heldOut[1], w, 4);
                    // The case is only meaningful if the garbage differed from the cleared buffer before the dispatch.
                    failures += !(motionSame && heldSame);
                    ++cases;
                }
        std::printf("PASS densify %ux%u: 8 cases, cleared and garbage motion give identical motion and held\n", w, h);
    }
    std::printf("%s densify: %d of %d cases identical\n", failures ? "FAIL" : "PASS", cases - failures, cases);
    return failures;
}

static int Compose(Gpu& g)
{
    // As Context: t0 result, u0 output, two constants.
    D3D12_DESCRIPTOR_RANGE ranges[2] {};
    ranges[0] = { D3D12_DESCRIPTOR_RANGE_TYPE_SRV, 1, 0, 0, 0 };
    ranges[1] = { D3D12_DESCRIPTOR_RANGE_TYPE_UAV, 1, 0, 0, 1 };
    auto root = g.Root(ranges, 2, 2);
    auto program = g.Program(LemmyPresentSource::PresentCompose, root.Get(), "Final-image compose");
    struct Case
    {
        DXGI_FORMAT format;
        UINT w, h, extraW, extraH;
        const char* name;
    };
    // Every code: 256 x 257 RGBA8 texels and 1024 x 67 RGB10A2 texels cycle each channel through all of its values with
    // different strides; the larger cases are the answer texture larger than the frame (dynamic resolution buckets).
    const Case cases[] = { { DXGI_FORMAT_R8G8B8A8_UNORM, 256, 257, 0, 0, "RGBA8" },
                           { DXGI_FORMAT_R8G8B8A8_UNORM, 256, 257, 6, 3, "RGBA8 larger answer" },
                           { DXGI_FORMAT_R8G8B8A8_UNORM, 2560, 1440, 0, 0, "RGBA8 1440p" },
                           { DXGI_FORMAT_R10G10B10A2_UNORM, 1024, 67, 0, 0, "RGB10A2" },
                           { DXGI_FORMAT_R10G10B10A2_UNORM, 1024, 67, 5, 2, "RGB10A2 larger answer" },
                           { DXGI_FORMAT_R10G10B10A2_UNORM, 3840, 2160, 0, 0, "RGB10A2 4K" } };
    int failures = 0;
    for (const auto& c : cases)
    {
        const UINT rw = c.w + c.extraW, rh = c.h + c.extraH;
        std::vector<uint8_t> source(size_t(rw) * rh * 4);
        for (size_t i = 0; i < size_t(rw) * rh; ++i)
        {
            uint32_t v;
            if (c.format == DXGI_FORMAT_R8G8B8A8_UNORM)
                v = uint32_t(i & 255) | uint32_t((i * 7 + 3) & 255) << 8 | uint32_t((i * 13 + 5) & 255) << 16 |
                    uint32_t((i * 29 + 11) & 255) << 24;
            else
                v = uint32_t(i & 1023) | uint32_t((i * 7 + 3) & 1023) << 10 | uint32_t((i * 13 + 5) & 1023) << 20 |
                    uint32_t((i / 1024 + i) & 3) << 30;
            std::memcpy(&source[i * 4], &v, 4);
        }
        auto result = g.Texture(rw, rh, c.format, D3D12_RESOURCE_FLAG_NONE);
        auto output = g.Texture(c.w, c.h, c.format, D3D12_RESOURCE_FLAG_ALLOW_UNORDERED_ACCESS);
        auto backShader = g.Texture(c.w, c.h, c.format, D3D12_RESOURCE_FLAG_NONE);
        auto backCopy = g.Texture(c.w, c.h, c.format, D3D12_RESOURCE_FLAG_NONE);
        g.Upload(result.Get(), source, 4);
        // 2.1.13: PresentCompose into `output`, then CopyResource(back, output).
        g.Srv(0, result.Get(), c.format);
        g.Uav(1, output.Get(), c.format);
        ID3D12DescriptorHeap* heaps[] = { g.heap.Get() };
        g.cmd->SetDescriptorHeaps(1, heaps);
        g.cmd->SetComputeRootSignature(root.Get());
        g.cmd->SetPipelineState(program.Get());
        g.cmd->SetComputeRootDescriptorTable(0, g.GpuHandle(0));
        const UINT dims[] = { c.w, c.h };
        g.cmd->SetComputeRoot32BitConstants(1, 2, dims, 0);
        g.Barrier(result.Get(), D3D12_RESOURCE_STATE_COMMON, D3D12_RESOURCE_STATE_NON_PIXEL_SHADER_RESOURCE);
        g.Barrier(output.Get(), D3D12_RESOURCE_STATE_COMMON, D3D12_RESOURCE_STATE_UNORDERED_ACCESS);
        g.cmd->Dispatch((c.w + 7) / 8, (c.h + 7) / 8, 1);
        g.Barrier(output.Get(), D3D12_RESOURCE_STATE_UNORDERED_ACCESS, D3D12_RESOURCE_STATE_COPY_SOURCE);
        g.Barrier(backShader.Get(), D3D12_RESOURCE_STATE_COMMON, D3D12_RESOURCE_STATE_COPY_DEST);
        g.cmd->CopyResource(backShader.Get(), output.Get());
        g.Barrier(backShader.Get(), D3D12_RESOURCE_STATE_COPY_DEST, D3D12_RESOURCE_STATE_COMMON);
        g.Barrier(output.Get(), D3D12_RESOURCE_STATE_COPY_SOURCE, D3D12_RESOURCE_STATE_COMMON);
        // 2.1.14: the frame's extent of the answer straight into the backbuffer (Context::Compose, ComposeCopies).
        g.Barrier(result.Get(), D3D12_RESOURCE_STATE_NON_PIXEL_SHADER_RESOURCE, D3D12_RESOURCE_STATE_COPY_SOURCE);
        g.Barrier(backCopy.Get(), D3D12_RESOURCE_STATE_COMMON, D3D12_RESOURCE_STATE_COPY_DEST);
        D3D12_TEXTURE_COPY_LOCATION dst { backCopy.Get(), D3D12_TEXTURE_COPY_TYPE_SUBRESOURCE_INDEX, {} };
        D3D12_TEXTURE_COPY_LOCATION src { result.Get(), D3D12_TEXTURE_COPY_TYPE_SUBRESOURCE_INDEX, {} };
        const D3D12_BOX box { 0, 0, 0, c.w, c.h, 1 };
        g.cmd->CopyTextureRegion(&dst, 0, 0, 0, &src, &box);
        g.Barrier(backCopy.Get(), D3D12_RESOURCE_STATE_COPY_DEST, D3D12_RESOURCE_STATE_COMMON);
        g.Barrier(result.Get(), D3D12_RESOURCE_STATE_COPY_SOURCE, D3D12_RESOURCE_STATE_COMMON);
        g.Run();
        const auto shader = g.Read(backShader.Get(), 4), copy = g.Read(backCopy.Get(), 4);
        std::vector<uint8_t> expected(size_t(c.w) * c.h * 4);
        for (UINT y = 0; y < c.h; ++y)
            std::memcpy(&expected[size_t(y) * c.w * 4], &source[size_t(y) * rw * 4], size_t(c.w) * 4);
        char what[96];
        std::snprintf(what, sizeof what, "compose %s shader vs copy", c.name);
        bool ok = Same(what, shader, copy, c.w, 4);
        std::snprintf(what, sizeof what, "compose %s shader vs source codes", c.name);
        ok = Same(what, shader, expected, c.w, 4) && ok;
        if (ok)
            std::printf("PASS compose %s %ux%u (answer %ux%u): shader, copy and source codes identical\n", c.name,
                        c.w, c.h, rw, rh);
        failures += !ok;
    }
    return failures;
}

// The float4 a shader loads through two views, compared bit for bit for every texel: o[0] counts the texels that
// differ, o[1] keeps the first one's index.
static const char kLoadProbe[] = R"(Texture2D<float4> a:register(t0); Texture2D<float4> b:register(t1);
RWStructuredBuffer<uint> o:register(u0); cbuffer C:register(b0){uint w,h;}
[numthreads(8,8,1)] void main(uint3 p:SV_DispatchThreadID){ if(p.x>=w||p.y>=h) return;
 if(any(asuint(a.Load(int3(p.xy,0)))!=asuint(b.Load(int3(p.xy,0))))){uint n; InterlockedAdd(o[0],1u,n);
  if(n==0) o[1]=p.y*w+p.x;}})";

static int FlowColour(Gpu& g)
{
    // RecordFlow's conversion: t0 the frame in its own format, u0 flowInput (R8G8B8A8_UNORM).
    D3D12_DESCRIPTOR_RANGE ranges[2] {};
    ranges[0] = { D3D12_DESCRIPTOR_RANGE_TYPE_SRV, 1, 0, 0, 0 };
    ranges[1] = { D3D12_DESCRIPTOR_RANGE_TYPE_UAV, 1, 0, 0, 1 };
    auto root = g.Root(ranges, 2, 2);
    auto compose = g.Program(LemmyPresentSource::PresentCompose, root.Get(), "Final-image compose");
    D3D12_DESCRIPTOR_RANGE probeRanges[2] {};
    probeRanges[0] = { D3D12_DESCRIPTOR_RANGE_TYPE_SRV, 2, 0, 0, 0 };
    probeRanges[1] = { D3D12_DESCRIPTOR_RANGE_TYPE_UAV, 1, 0, 0, 2 };
    auto probeRoot = g.Root(probeRanges, 2, 2);
    auto probe = g.Program(kLoadProbe, probeRoot.Get(), "load probe");
    struct Case
    {
        DXGI_FORMAT format;
        UINT w, h;
        const char* name;
        bool equal; // expected: the two loads are the same
    };
    const Case cases[] = { { DXGI_FORMAT_B8G8R8A8_UNORM, 256, 257, "BGRA8 every code", true },
                           { DXGI_FORMAT_B8G8R8A8_UNORM, 2560, 1440, "BGRA8 1440p", true },
                           { DXGI_FORMAT_R8G8B8A8_UNORM, 256, 257, "RGBA8 every code", true },
                           { DXGI_FORMAT_R10G10B10A2_UNORM, 1024, 67, "RGB10A2 (control: rounded)", false } };
    std::mt19937 rng(3214);
    int failures = 0;
    for (const auto& c : cases)
    {
        std::vector<uint8_t> source(size_t(c.w) * c.h * 4);
        for (size_t i = 0; i < size_t(c.w) * c.h; ++i)
        {
            uint32_t v;
            if (c.format == DXGI_FORMAT_R10G10B10A2_UNORM)
                v = uint32_t(i & 1023) | uint32_t((i * 7 + 3) & 1023) << 10 | uint32_t((i * 13 + 5) & 1023) << 20 |
                    uint32_t((i / 1024 + i) & 3) << 30;
            else if (c.w == 256)
                v = uint32_t(i & 255) | uint32_t((i * 7 + 3) & 255) << 8 | uint32_t((i * 13 + 5) & 255) << 16 |
                    uint32_t((i * 29 + 11) & 255) << 24;
            else
                v = uint32_t(rng());
            std::memcpy(&source[i * 4], &v, 4);
        }
        auto input = g.Texture(c.w, c.h, c.format, D3D12_RESOURCE_FLAG_NONE);
        auto flowInput = g.Texture(c.w, c.h, DXGI_FORMAT_R8G8B8A8_UNORM, D3D12_RESOURCE_FLAG_ALLOW_UNORDERED_ACCESS);
        ComPtr<ID3D12Resource> counter; // zeroed, as committed resources are
        {
            D3D12_HEAP_PROPERTIES hp { D3D12_HEAP_TYPE_DEFAULT };
            D3D12_RESOURCE_DESC rd {};
            rd.Dimension = D3D12_RESOURCE_DIMENSION_BUFFER;
            rd.Width = 16;
            rd.Height = rd.DepthOrArraySize = rd.MipLevels = 1;
            rd.SampleDesc.Count = 1;
            rd.Layout = D3D12_TEXTURE_LAYOUT_ROW_MAJOR;
            rd.Flags = D3D12_RESOURCE_FLAG_ALLOW_UNORDERED_ACCESS;
            Check(g.device->CreateCommittedResource(&hp, D3D12_HEAP_FLAG_NONE, &rd, D3D12_RESOURCE_STATE_COMMON, nullptr,
                                                    IID_PPV_ARGS(&counter)),
                  "counter");
        }
        g.Upload(input.Get(), source, 4);
        // 2.1.13 for every frame, 2.1.14 for RGB10A2: PresentCompose(input) into flowInput.
        g.Srv(0, input.Get(), c.format);
        g.Uav(1, flowInput.Get(), DXGI_FORMAT_R8G8B8A8_UNORM);
        ID3D12DescriptorHeap* heaps[] = { g.heap.Get() };
        g.cmd->SetDescriptorHeaps(1, heaps);
        g.cmd->SetComputeRootSignature(root.Get());
        g.cmd->SetPipelineState(compose.Get());
        g.cmd->SetComputeRootDescriptorTable(0, g.GpuHandle(0));
        const UINT dims[] = { c.w, c.h };
        g.cmd->SetComputeRoot32BitConstants(1, 2, dims, 0);
        g.Barrier(input.Get(), D3D12_RESOURCE_STATE_COMMON, D3D12_RESOURCE_STATE_NON_PIXEL_SHADER_RESOURCE);
        g.Barrier(flowInput.Get(), D3D12_RESOURCE_STATE_COMMON, D3D12_RESOURCE_STATE_UNORDERED_ACCESS);
        g.cmd->Dispatch((c.w + 7) / 8, (c.h + 7) / 8, 1);
        g.Barrier(flowInput.Get(), D3D12_RESOURCE_STATE_UNORDERED_ACCESS, D3D12_RESOURCE_STATE_NON_PIXEL_SHADER_RESOURCE);
        // What Optical Flow loads: the frame through a view of its own format (2.1.14), flowInput's (2.1.13).
        g.Srv(2, input.Get(), c.format);
        g.Srv(3, flowInput.Get(), DXGI_FORMAT_R8G8B8A8_UNORM);
        D3D12_UNORDERED_ACCESS_VIEW_DESC uv {};
        uv.Format = DXGI_FORMAT_UNKNOWN;
        uv.ViewDimension = D3D12_UAV_DIMENSION_BUFFER;
        uv.Buffer.NumElements = 4;
        uv.Buffer.StructureByteStride = 4;
        g.device->CreateUnorderedAccessView(counter.Get(), nullptr, &uv, g.Cpu(4));
        g.Barrier(counter.Get(), D3D12_RESOURCE_STATE_COMMON, D3D12_RESOURCE_STATE_UNORDERED_ACCESS);
        g.cmd->SetComputeRootSignature(probeRoot.Get());
        g.cmd->SetPipelineState(probe.Get());
        g.cmd->SetComputeRootDescriptorTable(0, g.GpuHandle(2));
        g.cmd->SetComputeRoot32BitConstants(1, 2, dims, 0);
        g.cmd->Dispatch((c.w + 7) / 8, (c.h + 7) / 8, 1);
        g.Barrier(counter.Get(), D3D12_RESOURCE_STATE_UNORDERED_ACCESS, D3D12_RESOURCE_STATE_COMMON);
        g.Barrier(input.Get(), D3D12_RESOURCE_STATE_NON_PIXEL_SHADER_RESOURCE, D3D12_RESOURCE_STATE_COMMON);
        g.Barrier(flowInput.Get(), D3D12_RESOURCE_STATE_NON_PIXEL_SHADER_RESOURCE, D3D12_RESOURCE_STATE_COMMON);
        auto readback = g.Buffer(16, D3D12_HEAP_TYPE_READBACK, D3D12_RESOURCE_STATE_COPY_DEST);
        g.Barrier(counter.Get(), D3D12_RESOURCE_STATE_COMMON, D3D12_RESOURCE_STATE_COPY_SOURCE);
        g.cmd->CopyBufferRegion(readback.Get(), 0, counter.Get(), 0, 16);
        g.Barrier(counter.Get(), D3D12_RESOURCE_STATE_COPY_SOURCE, D3D12_RESOURCE_STATE_COMMON);
        g.Run();
        uint32_t found[4] = {};
        void* map = nullptr;
        Check(readback->Map(0, nullptr, &map), "map counter");
        std::memcpy(found, map, 16);
        const D3D12_RANGE none { 0, 0 };
        readback->Unmap(0, &none);
        // flowInput's bytes: the frame's codes in RGBA order (8-bit frames).
        bool ok = true;
        if (c.format != DXGI_FORMAT_R10G10B10A2_UNORM)
        {
            auto expected = source;
            if (c.format == DXGI_FORMAT_B8G8R8A8_UNORM)
                for (size_t i = 0; i < expected.size(); i += 4)
                    std::swap(expected[i], expected[i + 2]);
            char what[96];
            std::snprintf(what, sizeof what, "flowInput %s holds the frame's codes", c.name);
            ok = Same(what, g.Read(flowInput.Get(), 4), expected, c.w, 4);
        }
        if (c.equal && found[0])
        {
            std::printf("FAIL flow colour %s: %u texels load differently, the first at x=%u y=%u\n", c.name, found[0],
                        found[1] % c.w, found[1] / c.w);
            ok = false;
        }
        if (!c.equal && !found[0])
        {
            std::printf("FAIL flow colour %s: the control shows no difference; the probe does not work\n", c.name);
            ok = false;
        }
        if (ok)
            std::printf("PASS flow colour %s %ux%u: %s\n", c.name, c.w, c.h,
                        c.equal ? "the frame's own view loads exactly what flowInput's loads"
                                : "the 8-bit copy differs, as expected (still converted)");
        failures += !ok;
    }
    return failures;
}

int main()
{
    Gpu g;
    g.Init();
    const int failures = Densify(g) + Compose(g) + FlowColour(g);
    if (failures)
    {
        std::printf("FAIL present214_warp: %d failing groups\n", failures);
        return 1;
    }
    std::printf("PASS present214_warp: densify overwrites all motion; compose equals a copy for RGBA8 and RGB10A2; "
                "Optical Flow loads the same colour from an 8-bit frame as from its copy\n");
    return 0;
}
