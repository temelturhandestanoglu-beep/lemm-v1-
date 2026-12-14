// GPL-3.0. Lemmylevni 2.1.4: passive colour measurement. Always on, no menu entry and no INI key.
// Every 30 s of NR frames it samples one frame at up to 256x144 points: the game's frame (in), NR's answer before the
// image guard (nr) and what is shown (out). The OptiScaler log gets one "LemmySDR" line per sample; nothing on screen
// changes. Read-only measurement on the same command list, before composition: the host already owns the completion
// fence. Never wait here or issue a separate queue submission. Any failure turns it off for the session.
#pragma once
#include "SdrSchedule.h"
#include <array>
#include <cstdint>

#include <algorithm>
#include <cstring>
#include <sstream>
#include <iomanip>
#include <stdexcept>
#include <wrl/client.h>
#include <d3d12.h>
#include <d3dcompiler.h>

namespace LemmySdr
{
using Microsoft::WRL::ComPtr;
class SdrMeter
{
  public:
    static constexpr UINT stride = 272, bytes = 3 * stride * sizeof(UINT);
    using Sample = std::array<UINT, 3 * stride>;
    Schedule timer;
    UINT64 ticket = 0;
    uint32_t stage = 0;
    std::string settings;

    std::string Line(const Sample& data) const
    {
        std::ostringstream log;
        log.imbue(std::locale::classic());
        log << "LemmySDR v=1 " << settings << " serial=" << ticket;
        if (stage & (1u << 26))
        {
            const bool reuse = (stage >> 14) & 1u, prep = (stage >> 8) & 1u;
            log << " model=" << ((stage >> 12) & 1u ? "SmallFp8" : "SilverAardwold")
                << " optimized=" << ((stage >> 13) & 1u) << " apply=" << ((stage >> 24) & 1u)
                << " passes=" << (stage & 31u) << " style=" << ((stage >> 5) & 3u)
                << " styleGrade=" << ((stage >> 7) & 1u) << " styledPass=" << ((stage >> 25) & 1u)
                << " preprocess=" << prep << " curve=" << (prep ? int((stage >> 9) & 7u) : -1)
                << " frameReuse=" << reuse;
            if (reuse)
                log << " mode=" << ((stage >> 15) & 3u) << " cycle=" << ((stage >> 17) & 15u)
                    << " anchor=" << ((stage >> 21) & 1u) << " late=" << ((stage >> 22) & 3u);
        }
        else
            log << " runtimeSettings=unavailable";
        log << std::fixed << std::setprecision(5);
        for (UINT i = 0; i < 3; ++i)
        {
            const auto* a = data.data() + stride * i;
            UINT n = 0;
            for (UINT j = 0; j < 256; ++j)
                n += a[j];
            if (!n || n > 36864 || a[267])
                throw std::domain_error("invalid SDR histogram");
            // The three bands are a partition by source luminance. Every tap uses the
            // same denominator and each fixed-point sum must reconcile exactly.
            if (uint64_t(a[262]) + a[269] + a[271] != n || uint64_t(a[261]) + a[268] + a[270] != a[256] ||
                a[261] > 65280ull * a[262] || a[268] > 65280ull * a[269] || a[270] > 65280ull * a[271])
                throw std::domain_error("inconsistent SDR bands");
            auto percentile = [&](UINT divisor)
            {
                UINT acc = 0;
                for (UINT k = 0; k < 256; ++k)
                    if ((acc += a[k]) * divisor >= n)
                        return k;
                return 255u;
            };
            const auto avg = [&](UINT pos, double scale) { return a[pos + 1] ? a[pos] / (scale * a[pos + 1]) : -1.; };
            log << (i == 0   ? " in["
                    : i == 1 ? " nr["
                             : " out[")
                << "n=" << n << " p0.1=" << percentile(1000) << " p1=" << percentile(100)
                << " Y=" << a[256] / (256. * n) << " C=" << a[257] / (65536. * n) << " dE=" << a[258] / (32768. * n)
                << " hue=" << avg(259, 256.) << " dark=" << avg(261, 256.) << " darkN=" << a[262]
                << " excess=" << avg(263, 256.) << " edgeN=" << a[264] << " step1=" << avg(265, 1.)
                << " rampN=" << a[266] << " mid=" << avg(268, 256.) << " midN=" << a[269]
                << " bright=" << avg(270, 256.) << " brightN=" << a[271] << "]";
        }
        return log.str();
    }

