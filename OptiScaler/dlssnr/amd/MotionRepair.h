// GPL-3.0. Independent XeFG guide, never fed back into F5 or NR.
// The owner serializes recording and completes the prior list before descriptor reuse.
#pragma once
#include "MotionWindow.h"
#include "MotionTimer.h"
#include <atomic>
#include <initializer_list>
#include <windows.h>
#include <d3d12.h>
#include <d3dcompiler.h>
#include <wrl/client.h>

namespace LemmyMotion
{
using Microsoft::WRL::ComPtr;
inline std::atomic<uint64_t> session { 0 };
enum class Stage : unsigned
{
    Idle,
    Prepared,
    Active,
    Cost,
    Unavailable
};
inline std::atomic<Stage> stage { Stage::Idle };

inline bool IsBridge()
{
    static const bool bridge = GetModuleHandleW(L"OptiScalerDx9Host.exe") == GetModuleHandleW(nullptr);
    return bridge;
}

inline constexpr char source[] = R"shader(
Texture2D<float4> colour : register(t0);
Texture2D<float2> motion : register(t1);
Texture2D<float> previous : register(t2);
RWTexture2D<float2> repaired : register(u0);
RWTexture2D<unorm float> nextLuma : register(u1);
SamplerState linearClamp : register(s0);
cbuffer Settings : register(b0) { uint w, h, paired; }

float luma(int2 p) { return dot(colour.Load(int3(p, 0)).rgb, float3(.2126, .7152, .0722)); }
float2 mv(int2 p) { return motion.Load(int3(p, 0)); }
bool inside(float2 p) { return all(p >= 4) && all(p < float2(w,h) - 5); }
float errorAt(int2 p, float2 v, float current) {
    return abs(previous.SampleLevel(linearClamp, (float2(p) + v + .5) / float2(w,h), 0) - current);
}


float2 refine(int2 p, float2 v, float c) {
    if (!paired || any(p < 12) || any(p >= int2(w,h)-12) || !inside(p+v) || length(v) >= w*.18) return v;
    if (abs(c - previous.Load(int3(p,0))) <= 8./255.) return v;

    // Two centred estimates cancel a first-order camera gradient. Require both axes,
    // then independent support closer to the centre to avoid crossing surfaces.
    const int2 x = int2(12,0), y = int2(0,12);
    float2 a = mv(p+x), b = mv(p-x), d = mv(p+y), e = mv(p-y);
    float2 m = ((a+b)+(d+e)) * .25;
    float delta = length(m-v);
    if (delta < .75 || delta >= w*.18 || length(m) < 1.5 || !inside(p+m)) return v;
    float spread = max(max(length(a-m),length(b-m)),max(length(d-m),length(e-m)));
    if (spread >= 1.6 || (delta < 3.5 && spread >= .05)) return v;
    // Three votes alone can straddle a moving edge. The centre must also
    // be the strongest outlier in the inner cross.
    float4 inner = float4(length(mv(p+x/2)-m),length(mv(p-x/2)-m),
                          length(mv(p+y/2)-m),length(mv(p-y/2)-m));
    if (any(inner >= delta)) return v;
    int agree = (int)(inner.x < 1.6) + (int)(inner.y < 1.6)
              + (int)(inner.z < 1.6) + (int)(inner.w < 1.6);
    if (agree < 3) return v;

    float oldSum = errorAt(p,v,c), goalSum = errorAt(p,m,c);
    if (oldSum <= 12./255. || goalSum >= 15./255.) return v;
    float centreError = oldSum;
    float worst = goalSum, low = c, high = c;
    const int2 offsets[8] = { int2(2,0),int2(-2,0),int2(0,2),int2(0,-2),
                              int2(1,1),int2(-1,1),int2(1,-1),int2(-1,-1) };
    [unroll] for (uint k=0; k<8; ++k) {
        int2 q = p+offsets[k];
        float value = luma(q);
        low = min(low,value);
        high = max(high,value);
        float err = errorAt(q,m,value);
        worst = max(worst,err);
        goalSum += err;
        oldSum += errorAt(q,v,value);
    }
    if (high-low <= 45./255. || worst >= 15./255. ||
        goalSum >= 9.*9./255. || goalSum >= oldSum*.45) return v;
    // Small displacements require a rigid field and a virtually exact patch.
    if (delta < 3.5 && (agree != 4 || worst > .25/255. || spread > .001)) return v;
    // A coherent block can carry a similar error into the next frame. Do
    // not give a block boundary the same step as an isolated outlier.
    int adjacent = (int)(length(mv(p+int2(1,0))-v) < 1.6) + (int)(length(mv(p-int2(1,0))-v) < 1.6)
                 + (int)(length(mv(p+int2(0,1))-v) < 1.6) + (int)(length(mv(p-int2(0,1))-v) < 1.6);
    float cap = adjacent >= 2 ? .125 : .375;
    float2 trial = f16tof32(f32tof16(v + (m-v)*(cap/delta)));
    if (length(trial-v) >= .48 || !inside(p+trial)) return v;
    // Moving towards a correct but distant target can cross a different
    // surface. Test the rounded displacement that XeFG will actually see.
    float trialSum = errorAt(p,trial,c);
    if (trialSum >= centreError - 1.5/255.) return v;
    [unroll] for (uint n=0; n<8; ++n) {
        int2 q = p+offsets[n];
        trialSum += errorAt(q,trial,luma(q));
    }
    return trialSum < oldSum - 4.5/255. ? trial : v;
}

[numthreads(8,8,1)]
void main(uint3 id : SV_DispatchThreadID) {
    if (id.x >= w || id.y >= h) return;
    int2 p = id.xy;
    float c = luma(p);
    nextLuma[p] = c;
    repaired[p] = refine(p, mv(p), c);
}
)shader";

