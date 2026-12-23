#pragma once
// Lemmylevni tone and colour match: the slider of the same name (old games: NR over the final image, SDR).
// What NR does to a colour ON AVERAGE in a region is measured, and only that is taken back. The correction is a
// function of the game's own surface colour, so whatever NR adds on top of that average (texture, lines, small shading)
// stays as it is. Where the correction would lower contrast NR gave a surface or a text, that share of it is dropped.
// Nothing is read from an earlier frame. CPU reference, limits and both exams: arastirma/renk/ton-esleme.
//
//   Measure  a quarter of the size: means of the frame and of NR's answer, the frame's second moment, NR's change
//   Across   a 15 cell tent across,
//   Down     and down: the surroundings' mean, and how far a pixel is a border between surfaces, not texture
//   Gather   per 64 pixel tile and brightness step: the linear relation of (frame - answer) to the surface colour
//   Whole    the same relation over the whole picture
//   Fit      each tile with its neighbours, leaning on the whole picture where it has few samples
//   Match    per pixel, ten reads
#include "AmdPreSr.h"
#ifdef LEMMY_GUARD_DXBC
#include "LemmyGuardDxbc.h"
#endif
#include <d3d12.h>
#include <d3dcompiler.h>
#include <wrl/client.h>
#include <algorithm>
#include <atomic>
#include <cstring>
#include <memory>
#include <stdexcept>
#include <string>
#include <utility>
namespace AmdPreSr
{
inline constexpr char ToneMatchShader[] =
    R"(
Texture2D<float4> A0:register(t0);Texture2D<float4> A1:register(t1);Texture2D<float4> A2:register(t2);Texture2D<float4> A3:register(t3);
Texture3D<float4> C0:register(t4);Texture3D<float4> C1:register(t5);Texture3D<float4> C2:register(t6);
RWTexture2D<float4> O0:register(u0);RWTexture2D<float4> O1:register(u1);
RWTexture3D<float4> P0:register(u2);RWTexture3D<float4> P1:register(u3);RWTexture3D<float4> P2:register(u4);
SamplerState linearClamp:register(s0);
// size: the picture; cells: ceil(size / 4); tiles: ceil(size / 64). late: the frame's alpha says whether it is verified.
cbuffer Params:register(b0){uint2 size,cells,tiles;float strength;uint late;}
static const float3 L=float3(.2126,.7152,.0722);
#define STEPS 10
[numthreads(8,8,1)]void Measure(uint3 id:SV_DispatchThreadID){
 if(any(id.xy>=cells))return;
 uint2 full0,full1;A0.GetDimensions(full0.x,full0.y);A1.GetDimensions(full1.x,full1.y);
 float3 f=0,a=0;float k=0,known=1;
 [unroll]for(uint i=0;i<4;++i){
  // The corner of four pixels: their exact mean. Past the picture its last row and column repeat.
  float2 at=min(float2(id.xy)*4+float2(i&1,i>>1)*2+1,float2(size)-.5);
  float4 x=A0.SampleLevel(linearClamp,at/float2(full0),0);
  f+=.25*x.rgb;k+=.25*dot(x.rgb-.5,x.rgb-.5);known=min(known,x.a);
  a+=.25*saturate(A1.SampleLevel(linearClamp,at/float2(full1),0).rgb);
 }
 if(late&&known<.5)f=a;
 float3 d=abs(f-a);
 O0[id.xy]=float4(f,k);O1[id.xy]=float4(a,max(d.r,max(d.g,d.b)));
}
[numthreads(8,8,1)]void Across(uint3 id:SV_DispatchThreadID){
 if(any(id.xy>=cells))return;
 float4 m=0;float2 n=0;
 [unroll]for(int i=-7;i<=7;++i){
  int3 p=int3(clamp(int(id.x)+i,0,int(cells.x)-1),id.y,0);
  float g=(8-abs(i))/64.;float4 x=A1.Load(p);
  m+=g*A0.Load(p);n+=g*float2(dot(x.rgb,L),x.a);
 }
 O0[id.xy]=m;O1[id.xy]=float4(n,0,0);
}
[numthreads(8,8,1)]void Down(uint3 id:SV_DispatchThreadID){
 if(any(id.xy>=cells))return;
 float4 m=0;float2 n=0;
 [unroll]for(int i=-7;i<=7;++i){
  int3 p=int3(id.x,clamp(int(id.y)+i,0,int(cells.y)-1),0);
  float g=(8-abs(i))/64.;
  m+=g*A0.Load(p);n+=g*A1.Load(p).xy;
 }
 // A spread above 40 codes around here is a border between surfaces, not texture.
 float v=max(m.a-dot(m.rgb-.5,m.rgb-.5),0)/(3*(40./255)*(40./255));
 O0[id.xy]=float4(m.rgb,v/(v+1));O1[id.xy]=float4(n,0,0);
}
// The brightness step a colour falls in, finer in the dark.
float Step(float y){return pow(saturate(y),.6)*(STEPS-1);}
groupshared float4 gZ[256],gD[256];
[numthreads(16,16,1)]void Gather(uint3 g:SV_GroupID,uint t:SV_GroupIndex,uint3 id:SV_DispatchThreadID){
 float4 z=0,d=0;
 if(all(id.xy<cells)){
  float3 f=A0.Load(int3(id.xy,0)).rgb;float4 m=A2.Load(int3(id.xy,0));
  float3 c=m.rgb+m.a*(f-m.rgb);float y=dot(c,L);
  z=float4(c.r-y,c.b-y,Step(y),1);d=float4(f-A1.Load(int3(id.xy,0)).rgb,0);
 }
 gZ[t]=z;gD[t]=d;
 GroupMemoryBarrierWithGroupSync();
 if(t<STEPS){
  float4 a=0,b=0,c=0,e=0;
  [loop]for(uint i=0;i<256;++i){
   float4 q=gZ[i];float3 r=gD[i].rgb;
   float n=q.w*saturate(1-abs(q.z-float(t)));
   a+=n*float4(1,q.x,q.y,q.x*q.x);b+=n*float4(q.x*q.y,q.y*q.y,r.rg);
   c+=n*float4(r.b,q.x*r);e+=n*float4(q.y*r,0);
  }
  uint2 p=uint2(g.x*STEPS+t,g.y*4);
  O0[p]=a;O0[p+uint2(0,1)]=b;O0[p+uint2(0,2)]=c;O0[p+uint2(0,3)]=e;
 }
}
// (S + diag(l0,l1,l1)) B = T + diag(l0,l1,l1) prior. Rows of B: constant, red and blue difference; columns: r g b.
float3x3 Solve(float4 a,float4 b,float4 c,float4 e,float3x3 prior,float l0,float l1){
 float n=a.x+l0,p=a.y,q=a.z,pp=a.w+l1,pq=b.x,qq=b.y+l1;
 float3 r0=float3(b.zw,c.x)+l0*prior[0],r1=c.yzw+l1*prior[1],r2=e.xyz+l1*prior[2];
 float i00=pp*qq-pq*pq,i01=q*pq-p*qq,i02=p*pq-q*pp,i11=n*qq-q*q,i12=p*q-n*pq,i22=n*pp-p*p;
 float k=1/(n*i00+p*i01+q*i02);
 return float3x3(k*(i00*r0+i01*r1+i02*r2),k*(i01*r0+i11*r1+i12*r2),k*(i02*r0+i12*r1+i22*r2));
}
groupshared float4 gS[40];
[numthreads(STEPS,1,1)]void Whole(uint t:SV_GroupIndex){
 float4 s[4]={(float4)0,(float4)0,(float4)0,(float4)0};
 [loop]for(uint i=0;i<tiles.x*tiles.y;++i){
  uint2 p=uint2((i%tiles.x)*STEPS+t,(i/tiles.x)*4);
  [unroll]for(uint k=0;k<4;++k)s[k]+=A0.Load(int3(p+uint2(0,k),0));
 }
 [unroll]for(uint u=0;u<4;++u)gS[t*4+u]=s[u];
 GroupMemoryBarrierWithGroupSync();
 float n=0;float3 mean=0;
 [unroll]for(uint j=0;j<STEPS;++j){
  float g=j==0||j==STEPS-1?1.5:2;
  n+=g*gS[j*4].x;mean+=g*float3(gS[j*4+1].zw,gS[j*4+2].x);
 }
 [unroll]for(uint v=0;v<4;++v){
  s[v]=.5*gS[t*4+v];
  if(t>0)s[v]+=.25*gS[(t-1)*4+v];
  if(t<STEPS-1)s[v]+=.25*gS[(t+1)*4+v];
 }
 float3x3 b=Solve(s[0],s[1],s[2],s[3],float3x3(mean/max(n,1),(float3)0,(float3)0),8,.08);
 O0[uint2(t,0)]=float4(b[0],0);O0[uint2(t,1)]=float4(b[1],0);O0[uint2(t,2)]=float4(b[2],0);
}
[numthreads(4,4,4)]void Fit(uint3 id:SV_DispatchThreadID){
 if(any(id.xy>=tiles)||id.z>=STEPS)return;
 float4 s[4]={(float4)0,(float4)0,(float4)0,(float4)0};
 [unroll]for(int j=-1;j<=1;++j)[unroll]for(int i=-1;i<=1;++i){
  int2 p=int2(id.xy)+int2(i,j);
  if(all(p>=0)&&all(p<int2(tiles))){
   float g=.25*(i==0?1:.5)*(j==0?1:.5);
   [unroll]for(uint k=0;k<4;++k)s[k]+=g*A0.Load(int3(p.x*STEPS+id.z,p.y*4+k,0));
  }
 }
 float3x3 prior=float3x3(A1.Load(int3(id.z,0,0)).rgb,A1.Load(int3(id.z,1,0)).rgb,A1.Load(int3(id.z,2,0)).rgb);
 float3x3 b=Solve(s[0],s[1],s[2],s[3],prior,60,.6);
 P0[id]=float4(b[0],0);P1[id]=float4(b[1],0);P2[id]=float4(b[2],0);
}
// The average shift back for a surface colour here.
float3 Shift(float3 c,float2 at){
 float y=dot(c,L);float3 p=float3(at,(Step(y)+.5)/STEPS);
 return C0.SampleLevel(linearClamp,p,0).rgb+(c.r-y)*C1.SampleLevel(linearClamp,p,0).rgb+(c.b-y)*C2.SampleLevel(linearClamp,p,0).rgb;
}
// The nearest value the FP16 target can hold: a store drops the rest on some hardware, and with it a whole 10 bit code.
float3 Near(float3 v){return asfloat((asuint(v)+0x1000u)&~0x1fffu);}
[numthreads(8,8,1)]void Match(uint3 id:SV_DispatchThreadID){
 if(any(id.xy>=size))return;
 float4 game=A0.Load(int3(id.xy,0)),src=A1.Load(int3(id.xy,0));
 [branch]if(late&&game.a<.5){O0[id.xy]=src;return;}
 float3 f=game.rgb,a=saturate(src.rgb);
 float2 at=(float2(id.xy)+.5)/4/float2(cells),tile=(float2(id.xy)+.5)/64/float2(tiles);
 float4 m=A2.SampleLevel(linearClamp,at,0);float2 n=A3.SampleLevel(linearClamp,at,0).xy;
 float3 z=m.rgb+m.a*(f-m.rgb);                       // the surface: its surroundings' mean, the pixel itself at a border
 float ay=dot(a,L),zy=dot(z,L),an=n.x+m.a*(ay-n.x),reach=1.5*n.y;
 float3 c=Shift(z,tile);
 c*=min(1,reach/(max(abs(c.r),max(abs(c.g),abs(c.b)))+.01/255)); // nothing where NR changed nothing
 float d=dot(c,L),even=clamp(dot(Shift(m.rgb,tile),L),-reach,reach),own=d-even;
 // The share that varies within the surroundings counts only where it adds to NR's local contrast.
 float x=saturate(.5+.5*(ay-n.x)*sign(own)/(6./255));
 float e=even+own*x*x*(3-2*x);
 // A surface passes the game's own level by at most 8 codes, and never ends far beyond the darker or the brighter of the two.
 e=clamp(e,min(zy-an,0)-8./255,max(zy-an,0)+8./255);
 e=clamp(e,min(.7*min(zy,an)-an,0),max((1-an)-.7*(1-max(zy,an)),0));
 // The game's black stays black; what is not black in the game does not stick to it.
 if(e<0){
  float v=ay+e,k=min(dot(f,L),6./255);
  if(v<k)v=k*exp((v-k)/max(k,.001/255));
  e=min(v,ay)-ay;
 }
 O0[id.xy]=float4(Near(saturate(a+strength*(c+e-d))),src.a);
}
)";

