#pragma once
// Lemmylevni 2.1.14 WARP test helpers (test code only): a D3D12 WARP device with the D3D12 debug layer and, on request,
// GPU-based validation; uploads, readbacks, byte comparisons and the validation messages.
//
// The debug layer is d3d12SDKLayers.dll. Windows has it only with the optional "Graphics Tools"; the CI steps place
// the DirectX Agility SDK (the same 1.615.1 D3D12Core.dll as external/directx_agility_sdk, plus its d3d12SDKLayers.dll)
// in a D3D12 folder beside the test, which the exported D3D12SDKVersion/D3D12SDKPath below select. Without that folder
// the system runtime is used. WARP214_REQUIRE_DEBUG=1 makes a missing debug layer a failure instead of a note, and
// WARP214_REQUIRE_GBV=1 the same for GPU-based validation where a test asks for it (checked by a deliberate error).
#include <windows.h>
#include <d3d12.h>
#include <d3d12sdklayers.h>
#include <d3dcompiler.h>
#include <dxgi1_4.h>
#include <wrl/client.h>
#include <algorithm>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <memory>
#include <string>
#include <thread>
#include <vector>
#pragma comment(lib, "d3d12.lib")
#pragma comment(lib, "dxgi.lib")
#pragma comment(lib, "d3dcompiler.lib")

#ifndef WARP214_NO_AGILITY
extern "C"
{
    __declspec(dllexport) extern const UINT D3D12SDKVersion = 615;
    __declspec(dllexport) extern const char* D3D12SDKPath = ".\\D3D12\\";
}
#endif

namespace Warp214
{
using Microsoft::WRL::ComPtr;

[[noreturn]] inline void Fail(const std::string& what)
{
    std::fprintf(stderr, "FAIL %s\n", what.c_str());
    std::fflush(stdout);
    std::fflush(stderr);
    std::exit(1);
}
inline void Check(HRESULT hr, const char* what)
{
    if (FAILED(hr))
    {
        char code[32];
        std::snprintf(code, sizeof code, " 0x%08lx", static_cast<unsigned long>(hr));
        Fail(std::string(what) + code);
    }
}
inline bool Required(const char* name = "WARP214_REQUIRE_DEBUG")
{
    const char* v = std::getenv(name);
    return v && *v == '1';
}
inline UINT TexelBytes(DXGI_FORMAT f)
{
    switch (f)
    {
    case DXGI_FORMAT_R8_UNORM:
        return 1;
    case DXGI_FORMAT_R16_FLOAT:
        return 2;
    case DXGI_FORMAT_R16G16B16A16_FLOAT:
        return 8;
    case DXGI_FORMAT_R32G32B32A32_FLOAT:
        return 16;
    case DXGI_FORMAT_R8G8B8A8_UNORM:
    case DXGI_FORMAT_B8G8R8A8_UNORM:
    case DXGI_FORMAT_R10G10B10A2_UNORM:
    case DXGI_FORMAT_R32_FLOAT:
    case DXGI_FORMAT_R32_UINT:
    case DXGI_FORMAT_R16G16_FLOAT:
    case DXGI_FORMAT_R16G16_SINT:
        return 4;
    default:
        Fail("texel size of format " + std::to_string(int(f)));
    }
}
inline void Barrier(ID3D12GraphicsCommandList* c, ID3D12Resource* r, D3D12_RESOURCE_STATES a, D3D12_RESOURCE_STATES b)
{
    if (!r || a == b)
        return;
    D3D12_RESOURCE_BARRIER v {};
    v.Type = D3D12_RESOURCE_BARRIER_TYPE_TRANSITION;
    v.Transition.pResource = r;
    v.Transition.Subresource = D3D12_RESOURCE_BARRIER_ALL_SUBRESOURCES;
    v.Transition.StateBefore = a;
    v.Transition.StateAfter = b;
    c->ResourceBarrier(1, &v);
}

// A copy of one texture into a readback buffer, recorded into a list; Bytes() after the list has finished.
struct Readback
{
    ComPtr<ID3D12Resource> buffer;
    D3D12_PLACED_SUBRESOURCE_FOOTPRINT fp {};
    UINT width = 0, height = 0, texel = 0;
};

struct Gpu
{
    ComPtr<ID3D12Device> device;
    ComPtr<ID3D12CommandQueue> queue;
    ComPtr<ID3D12CommandAllocator> allocator;
    ComPtr<ID3D12GraphicsCommandList> cmd;
    ComPtr<ID3D12Fence> fence;
    ComPtr<ID3D12InfoQueue> info;
    UINT64 value = 0;
    bool debugLayer = false, gpuBased = false;
    UINT64 warnings = 0, errors = 0, validated = 0;
    std::vector<ComPtr<ID3D12Resource>> uploads;

