#pragma once
#ifdef LEMMY_GUARD_DXBC
#include "LemmyGuardDxbc.h"
#endif
// Adapted from MatheusFerreiraS/OpenNR-OptiScaler, GPL-3.0, commit 4865ca776168f9d9ecab3a7151ba009a911f0a85.
// Filter shares FP32 neighbourhood samples within each 8x8 group. Prepare and the filter weights are unchanged.
// The host validates inputs, tracks actual submissions and allocates on demand.
#include <bit>
#include <cstdint>
#include "AmdPreSr.h"
#include "Ghost503.h"
#include <d3d12.h>
#include <d3dcompiler.h>
#include <wrl/client.h>
#include <algorithm>
#include <array>
#include <atomic>
#include <cmath>
#include <stdexcept>
#include <string>
#include <utility>
namespace AmdPreSr
{
// Boiling filter (MochizukiBoilFilter): the network's answer moves from frame to frame on a picture that does not (its
// noise input has a new seed every frame, as NVIDIA's DLL), yet it also takes some of the game's own noise out. So the
// last frame's answer is carried along the motion vectors with the share k of the game's change that the network lets
// through here (a regression over 7 x 7 pixels: 1 is a filter on the network's edit alone, 0 one on the whole answer),
// and this frame's answer moves it by alpha. Dropped where the carried picture is not in this one's 3 x 3 range (a
// disocclusion, the test RenoDX's Detail stability uses) or the mean over 7 x 7, where noise averages out, changed
// (light, a particle, a caption without vectors).
// E(c) = sRGB(c' / (1 + c')), c' the colour over the frame's pre-exposure; the history keeps answer - picture in E, so
// highlights keep FP16's precision.
inline constexpr char BoilFilterShader[] = R"(
Texture2D<float4> colour:register(t0);Texture2D<float4> result:register(t1);Texture2D<float2> motion:register(t2);
Texture2D<float4> lastIn:register(t3);Texture2D<float4> lastEdit:register(t4);Texture2D<float4> curIn:register(t5);
Texture2D<float2> change:register(t6);SamplerState linearClamp:register(s0);
RWTexture2D<float4> output:register(u0);RWTexture2D<float4> nextEdit:register(u1);RWTexture2D<float4> nextIn:register(u2);
RWTexture2D<float2> nextChange:register(u3);
cbuffer Params:register(b0){uint w,h,mvW,mvH;float2 mvScale,jitterStep;float alpha,preExposure;uint history,pad;}
static const float3 luma=float3(.2126,.7152,.0722);
float3 E(float3 c){c=min(max(c,0),65504)/preExposure;c/=1+c;return c<=.0031308?c*12.92:1.055*pow(c,1/2.4)-.055;}
float3 Einv(float3 y){float3 s=clamp(y,0,.99999326);s=s<=.04045?s/12.92:pow((s+.055)/1.055,2.4);
 return min(s/max(1-s,1e-7),65504)*preExposure;}
float2 Last(uint2 p){uint2 m=min(uint2((float2(p)+.5)*float2(mvW,mvH)/float2(w,h)),uint2(mvW-1,mvH-1));
 return float2(p)+.5+motion.Load(int3(m,0))*mvScale+jitterStep;}
bool Inside(float2 x){return history&&all(x>=0)&&all(x<float2(w,h));}
void Axis(float p,float extent,out float3 pos,out float3 weight){
 float c=floor(p-.5)+.5,t=saturate(p-c),t2=t*t,t3=t2*t;
 float l=t2-.5*(t+t3),m=1.5*t3-2.5*t2+1,r=.5*(t3-t2),o=1-l-m-r,s=m+o;
 pos=clamp(float3(c-1,c+o/s,c+2),.5,extent-.5)/extent;weight=float3(l,s,r);}
float4 Cubic(Texture2D<float4> t,float2 x){float3 px,py,wx,wy;Axis(x.x,w,px,wx);Axis(x.y,h,py,wy);
 float a=wx.x*wy.y,b=wx.y*wy.x,c=wx.y*wy.y,d=wx.y*wy.z,e=wx.z*wy.y;
 return(t.SampleLevel(linearClamp,float2(px.x,py.y),0)*a+t.SampleLevel(linearClamp,float2(px.y,py.x),0)*b+
  t.SampleLevel(linearClamp,float2(px.y,py.y),0)*c+t.SampleLevel(linearClamp,float2(px.y,py.z),0)*d+
  t.SampleLevel(linearClamp,float2(px.z,py.y),0)*e)/(a+b+c+d+e);}
int2 Clamp(int2 p){return clamp(p,0,int2(w,h)-1);}
[numthreads(8,8,1)]void Prepare(uint3 id:SV_DispatchThreadID){
 if(id.x>=w||id.y>=h)return;
 float3 e=E(colour.Load(int3(id.xy,0)).rgb);float o=dot(E(result.Load(int3(id.xy,0)).rgb),luma);
 nextIn[id.xy]=float4(e,o);
 float2 x=Last(id.xy),d=0;
 if(Inside(x)){float4 l=lastIn.SampleLevel(linearClamp,x/float2(w,h),0);d=255*float2(dot(e-l.rgb,luma),o-l.a);}
 nextChange[id.xy]=d;
}
// 3168 bytes per group. Reuse the same FP32 values without reducing the
// neighbourhood, changing the order of the sums or keeping an extra frame.
groupshared float2 changeTile[14][14];
groupshared float4 colourTile[10][10];
[numthreads(8,8,1)]void Filter(uint3 id:SV_DispatchThreadID,uint3 local:SV_GroupThreadID,
 uint3 group:SV_GroupID,uint lane:SV_GroupIndex){
 uint ow,oh;output.GetDimensions(ow,oh);
 int2 p=int2(id.xy),base=int2(group.xy)*8,center=Clamp(p);
 bool fillTile=history!=0&&base.x<int(w)&&base.y<int(h);
 float4 o=0;float3 e=0,eo=0;
 if(fillTile||(id.x<w&&id.y<h)){
  o=result.Load(int3(center,0));
  e=curIn.Load(int3(center,0)).rgb;eo=E(o.rgb);}
 // Only group-uniform inputs guard the barrier. Edge threads fill clamped
 // neighbours before any thread exits, including those outside the allocation.
 if(fillTile){
  for(uint t=lane;t<196;t+=64){
   int2 offset=int2(t%14,t/14);
   changeTile[offset.y][offset.x]=change.Load(int3(Clamp(base+offset-3),0));}
  colourTile[local.y+1][local.x+1]=float4(eo,dot(e,luma));
  if(lane<36){
   int2 rim=lane<20?int2(lane%10,9*(lane/10)):int2(9*((lane-20)%2),1+(lane-20)/2);
   int2 q=Clamp(base+rim-1);
   colourTile[rim.y][rim.x]=float4(E(result.Load(int3(q,0)).rgb),dot(curIn.Load(int3(q,0)).rgb,luma));}
  GroupMemoryBarrierWithGroupSync();}
 if(id.x>=ow||id.y>=oh)return;
 if(id.x>=w||id.y>=h){output[id.xy]=result.Load(int3(id.xy,0));return;}
 float3 r=eo-e;float2 x=Last(id.xy);float keep=0;
 if(Inside(x)){
  float n=0,cross=0,var=0,mean=0;
  for(int j=-3;j<=3;++j)for(int i=-3;i<=3;++i){if((i^j)&1)continue;
   float2 d=changeTile[int(local.y)+3+j][int(local.x)+3+i];float g=exp(-.173*float(i*i+j*j));
   n+=g;cross+=g*d.x*d.y;var+=g*d.x*d.x;mean+=g*d.x;}
  float k=saturate((cross/n+.06)/(var/n+.06));
  float3 lo=eo,hi=eo;float ilo=1e9,ihi=-1e9;
  for(int b=-1;b<=1;++b)for(int a=-1;a<=1;++a){
   float4 neighbour=colourTile[int(local.y)+1+b][int(local.x)+1+a];
   float3 v=neighbour.rgb;lo=min(lo,v);hi=max(hi,v);
   float y=neighbour.a;ilo=min(ilo,y);ihi=max(ihi,y);}
  float3 li=Cubic(lastIn,x).rgb;float ly=dot(li,luma),y=dot(e,luma)+.0235;
  float off=log2(1+max(max(ilo-ly,ly-ihi),0)/y),moved=log2(1+abs(mean/n)/(255*y));
  keep=(1-alpha)*(1-saturate((off-.05)/.1))*(1-saturate((moved-.015)/.045));
  float3 carried=clamp(e+Cubic(lastEdit,x).rgb+(k-1)*(e-li),lo,hi)-e;
  r+=keep*(carried-r);}
 output[id.xy]=keep>0?float4(Einv(e+r),o.a):o;
 nextEdit[id.xy]=float4(r,1);
}
)";
class BoilFilter
{
    using Resource = Microsoft::WRL::ComPtr<ID3D12Resource>;
    // Descriptor sets in flight: the game's resources rotate and a pending list reads its descriptors when it runs.
    static constexpr UINT kSets = Ghost503::capacity, kViews = 11;
    enum
    {
        LastIn,
        NextIn,
        LastEdit,
        NextEdit,
        Change,
        Output,
        Count
    };
    Microsoft::WRL::ComPtr<ID3D12Device> device;
    Microsoft::WRL::ComPtr<ID3D12RootSignature> root;
    Microsoft::WRL::ComPtr<ID3D12PipelineState> prepare, filter;
    Microsoft::WRL::ComPtr<ID3D12DescriptorHeap> heap;
    Resource textures[Count];
    // The two history pairs swap together. A discarded list or a #503-only frame can
    // change their direction relative to the ring, so slot parity is not a cache key.
    std::array<unsigned char, kSets> bound {};
    unsigned char direction = 1;
    // Heap lifetime is that of the filter. Only its contents and the slot change each frame.
    D3D12_CPU_DESCRIPTOR_HANDLE cpuBase {};
    D3D12_GPU_DESCRIPTOR_HANDLE gpuBase {};
    UINT stride = 0, outputW = 0, outputH = 0;
    static constexpr DXGI_FORMAT TextureFormat(int index)
    {
        return index == Change ? DXGI_FORMAT_R16G16_FLOAT : DXGI_FORMAT_R16G16B16A16_FLOAT;
    }
    UINT set = 0, idle = 0;
    UINT activeW = 0, activeH = 0, vectorW = 0, vectorH = 0;
    float lastStrength = 0;
    bool post = false;
    Ghost503 ghost;
    bool usedGhost = false, usedHistory503 = false, ghostFailed = false;
    UINT64 lastBoilUse = 0, lastGhostUse = 0;

