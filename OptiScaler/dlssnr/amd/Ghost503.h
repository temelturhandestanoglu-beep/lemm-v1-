#pragma once
#ifdef LEMMY_GUARD_DXBC
#include "LemmyGuardDxbc.h"
#endif
// GPL-3.0. Silver-specific adaptation of Janblade #503, CompactGhost.hlsl and GhostSurfaceContinuation.hlsli,
// janblade/OptiScaler-F5-DLSSNR-Multipass at 10308579f256f39e4fc735828cc4c8f4e40c5567.
// Full-resolution guides. No change to model inputs, Silver history, Sade, or the game's motion/depth.
#include "AmdPreSr.h"
#include <d3dcompiler.h>
#include <wrl/client.h>
#include <array>
#include <utility>
#include <stdexcept>

namespace AmdPreSr
{
inline constexpr char GhostShader503[] = R"(
Texture2D<float4> Original : register(t0);
Texture2D<float4> Answer : register(t1);
Texture2D<float2> Flow : register(t2);
Texture2D<float> Depth : register(t3);
Texture2D<uint2> Previous : register(t4);
RWTexture2D<float4> Output : register(u0);
RWTexture2D<uint2> NextGuide : register(u1);
cbuffer Params : register(b0)
{
    uint2 size, mvSize;
    float2 mvScale, jitter;
    uint2 depthSize;
    uint history, inverted;
}
bool inside503(int2 p) { return all(p>=0) && all(p<int2(size)); }
bool valid503(float x) { return (asuint(x) & 0x7f800000u)!=0x7f800000u; }
bool guide503(int2 p, out float z, out float2 mv)
{
    z=0; mv=0;
    if (!inside503(p)) return false;
    // Uniform flag for one-to-one guide grids. Keep the original UV arithmetic for scaled guides.
    uint2 dp=uint2(p), mp=uint2(p);
    [branch] if ((history & 2u)==0)
    {
        float2 uv=(float2(p)+.5)/float2(size);
        dp=min(uint2(uv*depthSize),depthSize-1);
        mp=min(uint2(uv*mvSize),mvSize-1);
    }
    float d=Depth.Load(int3(dp,0));
    if (!valid503(d) || d<=0 || d>=1) return false;
    z=inverted!=0 ? d : 1-d;
    mv=Flow.Load(int3(mp,0))*mvScale;
    return valid503(mv.x) && valid503(mv.y) && all(abs(mv)<min(float2(size),65504.0));
}
float2 unpack503(uint bits)
{
    return float2(f16tof32(bits & 65535u), f16tof32(bits>>16));
}
float square503(float2 v) { return dot(v,v); }

// Test whether the previous occupant remains visible at its predicted position. Unlike a depth-order test,
// the uncovered surface can be nearer, at the same depth or farther away. Never seed on an unread span.
uint age503(int2 p, float z, float2 mv)
{
    if ((history & 1u)==0) return 0;
    float2 back=float2(p)+mv+jitter;
    int2 q=int2(round(back));
    if (!inside503(q)) return 0;
    uint2 old=Previous.Load(int3(q,0));
    float oldZ=asfloat(old.x & ~7u);
    if (oldZ<=0) return 0;
    float2 oldMv=unpack503(old.y);
    float gate=max(.75,2.0*size.y/1080.0);
    float limit=gate*gate;
    float eps=max(2.0/65535.0,max(z,oldZ)/65536.0);
    float error2=square503(mv-oldMv);
    // Carry only along the same moving surface. A timer decreases without a fresh crossing.
    if (error2<=4*limit)
    {
        uint age=old.x & 7u;
        return age>1 && abs(oldZ-z)<=max(oldZ,z)*.05+eps ? age-1 : 0;
    }

    float2 there=back-oldMv-jitter;
    float endZ,midZ;
    float2 endMv,midMv;
    if (!guide503(int2(round(there)),endZ,endMv)) return 0;
    if (abs(endZ-oldZ)>oldZ*.05+eps || square503(endMv-oldMv)>limit) return 0;
    if (!guide503(int2(round((float2(p)+there)*.5)),midZ,midMv)) return 0;
    bool plane=abs(midZ-(z+endZ)*.5)<=max(z,endZ)*.0125+eps;
    if (plane && square503(midMv-(mv+endMv)*.5)<=limit) return 0;

    // When a stationary object starts to move in front of a nearly coplanar wall, do not treat
    // its own trailing side as new ground. Require a previous witness of the ground's motion.
    [branch] if (square503(oldMv)<=limit && abs(z-oldZ)<=max(z,oldZ)*.05+eps)
    {
        uint2 witness=Previous.Load(int3(p,0));
        if (witness.x==0 || square503(unpack503(witness.y)-mv)>limit) return 0;
    }
    return 4;
}
[numthreads(8,8,1)]
void ReduceGhost503(uint3 id:SV_DispatchThreadID)
{
    uint ow,oh;
    Output.GetDimensions(ow,oh);
    if (id.x>=ow || id.y>=oh) return;
    int2 p=int2(id.xy);
    float4 value=Answer.Load(int3(p,0));
    if (inside503(p))
    {
        float z;
        float2 mv;
        uint2 packedGuide=uint2(0,0);
        if (guide503(p,z,mv))
        {
            uint age=age503(p,z,mv);
            packedGuide=uint2((asuint(z)&~7u)|age, f32tof16(mv.x)|(f32tof16(mv.y)<<16));
            [branch] if (age>0)
            {
                float3 src=Original.Load(int3(p,0)).rgb;
                if (all(isfinite(src)) && all(abs(src)<=65504.0))
                    value.rgb=lerp(value.rgb,src,float(age)*.15625);
            }
        }
        NextGuide[p]=packedGuide;
    }
    Output[p]=value;
}
)";