class ToneMatch
{
    using Resource = Microsoft::WRL::ComPtr<ID3D12Resource>;
    static constexpr UINT kSets = 8, kPasses = 7, kSrvs = 7, kUavs = 5, kViews = kSrvs + kUavs, kSteps = 10;
    static constexpr D3D12_RESOURCE_STATES kRead =
        D3D12_RESOURCE_STATE_NON_PIXEL_SHADER_RESOURCE | D3D12_RESOURCE_STATE_PIXEL_SHADER_RESOURCE;
    enum Pass : UINT
    {
        Measure,
        Across,
        Down,
        Gather,
        Whole,
        Fit,
        Match
    };
    struct Programs
    {
        Microsoft::WRL::ComPtr<ID3D12RootSignature> root;
        Microsoft::WRL::ComPtr<ID3D12PipelineState> pass[kPasses];
    };

    Microsoft::WRL::ComPtr<ID3D12Device> device;
    Programs programs;
    Microsoft::WRL::ComPtr<ID3D12DescriptorHeap> heap;
    // Quarter size: frame, answer, both across, surface (mean and alpha), level (NR's mean, how much it changed).
    Resource frameCells, answerCells, frameAcross, answerAcross, surface, level;
    Resource sums, whole, shift[3], output;
    // Views of the textures above are written once per set. Only the two passes that read the game's frame and NR's
    // answer get theirs every frame.
    UINT64 generation = 1, setGeneration[kSets] {};
    UINT width = 0, height = 0, set = 0, idle = 0;
    D3D12_CPU_DESCRIPTOR_HANDLE lateSlot[2] {};
    bool failed = false;
    std::string error;