    // Present already waits for its own submission fence before reusing the command allocator.
    // For lists supplied by the game, only the queue which actually executed the list can retire it.
    const bool trackSubmission;
    Microsoft::WRL::ComPtr<ID3D12Fence> fence;
    Microsoft::WRL::ComPtr<ID3D12CommandQueue> owner;
    UINT64 submitted = 0;
    mutable UINT64 observedFence = 0; // published with pending for the submitting thread
    // nullptr = safe to inspect the fence. The callback claims a matching list by replacing it with
    // this object's address. A failed signal leaves the slot claimed, so no unproven reuse is possible.
    std::atomic<void*> pending { nullptr };
    bool changingQueue = false; // first list on the new queue must complete before reusing any set
    bool rollbackDescriptors = false; // published by DiscardRecording through pending, consumed after Ready
    float jitterX = 0, jitterY = 0;
    std::atomic<bool> invalid { false };
    static void Check(HRESULT hr)
    {
        if (FAILED(hr))
            throw std::runtime_error("boiling filter D3D12 error " + std::to_string((UINT) hr));
    }
    static void Barrier(ID3D12GraphicsCommandList* c, ID3D12Resource* r, D3D12_RESOURCE_STATES a,
                        D3D12_RESOURCE_STATES b)
    {
        if (a == b)
            return;
        D3D12_RESOURCE_BARRIER v {};
        v.Type = D3D12_RESOURCE_BARRIER_TYPE_TRANSITION;
        v.Transition = { r, D3D12_RESOURCE_BARRIER_ALL_SUBRESOURCES, a, b };
        c->ResourceBarrier(1, &v);
    }
    // The two game inputs were checked for aliases. Keep the original order in each direction.
    static void TransitionInputs(ID3D12GraphicsCommandList* c, const Frame& f, bool restore)
    {
        constexpr auto read = D3D12_RESOURCE_STATE_NON_PIXEL_SHADER_RESOURCE;
        if (f.colourState == read && f.motionState == read)
            return;
        D3D12_RESOURCE_BARRIER barriers[2] {};
        UINT count = 0;
        auto add = [&](ID3D12Resource* resource, D3D12_RESOURCE_STATES state)
        {
            if (state == read)
                return;
            auto& barrier = barriers[count++];
            barrier.Type = D3D12_RESOURCE_BARRIER_TYPE_TRANSITION;
            barrier.Transition = { resource, D3D12_RESOURCE_BARRIER_ALL_SUBRESOURCES,
                                   restore ? read : state, restore ? state : read };
        };
        if (restore)
            add(f.motion, f.motionState);
        add(f.colour, f.colourState);
        if (!restore)
            add(f.motion, f.motionState);
        c->ResourceBarrier(count, barriers);
    }
    static bool Finite(float v)
    {
        // The production DLL is built with /fp:fast.
        return (std::bit_cast<std::uint32_t>(v) & 0x7f800000u) != 0x7f800000u;
    }
    static bool Fits(const D3D12_RESOURCE_DESC& d, UINT w, UINT h)
    {
        return d.Dimension == D3D12_RESOURCE_DIMENSION_TEXTURE2D && d.DepthOrArraySize == 1 &&
               d.SampleDesc.Count == 1 && !(d.Flags & D3D12_RESOURCE_FLAG_DENY_SHADER_RESOURCE) &&
               w && h && d.Width >= w && d.Height >= h;
    }
    static bool Colour(DXGI_FORMAT fmt)
    {
        switch (ReadFormat(fmt))
        {
        case DXGI_FORMAT_R16G16B16A16_FLOAT:
        case DXGI_FORMAT_R32G32B32A32_FLOAT:
        case DXGI_FORMAT_R8G8B8A8_UNORM:
        case DXGI_FORMAT_B8G8R8A8_UNORM:
        case DXGI_FORMAT_R10G10B10A2_UNORM:
        case DXGI_FORMAT_R11G11B10_FLOAT:
            return true;
        default:
            return false;
        }
    }
    bool Ready(bool drain, UINT64* completedValue = nullptr) const
    {
        if (!trackSubmission)
            return true;
        if (pending.load(std::memory_order_acquire))
            return false;
        const auto completed = fence ? fence->GetCompletedValue() : 0;
        if (completedValue)
            *completedValue = completed;
        observedFence = completed;
        return completed != UINT64_MAX && ((drain || changingQueue) ? completed == submitted : submitted - completed < kSets);
    }
    Resource Make(UINT w, UINT h, DXGI_FORMAT format)
    {
        D3D12_HEAP_PROPERTIES hp {};
        hp.Type = D3D12_HEAP_TYPE_DEFAULT;
        D3D12_RESOURCE_DESC rd {};
        rd.Dimension = D3D12_RESOURCE_DIMENSION_TEXTURE2D;
        rd.Width = w;
        rd.Height = h;
        rd.DepthOrArraySize = 1;
        rd.MipLevels = 1;
        rd.Format = format;
        rd.SampleDesc.Count = 1;
        rd.Flags = D3D12_RESOURCE_FLAG_ALLOW_UNORDERED_ACCESS;
        Resource r;
        Check(device->CreateCommittedResource(
            &hp, D3D12_HEAP_FLAG_NONE, &rd, D3D12_RESOURCE_STATE_NON_PIXEL_SHADER_RESOURCE, nullptr, IID_PPV_ARGS(&r)));
        return r;
    }
    void Build()
    {
        D3D12_DESCRIPTOR_RANGE ranges[2] = { { D3D12_DESCRIPTOR_RANGE_TYPE_SRV, 7, 0, 0, 0 },
                                             { D3D12_DESCRIPTOR_RANGE_TYPE_UAV, 4, 0, 0, 7 } };
        D3D12_ROOT_PARAMETER params[2] {};
        params[0].ParameterType = D3D12_ROOT_PARAMETER_TYPE_DESCRIPTOR_TABLE;
        params[0].DescriptorTable = { 2, ranges };
        params[1].ParameterType = D3D12_ROOT_PARAMETER_TYPE_32BIT_CONSTANTS;
        params[1].Constants = { 0, 0, 12 };
        D3D12_STATIC_SAMPLER_DESC sampler {};
        sampler.Filter = D3D12_FILTER_MIN_MAG_LINEAR_MIP_POINT;
        sampler.AddressU = sampler.AddressV = sampler.AddressW = D3D12_TEXTURE_ADDRESS_MODE_CLAMP;
        sampler.MaxLOD = D3D12_FLOAT32_MAX;
        D3D12_ROOT_SIGNATURE_DESC rd {};
        rd.NumParameters = 2;
        rd.pParameters = params;
        rd.NumStaticSamplers = 1;
        rd.pStaticSamplers = &sampler;
        Microsoft::WRL::ComPtr<ID3DBlob> b, e;
        Check(D3D12SerializeRootSignature(&rd, D3D_ROOT_SIGNATURE_VERSION_1, &b, &e));
        Check(device->CreateRootSignature(0, b->GetBufferPointer(), b->GetBufferSize(), IID_PPV_ARGS(&root)));
        auto install = [&](D3D12_SHADER_BYTECODE shader, Microsoft::WRL::ComPtr<ID3D12PipelineState>& out)
        {
            D3D12_COMPUTE_PIPELINE_STATE_DESC pd {};
            pd.pRootSignature = root.Get();
            pd.CS = shader;
            Check(device->CreateComputePipelineState(&pd, IID_PPV_ARGS(&out)));
        };
#ifdef LEMMY_GUARD_DXBC
        install({ LemmyGuardDxbc::BoilPrepare, sizeof(LemmyGuardDxbc::BoilPrepare) }, prepare);
        install({ LemmyGuardDxbc::BoilFilter, sizeof(LemmyGuardDxbc::BoilFilter) }, filter);
#else
        auto compile = [&](const char* entry, Microsoft::WRL::ComPtr<ID3D12PipelineState>& out)
        {
            Check(D3DCompile(BoilFilterShader, sizeof(BoilFilterShader), "NR boiling filter", nullptr, nullptr, entry,
                             "cs_5_0", 0, 0, &b, &e));
            install({ b->GetBufferPointer(), b->GetBufferSize() }, out);
        };
        compile("Prepare", prepare);
        compile("Filter", filter);
#endif
        D3D12_DESCRIPTOR_HEAP_DESC hd {};
        hd.Type = D3D12_DESCRIPTOR_HEAP_TYPE_CBV_SRV_UAV;
        hd.NumDescriptors = kSets * kViews;
        hd.Flags = D3D12_DESCRIPTOR_HEAP_FLAG_SHADER_VISIBLE;
        Check(device->CreateDescriptorHeap(&hd, IID_PPV_ARGS(&heap)));
        stride = device->GetDescriptorHandleIncrementSize(D3D12_DESCRIPTOR_HEAP_TYPE_CBV_SRV_UAV);
        cpuBase = heap->GetCPUDescriptorHandleForHeapStart();
        gpuBase = heap->GetGPUDescriptorHandleForHeapStart();
    }

