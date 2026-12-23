#pragma once
// Lemmylevni 2.1.17 test (GPL-3.0). "NR without upscaling": the copy of the guide motion that frame generation reads,
// put right around what stands before a moving picture. NR, Optical Flow and F5 never read or write anything of this
// file.
//
// Old games give no motion vectors, so the guide is optical flow. It is found in blocks: beside a weapon, a subtitle or
// a post the ground gets a mixture of its own motion and theirs, and frame generation drags a rim of ground along.
// Measured on D3D12 WARP with XeFG's own frames (branch work/lemmylevni-2.1.17-sabit-maske, arastirma/akis): putting
// the thing itself right (MFG Unlocker's stay mask) changes nothing that can be seen, the rim around it does.
//
// Fit: each half-size texel asks the picture whether the frame before shows, where its vector points, what is here. If
// not, the vectors of 16 places around it and no motion at all are asked too; one that fits clearly better is taken.
// Fill: where nothing fits (ground uncovered in this frame), it moves as the most alike place around does whose own
// vector does fit.
// Apply: of a texel's four pixels only those take the new vector that it fits better than their own, asked in full
// size; at a silhouette the four belong to two things. Everything else keeps its vector, bit for bit.
//
// The picture read is the game's own frame, copied before NR. One per Context, used on its thread and command list. The
// Context waits for its previous frame before it records the next one, so every resource here is idle at Record. No
// fence, wait, queue or readback is added.
#include <d3d12.h>
#include <d3dcompiler.h>
#include <wrl/client.h>
#include <algorithm>
#include <cstring>
#include <iterator>
#include <utility>
#include <vector>