    static void Check(HRESULT hr)
    {
        if (FAILED(hr))
            throw std::runtime_error("Lemmylevni tone match D3D12 error " + std::to_string((UINT) hr));
    }
    // Part 0 is the root signature, the passes follow in order.
    static void Make(ID3D12Device* d, Programs& p, UINT part)
    {
        if (part == 0)
        {
            const D3D12_DESCRIPTOR_RANGE ranges[2] = { { D3D12_DESCRIPTOR_RANGE_TYPE_SRV, kSrvs, 0, 0, 0 },
                                                       { D3D12_DESCRIPTOR_RANGE_TYPE_UAV, kUavs, 0, 0, kSrvs } };
            D3D12_ROOT_PARAMETER params[2] {};
            params[0].ParameterType = D3D12_ROOT_PARAMETER_TYPE_DESCRIPTOR_TABLE;
            params[0].DescriptorTable = { 2, ranges };
            params[1].ParameterType = D3D12_ROOT_PARAMETER_TYPE_32BIT_CONSTANTS;
            params[1].Constants = { 0, 0, 8 };
            D3D12_STATIC_SAMPLER_DESC sampler {};
            sampler.Filter = D3D12_FILTER_MIN_MAG_MIP_LINEAR;
            sampler.AddressU = sampler.AddressV = sampler.AddressW = D3D12_TEXTURE_ADDRESS_MODE_CLAMP;
            sampler.ComparisonFunc = D3D12_COMPARISON_FUNC_NEVER;
            sampler.MaxLOD = D3D12_FLOAT32_MAX;
            D3D12_ROOT_SIGNATURE_DESC rd {};
            rd.NumParameters = 2;
            rd.pParameters = params;
            rd.NumStaticSamplers = 1;
            rd.pStaticSamplers = &sampler;
            Microsoft::WRL::ComPtr<ID3DBlob> b, e;
            Check(D3D12SerializeRootSignature(&rd, D3D_ROOT_SIGNATURE_VERSION_1, &b, &e));
            Check(d->CreateRootSignature(0, b->GetBufferPointer(), b->GetBufferSize(), IID_PPV_ARGS(&p.root)));
            return;
        }
        D3D12_COMPUTE_PIPELINE_STATE_DESC pd {};
        pd.pRootSignature = p.root.Get();
#ifdef LEMMY_GUARD_DXBC
        const auto use = [&](const auto& code) { pd.CS = { code, sizeof(code) }; };
        switch (part - 1)
        {
        case Measure:
            use(LemmyGuardDxbc::ToneMeasure);
            break;
        case Across:
            use(LemmyGuardDxbc::ToneAcross);
            break;
        case Down:
            use(LemmyGuardDxbc::ToneDown);
            break;
        case Gather:
            use(LemmyGuardDxbc::ToneGather);
            break;
        case Whole:
            use(LemmyGuardDxbc::ToneWhole);
            break;
        case Fit:
            use(LemmyGuardDxbc::ToneFit);
            break;
        default:
            use(LemmyGuardDxbc::ToneMatch);
            break;
        }
#endif
#if !defined(LEMMY_GUARD_DXBC) || defined(LEMMY_VERIFY_GUARD_DXBC)
        static constexpr const char* entries[kPasses] = {
            "Measure", "Across", "Down", "Gather", "Whole", "Fit", "Match"
        };
        const char* entry = entries[part - 1];
        const auto name = std::string("Lemmylevni tone match: ") + entry;
        Microsoft::WRL::ComPtr<ID3DBlob> b, e;
        if (FAILED(D3DCompile(ToneMatchShader, sizeof(ToneMatchShader), name.c_str(), nullptr, nullptr, entry, "cs_5_0",
                              0, 0, &b, &e)))
            throw std::runtime_error(name + ": " + (e ? static_cast<const char*>(e->GetBufferPointer()) : "error"));
#ifdef LEMMY_GUARD_DXBC
        if (pd.CS.BytecodeLength != b->GetBufferSize() ||
            std::memcmp(pd.CS.pShaderBytecode, b->GetBufferPointer(), b->GetBufferSize()) != 0)
            throw std::runtime_error("Guard bytecode differs: " + name);
#else
        pd.CS = { b->GetBufferPointer(), b->GetBufferSize() };
#endif
#endif
        Check(d->CreateComputePipelineState(&pd, IID_PPV_ARGS(&p.pass[part - 1])));
    }
#ifdef LEMMY_GUARD_DXBC
  public:
    // The worker fills its own programs in order and publishes how many are finished. Nothing else crosses threads.
    struct Preparation
    {
        Microsoft::WRL::ComPtr<ID3D12Device> device;
        Programs programs;
        std::atomic<UINT> made { 0 };
        std::atomic<bool> stop { false };
        const ULONGLONG start = GetTickCount64();
        // A time budget for starting new work. A driver call already in progress cannot be interrupted.
        bool Open() const { return !stop.load(std::memory_order_acquire) && GetTickCount64() - start < 64; }
        void Run()
        {
            for (UINT part = 0; part <= kPasses && Open(); ++part)
            {
                Make(device.Get(), programs, part);
                made.store(part + 1, std::memory_order_release);
            }
        }
    };