// The owning BoilFilter uses one submission fence and descriptor slot index for the entire chain.
class Ghost503
{
  public:
    static constexpr UINT capacity = 8;

  private:
    using Resource = Microsoft::WRL::ComPtr<ID3D12Resource>;
    Microsoft::WRL::ComPtr<ID3D12RootSignature> root;
    Microsoft::WRL::ComPtr<ID3D12PipelineState> pipeline;
    Microsoft::WRL::ComPtr<ID3D12DescriptorHeap> heap;
    Resource last, next, output;
    static constexpr UINT views = 7;
    UINT w = 0, h = 0, dw = 0, dh = 0, outputW = 0, outputH = 0, stride = 0;
    D3D12_CPU_DESCRIPTOR_HANDLE cpuBase {};
    D3D12_GPU_DESCRIPTOR_HANDLE gpuBase {};
    // 0 = stale, 1/2 = which of our two guides is last. A Boiling-only frame may advance
    // the shared slot without advancing these guides, so slot parity alone is insufficient.
    std::array<unsigned char, capacity> bound {};
    unsigned char direction = 1;
    bool reverse = false;
    DXGI_FORMAT depthFormat = DXGI_FORMAT_UNKNOWN;
    UINT sourceFormat = 0;

    static void Check(HRESULT hr)
    {
        if (FAILED(hr))
            throw std::runtime_error("Silver #503 D3D12 initialization failed");
    }

