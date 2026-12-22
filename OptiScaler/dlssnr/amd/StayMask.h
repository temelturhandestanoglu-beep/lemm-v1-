#pragma once
// Lemmylevni 2.1.17 test (GPL-3.0). "NR without upscaling": what stays put on the screen gets no motion in the copy of
// the guide motion that frame generation reads. NR, Optical Flow and F5 never read or write anything of this file.
//
// Old games give no motion vectors, so the guide is optical flow, and a weapon, a crosshair or a subtitle gets the
// motion of the ground moving behind it. Frame generation then smears it. The rule that finds such places is staymask
// of dashdogy's MFG Unlocker 1.8.1 (source/native/scene_feed/shaders/compose.hlsl: StoodDetail, StillAndMoved,
// CarriedLight, MoreThanShading and StayCS), used under the MIT License, Copyright (c) 2026 Michael Robles; its text is
// in Licenses/MFG-Unlocker_LICENSE.txt. What differs here: the motion asked about is the guide's own vector, not a
// fitted camera's; there is no jitter; and CarriedLight is asked once per luma texel instead of once per output pixel.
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

namespace AmdPresentExperimental
{
inline constexpr char StayMaskShader[] = R"(
cbuffer Size : register(b0) { uint width, height, lumaWidth, lumaHeight, reach, hasBefore; };
SamplerState linearClamp : register(s0);

// The texel of a source texture under the centre of texel `at` of a `size` texture.
uint2 Matching(uint2 at, uint2 size, uint2 sourceSize)
{
    return min(((at * 2u + 1u) * sourceSize) / (size * 2u), sourceSize - 1u);
}

#ifdef LUMA
// Half the picture's size: the sampler averages the four pixels under a luma texel.
Texture2D<float4> picture : register(t0);
RWTexture2D<float> lumaOut : register(u0);
[numthreads(8, 8, 1)] void main(uint3 id : SV_DispatchThreadID)
{
    if (id.x >= lumaWidth || id.y >= lumaHeight) return;
    const float2 uv = (float2(id.xy) + 0.5) / float2(lumaWidth, lumaHeight);
    lumaOut[id.xy] = saturate(dot(picture.SampleLevel(linearClamp, uv, 0.0).rgb, float3(0.2126, 0.7152, 0.0722)));
}
#endif

#ifdef STAY
// Copyright (c) 2026 Michael Robles, MIT License (Licenses/MFG-Unlocker_LICENSE.txt).
Texture2D<float2> motion : register(t0);
Texture2D<float> lumaNow : register(t1);
Texture2D<float> lumaBefore : register(t2);
Texture2D<float> stayBefore : register(t3);
RWTexture2D<float> stayOut : register(u0);
RWTexture2D<float> heldOut : register(u1);

#define DETAIL_STEPS 3.5
#define DETAIL_PLACES 2u
#define LIGHT_SHARE 0.5
#define LIGHT_STEPS 4.0
#define STAY_ON 0.5
#define STAY_GAIN 0.25
#define STAY_REACH 0.25
#define STAY_SHARE 0.5
#define STAY_STEPS 3.0
#define STAY_FADE (4.0 / 255.0)       // the picture changed there, neither way clearly
#define STAY_FADE_FLAT (1.0 / 255.0)  // and where it shows nothing to tell by
#define STAY_PARTS 16u
static const int2 DETAIL_WAYS[8] = { int2(1, 0), int2(-1, 0), int2(0, 1), int2(0, -1),
                                     int2(1, 1), int2(1, -1), int2(-1, 1), int2(-1, -1) };

// Of sixteen places on two rings around `centre`, at least DETAIL_PLACES differ from it by four steps of 255 or more and
// show about what they showed a frame ago.
bool StoodDetail(int2 centre)
{
    const int2 last = int2(lumaWidth, lumaHeight) - 1;
    const float here = lumaNow.Load(int3(centre, 0));
    uint stood = 0u;
    [unroll] for (uint place = 0u; place < 16u; ++place)
    {
        const int2 texel = clamp(centre + DETAIL_WAYS[place & 7u] * int(place < 8u ? reach : reach >> 1), int2(0, 0), last);
        const float now = lumaNow.Load(int3(texel, 0));
        const float detail = abs(now - here);
        if (detail * 255.0 >= DETAIL_STEPS && abs(now - lumaBefore.Load(int3(texel, 0))) <= LIGHT_SHARE * detail)
            ++stood;
    }
    return stood >= DETAIL_PLACES;
}

// The 3x3 luma texels around `centre` against the frame before, in mean 8-bit steps: where they are (`still`) and `way`
// luma texels off, where the motion says they were (`moved`). False: that place is off the picture.
bool StillAndMoved(int2 centre, float2 way, out float still, out float moved)
{
    const float2 lumaSize = float2(lumaWidth, lumaHeight);
    const int2 last = int2(lumaWidth, lumaHeight) - 1;
    const float2 from = float2(centre) + 0.5 + way;
    still = 0.0;
    moved = 0.0;
    if (from.x < 0.0 || from.y < 0.0 || from.x > lumaSize.x || from.y > lumaSize.y)
        return false;
    [unroll] for (int dy = -1; dy <= 1; ++dy)
    {
        [unroll] for (int dx = -1; dx <= 1; ++dx)
        {
            const int2 texel = clamp(centre + int2(dx, dy), int2(0, 0), last);
            const float now = lumaNow.Load(int3(texel, 0));
            still += abs(now - lumaBefore.Load(int3(texel, 0)));
            moved += abs(now - lumaBefore.SampleLevel(linearClamp, (float2(texel) + 0.5 + way) / lumaSize, 0.0));
        }
    }
    still *= 255.0 / 9.0;
    moved *= 255.0 / 9.0;
    return true;
}

// Whether the picture differs between `centre` and where `way` leads by more than the soft shading of a plain surface
// does: by all of it (`moved`), or at a step somewhere on the way. Shading that stays on the screen while the camera
// turns sets "moved" apart over a long motion, and would mark a white wall as an interface.
bool MoreThanShading(int2 centre, float2 way, float moved)
{
    const float reaches = length(way) / float(reach);
    if (moved >= DETAIL_STEPS * reaches)
        return true;
    const uint parts = clamp(uint(ceil(reaches)), 1u, STAY_PARTS);
    const float least = DETAIL_STEPS * max(1.0, reaches / float(parts));
    const float2 from = float2(centre) + 0.5, lumaSize = float2(lumaWidth, lumaHeight);
    float last = lumaBefore.SampleLevel(linearClamp, from / lumaSize, 0.0);
    bool found = false;
    [loop] for (uint part = 1u; part <= parts && !found; ++part)
    {
        const float next =
            lumaBefore.SampleLevel(linearClamp, (from + way * (float(part) / float(parts))) / lumaSize, 0.0);
        found = abs(next - last) * 255.0 >= least;
        last = next;
    }
    return found;
}

// The picture's word is kept from frame to frame: a mark rises by STAY_GAIN each frame the picture clearly stayed put
// while the guide says it moved, goes to nothing the first frame it clearly moved with the guide, and fades slowly where
// neither is clear. Where the guide has no motion nothing tells, and the mark stays.
[numthreads(8, 8, 1)] void main(uint3 id : SV_DispatchThreadID)
{
    if (id.x >= lumaWidth || id.y >= lumaHeight) return;
    const int2 centre = int2(id.xy);
    float mark = hasBefore != 0u ? stayBefore.Load(int3(centre, 0)) : 0.0;
    bool carried = false;
    const float2 way = motion.Load(int3(Matching(id.xy, uint2(lumaWidth, lumaHeight), uint2(width, height)), 0)) *
                       float2(lumaWidth, lumaHeight) / float2(width, height);
    [branch] if (hasBefore != 0u && length(way) >= STAY_REACH)
    {
        float still, moved;
        if (StillAndMoved(centre, way, still, moved))
        {
            // In place fits, and clearly better than the guide's place. LIGHT_SHARE is the same half as STAY_SHARE.
            const bool stood = still < STAY_SHARE * moved && moved - still >= STAY_STEPS;
            bool sure = false;
            [branch] if (stood)
            {
                sure = MoreThanShading(centre, way, moved);
                carried = moved - still >= LIGHT_STEPS && StoodDetail(centre);
            }
            if (sure)
                mark += STAY_GAIN;
            else if (moved < STAY_SHARE * still && still - moved >= STAY_STEPS)
                mark = 0.0;
            else
                mark -= max(still, moved) >= STAY_STEPS ? STAY_FADE : STAY_FADE_FLAT;
        }
    }
    mark = saturate(mark);
    stayOut[id.xy] = mark;
    heldOut[id.xy] = mark >= STAY_ON || carried ? 1.0 : 0.0;
}
#endif

#ifdef APPLY
Texture2D<float2> motion : register(t0);
Texture2D<float> held : register(t1);
RWTexture2D<float2> corrected : register(u0);
[numthreads(8, 8, 1)] void main(uint3 id : SV_DispatchThreadID)
{
    if (id.x >= width || id.y >= height) return;
    const uint2 texel = Matching(id.xy, uint2(width, height), uint2(lumaWidth, lumaHeight));
    corrected[id.xy] = held.Load(int3(texel, 0)) > 0.5 ? float2(0.0, 0.0) : motion.Load(int3(id.xy, 0));
}
#endif
)";