  private:
    std::shared_ptr<Preparation> pending;
#endif
    void Build()
    {
        UINT ready = 0;
#ifdef LEMMY_GUARD_DXBC
        if (const auto job = std::move(pending))
        {
            job->stop.store(true, std::memory_order_release);
            // Copy only published parts: the worker may still be inside the call for the next one.
            ready = job->made.load(std::memory_order_acquire);
            if (ready)
                programs.root = job->programs.root;
            for (UINT i = 1; i < ready; ++i)
                programs.pass[i - 1] = job->programs.pass[i - 1];
        }
#endif
        for (UINT part = ready; part <= kPasses; ++part)
            Make(device.Get(), programs, part);
        D3D12_DESCRIPTOR_HEAP_DESC hd {};
        hd.Type = D3D12_DESCRIPTOR_HEAP_TYPE_CBV_SRV_UAV;
        hd.NumDescriptors = kSets * kPasses * kViews;
        hd.Flags = D3D12_DESCRIPTOR_HEAP_FLAG_SHADER_VISIBLE;
        Check(device->CreateDescriptorHeap(&hd, IID_PPV_ARGS(&heap)));
        ++generation;
    }
    Resource Texture(UINT w, UINT h, UINT slices, DXGI_FORMAT f)
    {
        D3D12_HEAP_PROPERTIES hp {};
        hp.Type = D3D12_HEAP_TYPE_DEFAULT;
        D3D12_RESOURCE_DESC rd {};
        rd.Dimension = slices ? D3D12_RESOURCE_DIMENSION_TEXTURE3D : D3D12_RESOURCE_DIMENSION_TEXTURE2D;
        rd.Width = w;
        rd.Height = h;
        rd.DepthOrArraySize = UINT16(slices ? slices : 1);
        rd.MipLevels = 1;
        rd.Format = f;
        rd.SampleDesc.Count = 1;
        rd.Flags = D3D12_RESOURCE_FLAG_ALLOW_UNORDERED_ACCESS;
        Resource r;
        Check(device->CreateCommittedResource(&hp, D3D12_HEAP_FLAG_NONE, &rd, kRead, nullptr, IID_PPV_ARGS(&r)));
        return r;
    }
    void Release()
    {
        const auto drop = [](auto&... textures) { (textures.Reset(), ...); };
        drop(frameCells, answerCells, frameAcross, answerAcross, surface, level, sums, whole, shift[0], shift[1],
             shift[2], output);
        width = height = 0;
        ++generation;
    }
    // The caller has already waited for the preceding submission.
    void Size(UINT w, UINT h)
    {
        if (output && width == w && height == h)
            return;
        Release();
        const UINT cw = (w + 3) / 4, ch = (h + 3) / 4, tx = (w + 63) / 64, ty = (h + 63) / 64;
        constexpr auto four = DXGI_FORMAT_R16G16B16A16_FLOAT, two = DXGI_FORMAT_R16G16_FLOAT,
                       exact = DXGI_FORMAT_R32G32B32A32_FLOAT;
        frameCells = Texture(cw, ch, 0, four);
        answerCells = Texture(cw, ch, 0, four);
        frameAcross = Texture(cw, ch, 0, four);
        answerAcross = Texture(cw, ch, 0, two);
        surface = Texture(cw, ch, 0, four);
        level = Texture(cw, ch, 0, two);
        sums = Texture(tx * kSteps, ty * 4, 0, exact);
        whole = Texture(kSteps, 3, 0, exact);
        for (auto& t : shift)
            t = Texture(tx, ty, kSteps, four);
        output = Texture(w, h, 0, four);
        width = w;
        height = h;
    }
    struct Binding
    {
        ID3D12Resource* srv[kSrvs];
        ID3D12Resource* uav[kUavs];
    };
    Binding Bind(UINT pass, ID3D12Resource* frame, ID3D12Resource* answer) const
    {
        switch (pass)
        {
        case Measure:
            return { { frame, answer }, { frameCells.Get(), answerCells.Get() } };
        case Across:
            return { { frameCells.Get(), answerCells.Get() }, { frameAcross.Get(), answerAcross.Get() } };
        case Down:
            return { { frameAcross.Get(), answerAcross.Get() }, { surface.Get(), level.Get() } };
        case Gather:
            return { { frameCells.Get(), answerCells.Get(), surface.Get() }, { sums.Get() } };
        case Whole:
            return { { sums.Get() }, { whole.Get() } };
        case Fit:
            return { { sums.Get(), whole.Get() },
                     { nullptr, nullptr, shift[0].Get(), shift[1].Get(), shift[2].Get() } };
        default:
            return { { frame, answer, surface.Get(), level.Get(), shift[0].Get(), shift[1].Get(), shift[2].Get() },
                     { output.Get() } };
        }
    }
    void Srv(D3D12_CPU_DESCRIPTOR_HANDLE at, ID3D12Resource* r, bool volume, UINT mapping)
    {
        D3D12_SHADER_RESOURCE_VIEW_DESC v {};
        v.Format = r ? ReadFormat(r->GetDesc().Format) : DXGI_FORMAT_R16G16B16A16_FLOAT;
        v.Shader4ComponentMapping = mapping;
        if (volume)
        {
            v.ViewDimension = D3D12_SRV_DIMENSION_TEXTURE3D;
            v.Texture3D.MipLevels = 1;
        }
        else
        {
            v.ViewDimension = D3D12_SRV_DIMENSION_TEXTURE2D;
            v.Texture2D.MipLevels = 1;
        }
        device->CreateShaderResourceView(r, &v, at);
    }
    void Uav(D3D12_CPU_DESCRIPTOR_HANDLE at, ID3D12Resource* r, bool volume)
    {
        D3D12_UNORDERED_ACCESS_VIEW_DESC v {};
        v.Format = r ? r->GetDesc().Format : DXGI_FORMAT_R16G16B16A16_FLOAT;
        if (volume)
        {
            v.ViewDimension = D3D12_UAV_DIMENSION_TEXTURE3D;
            v.Texture3D.WSize = UINT(-1);
        }
        else
            v.ViewDimension = D3D12_UAV_DIMENSION_TEXTURE2D;
        device->CreateUnorderedAccessView(r, nullptr, &v, at);
    }
    static void Move(ID3D12GraphicsCommandList* c, const Binding& b, D3D12_RESOURCE_STATES from,
                     D3D12_RESOURCE_STATES to)
    {
        D3D12_RESOURCE_BARRIER v[kUavs] {};
        UINT n = 0;
        for (auto* r : b.uav)
            if (r)
            {
                v[n].Type = D3D12_RESOURCE_BARRIER_TYPE_TRANSITION;
                v[n++].Transition = { r, D3D12_RESOURCE_BARRIER_ALL_SUBRESOURCES, from, to };
            }
        c->ResourceBarrier(n, v);
    }