    void Build(ID3D12Device* device, UINT slots)
    {
        D3D12_DESCRIPTOR_RANGE ranges[] = { { D3D12_DESCRIPTOR_RANGE_TYPE_SRV, 5, 0, 0, 0 },
                                           { D3D12_DESCRIPTOR_RANGE_TYPE_UAV, 2, 0, 0, 5 } };
        D3D12_ROOT_PARAMETER args[2] {};
        args[0].ParameterType = D3D12_ROOT_PARAMETER_TYPE_DESCRIPTOR_TABLE;
        args[0].DescriptorTable = { 2, ranges };
        args[1].ParameterType = D3D12_ROOT_PARAMETER_TYPE_32BIT_CONSTANTS;
        args[1].Constants = { 0, 0, 12 };
        D3D12_ROOT_SIGNATURE_DESC desc {};
        desc.NumParameters = 2;
        desc.pParameters = args;
        Microsoft::WRL::ComPtr<ID3DBlob> blob, errors;
        Check(D3D12SerializeRootSignature(&desc, D3D_ROOT_SIGNATURE_VERSION_1, &blob, &errors));
        Check(device->CreateRootSignature(0, blob->GetBufferPointer(), blob->GetBufferSize(), IID_PPV_ARGS(&root)));
        D3D12_COMPUTE_PIPELINE_STATE_DESC pd {};
        pd.pRootSignature = root.Get();
#ifdef LEMMY_GUARD_DXBC
        pd.CS = { LemmyGuardDxbc::GhostReduce503, sizeof(LemmyGuardDxbc::GhostReduce503) };
#else
        Check(D3DCompile(GhostShader503, sizeof(GhostShader503) - 1, "Silver #503", nullptr, nullptr,
                         "ReduceGhost503", "cs_5_0", 0, 0, &blob, &errors));
        pd.CS = { blob->GetBufferPointer(), blob->GetBufferSize() };
#endif
        Check(device->CreateComputePipelineState(&pd, IID_PPV_ARGS(&pipeline)));
        D3D12_DESCRIPTOR_HEAP_DESC hd {};
        hd.Type = D3D12_DESCRIPTOR_HEAP_TYPE_CBV_SRV_UAV;
        hd.NumDescriptors = views * slots;
        hd.Flags = D3D12_DESCRIPTOR_HEAP_FLAG_SHADER_VISIBLE;
        Check(device->CreateDescriptorHeap(&hd, IID_PPV_ARGS(&heap)));
        stride = device->GetDescriptorHandleIncrementSize(D3D12_DESCRIPTOR_HEAP_TYPE_CBV_SRV_UAV);
        cpuBase = heap->GetCPUDescriptorHandleForHeapStart();
        gpuBase = heap->GetGPUDescriptorHandleForHeapStart();
    }

  public:
    bool allocated() const { return output.Get() != nullptr; }
    void Retire()
    {
        bound.fill(0);
        output.Reset();
        last.Reset();
        next.Reset();
    }

    // All creation is transactional and happens before either effect records its first command.
    template<class Make>
    bool Prepare(ID3D12Device* d, const Frame& f, ID3D12Resource* answer, const D3D12_RESOURCE_DESC& size,
                 bool drained,
                 bool& continuous, Make make)
    {
        if (!f.depth || f.depth == f.motion || f.depth == f.colour || f.depth == answer || f.continuityCrop ||
            f.terminalImage || (f.afterUpscale && (!f.guideWidth || !f.guideHeight)))
            return false;
        const auto depth = f.depth->GetDesc();
        const auto format = DepthReadFormat(depth.Format);
        const UINT x = f.guideWidth ? f.guideWidth : f.width, y = f.guideHeight ? f.guideHeight : f.height;
        if (format == DXGI_FORMAT_UNKNOWN || depth.Dimension != D3D12_RESOURCE_DIMENSION_TEXTURE2D ||
            depth.DepthOrArraySize != 1 || depth.SampleDesc.Count != 1 || depth.Width < x || depth.Height < y ||
            (depth.Flags & D3D12_RESOURCE_FLAG_DENY_SHADER_RESOURCE))
            return false;
        if (!output || w != f.width || h != f.height || size.Width != outputW || size.Height != outputH)
        {
            if (output && !drained)
                return false;
            if (!heap)
                Build(d, capacity);
            auto a = make(f.width, f.height, DXGI_FORMAT_R32G32_UINT);
            auto b = make(f.width, f.height, DXGI_FORMAT_R32G32_UINT);
            auto c = make(UINT(size.Width), size.Height, DXGI_FORMAT_R16G16B16A16_FLOAT);
            last = std::move(a);
            next = std::move(b);
            output = std::move(c);
            bound.fill(0);
            outputW = UINT(size.Width);
            outputH = size.Height;
            w = f.width;
            h = f.height;
            continuous = false;
        }
        continuous = continuous && f.depthInverted == reverse && dw == x && dh == y && depthFormat == format &&
                     sourceFormat == f.depthSourceFormat;
        sourceFormat = f.depthSourceFormat;
        dw = x;
        dh = y;
        reverse = f.depthInverted;
        depthFormat = format;
        return true;
    }