class Repair
{
    ComPtr<ID3D12RootSignature> root;
    ComPtr<ID3D12PipelineState> pipeline;
    ComPtr<ID3D12DescriptorHeap> heap;
    ComPtr<ID3D12Resource> luma[2];
    UINT w = 0, h = 0, index = 0;
    Window window;
    Timer timer;
    Budget budget;
    uint64_t epoch = 0;
    unsigned samples = 0;
    bool failed = false;

    bool Init(ID3D12Device* device, UINT width, UINT height)
    {
        D3D12_DESCRIPTOR_RANGE ranges[2] {};
        ranges[0] = { D3D12_DESCRIPTOR_RANGE_TYPE_SRV, 3, 0, 0, 0 };
        ranges[1] = { D3D12_DESCRIPTOR_RANGE_TYPE_UAV, 2, 0, 0, 3 };
        D3D12_ROOT_PARAMETER parameters[2] {};
        parameters[0].ParameterType = D3D12_ROOT_PARAMETER_TYPE_DESCRIPTOR_TABLE;
        parameters[0].DescriptorTable = { 2, ranges };
        parameters[1].ParameterType = D3D12_ROOT_PARAMETER_TYPE_32BIT_CONSTANTS;
        parameters[1].Constants = { 0, 0, 3 };
        D3D12_STATIC_SAMPLER_DESC sampler {};
        sampler.Filter = D3D12_FILTER_MIN_MAG_LINEAR_MIP_POINT;
        sampler.AddressU = sampler.AddressV = sampler.AddressW = D3D12_TEXTURE_ADDRESS_MODE_CLAMP;
        sampler.ComparisonFunc = D3D12_COMPARISON_FUNC_ALWAYS;
        sampler.MaxAnisotropy = 1;
        D3D12_ROOT_SIGNATURE_DESC desc { 2, parameters, 1, &sampler, D3D12_ROOT_SIGNATURE_FLAG_NONE };
        ComPtr<ID3DBlob> signature, shader, error;
        if (FAILED(D3D12SerializeRootSignature(&desc, D3D_ROOT_SIGNATURE_VERSION_1, &signature, nullptr)) ||
            FAILED(device->CreateRootSignature(0, signature->GetBufferPointer(), signature->GetBufferSize(),
                                               IID_PPV_ARGS(&root))))
            return false;
        if (FAILED(D3DCompile(source, sizeof(source) - 1, "LemmyMotion", nullptr, nullptr, "main", "cs_5_0",
                              D3DCOMPILE_OPTIMIZATION_LEVEL3, 0, &shader, &error)))
        {
            if (error)
                OutputDebugStringA(static_cast<const char*>(error->GetBufferPointer()));
            return false;
        }
        D3D12_COMPUTE_PIPELINE_STATE_DESC pso {};
        pso.pRootSignature = root.Get();
        pso.CS = { shader->GetBufferPointer(), shader->GetBufferSize() };
        D3D12_DESCRIPTOR_HEAP_DESC hd { D3D12_DESCRIPTOR_HEAP_TYPE_CBV_SRV_UAV, 5,
                                        D3D12_DESCRIPTOR_HEAP_FLAG_SHADER_VISIBLE, 0 };
        if (FAILED(device->CreateComputePipelineState(&pso, IID_PPV_ARGS(&pipeline))) ||
            FAILED(device->CreateDescriptorHeap(&hd, IID_PPV_ARGS(&heap))))
            return false;

        D3D12_HEAP_PROPERTIES hp {};
        hp.Type = D3D12_HEAP_TYPE_DEFAULT;
        D3D12_RESOURCE_DESC rd {};
        rd.Dimension = D3D12_RESOURCE_DIMENSION_TEXTURE2D;
        rd.Width = width;
        rd.Height = height;
        rd.MipLevels = rd.DepthOrArraySize = rd.SampleDesc.Count = 1;
        rd.Flags = D3D12_RESOURCE_FLAG_ALLOW_UNORDERED_ACCESS;
        const auto common = D3D12_RESOURCE_STATE_COMMON;
        const auto flags = D3D12_HEAP_FLAG_NONE;
        rd.Format = DXGI_FORMAT_R8_UNORM;
        for (auto& r : luma)
            if (FAILED(device->CreateCommittedResource(&hp, flags, &rd, common, nullptr, IID_PPV_ARGS(&r))))
                return false;
        rd.Format = DXGI_FORMAT_R16G16_FLOAT;
        w = width;
        h = height;
        return SUCCEEDED(device->CreateCommittedResource(&hp, flags, &rd, common, nullptr, IID_PPV_ARGS(&output)));
    }