    void Init(bool wantDebug, bool wantGpuBased)
    {
        if (wantDebug)
        {
            ComPtr<ID3D12Debug> debug;
            if (SUCCEEDED(D3D12GetDebugInterface(IID_PPV_ARGS(&debug))))
            {
                debug->EnableDebugLayer();
                debugLayer = true;
                ComPtr<ID3D12Debug1> debug1;
                if (wantGpuBased && SUCCEEDED(debug.As(&debug1)))
                {
                    debug1->SetEnableGPUBasedValidation(TRUE);
                    debug1->SetEnableSynchronizedCommandQueueValidation(TRUE);
                    gpuBased = true;
                }
            }
            if (!debugLayer && Required())
                Fail("the D3D12 debug layer (d3d12SDKLayers.dll) is not available");
        }
        ComPtr<IDXGIFactory4> factory;
        Check(CreateDXGIFactory1(IID_PPV_ARGS(&factory)), "CreateDXGIFactory1");
        ComPtr<IDXGIAdapter> warp;
        Check(factory->EnumWarpAdapter(IID_PPV_ARGS(&warp)), "EnumWarpAdapter");
        Check(D3D12CreateDevice(warp.Get(), D3D_FEATURE_LEVEL_11_0, IID_PPV_ARGS(&device)), "D3D12CreateDevice (WARP)");
        if (debugLayer)
        {
            Check(device.As(&info), "ID3D12InfoQueue");
            info->SetBreakOnSeverity(D3D12_MESSAGE_SEVERITY_CORRUPTION, FALSE);
            info->SetBreakOnSeverity(D3D12_MESSAGE_SEVERITY_ERROR, FALSE);
            info->SetBreakOnSeverity(D3D12_MESSAGE_SEVERITY_WARNING, FALSE);
            info->ClearStoredMessages();
        }
        D3D12_COMMAND_QUEUE_DESC qd {};
        qd.Type = D3D12_COMMAND_LIST_TYPE_DIRECT;
        Check(device->CreateCommandQueue(&qd, IID_PPV_ARGS(&queue)), "CreateCommandQueue");
        Check(device->CreateCommandAllocator(D3D12_COMMAND_LIST_TYPE_DIRECT, IID_PPV_ARGS(&allocator)), "allocator");
        Check(device->CreateCommandList(0, D3D12_COMMAND_LIST_TYPE_DIRECT, allocator.Get(), nullptr,
                                        IID_PPV_ARGS(&cmd)),
              "CreateCommandList");
        Check(device->CreateFence(0, D3D12_FENCE_FLAG_NONE, IID_PPV_ARGS(&fence)), "CreateFence");
        if (gpuBased && !GpuBasedSelfTest())
        {
            // Reported by Mode(); a failure only where WARP214_REQUIRE_GBV=1 asks for it.
            gpuBased = false;
            if (Required("WARP214_REQUIRE_GBV"))
                Fail("GPU-based validation was asked for but did not report a deliberate state error");
        }
    }
    const char* Mode() const
    {
        return gpuBased ? "debug layer + GPU-based validation" : debugLayer ? "debug layer" : "no debug layer";
    }
    void Wait()
    {
        Check(queue->Signal(fence.Get(), ++value), "Signal");
        if (fence->GetCompletedValue() < value)
        {
            HANDLE e = CreateEventW(nullptr, FALSE, FALSE, nullptr);
            if(!e)Fail("create validation fence event");
            const HRESULT hr = fence->SetEventOnCompletion(value, e);
            const DWORD wait = SUCCEEDED(hr) ? WaitForSingleObject(e, INFINITE) : WAIT_FAILED;
            CloseHandle(e);
            Check(hr, "SetEventOnCompletion");
            if(wait != WAIT_OBJECT_0)Fail("validation fence wait failed");
        }
        Check(device->GetDeviceRemovedReason(), "device removed");
        const UINT64 completed = fence->GetCompletedValue();
        if(completed == UINT64_MAX || completed < value)Fail("validation fence incomplete before resource reuse");
    }
    // Every message since the last call: errors and corruption fail unless `expect` is given, in which case the
    // function returns whether a message containing it arrived (and ignores the rest).
    bool Messages(const char* expect = nullptr)
    {
        if (!info)
            return false;
        bool found = false;
        const UINT64 n = info->GetNumStoredMessages();
        for (UINT64 i = 0; i < n; ++i)
        {
            SIZE_T size = 0;
            if (FAILED(info->GetMessage(i, nullptr, &size)) || !size)
                continue;
            std::vector<unsigned char> storage(size);
            auto* m = reinterpret_cast<D3D12_MESSAGE*>(storage.data());
            if (FAILED(info->GetMessage(i, m, &size)))
                continue;
            const std::string text = m->pDescription ? m->pDescription : "";
            if (expect)
            {
                found = found || text.find(expect) != std::string::npos;
                continue;
            }
            if (m->Severity <= D3D12_MESSAGE_SEVERITY_ERROR)
            {
                ++errors;
                std::fprintf(stderr, "D3D12 %s (id %d): %s\n",
                             m->Severity == D3D12_MESSAGE_SEVERITY_CORRUPTION ? "CORRUPTION" : "ERROR", int(m->ID),
                             text.c_str());
            }
            else if (m->Severity == D3D12_MESSAGE_SEVERITY_WARNING)
            {
                if (++warnings <= 20)
                    std::printf("D3D12 warning (id %d): %s\n", int(m->ID), text.c_str());
            }
        }
        info->ClearStoredMessages();
        if (!expect && errors)
            Fail(std::to_string(errors) + " D3D12 validation error(s)");
        return found;
    }
    // Close, run and wait for `list` (default: cmd), then the validation messages; resets cmd for the next use.
    void Run(ID3D12GraphicsCommandList* list = nullptr)
    {
        list = list ? list : cmd.Get();
        Check(list->Close(), "Close");
        ID3D12CommandList* lists[] = { list };
        queue->ExecuteCommandLists(1, lists);
        Wait();
        ++validated;
        Messages();
        uploads.clear();
        if (list == cmd.Get())
        {
            Check(allocator->Reset(), "allocator reset");
            Check(cmd->Reset(allocator.Get(), nullptr), "list reset");
        }
    }
    ComPtr<ID3D12Resource> Texture(UINT w, UINT h, DXGI_FORMAT f, D3D12_RESOURCE_FLAGS flags,
                                   D3D12_RESOURCE_STATES state = D3D12_RESOURCE_STATE_COMMON)
    {
        D3D12_HEAP_PROPERTIES hp {};
        hp.Type = D3D12_HEAP_TYPE_DEFAULT;
        D3D12_RESOURCE_DESC rd {};
        rd.Dimension = D3D12_RESOURCE_DIMENSION_TEXTURE2D;
        rd.Width = w;
        rd.Height = h;
        rd.DepthOrArraySize = 1;
        rd.MipLevels = 1;
        rd.Format = f;
        rd.SampleDesc.Count = 1;
        rd.Flags = flags;
        ComPtr<ID3D12Resource> r;
        Check(device->CreateCommittedResource(&hp, D3D12_HEAP_FLAG_NONE, &rd, state, nullptr, IID_PPV_ARGS(&r)),
              "texture");
        return r;
    }
    ComPtr<ID3D12Resource> Buffer(UINT64 bytes, D3D12_HEAP_TYPE type, D3D12_RESOURCE_STATES state)
    {
        D3D12_HEAP_PROPERTIES hp {};
        hp.Type = type;
        D3D12_RESOURCE_DESC rd {};
        rd.Dimension = D3D12_RESOURCE_DIMENSION_BUFFER;
        rd.Width = bytes;
        rd.Height = 1;
        rd.DepthOrArraySize = 1;
        rd.MipLevels = 1;
        rd.SampleDesc.Count = 1;
        rd.Layout = D3D12_TEXTURE_LAYOUT_ROW_MAJOR;
        ComPtr<ID3D12Resource> r;
        Check(device->CreateCommittedResource(&hp, D3D12_HEAP_FLAG_NONE, &rd, state, nullptr, IID_PPV_ARGS(&r)),
              "buffer");
        return r;
    }
    // Tightly packed rows into the texture, recorded into `c`; the texture is in `state` before and after.
    void Upload(ID3D12GraphicsCommandList* c, ID3D12Resource* t, D3D12_RESOURCE_STATES state, const void* data)
    {
        const auto desc = t->GetDesc();
        D3D12_PLACED_SUBRESOURCE_FOOTPRINT fp {};
        UINT64 total = 0;
        device->GetCopyableFootprints(&desc, 0, 1, 0, &fp, nullptr, nullptr, &total);
        auto up = Buffer(total, D3D12_HEAP_TYPE_UPLOAD, D3D12_RESOURCE_STATE_GENERIC_READ);
        unsigned char* map = nullptr;
        Check(up->Map(0, nullptr, reinterpret_cast<void**>(&map)), "map upload");
        const size_t row = size_t(desc.Width) * TexelBytes(desc.Format);
        for (UINT y = 0; y < desc.Height; ++y)
            std::memcpy(map + fp.Offset + size_t(y) * fp.Footprint.RowPitch,
                        static_cast<const unsigned char*>(data) + size_t(y) * row, row);
        up->Unmap(0, nullptr);
        Barrier(c, t, state, D3D12_RESOURCE_STATE_COPY_DEST);
        D3D12_TEXTURE_COPY_LOCATION dst {}, src {};
        dst.pResource = t;
        dst.Type = D3D12_TEXTURE_COPY_TYPE_SUBRESOURCE_INDEX;
        src.pResource = up.Get();
        src.Type = D3D12_TEXTURE_COPY_TYPE_PLACED_FOOTPRINT;
        src.PlacedFootprint = fp;
        c->CopyTextureRegion(&dst, 0, 0, 0, &src, nullptr);
        Barrier(c, t, D3D12_RESOURCE_STATE_COPY_DEST, state);
        uploads.push_back(up);
    }
    // A readback of `t` (in `state` before and after), recorded into `c`. Reuses `rb` when it fits.
    void Record(ID3D12GraphicsCommandList* c, ID3D12Resource* t, D3D12_RESOURCE_STATES state, Readback& rb)
    {
        const auto desc = t->GetDesc();
        UINT64 total = 0;
        device->GetCopyableFootprints(&desc, 0, 1, 0, &rb.fp, nullptr, nullptr, &total);
        if (!rb.buffer || rb.buffer->GetDesc().Width < total)
            rb.buffer = Buffer(total, D3D12_HEAP_TYPE_READBACK, D3D12_RESOURCE_STATE_COPY_DEST);
        rb.width = UINT(desc.Width);
        rb.height = desc.Height;
        rb.texel = TexelBytes(desc.Format);
        Barrier(c, t, state, D3D12_RESOURCE_STATE_COPY_SOURCE);
        D3D12_TEXTURE_COPY_LOCATION dst {}, src {};
        dst.pResource = rb.buffer.Get();
        dst.Type = D3D12_TEXTURE_COPY_TYPE_PLACED_FOOTPRINT;
        dst.PlacedFootprint = rb.fp;
        src.pResource = t;
        src.Type = D3D12_TEXTURE_COPY_TYPE_SUBRESOURCE_INDEX;
        c->CopyTextureRegion(&dst, 0, 0, 0, &src, nullptr);
        Barrier(c, t, D3D12_RESOURCE_STATE_COPY_SOURCE, state);
    }
    // The texels of the first `w` x `h` of the readback, tightly packed.
    std::vector<unsigned char> Bytes(const Readback& rb, UINT w = 0, UINT h = 0)
    {
        w = w ? w : rb.width;
        h = h ? h : rb.height;
        const size_t row = size_t(w) * rb.texel;
        std::vector<unsigned char> out(row * h);
        unsigned char* map = nullptr;
        Check(rb.buffer->Map(0, nullptr, reinterpret_cast<void**>(&map)), "map readback");
        for (UINT y = 0; y < h; ++y)
            std::memcpy(out.data() + y * row, map + rb.fp.Offset + size_t(y) * rb.fp.Footprint.RowPitch, row);
        const D3D12_RANGE none { 0, 0 };
        rb.buffer->Unmap(0, &none);
        return out;
    }
    ComPtr<ID3D12RootSignature> RootSignature(const D3D12_ROOT_SIGNATURE_DESC& rd)
    {
        ComPtr<ID3DBlob> blob, errors;
        Check(D3D12SerializeRootSignature(&rd, D3D_ROOT_SIGNATURE_VERSION_1, &blob, &errors), "root signature");
        ComPtr<ID3D12RootSignature> root;
        Check(device->CreateRootSignature(0, blob->GetBufferPointer(), blob->GetBufferSize(), IID_PPV_ARGS(&root)),
              "CreateRootSignature");
        return root;
    }