  public:
    // Keeps the device only: the pipelines and the textures come with the first Record.
    explicit BoilFilter(ID3D12Device* d, bool tracked = false) : device(d), trackSubmission(tracked) {}

    // The submit thread only publishes a fence value. Never wait for a list or signal unrelated queues.
    void Submitted(ID3D12CommandQueue* q, UINT n, ID3D12CommandList* const* lists)
    {
        void* target = pending.load(std::memory_order_acquire);
        if (!target || target == this || !q || !lists)
            return;
        for (UINT i = 0; i < n; ++i)
        {
            if (static_cast<void*>(lists[i]) != target)
                continue;
            if (!pending.compare_exchange_strong(target, this, std::memory_order_acq_rel))
                return;
            // A different queue cannot signal past unfinished work on the previous one. The
            // normal Ready check can already have proved the previous submission fully drained.
            if (!owner)
                owner = q;
            else if (q != owner.Get() && observedFence == submitted)
            {
                owner = q;
                changingQueue = true;
            }
            if (q != owner.Get() || FAILED(q->Signal(fence.Get(), submitted + 1)))
                return;
            ++submitted;
            pending.store(nullptr, std::memory_order_release);
            return;
        }
    }

    // Only the backend's successful proxy Reset or final Release proves a pending list was discarded.
    // Claim exactly as Submitted does. A submit, failed Signal or queue change already owns its slot.
    void DiscardRecording(ID3D12CommandList* list) noexcept
    {
        void* expected = list;
        if (!list || !pending.compare_exchange_strong(expected, this, std::memory_order_acq_rel))
            return;
        Invalidate();
        // No writes here to render-thread history, observations or descriptor indices. The
        // renderer may still be inspecting the old recording's ticket.
        rollbackDescriptors = true;
        pending.store(nullptr, std::memory_order_release);
    }