    static void Move(ID3D12GraphicsCommandList* list, ID3D12Resource* r, D3D12_RESOURCE_STATES a,
                     D3D12_RESOURCE_STATES b)
    {
        D3D12_RESOURCE_BARRIER barrier {};
        barrier.Type = D3D12_RESOURCE_BARRIER_TYPE_TRANSITION;
        barrier.Transition = { r, D3D12_RESOURCE_BARRIER_ALL_SUBRESOURCES, a, b };
        list->ResourceBarrier(1, &barrier);
    }

  public:
    ComPtr<ID3D12Resource> output;
    void Invalidate() { window.Clear(); }
    bool Failed() const { return failed; }
    bool Suspended() const { return budget.suspended; }
    bool Ready() const { return output && !failed; }

    // Only the open menu may pay for setup. No retries in a frame loop on allocation or shader failure.
    bool Record(ID3D12Device* device, ID3D12GraphicsCommandList* list, ID3D12Resource* colour, ID3D12Resource* motion,
                UINT width, UINT height, Request request, ID3D12CommandQueue* queue = nullptr)
    {
        if (failed || !request.Allowed() || width < 25 || height < 25 || !device || !list || !colour || !motion)
        {
            Invalidate();
            return false;
        }
        if (epoch != request.epoch)
        {
            Invalidate();
            epoch = request.epoch;
            samples = 0;
            budget = {};
            timer.Forget();
        }
        if (request.menu)
        {
            Invalidate();
            if (!Ready() && (!Init(device, width, height) || (queue && !timer.Init(device, queue))))
            {
                *this = Repair {};
                failed = true;
            }
            return false;
        }
        if (!Ready() || width != w || height != h || (queue && !timer.Ready()))
        {
            Invalidate();
            return false;
        }
        // A missing queue is reserved for the isolated WARP quality test.
        if (queue && !timer.Consume(budget))
        {
            Invalidate();
            return false;
        }
        const bool sample = queue && (samples < 8 || budget.over || (samples & 31u) == 0);
        ++samples;
        const UINT constants[] = { w, h, window.Advance(request) ? 1u : 0u };
        const auto increment = device->GetDescriptorHandleIncrementSize(D3D12_DESCRIPTOR_HEAP_TYPE_CBV_SRV_UAV);
        auto cpu = heap->GetCPUDescriptorHandleForHeapStart();
        auto before = luma[index].Get();
        auto after = luma[index ^ 1].Get();
        for (auto r : { colour, motion, before })
        {
            device->CreateShaderResourceView(r, nullptr, cpu);
            cpu.ptr += increment;
        }
        for (auto r : { output.Get(), after })
        {
            device->CreateUnorderedAccessView(r, nullptr, nullptr, cpu);
            cpu.ptr += increment;
        }
        constexpr auto common = D3D12_RESOURCE_STATE_COMMON;
        constexpr auto read = D3D12_RESOURCE_STATE_NON_PIXEL_SHADER_RESOURCE;
        constexpr auto write = D3D12_RESOURCE_STATE_UNORDERED_ACCESS;
        if (sample)
            timer.Begin(list);
        Move(list, before, common, read);
        Move(list, after, common, write);
        Move(list, output.Get(), common, write);
        ID3D12DescriptorHeap* heaps[] = { heap.Get() };
        list->SetDescriptorHeaps(1, heaps);
        list->SetComputeRootSignature(root.Get());
        list->SetComputeRootDescriptorTable(0, heap->GetGPUDescriptorHandleForHeapStart());
        list->SetComputeRoot32BitConstants(1, 3, constants, 0);
        list->SetPipelineState(pipeline.Get());
        list->Dispatch((w + 7) / 8, (h + 7) / 8, 1);
        Move(list, output.Get(), write, common);
        Move(list, after, write, common);
        Move(list, before, read, common);
        if (sample)
            timer.End(list);
        index ^= 1;
        return constants[2] != 0;
    }
};
} // namespace LemmyMotion