class StayMask
{
    template <class T> using Com = Microsoft::WRL::ComPtr<T>;
    static constexpr UINT kViews = 6; // four SRVs and two UAVs for each of the three passes

  public:
    // Records this frame's marks and `corrected`, the guide motion with nothing where the picture stays put.
    // colour: the game's frame before NR, and motion: R16G16_FLOAT, width x height, previous minus current in pixels;
    //         both in NON_PIXEL_SHADER_RESOURCE before and after, and only read.
    // corrected: the caller's R16G16_FLOAT texture with unordered access, COMMON before and after; all of it is
    // written. restart: the frame before is not this frame's (a cut, a pause): every mark starts from nothing. false:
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
        const UINT lumaWidth = LumaSize(width), lumaHeight = LumaSize(height);
        const UINT constants[] = { width, height, lumaWidth, lumaHeight,
                                   // 8 texels on a 3840-wide picture and never less than 5
                                   std::max(5u, UINT(8.0 * width / 3840.0 + 0.5)), seen_ && !restart ? 1u : 0u };
        const auto read = D3D12_RESOURCE_STATE_NON_PIXEL_SHADER_RESOURCE;
        const auto write = D3D12_RESOURCE_STATE_UNORDERED_ACCESS;
        // The previous frame has finished: its descriptors may be written again.
        Srv(device, 0, 0, colour, format);
        Uav(device, 0, 0, luma_[now].Get(), DXGI_FORMAT_R16_FLOAT);
        Srv(device, 1, 0, motion, DXGI_FORMAT_R16G16_FLOAT);
        Srv(device, 1, 1, luma_[now].Get(), DXGI_FORMAT_R16_FLOAT);
        Srv(device, 1, 2, luma_[before].Get(), DXGI_FORMAT_R16_FLOAT);
        Srv(device, 1, 3, mark_[before].Get(), DXGI_FORMAT_R8_UNORM);
        Uav(device, 1, 0, mark_[now].Get(), DXGI_FORMAT_R8_UNORM);
        Uav(device, 1, 1, held_.Get(), DXGI_FORMAT_R8_UNORM);
        Srv(device, 2, 0, motion, DXGI_FORMAT_R16G16_FLOAT);
        Srv(device, 2, 1, held_.Get(), DXGI_FORMAT_R8_UNORM);
        Uav(device, 2, 0, corrected, DXGI_FORMAT_R16G16_FLOAT);