namespace AmdPresentExperimental
{
inline constexpr char GuideRepairShader[] = R"(
cbuffer Size : register(b0) { uint width, height, halfWidth, halfHeight, hasBefore; };
SamplerState linearClamp : register(s0);

#ifdef LUMA
// Half the picture's size: the sampler averages the four pixels under a texel. In 8-bit steps.
Texture2D<float4> picture : register(t0);
RWTexture2D<float> lumaOut : register(u0);
[numthreads(8, 8, 1)] void main(uint3 id : SV_DispatchThreadID)
{
    if (id.x >= halfWidth || id.y >= halfHeight) return;
    const float2 uv = (float2(id.xy) + 0.5) / float2(halfWidth, halfHeight);
    lumaOut[id.xy] = 255.0 * dot(picture.SampleLevel(linearClamp, uv, 0.0).rgb, float3(0.2126, 0.7152, 0.0722));
}
#endif

#ifdef WHOLE
Texture2D<float4> picture : register(t0);
RWTexture2D<unorm float> lumaOut : register(u0);
[numthreads(8, 8, 1)] void main(uint3 id : SV_DispatchThreadID)
{
    if (id.x >= width || id.y >= height) return;
    lumaOut[id.xy] = dot(picture.Load(int3(id.xy, 0)).rgb, float3(0.2126, 0.7152, 0.0722));
}
#endif

#define FITS_NOT 6.0   // a mean difference of this many steps: the picture before does not show this place

#ifdef FIT
Texture2D<float2> motion : register(t0);
Texture2D<float> lumaNow : register(t1);
Texture2D<float> lumaBefore : register(t2);
RWTexture2D<float4> fitOut : register(u0);   // the vector in half-size texels, what is left of the difference, taken
static const float WEIGHT[3] = { 0.5230, 0.2385, 0.2385 };

// The guide's vector around texel `at`: the mean of the four pixels under it, in half-size texels.
float2 Guide(int2 at)
{
    const int2 last = int2(width, height) - 1;
    const int2 a = clamp(at, int2(0, 0), int2(halfWidth, halfHeight) - 1) * 2;
    return (motion.Load(int3(min(a, last), 0)) + motion.Load(int3(min(a + int2(1, 0), last), 0)) +
            motion.Load(int3(min(a + int2(0, 1), last), 0)) + motion.Load(int3(min(a + 1, last), 0))) * 0.125;
}
// The 3x3 texels around `at` against the frame before, moved by `way`.
float Difference(int2 at, float2 way)
{
    const float2 size = float2(halfWidth, halfHeight);
    const int2 last = int2(halfWidth, halfHeight) - 1;
    float sum = 0.0;
    [unroll] for (int y = -1; y <= 1; ++y)
        [unroll] for (int x = -1; x <= 1; ++x)
        {
            const int2 c = clamp(at + int2(x, y), int2(0, 0), last);
            sum += WEIGHT[abs(x)] * WEIGHT[abs(y)] *
                   abs(lumaNow.Load(int3(c, 0)) - lumaBefore.SampleLevel(linearClamp, (float2(c) + 0.5 + way) / size, 0.0));
        }
    return sum;
}
[numthreads(8, 8, 1)] void main(uint3 id : SV_DispatchThreadID)
{
    if (id.x >= halfWidth || id.y >= halfHeight) return;
    const int2 at = int2(id.xy);
    const float2 own = Guide(at);
    const float first = hasBefore != 0u ? Difference(at, own) : 0.0;
    float2 pick = own;
    float best = first;
    [branch] if (first >= 3.0)
    {
        const float still = Difference(at, float2(0.0, 0.0));
        if (still < best) { best = still; pick = float2(0.0, 0.0); }
        static const int2 WAYS[16] = { int2(6, 0), int2(-6, 0), int2(0, 6), int2(0, -6), int2(4, 4), int2(4, -4), int2(-4, 4), int2(-4, -4),
                                       int2(13, 0), int2(-13, 0), int2(0, 13), int2(0, -13), int2(9, 9), int2(9, -9), int2(-9, 9), int2(-9, -9) };
        [loop] for (uint k = 0u; k < 16u; ++k)
        {
            const float2 other = Guide(at + WAYS[k]);
            const float e = Difference(at, other);
            if (e < best) { best = e; pick = other; }
        }
    }
    const bool taken = best < 0.5 * first && first - best >= 3.0;
    fitOut[id.xy] = taken ? float4(pick, best, 1.0) : float4(own, first, 0.0);
}
#endif

#ifdef FILL
Texture2D<float4> fit : register(t0);
Texture2D<float> lumaNow : register(t1);
RWTexture2D<float4> fillOut : register(u0);
float Shade(float2 at)   // the mean of 3x3 texels
{
    const float2 one = 1.0 / float2(halfWidth, halfHeight), uv = (at + 0.5) * one;
    return 0.25 * (lumaNow.SampleLevel(linearClamp, uv + float2(-0.6, -0.6) * one, 0.0) +
                   lumaNow.SampleLevel(linearClamp, uv + float2(0.6, -0.6) * one, 0.0) +
                   lumaNow.SampleLevel(linearClamp, uv + float2(-0.6, 0.6) * one, 0.0) +
                   lumaNow.SampleLevel(linearClamp, uv + float2(0.6, 0.6) * one, 0.0));
}
[numthreads(8, 8, 1)] void main(uint3 id : SV_DispatchThreadID)
{
    if (id.x >= halfWidth || id.y >= halfHeight) return;
    const int2 at = int2(id.xy), last = int2(halfWidth, halfHeight) - 1;
    float4 here = fit.Load(int3(at, 0));
    [branch] if (here.z >= FITS_NOT)
    {
        static const int2 WAYS[20] = { int2(6, 0), int2(-6, 0), int2(0, 6), int2(0, -6), int2(4, 4), int2(4, -4), int2(-4, 4), int2(-4, -4),
                                       int2(13, 0), int2(-13, 0), int2(0, 13), int2(0, -13), int2(9, 9), int2(9, -9), int2(-9, 9), int2(-9, -9),
                                       int2(20, 0), int2(-20, 0), int2(0, 20), int2(0, -20) };
        const float shade = Shade(float2(at));
        float2 pick = here.xy;
        float best = 40.0;
        [loop] for (uint k = 0u; k < 20u; ++k)
        {
            const int2 c = clamp(at + WAYS[k], int2(0, 0), last);
            const float4 there = fit.Load(int3(c, 0));
            if (there.z < FITS_NOT)
            {
                const float score = abs(Shade(float2(c)) - shade) + 1.5 * there.z + 0.15 * length(float2(WAYS[k]));
                if (score < best) { best = score; pick = there.xy; }
            }
        }
        if (best < 40.0)
            here = float4(pick, here.z, 1.0);
    }
    fillOut[id.xy] = here;
}
#endif

#ifdef APPLY
Texture2D<float2> motion : register(t0);
Texture2D<float4> repaired : register(t1);
Texture2D<float> wholeNow : register(t2);
Texture2D<float> wholeBefore : register(t3);
RWTexture2D<float2> corrected : register(u0);
// The pixel and the four beside it against the frame before, moved by `way`.
float Difference(int2 at, float2 way)
{
    static const int2 CROSS[5] = { int2(0, 0), int2(1, 0), int2(-1, 0), int2(0, 1), int2(0, -1) };
    const int2 last = int2(width, height) - 1;
    float sum = 0.0;
    [unroll] for (uint k = 0u; k < 5u; ++k)
    {
        const int2 c = clamp(at + CROSS[k], int2(0, 0), last);
        sum += (k == 0u ? 0.4 : 0.15) * abs(wholeNow.Load(int3(c, 0)) -
               wholeBefore.SampleLevel(linearClamp, (float2(c) + 0.5 + way) / float2(width, height), 0.0));
    }
    return 255.0 * sum;
}
[numthreads(8, 8, 1)] void main(uint3 id : SV_DispatchThreadID)
{
    if (id.x >= width || id.y >= height) return;
    const float2 own = motion.Load(int3(id.xy, 0));
    const float4 r = repaired.Load(int3(min(id.xy / 2u, uint2(halfWidth, halfHeight) - 1u), 0));
    float2 pick = own;
    [branch] if (r.w > 0.5)
    {
        const float mine = Difference(int2(id.xy), own), other = Difference(int2(id.xy), r.xy * 2.0);
        if (other < mine || min(mine, other) >= FITS_NOT) pick = r.xy * 2.0;
    }
    corrected[id.xy] = pick;
}
#endif
)";

