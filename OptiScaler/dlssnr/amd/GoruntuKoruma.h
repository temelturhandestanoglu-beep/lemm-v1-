#pragma once
// Lemmylevni 2.1: NR without upscaling's image guard, after the runtime (and the stabilizer) and before the compose.
// Every part is off by default; with all of them off Record records nothing and returns the result itself, so the
// frame is bit for bit what it was before. CPU reference and its test: arastirma/renk/koruma_ref.py, koruma_test.py.
//
// 1. Colour fidelity (Renk sadakati): OKLab means of the game's frame and NR's answer over 16x16 blocks; the answer's
//    coarse L (tone, black level) and a,b (colour) are pulled back to the frame's, the block difference enlarged to
//    the pixel edge-aware (joint bilateral on the frame's L). NR's fine detail stays.
// 2. HUD guard: while most of the frame changes (the camera moves), a pixel on an edge that does not change is the
//    HUD's (flat areas stay the same in motion too, so they do not count); the mask builds up over 8 such frames,
//    drops at once when the pixel changes, is held while the camera rests, and is widened by a pixel. There the
//    game's own pixel is put back.
// 3. Dither: before the compose rounds to the backbuffer's 8 or 10 bits, +-0.5 step of interleaved gradient noise,
//    so NR's smooth gradients do not band.
// 4. Frame pairs (the capture build): with the named event Local\Lemmylevni-KareKaydi set (proxy_kayit's Scroll
//    Lock), the next kDumpFrames frames are written as PNG: the game's frame, NR's answer and what goes on screen.
#include "AmdPreSr.h"
#include <d3d12.h>
#include <d3dcompiler.h>
#include <wincodec.h>
#include <wrl/client.h>
#include <algorithm>
#include <atomic>
#include <chrono>
#include <cmath>
#include <cstdio>
#include <cstring>
#include <filesystem>
#include <memory>
#include <mutex>
#include <stdexcept>
#include <string>
#include <thread>
#include <vector>
#pragma comment(lib, "windowscodecs.lib")
#ifndef LOG_INFO
#define LOG_INFO(...) ((void) 0)
#endif
namespace AmdPreSr
{
// t0 frame, t1 NR's answer, t2 the previous frame, t3/t4 block means (frame, answer), t5 previous HUD mask,
// t6 the frame's share of changed blocks. u0/u1 block means, u2 share, u3 output, u4 next mask, u5 next previous
// frame, u6 copy of NR's answer (frame pairs only).
inline constexpr char GoruntuKorumaShader[] = R"(
Texture2D<float4> frame:register(t0);Texture2D<float4> answer:register(t1);Texture2D<float4> previous:register(t2);
Texture2D<float4> blockFrame:register(t3);Texture2D<float4> blockAnswer:register(t4);Texture2D<float> maskIn:register(t5);
Texture2D<float> share:register(t6);
Texture2D<float4> historyIn:register(t7);
RWTexture2D<float4> historyOut:register(u7);
RWTexture2D<float4> blockFrameW:register(u0);RWTexture2D<float4> blockAnswerW:register(u1);RWTexture2D<float> shareW:register(u2);
RWTexture2D<float4> output:register(u3);RWTexture2D<float> maskOut:register(u4);RWTexture2D<float4> previousW:register(u5);
RWTexture2D<float4> answerCopy:register(u6);
cbuffer Params:register(b0){uint w,h,bw,bh;float tone,colour,hud,sigma;uint flags,frameIndex,blockSize,pad1;}
float3 S2L(float3 c){c=saturate(c);return c<=.04045?c/12.92:pow((c+.055)/1.055,2.4);}
float3 L2S(float3 c){c=saturate(c);return c<=.0031308?c*12.92:1.055*pow(c,1/2.4)-.055;}
float Cbrt(float x){return x<0?-pow(-x,1./3):pow(x,1./3);}
float3 Lab(float3 c){
 float l=.4122214708*c.r+.5363325363*c.g+.0514459929*c.b,m=.2119034982*c.r+.6806995451*c.g+.1073969566*c.b,
  s=.0883024619*c.r+.2817188376*c.g+.6299787005*c.b;
 l=Cbrt(max(l,0));m=Cbrt(max(m,0));s=Cbrt(max(s,0));
 return float3(.2104542553*l+.7936177850*m-.0040720468*s,1.9779984951*l-2.4285922050*m+.4505937099*s,
  .0259040371*l+.7827717662*m-.8086757660*s);}
float3 Unlab(float3 c){
 float l=c.x+.3963377774*c.y+.2158037573*c.z,m=c.x-.1055613458*c.y-.0638541728*c.z,s=c.x-.0894841775*c.y-1.2914855480*c.z;
 l*=l*l;m*=m*m;s*=s*s;
 return float3(4.0767416621*l-3.3077115913*m+.2309699292*s,-1.2684380046*l+2.6097574011*m-.3413193965*s,
  -.0041960863*l-.7034186147*m+1.7076147010*s);}
bool Changed(uint2 p){return any(abs(frame.Load(int3(p,0)).rgb-previous.Load(int3(p,0)).rgb)>=.5/255);}
groupshared float4 gF[256];groupshared float4 gA[256];
void Reduce(uint3 g,uint t,uint3 id,uint halfCount){
 bool inside=id.x<w&&id.y<h;
 gF[t]=inside?float4(Lab(S2L(frame.Load(int3(id.xy,0)).rgb)),Changed(id.xy)?1:0):0;
 gA[t]=inside?float4(Lab(S2L(answer.Load(int3(id.xy,0)).rgb)),1):0;
 GroupMemoryBarrierWithGroupSync();
 [unroll]for(uint s=halfCount;s>0;s>>=1){if(t<s){gF[t]+=gF[t+s];gA[t]+=gA[t+s];}GroupMemoryBarrierWithGroupSync();}
 if(t==0){float n=max(gA[0].w,1);blockFrameW[g.xy]=gF[0]/n;blockAnswerW[g.xy]=float4(gA[0].xyz/n,n);}
}
[numthreads(16,16,1)]void Blocks(uint3 g:SV_GroupID,uint t:SV_GroupIndex,uint3 id:SV_DispatchThreadID){Reduce(g,t,id,128);}
[numthreads(8,8,1)]void Blocks8(uint3 g:SV_GroupID,uint t:SV_GroupIndex,uint3 id:SV_DispatchThreadID){Reduce(g,t,id,32);}
groupshared float gS[256];
[numthreads(16,16,1)]void Share(uint t:SV_GroupIndex){
 float s=0;for(uint i=t;i<bw*bh;i+=256){uint2 b=uint2(i%bw,i/bw);s+=blockFrame.Load(int3(b,0)).w>.25?1:0;}
 gS[t]=s;GroupMemoryBarrierWithGroupSync();
 [unroll]for(uint k=128;k>0;k>>=1){if(t<k)gS[t]+=gS[t+k];GroupMemoryBarrierWithGroupSync();}
 if(t==0)shareW[uint2(0,0)]=gS[0]/max(bw*bh,1);
}
[numthreads(8,8,1)]void Apply(uint3 id:SV_DispatchThreadID){
 if(id.x>=w||id.y>=h)return;
 float4 a=answer.Load(int3(id.xy,0));float3 f=frame.Load(int3(id.xy,0)).rgb;
 if(flags&16)answerCopy[id.xy]=a;
 float3 lf=S2L(f),la=S2L(a.rgb),res=la;
 if(flags&1){
  float3 Lf=Lab(lf),La=Lab(la);
  float2 b=(float2(id.xy)+.5)/blockSize-.5;int2 b0=int2(floor(b));float2 tt=b-b0;
  float3 d=0;float ws=0;
  [unroll]for(int j=0;j<2;++j)[unroll]for(int i=0;i<2;++i){
   int2 q=clamp(b0+int2(i,j),0,int2(bw-1,bh-1));float4 bf=blockFrame.Load(int3(q,0));
   float wgt=(i?tt.x:1-tt.x)*(j?tt.y:1-tt.y)*(exp(-(Lf.x-bf.x)*(Lf.x-bf.x)/(2*sigma*sigma))+1e-3);
   d+=wgt*(bf.xyz-blockAnswer.Load(int3(q,0)).xyz);ws+=wgt;}
  d/=max(ws,1e-6);
  res=max(Unlab(La+d*float3(tone,colour,colour)),0);
 }
 if(flags&4){
  float m=maskIn.Load(int3(id.xy,0));
  bool moving=share.Load(int3(0,0,0))>.3;
  if(flags&8)m=0;
  else if(Changed(id.xy))m=0;
  else if(moving){
   // Only a still pixel on an edge counts: flat areas (sky, a plain wall) stay the same between frames as well.
   float e=0;int2 p=int2(id.xy);
   [unroll]for(int k=0;k<4;++k){int2 o=k==0?int2(1,0):k==1?int2(-1,0):k==2?int2(0,1):int2(0,-1);
    float3 n=frame.Load(int3(clamp(p+o,0,int2(w-1,h-1)),0)).rgb;e=max(e,max(abs(n.r-f.r),max(abs(n.g-f.g),abs(n.b-f.b))));}
   m=e>=5.5/255?min(m+.125,1):m;}
  maskOut[id.xy]=m;
  float wide=m;
  if(!(flags&8)&&!Changed(id.xy))[unroll]for(int j=-1;j<=1;++j)[unroll]for(int i=-1;i<=1;++i)
   wide=max(wide,maskIn.Load(int3(clamp(int2(id.xy)+int2(i,j),0,int2(w-1,h-1)),0)));
  res=lerp(res,lf,hud*smoothstep(.5,1,wide));
  previousW[id.xy]=float4(f,1);
 }
 float3 e=L2S(res);
 // SDR only. Preserve small residuals. Limit the total spatial correction to two codes.
 if(flags&192){
  float3 luma=float3(.2126,.7152,.0722);
  float y=dot(f,luma),z=dot(e,luma);
  // Use the same source range for both gates. Do not flatten dark texture.
  float lo=y,hi=y;
  [unroll]for(int j=-2;j<=2;++j)[unroll]for(int i=-2;i<=2;++i){
   int2 q=clamp(int2(id.xy)+int2(i,j),0,int2(w-1,h-1));
   float v=dot(frame.Load(int3(q,0)).rgb,luma);lo=min(lo,v);hi=max(hi,v);
  }
  float correction=0;
  if(flags&64){
   float drift=y-z;
   float weight=(1-smoothstep(.055,.18,y))*(1-smoothstep(.035,.08,hi-lo));
   correction=weight*clamp(drift-clamp(drift,-1./255,1./255),-2./255,2./255);
  }
  if(flags&128){
   float excess=z-clamp(z,lo-3./255,hi+3./255);
   correction-=smoothstep(.08,.20,hi-lo)*clamp(excess*.5,-.5/255,.5/255);
  }
  e=saturate(e+clamp(correction,-2./255,2./255));
 }
#ifdef LEMMY_SCENE_SDR
 // Require a coherent low-frequency shift in the current pair. No temporal feedback.
 if(flags&1536){
  const float3 luma=float3(.2126,.7152,.0722);
  float3 avgF=0,avgA=0,lo=f,hi=f;
  [unroll]for(int j=-1;j<=1;++j)[unroll]for(int i=-1;i<=1;++i){
   int2 q=clamp(int2(id.xy)+int2(i,j),0,int2(w-1,h-1));
   float3 u=frame.Load(int3(q,0)).rgb;
   float3 v=answer.Load(int3(q,0)).rgb;
   avgF+=u;avgA+=v;lo=min(lo,u);hi=max(hi,u);
  }
  avgF/=9;avgA/=9;
  float3 span=hi-lo;
  float uniformity=1-smoothstep(12./255,36./255,max(span.r,max(span.g,span.b)));
  float y=dot(f,luma),z=dot(e,luma);
  float drift=dot(avgF-avgA,luma),delta=y-z;
  // Do not undo detail that differs from the neighborhood, or overshoot after older guards.
  float support=uniformity*(1-smoothstep(2./255,7./255,abs(dot(f-a.rgb,luma)-drift)));
  float cap=0;
  // A clipped black plateau must not get darker as the actual game ramp rises.
  if(flags&512)cap=(1-smoothstep(18./255,60./255,min(y,z+18./255)))*5./255;
  if((flags&1024)&&delta>0)cap+=smoothstep(155./255,210./255,y)*10./255;
  float stepY=sign(delta)*min(min(abs(delta),max(0,sign(delta)*drift-.5/255))*.72,cap)*support;
  float down=min(e.r,min(e.g,e.b)),up=1-max(e.r,max(e.g,e.b));
  float shift=clamp(stepY,-down,up);
  // A single rounded offset keeps RGB together even at half-precision rounding boundaries.
  bool finalRGB=!(flags&258);
  e=saturate(e+(finalRGB ? round(shift*255.)/255. : shift));
  if(flags&1024){
   // Recover only lost chroma in the same hue direction. Limit the vector as a whole to fit RGB.
   float3 src=f-y,now=e-dot(e,luma);
   float3 localF=avgF-dot(avgF,luma),localA=avgA-dot(avgA,luma);
   float loss=min(length(src)-length(now),length(localF)-length(localA));
   float agree=dot(src,now)/max(length(src)*length(now),1e-6);
   float gain=uniformity*smoothstep(.88,.98,agree)*smoothstep(18./255,48./255,y);
   float3 d=now/max(length(now),1e-5)*(min(7./255,.55*max(0,loss-1./255))*gain);
   float3 room=max(0,lerp(e,1-e,step(0,d)))/max(abs(d),1e-6);
   float3 moveRGB=d*min(1,min(room.x,min(room.y,room.z)));
   float3 desired=saturate(e+moveRGB)*255;
   // The nearest RGB8 triplet can move Y even for a zero-luma edit. Pick among the
   // enclosing lattice points. Leave quantization to the later pass with history or dither.
   [branch] if(finalRGB && dot(moveRGB,moveRGB)>.25/(255.*255.)){
    float targetY=dot(round(e*255),luma);
    targetY+=clamp(y*255-targetY,-.28,.28);
    float3 best=0;float cost=1e6;
    [unroll]for(uint k=0;k<8;k++){
     float3 q=lerp(floor(desired),ceil(desired),float3(k&1,(k>>1)&1,(k>>2)&1));
     float3 dist=q-desired;
     float score=abs(dot(q,luma)-targetY)+.04*dot(dist,dist);
     if(score<cost){best=q;cost=score;}
    }
    float3 prior=round(e*255.);
    float3 c0=prior-dot(prior,luma)-src*255.;
    float3 c1=best-dot(best,luma)-src*255.;
    if(dot(c1,c1)<=dot(c0,c0) && abs(dot(best,luma)-y*255.)<=abs(dot(prior,luma)-y*255.)+.1)
     e=best/255.;
   }else if(!finalRGB)e=desired/255.;
  }
 }
#endif
 // Filter only unchanged neighborhoods. Never feed dither into the next frame.
 if(flags&256){
  if(!(flags&8)){
   bool still=true;
   [unroll]for(int j=-2;j<=2;++j)[unroll]for(int i=-2;i<=2;++i){
    int2 q=clamp(int2(id.xy)+int2(i,j),0,int2(w-1,h-1));
    still=still&&!Changed(q);
   }
   if(still)e+=.85*clamp(historyIn.Load(int3(id.xy,0)).rgb-e,-4./255,4./255);
  }
  historyOut[id.xy]=float4(e,1);
 }
 if(flags&2){
  float n=frac(52.9829189*frac(.06711056*id.x+.00583715*id.y));
  e+=(n-.5)/((flags&32)?1023.:255.);
 }
 output[id.xy]=float4(e,a.a);
}
)";