    UINT64 LastCompleted() const noexcept { return observedFence; }
    UINT64 GhostTicket() const noexcept { return usedGhost ? lastGhostUse : 0; }
    bool GhostActive() const { return usedGhost; }
    bool GhostHistory() const { return usedHistory503; }
    bool GhostFailed() const { return ghostFailed; }

    // Records the filter over result (NON_PIXEL_SHADER_RESOURCE, the frame at its top left) and returns an FP16 texture
    // of result's size in the same state; result itself without motion vectors. strength 0..1: how much of a change is
    // held back. Throws before recording anything on failure.
    ID3D12Resource* Record(ID3D12GraphicsCommandList* c, const Frame& f, ID3D12Resource* result, bool continuous,
                           float strength, bool reduceGhost = false)
    {
        const UINT w = f.width, h = f.height;
        const UINT mvW = f.motionWidth ? f.motionWidth : w, mvH = f.motionHeight ? f.motionHeight : h;
        const auto bypass = [&]() {
            Idle();
            return result;
        };
        if (!c || !device || !result || !f.colour || !f.motion || !f.fastMotionAvailable ||
            f.colour == f.motion || f.motion == result || f.colour == result ||
            f.terminalImage || !Finite(strength) || strength < 0 || (!reduceGhost && strength == 0) || strength > 1 ||
            !Finite(f.motionScaleX) || !Finite(f.motionScaleY) || !f.motionScaleX || !f.motionScaleY ||
            (!f.afterUpscale && (!Finite(f.jitterX) || !Finite(f.jitterY))) ||
            !Finite(f.preExposure) || f.preExposure <= 0)
            return bypass();
        const auto size = result->GetDesc(), colour = f.colour->GetDesc(), motion = f.motion->GetDesc();
        const auto fmt = ReadFormat(motion.Format);
        if (!Fits(size, w, h) || !Fits(colour, w, h) || !Fits(motion, mvW, mvH) ||
            !Colour(size.Format) || !Colour(colour.Format) ||
            (fmt != DXGI_FORMAT_R16G16_FLOAT && fmt != DXGI_FORMAT_R32G32_FLOAT &&
             fmt != DXGI_FORMAT_R16G16_SNORM && fmt != DXGI_FORMAT_R16G16B16A16_FLOAT &&
             fmt != DXGI_FORMAT_R32G32B32A32_FLOAT))
            return bypass();

        const bool boil = strength > 0;
        const bool resize = boil && (!textures[Output] || w != activeW || h != activeH ||
                                 size.Width != outputW || size.Height != outputH);
        UINT64 completed = 0;
        if (!Ready(resize, &completed))
            return bypass();
        if (changingQueue)
        {
            Invalidate();
            changingQueue = false;
        }
        if (rollbackDescriptors)
        {
            // No GPU work consumed this descriptor set or advanced the fence. Do not skip the
            // free slot and wrap into a set still in flight. Older work still owns its fence.
            rollbackDescriptors = false;
            set = static_cast<UINT>(submitted % kSets);
            if (lastGhostUse > submitted)
                lastGhostUse = submitted;
            if (lastBoilUse > submitted)
                lastBoilUse = submitted;
        }
        if (boil && !heap)
            Build();
        if (resize)
        {
            // Allocate a complete replacement or leave the last successful set intact.
            Invalidate();
            Resource fresh[Count];
            for (int t : { LastIn, NextIn, LastEdit, NextEdit, Change })
                fresh[t] = Make(w, h, TextureFormat(t));
            fresh[Output] = Make(static_cast<UINT>(size.Width), size.Height, TextureFormat(Output));
            std::swap(textures, fresh);
            bound.fill(0);
            outputW = static_cast<UINT>(size.Width);
            outputH = size.Height;
            activeW = w;
            activeH = h;
        }
        // One fence and one ring index for whichever passes recorded work on this list.
        // A disabled pass may retire its own resources even while the other pass keeps submitting.
        auto retired = [&](UINT64 usage) { return !trackSubmission || (completed != UINT64_MAX && completed >= usage); };
        bool history = !invalid.exchange(false) && continuous && !f.reset && lastStrength == strength &&
                       vectorW == mvW && vectorH == mvH && post == f.afterUpscale;
        bool ghostHistory = history && usedGhost;
        bool runGhost = false;
        if (reduceGhost && !ghostFailed)
        {
            try
            {
                runGhost = ghost.Prepare(device.Get(), f, result, size, retired(lastGhostUse), ghostHistory,
                                         [this](UINT x, UINT y, DXGI_FORMAT fmt) { return Make(x, y, fmt); });
            }
            catch (const std::exception&)
            {
                // Keep the independent Boiling Filter usable if #503 cannot be allocated.
                ghostFailed = true;
            }
        }
        if (!boil && !runGhost)
            return bypass();
        if (trackSubmission && !fence)
            Check(device->CreateFence(0, D3D12_FENCE_FLAG_NONE, IID_PPV_ARGS(&fence)));
        if (!runGhost && ghost.allocated() && retired(lastGhostUse))
            ghost.Retire();
        if (!boil && textures[Output] && retired(lastBoilUse))
            for (auto& texture : textures)
                texture.Reset();
        usedGhost = runGhost;
        usedHistory503 = runGhost && ghostHistory;
        lastStrength = strength;
        vectorW = mvW;
        vectorH = mvH;
        post = f.afterUpscale;
        const float jx = f.afterUpscale ? 0.f : f.jitterX, jy = f.afterUpscale ? 0.f : f.jitterY;
        TransitionInputs(c, f, false);
        if (boil)
        {
            RecordBoil(c, f, result, mvW, mvH, jx, jy, strength, history, size, ReadFormat(colour.Format), fmt);
            lastBoilUse = submitted + 1;
            result = textures[Output].Get();
        }
        if (runGhost)
        {
            result = ghost.Record(device.Get(), c, f, result, set, mvW, mvH, jitterX - jx, jitterY - jy,
                                  ghostHistory, ReadFormat(colour.Format),
                                  boil ? TextureFormat(Output) : ReadFormat(size.Format), fmt);
            lastGhostUse = submitted + 1;
        }
        TransitionInputs(c, f, true);
        set = (set + 1) % kSets;
        jitterX = jx;
        jitterY = jy;
        idle = 0;
        if (trackSubmission)
            pending.store(static_cast<ID3D12CommandList*>(c), std::memory_order_release);
        return result;
    }