class GuideRepair
{
    template <class T> using Com = Microsoft::WRL::ComPtr<T>;
    static constexpr UINT kPasses = 5, kSrvs = 4, kViews = kSrvs + 1; // each pass: four SRVs and one UAV

  public:
    // Records this frame's `corrected`, the guide motion with the vectors around moving edges put right.
    // colour: the game's frame before NR, and motion: R16G16_FLOAT, width x height, previous minus current in pixels;
    //         both in NON_PIXEL_SHADER_RESOURCE before and after, and only read.
    // corrected: the caller's R16G16_FLOAT texture with unordered access, COMMON before and after; all of it is
    // written. restart: the frame before is not this frame's (a cut, a pause): the guide is passed on as it is. false:
    // nothing usable was made (Failed(): for this session).
    bool Record(ID3D12Device* device, ID3D12GraphicsCommandList* list, ID3D12Resource* colour, DXGI_FORMAT format,
                ID3D12Resource* motion, ID3D12Resource* corrected, UINT width, UINT height, bool restart)
    {
        if (failed_ || !device || !list || !colour || !motion || !corrected || !width || !height)
            return false;
        if (!Ready(device) || !Sized(device, width, height))
        {
            failed_ = true;
            return false;
        }
        const UINT now = current_, before = 1 - current_;
        const UINT w = Half(width), h = Half(height);
        const UINT constants[] = { width, height, w, h, seen_ && !restart ? 1u : 0u };
        const auto read = D3D12_RESOURCE_STATE_NON_PIXEL_SHADER_RESOURCE;
        const auto write = D3D12_RESOURCE_STATE_UNORDERED_ACCESS;
        // The previous frame has finished: its descriptors may be written again.
        Srv(device, 0, 0, colour, format);
        Uav(device, 0, luma_[now].Get(), DXGI_FORMAT_R16_FLOAT);
        Srv(device, 1, 0, motion, DXGI_FORMAT_R16G16_FLOAT);
        Srv(device, 1, 1, luma_[now].Get(), DXGI_FORMAT_R16_FLOAT);
        Srv(device, 1, 2, luma_[before].Get(), DXGI_FORMAT_R16_FLOAT);
        Uav(device, 1, fit_.Get(), DXGI_FORMAT_R16G16B16A16_FLOAT);
        Srv(device, 2, 0, fit_.Get(), DXGI_FORMAT_R16G16B16A16_FLOAT);
        Srv(device, 2, 1, luma_[now].Get(), DXGI_FORMAT_R16_FLOAT);
        Uav(device, 2, fill_.Get(), DXGI_FORMAT_R16G16B16A16_FLOAT);
        Srv(device, 3, 0, motion, DXGI_FORMAT_R16G16_FLOAT);
        Srv(device, 3, 1, fill_.Get(), DXGI_FORMAT_R16G16B16A16_FLOAT);
        Srv(device, 3, 2, whole_[now].Get(), DXGI_FORMAT_R8_UNORM);
        Srv(device, 3, 3, whole_[before].Get(), DXGI_FORMAT_R8_UNORM);
        Uav(device, 3, corrected, DXGI_FORMAT_R16G16_FLOAT);
        Srv(device, 4, 0, colour, format);
        Uav(device, 4, whole_[now].Get(), DXGI_FORMAT_R8_UNORM);

        ID3D12DescriptorHeap* heaps[] = { heap_.Get() };
        list->SetDescriptorHeaps(1, heaps);
        list->SetComputeRootSignature(root_.Get());
        list->SetComputeRoot32BitConstants(1, UINT(std::size(constants)), constants, 0);
        ID3D12Resource* const targets[] = { luma_[now].Get(), fit_.Get(), fill_.Get() };
        for (UINT pass = 0; pass < 3; ++pass)
        {
            Barrier(list, targets[pass], read, write);
            Dispatch(list, pass, w, h);
            Barrier(list, targets[pass], write, read);
        }
        Barrier(list, whole_[now].Get(), read, write);
        Dispatch(list, 4, width, height);
        Barrier(list, whole_[now].Get(), write, read);
        Barrier(list, corrected, D3D12_RESOURCE_STATE_COMMON, write);
        Dispatch(list, 3, width, height);
        Barrier(list, corrected, write, D3D12_RESOURCE_STATE_COMMON);
        current_ = before;
        seen_ = true;
        return true;
    }
    // The next frame recorded starts without a frame before it. The textures stay.
    void Forget() { seen_ = false; }
    // A new size: the caller's previous frame has finished.
    void Release()
    {
        for (auto& r : luma_)
            r.Reset();
        for (auto& r : whole_)
            r.Reset();
        fit_.Reset();
        fill_.Reset();
        width_ = height_ = 0;
        seen_ = false;
    }
    bool Failed() const { return failed_; }