  private:
    ComPtr<ID3D12RootSignature> root;
    ComPtr<ID3D12PipelineState> pipeline;
    ComPtr<ID3D12DescriptorHeap> heap;
    ComPtr<ID3D12Resource> zeros, stats, readback;
    UINT seed = 0;
    static void Check(HRESULT hr, const char* name)
    {
        if (FAILED(hr))
            throw std::runtime_error(name);
    }
    static void Barrier(ID3D12GraphicsCommandList* list, ID3D12Resource* r, D3D12_RESOURCE_STATES from,
                        D3D12_RESOURCE_STATES to)
    {
        D3D12_RESOURCE_BARRIER b {};
        b.Type = D3D12_RESOURCE_BARRIER_TYPE_TRANSITION;
        b.Transition = { r, D3D12_RESOURCE_BARRIER_ALL_SUBRESOURCES, from, to };
        list->ResourceBarrier(1, &b);
    }
    static DXGI_FORMAT View(DXGI_FORMAT f)
    {
        return f == DXGI_FORMAT_B8G8R8A8_TYPELESS ? DXGI_FORMAT_B8G8R8A8_UNORM : AmdPreSr::ReadFormat(f);
    }

  public:
    void Create(ID3D12Device* d)
    {
        const auto bufferFor = [d](UINT size, D3D12_HEAP_TYPE type, D3D12_RESOURCE_STATES state)
        {
            D3D12_HEAP_PROPERTIES props {};
            props.Type = type;
            D3D12_RESOURCE_DESC desc {};
            desc.Dimension = D3D12_RESOURCE_DIMENSION_BUFFER;
            desc.Width = size;
            desc.Height = desc.DepthOrArraySize = desc.MipLevels = desc.SampleDesc.Count = 1;
            desc.Layout = D3D12_TEXTURE_LAYOUT_ROW_MAJOR;
            ComPtr<ID3D12Resource> r;
            Check(d->CreateCommittedResource(&props, D3D12_HEAP_FLAG_NONE, &desc, state, nullptr, IID_PPV_ARGS(&r)),
                  "meter staging");
            return r;
        };
        D3D12_DESCRIPTOR_RANGE range { D3D12_DESCRIPTOR_RANGE_TYPE_SRV, 3, 0, 0, 0 };
        D3D12_ROOT_PARAMETER p[3] {};
        p[0].ParameterType = D3D12_ROOT_PARAMETER_TYPE_DESCRIPTOR_TABLE;
        p[0].DescriptorTable = { 1, &range };
        p[1].ParameterType = D3D12_ROOT_PARAMETER_TYPE_UAV;
        p[1].Descriptor = { 0, 0 };
        p[2].ParameterType = D3D12_ROOT_PARAMETER_TYPE_32BIT_CONSTANTS;
        p[2].Constants = { 0, 0, 5 };
        D3D12_ROOT_SIGNATURE_DESC rd {};
        rd.NumParameters = 3;
        rd.pParameters = p;
        ComPtr<ID3DBlob> b, err;
        Check(D3D12SerializeRootSignature(&rd, D3D_ROOT_SIGNATURE_VERSION_1, &b, &err), "serialize meter");
        Check(d->CreateRootSignature(0, b->GetBufferPointer(), b->GetBufferSize(), IID_PPV_ARGS(&root)), "meter root");
        b.Reset();
        static constexpr char shader[] = R"SHADER(
// All three sources are read-only SDR code values at the same pixel.
// A maximum of 36,864 samples keeps even the largest fixed-point sum in uint32.
Texture2D<float4> source : register(t0);
Texture2D<float4> neural : register(t1);
Texture2D<float4> guarded : register(t2);
RWStructuredBuffer<uint> stats : register(u0);
cbuffer Grid : register(b0) { uint2 size; uint2 grid; uint seed; }

float y255(float3 v) { return dot(saturate(v), float3(.2126,.7152,.0722))*255; }
float3 lab(float3 v)
{
    v = saturate(v);
    v = v <= .04045 ? v/12.92 : pow((v+.055)/1.055, 2.4);
    float3 lms = float3(dot(v,float3(.4122214708,.5363325363,.0514459929)),
                        dot(v,float3(.2119034982,.6806995451,.1073969566)),
                        dot(v,float3(.0883024619,.2817188376,.6299787005)));
    lms = pow(max(lms,0), 1./3.);
    return float3(dot(lms,float3(.2104542553,.7936177850,-.0040720468)),
                  dot(lms,float3(1.9779984951,-2.4285922050,.4505937099)),
                  dot(lms,float3(.0259040371,.7827717662,-.8086757660)));
}

void count(uint offset, float3 rgb, float3 original, float baseY, float leftY, float lo, float hi)
{
    float y = y255(rgb);
    float3 value = lab(rgb);
    float c = length(value.yz);
    float c0 = length(original.yz);
    InterlockedAdd(stats[offset+(uint)round(y)], 1u);
    InterlockedAdd(stats[offset+256], (uint)round(y*256));
    InterlockedAdd(stats[offset+257], (uint)round(c*65536));
    InterlockedAdd(stats[offset+258], (uint)round(length(value-original)*32768));
    if (c > .03 && c0 > .03) {
        float angle = abs(atan2(original.y*value.z-original.z*value.y, dot(original.yz,value.yz)));
        InterlockedAdd(stats[offset+259], (uint)round(degrees(angle)*256));
        InterlockedAdd(stats[offset+260], 1u);
    }
    // Only source luminance determines membership. Count each sample once.
    if (baseY <= 32) {
        InterlockedAdd(stats[offset+261], (uint)round(y*256));
        if (offset == 0) InterlockedAdd(stats[262], 1u);
    }
    else {
        uint band=baseY<192 ? 268 : 270;
        InterlockedAdd(stats[offset+band], (uint)round(y*256));
        if (offset == 0) InterlockedAdd(stats[band+1],1u);
    }
    if (hi-lo > 40) {
        float excess = max(0,max(lo-y,y-hi));
        InterlockedAdd(stats[offset+263], (uint)round(excess*256));
        InterlockedAdd(stats[offset+264], 1u);
    }
    if (hi-lo > 0.5 && hi-lo < 8) {
        InterlockedAdd(stats[offset+265], abs(round(y)-round(leftY))==1 ? 1u : 0u);
        InterlockedAdd(stats[offset+266], 1u);
    }
}

[numthreads(8,8,1)]
void Meter(uint3 tid : SV_DispatchThreadID)
{
    if (any(tid.xy>=grid)) return;
    uint2 a = tid.xy * size / grid;
    uint2 b = (tid.xy + 1) * size / grid;
    uint h = (tid.x + tid.y*grid.x + seed*7919u) * 747796405u + 2891336453u;
    h = ((h >> ((h >> 28u) + 4u)) ^ h) * 277803737u;
    h = (h >> 22u) ^ h;
    int2 p = int2(a + uint2(h & 65535u, h >> 16u) % (b-a));
    int2 left = max(p-int2(1,0),int2(0,0));
    float3 s = source.Load(int3(p,0)).rgb;
    float3 base = lab(s);
    float sy = y255(s);
    float lo = sy, hi = sy;
    [loop] for (int j=-2;j<=2;j++)
    [loop] for (int i=-2;i<=2;i++) {
        int2 q = clamp(p+int2(i,j),int2(0,0),int2(size)-1);
        float y = y255(source.Load(int3(q,0)).rgb);
        lo=min(lo,y); hi=max(hi,y);
    }
    count(0, s,base,sy,y255(source.Load(int3(left,0)).rgb),lo,hi);
    count(272, neural.Load(int3(p,0)).rgb,base,sy,y255(neural.Load(int3(left,0)).rgb),lo,hi);
    count(544, guarded.Load(int3(p,0)).rgb,base,sy,y255(guarded.Load(int3(left,0)).rgb),lo,hi);
}
)SHADER";
        const HRESULT hr = D3DCompile(shader, sizeof shader - 1, nullptr, nullptr, nullptr, "Meter", "cs_5_0",
                                      D3DCOMPILE_OPTIMIZATION_LEVEL3, 0, &b, &err);
        Check(hr, "meter HLSL");
        D3D12_COMPUTE_PIPELINE_STATE_DESC pd {};
        pd.pRootSignature = root.Get();
        pd.CS = { b->GetBufferPointer(), b->GetBufferSize() };
        Check(d->CreateComputePipelineState(&pd, IID_PPV_ARGS(&pipeline)), "meter pipeline");
        D3D12_DESCRIPTOR_HEAP_DESC hd {};
        hd.Type = D3D12_DESCRIPTOR_HEAP_TYPE_CBV_SRV_UAV;
        hd.NumDescriptors = 3;
        hd.Flags = D3D12_DESCRIPTOR_HEAP_FLAG_SHADER_VISIBLE;
        Check(d->CreateDescriptorHeap(&hd, IID_PPV_ARGS(&heap)), "meter descriptors");
        zeros = bufferFor(bytes, D3D12_HEAP_TYPE_UPLOAD, D3D12_RESOURCE_STATE_GENERIC_READ);
        readback = bufferFor(bytes, D3D12_HEAP_TYPE_READBACK, D3D12_RESOURCE_STATE_COPY_DEST);
        void* ptr = nullptr;
        D3D12_RANGE none { 0, 0 };
        Check(zeros->Map(0, &none, &ptr), "map zero");
        std::memset(ptr, 0, bytes);
        zeros->Unmap(0, nullptr);
        auto buffer = zeros->GetDesc();
        buffer.Flags = D3D12_RESOURCE_FLAG_ALLOW_UNORDERED_ACCESS;
        D3D12_HEAP_PROPERTIES hp {};
        hp.Type = D3D12_HEAP_TYPE_DEFAULT;
        Check(d->CreateCommittedResource(&hp, D3D12_HEAP_FLAG_NONE, &buffer, D3D12_RESOURCE_STATE_COMMON, nullptr,
                                         IID_PPV_ARGS(&stats)),
              "meter buffer");
    }