  public:
    explicit ToneMatch(ID3D12Device* d) : device(d) {}
#ifdef LEMMY_GUARD_DXBC
    ~ToneMatch()
    {
        if (pending)
            pending->stop.store(true, std::memory_order_release);
    }
    // Work for the caller to run on a worker thread, or nothing. If it never runs, Build makes everything itself.
    std::shared_ptr<Preparation> Reserve()
    {
        if (!device || heap || pending || failed)
            return {};
        pending = std::make_shared<Preparation>();
        pending->device = device;
        return pending;
    }
#endif
    // Records the match over NR's answer and returns an FP16 texture of the frame's size in both shader-read states, or
    // the answer itself when there is nothing to do or it cannot run. frame and answer are in a shader-read state.
    // Everything that can fail comes before the first command. A failure is kept: never retried every frame.
    // late: the game's frame of this answer is only known after the list is closed (RebindFrame).
    ID3D12Resource* Record(ID3D12GraphicsCommandList* c, ID3D12Resource* frame, ID3D12Resource* answer, UINT w, UINT h,
                           float strength, bool late)
    {
        lateSlot[0] = lateSlot[1] = {};
        if (failed || !(strength > 0) || !w || !h)
        {
            Idle();
            return answer;
        }
        try
        {
            if (!heap)
                Build();
            Size(w, h);
        }
        catch (const std::exception& e)
        {
            error = e.what();
            failed = true;
        }
        catch (...)
        {
            error = "unknown error";
            failed = true;
        }
        if (failed)
        {
            Release();
            return answer;
        }
        const UINT stride = device->GetDescriptorHandleIncrementSize(D3D12_DESCRIPTOR_HEAP_TYPE_CBV_SRV_UAV);
        const auto at = [&](UINT pass, UINT view)
        {
            auto p = heap->GetCPUDescriptorHandleForHeapStart();
            p.ptr += SIZE_T((set * kPasses + pass) * kViews + view) * stride;
            return p;
        };
        const bool all = setGeneration[set] != generation;
        setGeneration[set] = generation;
        const UINT pending0 =
            D3D12_ENCODE_SHADER_4_COMPONENT_MAPPING(0, 1, 2, D3D12_SHADER_COMPONENT_MAPPING_FORCE_VALUE_0);
        for (UINT pass = 0; pass < kPasses; ++pass)
        {
            const bool ends = pass == Measure || pass == Match;
            if (!all && !ends)
                continue;
            const Binding b = Bind(pass, frame, answer);
            for (UINT i = 0; i < (all ? kSrvs : 2u); ++i)
                Srv(at(pass, i), b.srv[i], i >= 4,
                    late && ends && i == 0 ? pending0 : D3D12_DEFAULT_SHADER_4_COMPONENT_MAPPING);
            for (UINT i = 0; all && i < kUavs; ++i)
                Uav(at(pass, kSrvs + i), b.uav[i], i >= 2);
        }
        if (late)
        {
            lateSlot[0] = at(Measure, 0);
            lateSlot[1] = at(Match, 0);
        }
        const UINT cw = (w + 3) / 4, ch = (h + 3) / 4, tx = (w + 63) / 64, ty = (h + 63) / 64;
        const struct
        {
            UINT w, h, cw, ch, tx, ty;
            float strength;
            UINT late;
        } k { w, h, cw, ch, tx, ty, std::min(strength, 1.f), late ? 1u : 0u };
        static_assert(sizeof(k) == 8 * sizeof(UINT));
        ID3D12DescriptorHeap* heaps[] = { heap.Get() };
        c->SetDescriptorHeaps(1, heaps);
        c->SetComputeRootSignature(programs.root.Get());
        c->SetComputeRoot32BitConstants(1, 8, &k, 0);
        const auto run = [&](UINT pass, UINT x, UINT y, UINT z)
        {
            const Binding b = Bind(pass, frame, answer);
            auto table = heap->GetGPUDescriptorHandleForHeapStart();
            table.ptr += UINT64((set * kPasses + pass) * kViews) * stride;
            Move(c, b, kRead, D3D12_RESOURCE_STATE_UNORDERED_ACCESS);
            c->SetComputeRootDescriptorTable(0, table);
            c->SetPipelineState(programs.pass[pass].Get());
            c->Dispatch(x, y, z);
            Move(c, b, D3D12_RESOURCE_STATE_UNORDERED_ACCESS, kRead);
        };
        run(Measure, (cw + 7) / 8, (ch + 7) / 8, 1);
        run(Across, (cw + 7) / 8, (ch + 7) / 8, 1);
        run(Down, (cw + 7) / 8, (ch + 7) / 8, 1);
        run(Gather, tx, ty, 1);
        run(Whole, 1, 1, 1);
        run(Fit, (tx + 3) / 4, (ty + 3) / 4, (kSteps + 3) / 4);
        run(Match, (w + 7) / 8, (h + 7) / 8, 1);
        set = (set + 1) % kSets;
        idle = 0;
        return output.Get();
    }
    // Root signature 1.0 views are volatile. Only the frame's two views in the unsubmitted list may change: alpha 1
    // marks the verified frame, 0 (as recorded) leaves NR's answer as it is.
    void RebindFrame(ID3D12Resource* source) noexcept
    {
        for (auto& slot : lateSlot)
        {
            if (slot.ptr && source)
                Srv(slot, source, false,
                    D3D12_ENCODE_SHADER_4_COMPONENT_MAPPING(0, 1, 2, D3D12_SHADER_COMPONENT_MAPPING_FORCE_VALUE_1));
            slot = {};
        }
    }
    // Only after the previous GPU submission has finished. Keep short interruptions cheap.
    void Idle()
    {
        lateSlot[0] = lateSlot[1] = {};
        if (output && ++idle > kSets)
            Release();
    }
    bool Failed() const { return failed; }
    const std::string& Error() const { return error; }
};
} // namespace AmdPreSr