  private:
    static UINT Half(UINT size) { return std::max(1u, (size + 1) / 2); }
    static void Barrier(ID3D12GraphicsCommandList* list, ID3D12Resource* resource, D3D12_RESOURCE_STATES from,
                        D3D12_RESOURCE_STATES to)
    {
        D3D12_RESOURCE_BARRIER b {};
        b.Type = D3D12_RESOURCE_BARRIER_TYPE_TRANSITION;
        b.Transition = { resource, D3D12_RESOURCE_BARRIER_ALL_SUBRESOURCES, from, to };
        list->ResourceBarrier(1, &b);
    }
    D3D12_CPU_DESCRIPTOR_HANDLE View(UINT pass, UINT slot) const
    {
        auto handle = heap_->GetCPUDescriptorHandleForHeapStart();
        handle.ptr += SIZE_T(pass * kViews + slot) * stride_;
        return handle;
    }
    void Srv(ID3D12Device* device, UINT pass, UINT slot, ID3D12Resource* resource, DXGI_FORMAT format) const
    {
        D3D12_SHADER_RESOURCE_VIEW_DESC v {};
        v.Format = format;
        v.ViewDimension = D3D12_SRV_DIMENSION_TEXTURE2D;
        v.Shader4ComponentMapping = D3D12_DEFAULT_SHADER_4_COMPONENT_MAPPING;
        v.Texture2D.MipLevels = 1;
        device->CreateShaderResourceView(resource, &v, View(pass, slot));
    }
    void Uav(ID3D12Device* device, UINT pass, ID3D12Resource* resource, DXGI_FORMAT format) const
    {
        D3D12_UNORDERED_ACCESS_VIEW_DESC v {};
        v.Format = format;
        v.ViewDimension = D3D12_UAV_DIMENSION_TEXTURE2D;
        device->CreateUnorderedAccessView(resource, nullptr, &v, View(pass, kSrvs));
    }
    void Dispatch(ID3D12GraphicsCommandList* list, UINT pass, UINT width, UINT height) const
    {
        auto table = heap_->GetGPUDescriptorHandleForHeapStart();
        table.ptr += UINT64(pass * kViews) * stride_;
        list->SetPipelineState(pipeline_[pass].Get());
        list->SetComputeRootDescriptorTable(0, table);
        list->Dispatch((width + 7) / 8, (height + 7) / 8, 1);
    }
    bool Ready(ID3D12Device* device)
    {
        if (ready_)
            return true;
        D3D12_DESCRIPTOR_HEAP_DESC hd {};
        hd.Type = D3D12_DESCRIPTOR_HEAP_TYPE_CBV_SRV_UAV;
        hd.NumDescriptors = kPasses * kViews;
        hd.Flags = D3D12_DESCRIPTOR_HEAP_FLAG_SHADER_VISIBLE;
        if (FAILED(device->CreateDescriptorHeap(&hd, IID_PPV_ARGS(&heap_))))
            return false;
        stride_ = device->GetDescriptorHandleIncrementSize(D3D12_DESCRIPTOR_HEAP_TYPE_CBV_SRV_UAV);
        // A pass leaves the slots it has no use for empty.
        for (UINT pass = 0; pass < kPasses; ++pass)
            for (UINT slot = 0; slot < kSrvs; ++slot)
                Srv(device, pass, slot, nullptr, DXGI_FORMAT_R16_FLOAT);
        D3D12_DESCRIPTOR_RANGE ranges[2] {};
        ranges[0] = { D3D12_DESCRIPTOR_RANGE_TYPE_SRV, kSrvs, 0, 0, 0 };
        ranges[1] = { D3D12_DESCRIPTOR_RANGE_TYPE_UAV, 1, 0, 0, kSrvs };
        D3D12_ROOT_PARAMETER params[2] {};
        params[0].ParameterType = D3D12_ROOT_PARAMETER_TYPE_DESCRIPTOR_TABLE;
        params[0].DescriptorTable = { 2, ranges };
        params[1].ParameterType = D3D12_ROOT_PARAMETER_TYPE_32BIT_CONSTANTS;
        params[1].Constants = { 0, 0, 5 };
        D3D12_STATIC_SAMPLER_DESC sampler {};
        sampler.Filter = D3D12_FILTER_MIN_MAG_LINEAR_MIP_POINT;
        sampler.AddressU = sampler.AddressV = sampler.AddressW = D3D12_TEXTURE_ADDRESS_MODE_CLAMP;
        sampler.ComparisonFunc = D3D12_COMPARISON_FUNC_NEVER;
        sampler.MaxLOD = D3D12_FLOAT32_MAX;
        D3D12_ROOT_SIGNATURE_DESC rd {};
        rd.NumParameters = 2;
        rd.pParameters = params;
        rd.NumStaticSamplers = 1;
        rd.pStaticSamplers = &sampler;
        Com<ID3DBlob> blob, errors;
        if (FAILED(D3D12SerializeRootSignature(&rd, D3D_ROOT_SIGNATURE_VERSION_1, &blob, &errors)) ||
            FAILED(
                device->CreateRootSignature(0, blob->GetBufferPointer(), blob->GetBufferSize(), IID_PPV_ARGS(&root_))))
            return false;
        const char* const names[] = { "LUMA", "FIT", "FILL", "APPLY", "WHOLE" };
        for (UINT pass = 0; pass < kPasses; ++pass)
        {
            const D3D_SHADER_MACRO macros[] = { { names[pass], "1" }, {} };
            Com<ID3DBlob> code;
            if (FAILED(D3DCompile(GuideRepairShader, std::strlen(GuideRepairShader), "Guide repair", macros, nullptr,
                                  "main", "cs_5_0", D3DCOMPILE_OPTIMIZATION_LEVEL3, 0, &code, &errors)))
                return false;
            D3D12_COMPUTE_PIPELINE_STATE_DESC pd {};
            pd.pRootSignature = root_.Get();
            pd.CS = { code->GetBufferPointer(), code->GetBufferSize() };
            if (FAILED(device->CreateComputePipelineState(&pd, IID_PPV_ARGS(&pipeline_[pass]))))
                return false;
        }
        return ready_ = true;
    }
    bool Sized(ID3D12Device* device, UINT width, UINT height)
    {
        if (fill_ && width == width_ && height == height_)
            return true;
        Release();
        const auto texture = [&](DXGI_FORMAT format, Com<ID3D12Resource>& out, bool half = true)
        {
            D3D12_HEAP_PROPERTIES hp {};
            hp.Type = D3D12_HEAP_TYPE_DEFAULT;
            D3D12_RESOURCE_DESC rd {};
            rd.Dimension = D3D12_RESOURCE_DIMENSION_TEXTURE2D;
            rd.Width = half ? Half(width) : width;
            rd.Height = half ? Half(height) : height;
            rd.DepthOrArraySize = rd.MipLevels = 1;
            rd.Format = format;
            rd.SampleDesc.Count = 1;
            rd.Flags = D3D12_RESOURCE_FLAG_ALLOW_UNORDERED_ACCESS;
            return SUCCEEDED(device->CreateCommittedResource(&hp, D3D12_HEAP_FLAG_NONE, &rd,
                                                             D3D12_RESOURCE_STATE_NON_PIXEL_SHADER_RESOURCE, nullptr,
                                                             IID_PPV_ARGS(&out)));
        };
        if (!texture(DXGI_FORMAT_R16_FLOAT, luma_[0]) || !texture(DXGI_FORMAT_R16_FLOAT, luma_[1]) ||
            !texture(DXGI_FORMAT_R16G16B16A16_FLOAT, fit_) || !texture(DXGI_FORMAT_R16G16B16A16_FLOAT, fill_) ||
            !texture(DXGI_FORMAT_R8_UNORM, whole_[0], false) || !texture(DXGI_FORMAT_R8_UNORM, whole_[1], false))
            return false;
        width_ = width;
        height_ = height;
        return true;
    }