class GoruntuKoruma
{
    using Resource = Microsoft::WRL::ComPtr<ID3D12Resource>;
    static constexpr UINT kSets = 8, kViews = 16;

  public:
    static constexpr UINT kDumpFrames = 4;
    struct Settings
    {
        float tone = 0, colour = 0, hud = 0;
        bool dither = false, temporal = false, shadow = false, halo = false, fine = false;
        bool adaptiveBlack = false, lightColour = false;
        bool Scene() const { return adaptiveBlack || lightColour; }
        bool Any() const
        {
            return tone > 0 || colour > 0 || hud > 0 || dither || temporal || shadow || halo || Scene();
        }
    };

  private:
    Microsoft::WRL::ComPtr<ID3D12Device> device;
    Microsoft::WRL::ComPtr<ID3D12RootSignature> root;
    Microsoft::WRL::ComPtr<ID3D12PipelineState> blocks, blocks8, shares, apply, sceneApply;
    Microsoft::WRL::ComPtr<ID3D12DescriptorHeap> heap;
    Resource blockFrame, blockAnswer, share, output, mask[2], previous[2], answerCopy, history[2];
    Settings last {};
    UINT blockSize = 16;
    UINT current = 0, set = 0, idle = 0, frameIndex = 0, width = 0, height = 0;
    bool hudHistory = false;
    bool broken = false;
    std::atomic<bool> invalid { false };
    // Frame pairs.
    HANDLE dumpEvent = nullptr;
    ULONGLONG dumpEventTry = 0;
    UINT dumpLeft = 0, dumpIndex = 0;
    std::filesystem::path dumpDir;
    struct Pending
    {
        Resource buffer[3];
        D3D12_PLACED_SUBRESOURCE_FOOTPRINT layout[3] {};
        DXGI_FORMAT format[3] {};
        UINT index = 0;
        bool used = false;
    };
    Pending pending[2];
    UINT pendingSlot = 0;
    std::vector<std::thread> writers;