  public:
    bool Record(ID3D12Device* d, ID3D12GraphicsCommandList* list, UINT64 now, UINT w, UINT h, ID3D12Resource* source,
                ID3D12Resource* nr, ID3D12Resource* output, bool sdr)
    {
        if (!timer.Due(now, sdr && source && nr && output && w && h))
            return false;
        ID3D12Resource* images[] = { source, nr, output };
        for (auto* r : images)
        {
            auto desc = r->GetDesc();
            auto format = View(desc.Format);
            if (desc.Dimension != D3D12_RESOURCE_DIMENSION_TEXTURE2D || desc.DepthOrArraySize != 1 ||
                (desc.Flags & D3D12_RESOURCE_FLAG_DENY_SHADER_RESOURCE) || w > desc.Width || h > desc.Height ||
                desc.SampleDesc.Count != 1 ||
                (format != DXGI_FORMAT_R8G8B8A8_UNORM && format != DXGI_FORMAT_B8G8R8A8_UNORM &&
                 format != DXGI_FORMAT_R10G10B10A2_UNORM && format != DXGI_FORMAT_R16G16B16A16_FLOAT))
                return false;
        }
        if (!root)
            Create(d);
        auto cpu = heap->GetCPUDescriptorHandleForHeapStart();
        for (auto* r : images)
        {
            D3D12_SHADER_RESOURCE_VIEW_DESC view {};
            view.ViewDimension = D3D12_SRV_DIMENSION_TEXTURE2D;
            view.Shader4ComponentMapping = D3D12_DEFAULT_SHADER_4_COMPONENT_MAPPING;
            view.Texture2D.MipLevels = 1;
            view.Format = View(r->GetDesc().Format);
            d->CreateShaderResourceView(r, &view, cpu);
            cpu.ptr += d->GetDescriptorHandleIncrementSize(D3D12_DESCRIPTOR_HEAP_TYPE_CBV_SRV_UAV);
        }
        const UINT constants[] = { w, h, std::min(w, 256u), std::min(h, 144u), seed++ };
        auto* descriptors = heap.Get();
        const auto copy = D3D12_RESOURCE_STATE_COPY_DEST, write = D3D12_RESOURCE_STATE_UNORDERED_ACCESS;
        const auto common = D3D12_RESOURCE_STATE_COMMON;
        Barrier(list, stats.Get(), common, copy);
        list->CopyBufferRegion(stats.Get(), 0, zeros.Get(), 0, bytes);
        Barrier(list, stats.Get(), copy, write);
        list->SetDescriptorHeaps(1, &descriptors);
        list->SetComputeRootSignature(root.Get());
        list->SetPipelineState(pipeline.Get());
        list->SetComputeRootDescriptorTable(0, heap->GetGPUDescriptorHandleForHeapStart());
        list->SetComputeRootUnorderedAccessView(1, stats->GetGPUVirtualAddress());
        list->SetComputeRoot32BitConstants(2, 5, constants, 0);
        list->Dispatch((constants[2] + 7) / 8, (constants[3] + 7) / 8, 1);
        Barrier(list, stats.Get(), write, D3D12_RESOURCE_STATE_COPY_SOURCE);
        list->CopyBufferRegion(readback.Get(), 0, stats.Get(), 0, bytes);
        Barrier(list, stats.Get(), D3D12_RESOURCE_STATE_COPY_SOURCE, common);
        stage = 0;
        ticket = 0;
        timer.Recorded(now);
        return true;
    }

    bool Collect(ID3D12Fence* fence, UINT64 submitted, Sample& out)
    {
        if (!timer.pending || !submitted || !fence)
            return false;
        UINT64 done = fence->GetCompletedValue();
        if (done == UINT64_MAX || done < submitted)
            return false;
        D3D12_RANGE range { 0, bytes }, none { 0, 0 };
        void* data = nullptr;
        Check(readback->Map(0, &range, &data), "meter read");
        std::memcpy(out.data(), data, bytes);
        readback->Unmap(0, &none);
        // Preserve the original sample layout for the log and reference tests.
        for (UINT i = 1; i < 3; ++i)
            for (UINT k : { 262u, 269u, 271u })
                out[stride * i + k] = out[k];
        timer.pending = false;
        return true;
    }
};
} // namespace LemmySdr