    Com<ID3D12DescriptorHeap> heap_;
    Com<ID3D12RootSignature> root_;
    Com<ID3D12PipelineState> pipeline_[kPasses];
    Com<ID3D12Resource> luma_[2], whole_[2], fit_, fill_;
    UINT stride_ = 0, width_ = 0, height_ = 0, current_ = 0;
    bool ready_ = false, failed_ = false, seen_ = false;
};

// The motion frame generation reads: the guide itself, or the repaired copy of it while the repair is on.
class RepairedGuide
{
    template <class T> using Com = Microsoft::WRL::ComPtr<T>;

  public:
    // Once per frame after the guides were recorded, on the same list. `on`: this frame's guides go to frame generation
    // and the repair is asked for. serial: the Context's last submitted frame. The other arguments as in Record above.
    // false: the repair failed on this frame. It stays off for the session, and the guide goes out as it is.
    bool Frame(ID3D12Device* device, ID3D12GraphicsCommandList* list, ID3D12Resource* colour, DXGI_FORMAT format,
               ID3D12Resource* motion, UINT width, UINT height, UINT64 serial, bool on, bool restart)
    {
        std::erase_if(held_, [&](const auto& h) { return serial >= h.second; });
        used_ = false;
        if (!on || repair_.Failed())
        {
            repair_.Forget();
            return true;
        }
        if (copy_ && (width != width_ || height != height_))
        {
            // Frame generation may still read the last size's copy, as it may the guides: two more frames.
            held_.emplace_back(std::move(copy_), serial + 2);
            repair_.Release();
        }
        if (!copy_)
        {
            D3D12_HEAP_PROPERTIES hp {};
            hp.Type = D3D12_HEAP_TYPE_DEFAULT;
            auto rd = motion->GetDesc();
            rd.Flags = D3D12_RESOURCE_FLAG_ALLOW_UNORDERED_ACCESS;
            if (FAILED(device->CreateCommittedResource(&hp, D3D12_HEAP_FLAG_NONE, &rd, D3D12_RESOURCE_STATE_COMMON,
                                                       nullptr, IID_PPV_ARGS(&copy_))))
                return true; // no memory for it now: the next frame asks again
            width_ = width;
            height_ = height;
        }
        used_ = repair_.Record(device, list, colour, format, motion, copy_.Get(), width, height, restart);
        return used_;
    }
    // What this frame hands to frame generation.
    const Com<ID3D12Resource>& Of(const Com<ID3D12Resource>& motion) const { return used_ ? copy_ : motion; }

  private:
    GuideRepair repair_;
    Com<ID3D12Resource> copy_;
    std::vector<std::pair<Com<ID3D12Resource>, UINT64>> held_;
    UINT width_ = 0, height_ = 0;
    bool used_ = false;
};
} // namespace AmdPresentExperimental