    static void Check(HRESULT hr)
    {
        if (FAILED(hr))
            throw std::runtime_error("Lemmylevni image guard D3D12 error " + std::to_string((UINT) hr));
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
    static constexpr D3D12_RESOURCE_STATES kRead =
        D3D12_RESOURCE_STATE_NON_PIXEL_SHADER_RESOURCE | D3D12_RESOURCE_STATE_PIXEL_SHADER_RESOURCE;
    Resource Make(UINT w, UINT h, DXGI_FORMAT f)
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
        rd.Flags = D3D12_RESOURCE_FLAG_ALLOW_UNORDERED_ACCESS;
        Resource r;
        Check(device->CreateCommittedResource(&hp, D3D12_HEAP_FLAG_NONE, &rd, kRead, nullptr, IID_PPV_ARGS(&r)));
        return r;
    }
    Microsoft::WRL::ComPtr<ID3D12PipelineState> Compile(const char* entry, const char* name, bool scene = false)
    {
        Microsoft::WRL::ComPtr<ID3DBlob> b, e;
        const D3D_SHADER_MACRO defines[] = { { "LEMMY_SCENE_SDR", "1" }, { nullptr, nullptr } };
        const HRESULT hr = D3DCompile(GoruntuKorumaShader, sizeof(GoruntuKorumaShader), name, scene ? defines : nullptr,
                                      nullptr, entry, "cs_5_0", 0, 0, &b, &e);
        if (FAILED(hr))
            throw std::runtime_error(std::string("Lemmylevni image guard shader ") + entry + ": " +
                                     (e ? static_cast<const char*>(e->GetBufferPointer()) : "error"));
        D3D12_COMPUTE_PIPELINE_STATE_DESC pd {};
        pd.pRootSignature = root.Get();
        pd.CS = { b->GetBufferPointer(), b->GetBufferSize() };
        Microsoft::WRL::ComPtr<ID3D12PipelineState> p;
        Check(device->CreateComputePipelineState(&pd, IID_PPV_ARGS(&p)));
        return p;
    }
    void Build()
    {
        D3D12_DESCRIPTOR_RANGE ranges[2] = { { D3D12_DESCRIPTOR_RANGE_TYPE_SRV, 8, 0, 0, 0 },
                                             { D3D12_DESCRIPTOR_RANGE_TYPE_UAV, 8, 0, 0, 8 } };
        D3D12_ROOT_PARAMETER params[2] {};
        params[0].ParameterType = D3D12_ROOT_PARAMETER_TYPE_DESCRIPTOR_TABLE;
        params[0].DescriptorTable = { 2, ranges };
        params[1].ParameterType = D3D12_ROOT_PARAMETER_TYPE_32BIT_CONSTANTS;
        params[1].Constants = { 0, 0, 12 };
        D3D12_ROOT_SIGNATURE_DESC rd {};
        rd.NumParameters = 2;
        rd.pParameters = params;
        Microsoft::WRL::ComPtr<ID3DBlob> b, e;
        Check(D3D12SerializeRootSignature(&rd, D3D_ROOT_SIGNATURE_VERSION_1, &b, &e));
        Check(device->CreateRootSignature(0, b->GetBufferPointer(), b->GetBufferSize(), IID_PPV_ARGS(&root)));
        blocks = Compile("Blocks", "Lemmylevni image guard: blocks");
        shares = Compile("Share", "Lemmylevni image guard: share");
        apply = Compile("Apply", "Lemmylevni image guard: apply");
        D3D12_DESCRIPTOR_HEAP_DESC hd {};
        hd.Type = D3D12_DESCRIPTOR_HEAP_TYPE_CBV_SRV_UAV;
        hd.NumDescriptors = kSets * kViews;
        hd.Flags = D3D12_DESCRIPTOR_HEAP_FLAG_SHADER_VISIBLE;
        Check(device->CreateDescriptorHeap(&hd, IID_PPV_ARGS(&heap)));
    }
    // Context::Frame has already waited for the preceding submission. Do not keep old full-size
    // render targets for another descriptor ring, or replace them when only the block grid changes.
    void Size(UINT w, UINT h, UINT kBlock)
    {
        if (output && width == w && height == h && blockSize == kBlock)
            return;
        if (!output || width != w || height != h)
        {
            ReleaseTextures();
            share = Make(1, 1, DXGI_FORMAT_R32_FLOAT);
            output = Make(w, h, DXGI_FORMAT_R16G16B16A16_FLOAT);
            width = w;
            height = h;
        }
        const UINT bw = (w + kBlock - 1) / kBlock, bh = (h + kBlock - 1) / kBlock;
        blockFrame = Make(bw, bh, DXGI_FORMAT_R32G32B32A32_FLOAT);
        blockAnswer = Make(bw, bh, DXGI_FORMAT_R32G32B32A32_FLOAT);
        blockSize = kBlock;
        hudHistory = false;
    }
    void ReleaseTextures()
    {
        blockFrame.Reset();
        blockAnswer.Reset();
        share.Reset();
        output.Reset();
        answerCopy.Reset();
        ReleaseHistory(false, false);
        width = height = current = 0;
    }
    void ReleaseHistory(bool keepHud, bool keepTemporal)
    {
        if (!keepTemporal)
            for (auto& t : history)
                t.Reset();
        if (!keepHud)
        {
            for (auto& t : mask)
                t.Reset();
            for (auto& t : previous)
                t.Reset();
            hudHistory = false;
        }
    }
    void EnsureHud()
    {
        if (mask[0])
            return;
        mask[0] = Make(width, height, DXGI_FORMAT_R16_FLOAT);
        mask[1] = Make(width, height, DXGI_FORMAT_R16_FLOAT);
        previous[0] = Make(width, height, DXGI_FORMAT_R8G8B8A8_UNORM);
        previous[1] = Make(width, height, DXGI_FORMAT_R8G8B8A8_UNORM);
        hudHistory = false;
    }
    bool DumpRequested()
    {
        if (!dumpEvent && GetTickCount64() - dumpEventTry > 2000)
        {
            dumpEventTry = GetTickCount64();
            dumpEvent = OpenEventW(SYNCHRONIZE | EVENT_MODIFY_STATE, FALSE, L"Local\\Lemmylevni-KareKaydi");
        }
        return dumpEvent && WaitForSingleObject(dumpEvent, 0) == WAIT_OBJECT_0;
    }
    Resource Readback(ID3D12Resource* source, D3D12_PLACED_SUBRESOURCE_FOOTPRINT& layout)
    {
        const auto desc = source->GetDesc();
        UINT64 bytes = 0;
        device->GetCopyableFootprints(&desc, 0, 1, 0, &layout, nullptr, nullptr, &bytes);
        D3D12_HEAP_PROPERTIES hp {};
        hp.Type = D3D12_HEAP_TYPE_READBACK;
        D3D12_RESOURCE_DESC rd {};
        rd.Dimension = D3D12_RESOURCE_DIMENSION_BUFFER;
        rd.Width = bytes;
        rd.Height = rd.DepthOrArraySize = rd.MipLevels = 1;
        rd.SampleDesc.Count = 1;
        rd.Layout = D3D12_TEXTURE_LAYOUT_ROW_MAJOR;
        Resource r;
        Check(device->CreateCommittedResource(&hp, D3D12_HEAP_FLAG_NONE, &rd, D3D12_RESOURCE_STATE_COPY_DEST, nullptr,
                                              IID_PPV_ARGS(&r)));
        return r;
    }
    static float Half(uint16_t h)
    {
        const uint32_t sign = uint32_t(h >> 15) << 31, exp = (h >> 10) & 31, man = h & 1023;
        uint32_t bits;
        if (exp == 0)
            return (sign ? -1.f : 1.f) * std::ldexp(float(man), -24);
        if (exp == 31)
            bits = sign | 0x7F800000u | (man << 13);
        else
            bits = sign | ((exp + 112) << 23) | (man << 13);
        float f;
        std::memcpy(&f, &bits, 4);
        return f;
    }
    // RGB8 rows of one readback, in the formats the copies have (the frame's, RGBA8 of our own or RGBA16F).
    static std::vector<unsigned char> Rgb(const unsigned char* data, const D3D12_PLACED_SUBRESOURCE_FOOTPRINT& l,
                                          DXGI_FORMAT f)
    {
        const UINT w = l.Footprint.Width, h = l.Footprint.Height, pitch = l.Footprint.RowPitch;
        std::vector<unsigned char> out(size_t(w) * h * 3);
        for (UINT y = 0; y < h; ++y)
            for (UINT x = 0; x < w; ++x)
            {
                const unsigned char* p = data + size_t(y) * pitch;
                unsigned char* o = &out[(size_t(y) * w + x) * 3];
                float c[3];
                if (f == DXGI_FORMAT_R16G16B16A16_FLOAT)
                {
                    uint16_t v[3];
                    std::memcpy(v, p + size_t(x) * 8, 6);
                    for (int i = 0; i < 3; ++i)
                        c[i] = Half(v[i]);
                }
                else if (f == DXGI_FORMAT_R10G10B10A2_UNORM)
                {
                    uint32_t v;
                    std::memcpy(&v, p + size_t(x) * 4, 4);
                    for (int i = 0; i < 3; ++i)
                        c[i] = float((v >> (10 * i)) & 1023) / 1023.f;
                }
                else
                {
                    const unsigned char* q = p + size_t(x) * 4;
                    const bool bgra = f == DXGI_FORMAT_B8G8R8A8_UNORM || f == DXGI_FORMAT_B8G8R8A8_UNORM_SRGB ||
                                      f == DXGI_FORMAT_B8G8R8A8_TYPELESS;
                    for (int i = 0; i < 3; ++i)
                        c[i] = q[bgra ? 2 - i : i] / 255.f;
                }
                for (int i = 0; i < 3; ++i)
                    o[i] = static_cast<unsigned char>(std::lround(std::clamp(c[i], 0.f, 1.f) * 255.f));
            }
        return out;
    }
    static void WritePng(const std::filesystem::path& file, UINT w, UINT h, const std::vector<unsigned char>& rgb)
    {
        const bool com = SUCCEEDED(CoInitializeEx(nullptr, COINIT_MULTITHREADED));
        {
            Microsoft::WRL::ComPtr<IWICImagingFactory> factory;
            Microsoft::WRL::ComPtr<IWICStream> stream;
            Microsoft::WRL::ComPtr<IWICBitmapEncoder> encoder;
            Microsoft::WRL::ComPtr<IWICBitmapFrameEncode> frame;
            WICPixelFormatGUID format = GUID_WICPixelFormat24bppBGR;
            if (SUCCEEDED(
                    CoCreateInstance(CLSID_WICImagingFactory, nullptr, CLSCTX_INPROC_SERVER, IID_PPV_ARGS(&factory))) &&
                SUCCEEDED(factory->CreateStream(&stream)) &&
                SUCCEEDED(stream->InitializeFromFilename(file.c_str(), GENERIC_WRITE)) &&
                SUCCEEDED(factory->CreateEncoder(GUID_ContainerFormatPng, nullptr, &encoder)) &&
                SUCCEEDED(encoder->Initialize(stream.Get(), WICBitmapEncoderNoCache)) &&
                SUCCEEDED(encoder->CreateNewFrame(&frame, nullptr)) && SUCCEEDED(frame->Initialize(nullptr)) &&
                SUCCEEDED(frame->SetSize(w, h)) && SUCCEEDED(frame->SetPixelFormat(&format)) &&
                format == GUID_WICPixelFormat24bppBGR)
            {
                // 24bpp BGR, as the capture build writes it (depth_capture9.h).
                std::vector<unsigned char> bgr(rgb.size());
                for (size_t i = 0; i < rgb.size(); i += 3)
                {
                    bgr[i] = rgb[i + 2];
                    bgr[i + 1] = rgb[i + 1];
                    bgr[i + 2] = rgb[i];
                }
                if (SUCCEEDED(frame->WritePixels(h, w * 3, UINT(bgr.size()), bgr.data())))
                {
                    frame->Commit();
                    encoder->Commit();
                }
            }
        }
        if (com)
            CoUninitialize();
    }
    // The readbacks of a finished frame go to a writer thread.
    void Collect(Pending& p)
    {
        if (!p.used)
            return;
        p.used = false;
        static const char* names[3] = { "giris", "nr", "cikis" };
        for (int i = 0; i < 3; ++i)
        {
            auto buffer = std::move(p.buffer[i]);
            if (!buffer)
                continue;
            void* data = nullptr;
            const D3D12_RANGE range { 0, SIZE_T(buffer->GetDesc().Width) };
            if (FAILED(buffer->Map(0, &range, &data)))
                continue;
            auto rgb = Rgb(static_cast<unsigned char*>(data), p.layout[i], p.format[i]);
            const D3D12_RANGE none { 0, 0 };
            buffer->Unmap(0, &none);
            const UINT w = p.layout[i].Footprint.Width, h = p.layout[i].Footprint.Height;
            char file[64];
            std::snprintf(file, sizeof file, "%s-%03u.png", names[i], p.index);
            writers.emplace_back([path = dumpDir / file, w, h, rgb = std::move(rgb)] { WritePng(path, w, h, rgb); });
        }
        if (writers.size() > 32)
            JoinWriters();
    }
    void JoinWriters()
    {
        for (auto& t : writers)
            if (t.joinable())
                t.join();
        writers.clear();
    }