        ID3D12DescriptorHeap* heaps[] = { heap_.Get() };
        list->SetDescriptorHeaps(1, heaps);
        list->SetComputeRootSignature(root_.Get());
        list->SetComputeRoot32BitConstants(1, UINT(std::size(constants)), constants, 0);
        Barrier(list, luma_[now].Get(), read, write);
        Dispatch(device, list, 0, lumaWidth, lumaHeight);
        Barrier(list, luma_[now].Get(), write, read);
        Barrier(list, mark_[now].Get(), read, write);
        Barrier(list, held_.Get(), read, write);
        Dispatch(device, list, 1, lumaWidth, lumaHeight);
        Barrier(list, mark_[now].Get(), write, read);
        Barrier(list, held_.Get(), write, read);
        Barrier(list, corrected, D3D12_RESOURCE_STATE_COMMON, write);
        Dispatch(device, list, 2, width, height);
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
        for (auto& r : mark_)
            r.Reset();
        held_.Reset();
        width_ = height_ = 0;
        seen_ = false;
    }
    bool Failed() const { return failed_; }
    // For the tests only: the marks of the frame recorded last, half size, R8_UNORM, NON_PIXEL_SHADER_RESOURCE.
    ID3D12Resource* Marks() const { return mark_[1 - current_].Get(); }

  private:
    static UINT LumaSize(UINT size) { return std::max(1u, (size + 1) / 2); }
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
    void Uav(ID3D12Device* device, UINT pass, UINT slot, ID3D12Resource* resource, DXGI_FORMAT format) const
    {
        D3D12_UNORDERED_ACCESS_VIEW_DESC v {};
        v.Format = format;
        v.ViewDimension = D3D12_UAV_DIMENSION_TEXTURE2D;
        device->CreateUnorderedAccessView(resource, nullptr, &v, View(pass, 4 + slot));
    }
    void Dispatch(ID3D12Device*, ID3D12GraphicsCommandList* list, UINT pass, UINT width, UINT height) const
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
        hd.NumDescriptors = 3 * kViews;
        hd.Flags = D3D12_DESCRIPTOR_HEAP_FLAG_SHADER_VISIBLE;
        if (FAILED(device->CreateDescriptorHeap(&hd, IID_PPV_ARGS(&heap_))))
            return false;
        stride_ = device->GetDescriptorHandleIncrementSize(D3D12_DESCRIPTOR_HEAP_TYPE_CBV_SRV_UAV);
        // A pass leaves the slots it has no use for empty.
        for (UINT pass = 0; pass < 3; ++pass)
        {
            for (UINT slot = 0; slot < 4; ++slot)
                Srv(device, pass, slot, nullptr, DXGI_FORMAT_R8_UNORM);
            for (UINT slot = 0; slot < 2; ++slot)
                Uav(device, pass, slot, nullptr, DXGI_FORMAT_R8_UNORM);
        }
        D3D12_DESCRIPTOR_RANGE ranges[2] {};
        ranges[0] = { D3D12_DESCRIPTOR_RANGE_TYPE_SRV, 4, 0, 0, 0 };
        ranges[1] = { D3D12_DESCRIPTOR_RANGE_TYPE_UAV, 2, 0, 0, 4 };
        D3D12_ROOT_PARAMETER params[2] {};
        params[0].ParameterType = D3D12_ROOT_PARAMETER_TYPE_DESCRIPTOR_TABLE;
        params[0].DescriptorTable = { 2, ranges };
        params[1].ParameterType = D3D12_ROOT_PARAMETER_TYPE_32BIT_CONSTANTS;
        params[1].Constants = { 0, 0, 6 };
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
        const char* const passes[] = { "LUMA", "STAY", "APPLY" };
        for (UINT pass = 0; pass < 3; ++pass)
        {
            const D3D_SHADER_MACRO macros[] = { { passes[pass], "1" }, {} };
            Com<ID3DBlob> code;
            if (FAILED(D3DCompile(StayMaskShader, std::strlen(StayMaskShader), "Stay mask", macros, nullptr, "main",
                                  "cs_5_0", D3DCOMPILE_OPTIMIZATION_LEVEL3, 0, &code, &errors)))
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
        if (held_ && width == width_ && height == height_)
            return true;
        Release();
        const auto texture = [&](DXGI_FORMAT format, Com<ID3D12Resource>& out)
        {
            D3D12_HEAP_PROPERTIES hp {};
            hp.Type = D3D12_HEAP_TYPE_DEFAULT;
            D3D12_RESOURCE_DESC rd {};
            rd.Dimension = D3D12_RESOURCE_DIMENSION_TEXTURE2D;
            rd.Width = LumaSize(width);
            rd.Height = LumaSize(height);
            rd.DepthOrArraySize = rd.MipLevels = 1;
            rd.Format = format;
            rd.SampleDesc.Count = 1;
            rd.Flags = D3D12_RESOURCE_FLAG_ALLOW_UNORDERED_ACCESS;
            return SUCCEEDED(device->CreateCommittedResource(&hp, D3D12_HEAP_FLAG_NONE, &rd,
                                                             D3D12_RESOURCE_STATE_NON_PIXEL_SHADER_RESOURCE, nullptr,
                                                             IID_PPV_ARGS(&out)));
        };
        for (auto& r : luma_)
            if (!texture(DXGI_FORMAT_R16_FLOAT, r))
                return false;
        for (auto& r : mark_)
            if (!texture(DXGI_FORMAT_R8_UNORM, r))
                return false;
        if (!texture(DXGI_FORMAT_R8_UNORM, held_))
            return false;
        width_ = width;
        height_ = height;
        return true;
    }

    Com<ID3D12DescriptorHeap> heap_;
    Com<ID3D12RootSignature> root_;
    Com<ID3D12PipelineState> pipeline_[3];
    Com<ID3D12Resource> luma_[2], mark_[2], held_;
    UINT stride_ = 0, width_ = 0, height_ = 0, current_ = 0;
    bool ready_ = false, failed_ = false, seen_ = false;
};
} // namespace AmdPresentExperimental