    ID3D12Resource* Record(ID3D12Device* d, ID3D12GraphicsCommandList* cmd, const Frame& f, ID3D12Resource* answer,
                           UINT slot, UINT mvW, UINT mvH, float jx, float jy, bool continuous,
                           DXGI_FORMAT colourFmt, DXGI_FORMAT answerFmt, DXGI_FORMAT motionFmt)
    {
        auto cpu = cpuBase;
        auto gpu = gpuBase;
        cpu.ptr += SIZE_T(slot) * views * stride;
        gpu.ptr += UINT64(slot) * views * stride;
        D3D12_SHADER_RESOURCE_VIEW_DESC view {};
        view.ViewDimension = D3D12_SRV_DIMENSION_TEXTURE2D;
        view.Shader4ComponentMapping = D3D12_DEFAULT_SHADER_4_COMPONENT_MAPPING;
        view.Texture2D.MipLevels = 1;
        auto srv = [&](ID3D12Resource* resource, DXGI_FORMAT format)
        {
            view.Format = format;
            d->CreateShaderResourceView(resource, &view, cpu);
            cpu.ptr += stride;
        };
        // Never infer the lifetime of a game or model resource from its pointer.
        srv(f.colour, colourFmt);
        srv(answer, answerFmt);
        srv(f.motion, motionFmt);
        srv(f.depth, depthFormat);
        if (bound[slot] != direction)
        {
            srv(last.Get(), DXGI_FORMAT_R32G32_UINT);
            D3D12_UNORDERED_ACCESS_VIEW_DESC uav {};
            uav.ViewDimension = D3D12_UAV_DIMENSION_TEXTURE2D;
            uav.Format = DXGI_FORMAT_R16G16B16A16_FLOAT;
            d->CreateUnorderedAccessView(output.Get(), nullptr, &uav, cpu);
            cpu.ptr += stride;
            uav.Format = DXGI_FORMAT_R32G32_UINT;
            d->CreateUnorderedAccessView(next.Get(), nullptr, &uav, cpu);
            bound[slot] = direction;
        }
        const bool direct = dw == w && dh == h && mvW == w && mvH == h;
        struct
        {
            UINT width, height, mvWidth, mvHeight;
            float sx, sy, jx, jy;
            UINT depthW, depthH, history, inverted;
        } k { w, h, mvW, mvH, f.motionScaleX * w / mvW, f.motionScaleY * h / mvH, jx, jy,
              dw, dh, UINT(continuous) | (UINT(direct) << 1), UINT(reverse) };
        static_assert(sizeof(k) == 12 * sizeof(UINT));
        const auto read = D3D12_RESOURCE_STATE_NON_PIXEL_SHADER_RESOURCE, write = D3D12_RESOURCE_STATE_UNORDERED_ACCESS;
        D3D12_RESOURCE_BARRIER transitions[3] {};
        for (auto& t : transitions)
            t.Type = D3D12_RESOURCE_BARRIER_TYPE_TRANSITION;
        transitions[0].Transition = { output.Get(), D3D12_RESOURCE_BARRIER_ALL_SUBRESOURCES, read, write };
        transitions[1].Transition = { next.Get(), D3D12_RESOURCE_BARRIER_ALL_SUBRESOURCES, read, write };
        transitions[2].Transition = { f.depth, D3D12_RESOURCE_BARRIER_ALL_SUBRESOURCES, f.depthState, read };
        const UINT count = f.depthState == read ? 2u : 3u;
        cmd->ResourceBarrier(count, transitions);
        auto hh = heap.Get();
        cmd->SetDescriptorHeaps(1, &hh);
        cmd->SetComputeRootSignature(root.Get());
        cmd->SetComputeRootDescriptorTable(0, gpu);
        cmd->SetComputeRoot32BitConstants(1, 12, &k, 0);
        cmd->SetPipelineState(pipeline.Get());
        cmd->Dispatch((outputW + 7) / 8, (outputH + 7) / 8, 1);
        for (UINT i = 0; i < count; ++i)
            std::swap(transitions[i].Transition.StateBefore, transitions[i].Transition.StateAfter);
        cmd->ResourceBarrier(count, transitions);
        std::swap(last, next);
        direction = 3 - direction;
        return output.Get();
    }
};
} // namespace AmdPreSr