  public:
    ID3D12Resource* HudMask(UINT w, UINT h) const
    {
        return hudHistory && !invalid.load() && width == w && height == h ? mask[current].Get() : nullptr;
    }
    explicit GoruntuKoruma(ID3D12Device* d) : device(d) {}
    ~GoruntuKoruma()
    {
        JoinWriters();
        if (dumpEvent)
            CloseHandle(dumpEvent);
    }
    // Called once the frame before this one finished on the GPU (Context::Frame's wait): its readbacks are written.
    void FrameFinished(const std::filesystem::path& directory)
    {
        for (auto& p : pending)
            Collect(p);
        if (!broken && dumpLeft == 0 && DumpRequested())
        {
            const auto now = std::chrono::system_clock::to_time_t(std::chrono::system_clock::now());
            tm local {};
            localtime_s(&local, &now);
            char stamp[32];
            std::strftime(stamp, sizeof stamp, "%Y%m%d-%H%M%S-nr", &local);
            dumpDir = directory / L"Lemmylevni-Kareler" / stamp;
            std::error_code ec;
            std::filesystem::create_directories(dumpDir, ec);
            if (!ec)
            {
                dumpLeft = kDumpFrames;
                dumpIndex = 0;
                LOG_INFO("Lemmylevni frame pairs: {} frames to {}", kDumpFrames, dumpDir.string());
            }
        }
    }
    bool Dumping() const { return dumpLeft > 0; }
    // Records the guard over result (read in a shader-readable state, as the compose reads it) and returns an FP16
    // texture of the frame's size in NON_PIXEL | PIXEL_SHADER_RESOURCE, or result itself when nothing is on. frame is
    // the game's frame in NON_PIXEL_SHADER_RESOURCE. bits10: the backbuffer has 10-bit channels.
    ID3D12Resource* Record(ID3D12GraphicsCommandList* c, ID3D12Resource* frame, ID3D12Resource* result, UINT w, UINT h,
                           const Settings& s, bool reset, bool bits10)
    {
        const bool dump = dumpLeft > 0;
        if (broken || (!s.Any() && !dump))
        {
            Idle();
            return result;
        }
        const UINT kBlock = s.fine ? 8 : 16;
        // Everything that can fail comes before the first command: a failure leaves the list as it was.
        try
        {
            if (!pipeline())
                Build();
            if (s.Scene() && !sceneApply)
                sceneApply = Compile("Apply", "Lemmylevni image guard: scene SDR", true);
            ReleaseHistory(s.hud > 0 || s.temporal || dump, s.temporal);
            if (!dump)
                answerCopy.Reset();
            if (s.fine && !blocks8)
                blocks8 = Compile("Blocks8", "Lemmylevni image guard: fine blocks");
            Size(w, h, kBlock);
            if (s.temporal && !history[0])
            {
                history[0] = Make(w, h, DXGI_FORMAT_R16G16B16A16_FLOAT);
                history[1] = Make(w, h, DXGI_FORMAT_R16G16B16A16_FLOAT);
            }
            if (s.hud > 0 || s.temporal || dump)
                EnsureHud();
            if (dump && !answerCopy)
                answerCopy = Make(w, h, DXGI_FORMAT_R16G16B16A16_FLOAT);
            if (dump)
            {
                Pending& p = pending[pendingSlot];
                Collect(p);
                ID3D12Resource* sources[3] = { previous[1 - current].Get(), answerCopy.Get(),
                                               s.Any() ? output.Get() : answerCopy.Get() };
                for (int i = 0; i < 3; ++i)
                {
                    p.buffer[i] = Readback(sources[i], p.layout[i]);
                    p.format[i] = sources[i]->GetDesc().Format;
                }
            }
        }
        catch (...)
        {
            ReleaseTextures();
            for (auto& p : pending)
                if (!p.used)
                    for (auto& buffer : p.buffer)
                        buffer.Reset();
            broken = true;
            dumpLeft = 0;
            throw;
        }
        const bool hudOn = s.hud > 0 || s.temporal || dump;
        const bool hudReset = invalid.exchange(false) || !hudHistory || reset || last.temporal != s.temporal ||
                              last.tone != s.tone || last.colour != s.colour || last.hud != s.hud ||
                              last.adaptiveBlack != s.adaptiveBlack || last.lightColour != s.lightColour ||
                              last.shadow != s.shadow || last.halo != s.halo || last.dither != s.dither;
        last = s;
        hudHistory = hudOn;
        const UINT stride = device->GetDescriptorHandleIncrementSize(D3D12_DESCRIPTOR_HEAP_TYPE_CBV_SRV_UAV);
        auto cpu = heap->GetCPUDescriptorHandleForHeapStart();
        auto gpu = heap->GetGPUDescriptorHandleForHeapStart();
        cpu.ptr += SIZE_T(set) * kViews * stride;
        gpu.ptr += UINT64(set) * kViews * stride;
        set = (set + 1) % kSets;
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
        auto uav = [&](ID3D12Resource* r, DXGI_FORMAT format)
        {
            D3D12_UNORDERED_ACCESS_VIEW_DESC u {};
            u.Format = format;
            u.ViewDimension = D3D12_UAV_DIMENSION_TEXTURE2D;
            device->CreateUnorderedAccessView(r, nullptr, &u, cpu);
            cpu.ptr += stride;
        };
        // A null view stands in for the textures a part that is off never made.
        ID3D12Resource* maskIn = hudOn ? mask[current].Get() : nullptr;
        ID3D12Resource* maskNext = hudOn ? mask[1 - current].Get() : nullptr;
        ID3D12Resource* prevIn = hudOn ? previous[current].Get() : nullptr;
        ID3D12Resource* prevNext = hudOn ? previous[1 - current].Get() : nullptr;
        srv(frame, ReadFormat(frame->GetDesc().Format));
        srv(result, ReadFormat(result->GetDesc().Format));
        srv(prevIn, DXGI_FORMAT_R8G8B8A8_UNORM);
        srv(blockFrame.Get(), DXGI_FORMAT_R32G32B32A32_FLOAT);
        srv(blockAnswer.Get(), DXGI_FORMAT_R32G32B32A32_FLOAT);
        srv(maskIn, DXGI_FORMAT_R16_FLOAT);
        srv(share.Get(), DXGI_FORMAT_R32_FLOAT);
        srv(s.temporal ? history[current].Get() : nullptr, DXGI_FORMAT_R16G16B16A16_FLOAT);
        uav(blockFrame.Get(), DXGI_FORMAT_R32G32B32A32_FLOAT);
        uav(blockAnswer.Get(), DXGI_FORMAT_R32G32B32A32_FLOAT);
        uav(share.Get(), DXGI_FORMAT_R32_FLOAT);
        uav(output.Get(), DXGI_FORMAT_R16G16B16A16_FLOAT);
        uav(maskNext, DXGI_FORMAT_R16_FLOAT);
        uav(prevNext, DXGI_FORMAT_R8G8B8A8_UNORM);
        uav(answerCopy.Get(), DXGI_FORMAT_R16G16B16A16_FLOAT);
        auto* nextHistory = s.temporal ? history[1 - current].Get() : nullptr;
        uav(nextHistory, DXGI_FORMAT_R16G16B16A16_FLOAT);
        const UINT bw = (w + kBlock - 1) / kBlock, bh = (h + kBlock - 1) / kBlock;
        // A frame pair only reads: the guard's own parts stay as the settings have them.
        const UINT flags = (s.tone > 0 || s.colour > 0 ? 1u : 0u) | (s.dither ? 2u : 0u) | (hudOn ? 4u : 0u) |
                           (hudOn && hudReset ? 8u : 0u) | (dump ? 16u : 0u) | (bits10 ? 32u : 0u) |
                           (s.shadow ? 64u : 0u) | (s.halo ? 128u : 0u) | (s.temporal ? 256u : 0u) |
                           (s.adaptiveBlack ? 512u : 0u) | (s.lightColour ? 1024u : 0u);
        struct
        {
            UINT w, h, bw, bh;
            float tone, colour, hud, sigma;
            UINT flags, frameIndex, pad0, pad1;
        } k { w,
              h,
              bw,
              bh,
              std::clamp(s.tone, 0.f, 1.f),
              std::clamp(s.colour, 0.f, 1.f),
              std::clamp(s.hud, 0.f, 1.f),
              .1f,
              flags,
              frameIndex++,
              kBlock,
              0 };
        static_assert(sizeof(k) == 12 * sizeof(UINT));
        const auto write = D3D12_RESOURCE_STATE_UNORDERED_ACCESS;
        auto hh = heap.Get();
        c->SetDescriptorHeaps(1, &hh);
        c->SetComputeRootSignature(root.Get());
        c->SetComputeRootDescriptorTable(0, gpu);
        c->SetComputeRoot32BitConstants(1, 12, &k, 0);
        Barrier(c, blockFrame.Get(), kRead, write);
        Barrier(c, blockAnswer.Get(), kRead, write);
        Barrier(c, share.Get(), kRead, write);
        c->SetPipelineState(s.fine ? blocks8.Get() : blocks.Get());
        c->Dispatch(bw, bh, 1);
        // The share pass reads the block means as a texture (no typed UAV load of RGBA32F).
        Barrier(c, blockFrame.Get(), write, kRead);
        Barrier(c, blockAnswer.Get(), write, kRead);
        c->SetPipelineState(shares.Get());
        c->Dispatch(1, 1, 1);
        Barrier(c, share.Get(), write, kRead);
        Barrier(c, output.Get(), kRead, write);
        if (hudOn)
        {
            Barrier(c, maskNext, kRead, write);
            Barrier(c, prevNext, kRead, write);
        }
        if (dump)
            Barrier(c, answerCopy.Get(), kRead, write);
        if (nextHistory)
            Barrier(c, nextHistory, kRead, write);
        c->SetPipelineState(s.Scene() ? sceneApply.Get() : apply.Get());
        c->Dispatch((w + 7) / 8, (h + 7) / 8, 1);
        if (nextHistory)
            Barrier(c, nextHistory, write, kRead);
        Barrier(c, output.Get(), write, kRead);
        if (hudOn)
        {
            Barrier(c, maskNext, write, kRead);
            Barrier(c, prevNext, write, kRead);
            current = 1 - current;
            hudHistory = true;
        }
        ID3D12Resource* shown = s.Any() ? output.Get() : result;
        if (dump)
        {
            Barrier(c, answerCopy.Get(), write, kRead);
            // The game's frame as this pass saw it (the previous-frame copy just written), NR's answer, the screen.
            Pending& p = pending[pendingSlot];
            pendingSlot = 1 - pendingSlot;
            ID3D12Resource* sources[3] = { prevNext, answerCopy.Get(),
                                           shown == result ? answerCopy.Get() : output.Get() };
            for (int i = 0; i < 3; ++i)
            {
                Barrier(c, sources[i], kRead, D3D12_RESOURCE_STATE_COPY_SOURCE);
                D3D12_TEXTURE_COPY_LOCATION dst {}, src {};
                dst.pResource = p.buffer[i].Get();
                dst.Type = D3D12_TEXTURE_COPY_TYPE_PLACED_FOOTPRINT;
                dst.PlacedFootprint = p.layout[i];
                src.pResource = sources[i];
                src.Type = D3D12_TEXTURE_COPY_TYPE_SUBRESOURCE_INDEX;
                c->CopyTextureRegion(&dst, 0, 0, 0, &src, nullptr);
                Barrier(c, sources[i], D3D12_RESOURCE_STATE_COPY_SOURCE, kRead);
            }
            p.index = dumpIndex++;
            p.used = true;
            --dumpLeft;
        }
        idle = 0;
        return shown;
    }
    bool pipeline() const { return apply != nullptr; }
    // Any thread: the HUD mask starts again.
    void Invalidate() { invalid = true; }
    // Only after the previous GPU submission has finished. Keep short interruptions cheap.
    void Idle()
    {
        hudHistory = false;
        if (output && ++idle > kSets)
            ReleaseTextures();
    }
};
} // namespace AmdPreSr