  private:
    void RecordBoil(ID3D12GraphicsCommandList* c, const Frame& f, ID3D12Resource* result, UINT mvW, UINT mvH,
                    float jx, float jy, float strength, bool continuous, const D3D12_RESOURCE_DESC& size,
                    DXGI_FORMAT colourFmt, DXGI_FORMAT motionFmt)
    {
        const UINT w = f.width, h = f.height;
        auto cpu = cpuBase;
        auto gpu = gpuBase;
        cpu.ptr += SIZE_T(set) * kViews * stride;
        gpu.ptr += UINT64(set) * kViews * stride;
        // External formats come from this Record's validation. Internal formats are fixed by Make.
        auto srv = [&](ID3D12Resource* r, DXGI_FORMAT format)
        {
            D3D12_SHADER_RESOURCE_VIEW_DESC v {};
            v.Format = format;
            v.ViewDimension = D3D12_SRV_DIMENSION_TEXTURE2D;
            v.Shader4ComponentMapping = D3D12_DEFAULT_SHADER_4_COMPONENT_MAPPING;
            v.Texture2D.MipLevels = 1;
            device->CreateShaderResourceView(r, &v, cpu);
            cpu.ptr += stride;
        };
        srv(f.colour, colourFmt);
        srv(result, ReadFormat(size.Format));
        srv(f.motion, motionFmt);
        // The three external resources above can rotate freely. Only our own textures
        // survive across visits to this retired slot, up to the next successful resize.
        if (bound[set] != direction)
        {
            for (int t : { LastIn, LastEdit, NextIn, Change })
                srv(textures[t].Get(), TextureFormat(t));
            D3D12_UNORDERED_ACCESS_VIEW_DESC u {};
            u.ViewDimension = D3D12_UAV_DIMENSION_TEXTURE2D;
            for (int t : { Output, NextEdit, NextIn, Change })
            {
                u.Format = TextureFormat(t);
                device->CreateUnorderedAccessView(textures[t].Get(), nullptr, &u, cpu);
                cpu.ptr += stride;
            }
            bound[set] = direction;
        }
        struct
        {
            UINT w, h, mvW, mvH;
            float mvScaleX, mvScaleY, jitterStepX, jitterStepY, alpha, preExposure;
            UINT history, pad;
        } k { w,
              h,
              mvW,
              mvH,
              f.motionScaleX * w / mvW,
              f.motionScaleY * h / mvH,
              jitterX - jx,
              jitterY - jy,
              1.f - .9f * std::clamp(strength, 0.f, 1.f),
              f.preExposure,
              continuous ? 1u : 0u,
              0u };
        static_assert(sizeof(k) == 12 * sizeof(UINT));
        const auto read = D3D12_RESOURCE_STATE_NON_PIXEL_SHADER_RESOURCE, write = D3D12_RESOURCE_STATE_UNORDERED_ACCESS;
        auto hh = heap.Get();
        c->SetDescriptorHeaps(1, &hh);
        c->SetComputeRootSignature(root.Get());
        c->SetComputeRootDescriptorTable(0, gpu);
        c->SetComputeRoot32BitConstants(1, 12, &k, 0);
        // Same eight transitions in the same order, grouped at the three dispatch boundaries.
        D3D12_RESOURCE_BARRIER transitions[4] {};
        for (auto& t : transitions)
            t.Type = D3D12_RESOURCE_BARRIER_TYPE_TRANSITION;
        transitions[0].Transition = { textures[NextIn].Get(), D3D12_RESOURCE_BARRIER_ALL_SUBRESOURCES, read, write };
        transitions[1].Transition = { textures[Change].Get(), D3D12_RESOURCE_BARRIER_ALL_SUBRESOURCES, read, write };
        transitions[2].Transition = { textures[Output].Get(), D3D12_RESOURCE_BARRIER_ALL_SUBRESOURCES, read, write };
        transitions[3].Transition = { textures[NextEdit].Get(), D3D12_RESOURCE_BARRIER_ALL_SUBRESOURCES, read, write };
        c->ResourceBarrier(2, transitions);
        c->SetPipelineState(prepare.Get());
        c->Dispatch((w + 7) / 8, (h + 7) / 8, 1);
        for (UINT i = 0; i < 2; ++i)
            std::swap(transitions[i].Transition.StateBefore, transitions[i].Transition.StateAfter);
        c->ResourceBarrier(4, transitions);
        c->SetPipelineState(filter.Get());
        c->Dispatch((static_cast<UINT>(size.Width) + 7) / 8, (size.Height + 7) / 8, 1);
        for (UINT i = 2; i < 4; ++i)
            std::swap(transitions[i].Transition.StateBefore, transitions[i].Transition.StateAfter);
        c->ResourceBarrier(2, transitions + 2);
        std::swap(textures[LastIn], textures[NextIn]);
        std::swap(textures[LastEdit], textures[NextEdit]);
        direction = 3 - direction;
    }

  public:
    // Any thread: the next Record starts without history.
    void Invalidate() { invalid = true; }
    // An idle period invalidates the previous edit immediately. Only retire resources after proof of completion.
    void Idle()
    {
        Invalidate();
        usedGhost = usedHistory503 = false;
        if ((!textures[Output] && !ghost.allocated()) || idle++ < kSets || !Ready(true))
            return;
        ghost.Retire();
        for (auto& r : textures)
            r.Reset();
    }
};
} // namespace AmdPreSr