    // A dispatch that reads a texture through a descriptor while it is in COPY_DEST: only GPU-based validation sees the
    // state of a resource reached through a descriptor table. True if it reported it.
    bool GpuBasedSelfTest();
};

inline const char kSelfTestShader[] =
    "Texture2D<float4> t:register(t0); RWTexture2D<float4> u:register(u0);"
    "[numthreads(1,1,1)] void main(){ u[uint2(0,0)] = t.Load(int3(0,0,0)); }";

inline bool Gpu::GpuBasedSelfTest()
{
    ComPtr<ID3DBlob> code, errorsBlob;
    Check(D3DCompile(kSelfTestShader, std::strlen(kSelfTestShader), "warp214 self test", nullptr, nullptr, "main",
                     "cs_5_0", 0, 0, &code, &errorsBlob),
          "self-test shader");
    D3D12_DESCRIPTOR_RANGE ranges[2] {};
    ranges[0].RangeType = D3D12_DESCRIPTOR_RANGE_TYPE_SRV;
    ranges[0].NumDescriptors = 1;
    ranges[0].OffsetInDescriptorsFromTableStart = 0;
    ranges[1].RangeType = D3D12_DESCRIPTOR_RANGE_TYPE_UAV;
    ranges[1].NumDescriptors = 1;
    ranges[1].OffsetInDescriptorsFromTableStart = 1;
    D3D12_ROOT_PARAMETER param {};
    param.ParameterType = D3D12_ROOT_PARAMETER_TYPE_DESCRIPTOR_TABLE;
    param.DescriptorTable.NumDescriptorRanges = 2;
    param.DescriptorTable.pDescriptorRanges = ranges;
    D3D12_ROOT_SIGNATURE_DESC rd {};
    rd.NumParameters = 1;
    rd.pParameters = &param;
    auto root = RootSignature(rd);
    D3D12_COMPUTE_PIPELINE_STATE_DESC pd {};
    pd.pRootSignature = root.Get();
    pd.CS.pShaderBytecode = code->GetBufferPointer();
    pd.CS.BytecodeLength = code->GetBufferSize();
    ComPtr<ID3D12PipelineState> pso;
    Check(device->CreateComputePipelineState(&pd, IID_PPV_ARGS(&pso)), "self-test pipeline");
    auto src = Texture(4, 4, DXGI_FORMAT_R8G8B8A8_UNORM, D3D12_RESOURCE_FLAG_NONE, D3D12_RESOURCE_STATE_COPY_DEST);
    auto dst = Texture(4, 4, DXGI_FORMAT_R8G8B8A8_UNORM, D3D12_RESOURCE_FLAG_ALLOW_UNORDERED_ACCESS,
                       D3D12_RESOURCE_STATE_UNORDERED_ACCESS);
    D3D12_DESCRIPTOR_HEAP_DESC hd {};
    hd.Type = D3D12_DESCRIPTOR_HEAP_TYPE_CBV_SRV_UAV;
    hd.NumDescriptors = 2;
    hd.Flags = D3D12_DESCRIPTOR_HEAP_FLAG_SHADER_VISIBLE;
    ComPtr<ID3D12DescriptorHeap> heap;
    Check(device->CreateDescriptorHeap(&hd, IID_PPV_ARGS(&heap)), "self-test heap");
    auto cpu = heap->GetCPUDescriptorHandleForHeapStart();
    D3D12_SHADER_RESOURCE_VIEW_DESC sv {};
    sv.Format = DXGI_FORMAT_R8G8B8A8_UNORM;
    sv.ViewDimension = D3D12_SRV_DIMENSION_TEXTURE2D;
    sv.Shader4ComponentMapping = D3D12_DEFAULT_SHADER_4_COMPONENT_MAPPING;
    sv.Texture2D.MipLevels = 1;
    device->CreateShaderResourceView(src.Get(), &sv, cpu);
    cpu.ptr += device->GetDescriptorHandleIncrementSize(D3D12_DESCRIPTOR_HEAP_TYPE_CBV_SRV_UAV);
    D3D12_UNORDERED_ACCESS_VIEW_DESC uv {};
    uv.Format = DXGI_FORMAT_R8G8B8A8_UNORM;
    uv.ViewDimension = D3D12_UAV_DIMENSION_TEXTURE2D;
    device->CreateUnorderedAccessView(dst.Get(), nullptr, &uv, cpu);
    ID3D12DescriptorHeap* heaps[] = { heap.Get() };
    cmd->SetDescriptorHeaps(1, heaps);
    cmd->SetComputeRootSignature(root.Get());
    cmd->SetComputeRootDescriptorTable(0, heap->GetGPUDescriptorHandleForHeapStart());
    cmd->SetPipelineState(pso.Get());
    cmd->Dispatch(1, 1, 1);
    Check(cmd->Close(), "Close");
    ID3D12CommandList* lists[] = { cmd.Get() };
    queue->ExecuteCommandLists(1, lists);
    Wait();
    // GPU-based validation reports when it reads its records back: give it one more submission.
    Check(allocator->Reset(), "allocator reset");
    Check(cmd->Reset(allocator.Get(), nullptr), "list reset");
    Check(cmd->Close(), "Close");
    queue->ExecuteCommandLists(1, lists);
    Wait();
    Check(allocator->Reset(), "allocator reset");
    Check(cmd->Reset(allocator.Get(), nullptr), "list reset");
    const bool seen = Messages("GPU-BASED VALIDATION");
    return seen;
}

// A panning, softly textured world with a still HUD (a bar and text), a flashing marker, two still frames and a cut
// every 16 frames; NR's answer is the frame darkened a little and lifted, with noise. Procedural (hashed value noise),
// so 4K needs no stored world; RGBA8 rows. The HUD mask, the changed share and the temporal history all evolve, as
// with tests/lemmylevni2/guard214.py's earlier numpy scene.
struct Scene
{
    UINT w, h;
    uint32_t seed;
    Scene(UINT width, UINT height, uint32_t s) : w(width), h(height), seed(s * 2654435761u + 12345u) {}
    static uint32_t Hash(uint32_t x)
    {
        x ^= x >> 16;
        x *= 0x7feb352du;
        x ^= x >> 15;
        x *= 0x846ca68bu;
        x ^= x >> 16;
        return x;
    }
    float Lattice(int x, int y, int c) const
    {
        const uint32_t k = uint32_t(x) * 73856093u ^ uint32_t(y) * 19349663u ^ uint32_t(c + 1) * 83492791u ^ seed;
        return float(Hash(k) >> 8) * (2.f / 16777216.f) - 1.f;
    }
    float Noise(float x, float y, int c) const
    {
        const float fx0 = std::floor(x), fy0 = std::floor(y);
        const int ix = int(fx0), iy = int(fy0);
        float fx = x - fx0, fy = y - fy0;
        fx = fx * fx * (3 - 2 * fx);
        fy = fy * fy * (3 - 2 * fy);
        const float a = Lattice(ix, iy, c), b = Lattice(ix + 1, iy, c);
        const float d = Lattice(ix, iy + 1, c), e = Lattice(ix + 1, iy + 1, c);
        const float top = a + (b - a) * fx, bottom = d + (e - d) * fx;
        return top + (bottom - top) * fy;
    }
    void Rows(UINT i, UINT y0, UINT y1, unsigned char* frame, unsigned char* nr) const
    {
        const UINT phase = i % 16;
        const int shift = (phase == 4 || phase == 5) ? 0 : int(3 * i + (phase > 9 ? 7 : 0));
        for (UINT y = y0; y < y1; ++y)
            for (UINT x = 0; x < w; ++x)
            {
                unsigned char* px = frame + (size_t(y) * w + x) * 4;
                const float X = float(int(x) + shift);
                for (int c = 0; c < 3; ++c)
                {
                    float v = 128.f + 70.f * Noise(X / 7.f, float(y) / 7.f, c) +
                              30.f * Noise(X / 2.3f, float(y) / 2.3f, c + 3) + (c == 0 ? 40.f * std::sin(X / 37.f) : 0.f);
                    v = v < 0 ? 0 : v > 255 ? 255 : v;
                    unsigned char b = (unsigned char) v;
                    px[c] = phase == 9 ? (unsigned char) (255 - b) : b;
                }
                px[3] = 255;
                const bool bar = y >= h / 6 && y < h / 6 + 9 && x >= 8 && x < w / 3;
                const bool text = y >= h / 6 + 2 && y < h / 6 + 7 && (y - (h / 6 + 2)) % 2 == 0 && x >= 10 &&
                                  x < w / 3 - 2 && (x - 10) % 3 == 0;
                const bool marker = y + 12 >= h && y + 4 < h && x + 40 >= w && x + 8 < w;
                if (bar)
                    px[0] = px[1] = px[2] = 230;
                if (text)
                    px[0] = px[1] = px[2] = 20;
                if (marker)
                    px[0] = px[1] = px[2] = (i % 2) ? 255 : 0;
                unsigned char* q = nr + (size_t(y) * w + x) * 4;
                for (int c = 0; c < 3; ++c)
                {
                    // Sum of three uniforms, scaled to sigma 1.5.
                    const uint32_t k = Hash(seed ^ Hash(i * 0x9E3779B9u ^ Hash(y * 7919u + x) ^ uint32_t(c) * 31u));
                    const float u = float(k & 1023) + float((k >> 10) & 1023) + float((k >> 20) & 1023);
                    const float noise = (u / 1023.f - 1.5f) * 2.f * 1.5f;
                    const float v = std::round(px[c] * .94f + 9.f + noise);
                    q[c] = (unsigned char) (v < 0 ? 0 : v > 255 ? 255 : v);
                }
                q[3] = 255;
            }
    }
    void Make(UINT i, std::vector<unsigned char>& frame, std::vector<unsigned char>& nr) const
    {
        frame.resize(size_t(w) * h * 4);
        nr.resize(size_t(w) * h * 4);
        const UINT n = (std::max)(1u, (std::min)(8u, std::thread::hardware_concurrency()));
        std::vector<std::thread> pool;
        for (UINT t = 0; t < n; ++t)
            pool.emplace_back([&, t] { Rows(i, h * t / n, h * (t + 1) / n, frame.data(), nr.data()); });
        for (auto& t : pool)
            t.join();
    }
};

// First texel where two images differ, or an empty string.
inline std::string Diff(const std::vector<unsigned char>& a, const std::vector<unsigned char>& b, UINT w, UINT texel)
{
    if (a.size() != b.size())
        return "sizes " + std::to_string(a.size()) + " and " + std::to_string(b.size());
    if (!std::memcmp(a.data(), b.data(), a.size()))
        return {};
    size_t i = 0;
    while (a[i] == b[i])
        ++i;
    const size_t texelIndex = i / texel;
    char where[160];
    std::snprintf(where, sizeof where, "first difference at x=%zu y=%zu (byte %zu of the texel: %u vs %u)",
                  texelIndex % w, texelIndex / w, i % texel, unsigned(a[i]), unsigned(b[i]));
    return where;
}
} // namespace Warp214
