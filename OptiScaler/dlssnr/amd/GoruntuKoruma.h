#pragma once
// Lemmylevni NR image guard. Record runs at Present. RecordSurface handles the bright edge guard on the SR path.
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
#include "AmdPreSr.h"
#include "ToneMatch.h"
#ifdef LEMMY_GUARD_DXBC
#include "LemmyGuardDxbc.h"
#include "WarmWork217.h"
#endif
#include <d3d12.h>
#include <d3dcompiler.h>
#include <wrl/client.h>
#include <algorithm>
#include <atomic>
#include <cmath>
#include <cstdio>
#include <cstring>
#include <filesystem>
#include <memory>
#include <mutex>
#include <stdexcept>
#include <string>
#include <utility>
#include <vector>
#ifndef LOG_INFO
#define LOG_INFO(...) ((void) 0)
#endif
namespace AmdPreSr
{
// t0 frame, t1 NR's answer, t2 the previous frame, t3/t4 block means (frame, answer), t5 previous HUD mask,
// t6 the frame's share of changed blocks. u0/u1 block means, u2 share, u3 output, u4 next mask, u5 next previous
// frame, u6 a null view (2.1.16's match cells; the tone and colour match is ToneMatch.h, on its own textures).
// MSVC limits an individual raw literal to 16,380 bytes. Adjacent literals keep
// the same HLSL and trailing NUL in the reference build and gen_nr_guard.ps1.
inline constexpr char GoruntuKorumaShader[] =
    R"(
Texture2D<float4> frame:register(t0);Texture2D<float4> answer:register(t1);Texture2D<float4> previous:register(t2);
Texture2D<float4> blockFrame:register(t3);Texture2D<float4> blockAnswer:register(t4);Texture2D<float> maskIn:register(t5);
Texture2D<float> share:register(t6);
Texture2D<float4> historyIn:register(t7);
RWTexture2D<float4> historyOut:register(u7);
RWTexture2D<float4> blockFrameW:register(u0);RWTexture2D<float4> blockAnswerW:register(u1);RWTexture2D<float> shareW:register(u2);
RWTexture2D<float4> output:register(u3);RWTexture2D<float> maskOut:register(u4);RWTexture2D<float4> previousW:register(u5);
cbuffer Params:register(b0){uint w,h,bw,bh;float tone,colour,hud,sigma;uint flags,frameIndex,blockSize,pad1;}
)"
    R"(// EDGELINE_BEGIN
// The one halo rule, for every pass setting. NR's network draws a neutral light line beside dark outlines, about four pixels deep
// inside and thinner outside; the second pass doubles it. The line belongs to neither surface: a few pixels further both keep a
// plain edit of their own. So beside a step in the game's picture a pixel may not stand above what those two edits make of it.
// Only light NR added is taken back, never below the darker of the game's pixel and the surface itself, so no dark contour can
// form. The pixel gets the surface's own colour back; shading without a step is left alone and nothing away from an outline changes.
int2 Ring(int k){
 return int2(k==0?5:k==4?-5:(k==1||k==7)?4:(k==3||k==5)?-4:0,k==2?5:k==6?-5:(k==1||k==3)?4:(k==5||k==7)?-4:0);
}
// Linear light is compared on a display-like curve against the brightest sample of the ring.
float Code(float v,float scale){return scale>0?.75*pow(max(v*scale,0.),1/2.2):v;}
float3 Code3(float3 v,float scale){return float3(Code(v.r,scale),Code(v.g,scale),Code(v.b,scale));}
float3 Decode3(float3 v,float scale){return float3(pow(v.r/.75,2.2),pow(v.g/.75,2.2),pow(v.b/.75,2.2))/scale;}
float3 GameRgb(int2 q){return frame.Load(int3(clamp(q,0,int2(w-1,h-1)),0)).rgb;}
float3 NeuralRgb(int2 q){return answer.Load(int3(clamp(q,0,int2(w-1,h-1)),0)).rgb;}
float Game(int2 q){return dot(GameRgb(q),float3(.2126,.7152,.0722));}
float Neural(int2 q){return dot(NeuralRgb(q),float3(.2126,.7152,.0722));}
// How far a pixel stands above what the two surfaces' own edits make of its game level.
float Above(float y,float z,float gameB,float gameD,float nrB,float nrD){
 const float c=8./255.;
 float allow=nrD+saturate((y-gameD)/(gameB-gameD))*(nrB-nrD);
 if(y<gameD)allow=max(nrD-(gameD-y)*min(1,(nrD+c)/(gameD+c)),min(y,nrD));
 else if(y>gameB)allow=(y+c)*(nrB+c)/(gameB+c)-c;
 return max(0.,z-allow);
}
float3 EdgeLine(int2 p,float3 f,float3 e,bool hdr){
 const float3 luma=float3(.2126,.7152,.0722);
 float y=dot(f,luma),z=dot(e,luma);
 float g[8];float lo=y,hi=y;int k;
 [unroll]for(k=0;k<8;k+=2){g[k]=Game(p+Ring(k));lo=min(lo,g[k]);hi=max(hi,g[k]);}
 // Most of the picture leaves here, after four reads.
 [branch]if(!(hi-lo>(hdr?.14*hi:13./255.)))return e;
 [unroll]for(k=1;k<8;k+=2){g[k]=Game(p+Ring(k));lo=min(lo,g[k]);hi=max(hi,g[k]);}
 float scale=hdr?1/max(hi,1e-6):0.;
 y=Code(y,scale);z=Code(z,scale);lo=Code(lo,scale);hi=Code(hi,scale);
 // Beside an outline the ring falls into one bright and one dark arc. Leaves, letters and texture do not.
 float gap=hi-lo,arcs=0;
 float s[8];
 [unroll]for(k=0;k<8;++k){g[k]=Code(g[k],scale);s[k]=smoothstep(.25,.75,(g[k]-lo)/max(gap,1e-6));}
 [unroll]for(k=0;k<8;++k)arcs+=abs(s[k]-s[(k+1)&7]);
 [branch]if(!(gap>13./255.&&arcs<3.))return e;
 float nx=0,ny=0,ringB=0,ringD=0,sb=1e-4,sd=1e-4;
 [unroll]for(k=0;k<8;++k){
  float a=(g[k]-lo)*((k&1)?.70711:1.);
  nx+=a*(k==0||k==1||k==7?1.:k==3||k==4||k==5?-1.:0.);ny+=a*(k==1||k==2||k==3?1.:k==5||k==6||k==7?-1.:0.);
  ringB+=s[k]*g[k];sb+=s[k];ringD+=(1-s[k])*g[k];sd+=1-s[k];
 }
 float len=max(sqrt(nx*nx+ny*ny),1e-6);nx/=len;ny/=len;
 float flatB=ringB/sb,flatD=ringD/sd,flat=flatB-flatD;
 [branch]if(!(flat>16./255.))return e;
 // Both surfaces seven and nine pixels away from this pixel, across the outline. Only samples that show the surface the ring
 // shows count: a strap, a wire or a far limb among them says nothing about this outline.
 float gameB=0,gameD=0,nrB=0,nrD=0,wB=1e-4,wD=1e-4,loNB=1e9,hiNB=0,loND=1e9,hiND=0;float3 colourB=0,colourD=0,paintB=0,paintD=0;
 [unroll]for(k=0;k<4;++k){
  float a=k<2?7.:9.,b=(k&1)?2.:-2.;
  int2 q=p+int2(round(float2(nx*a-ny*b,ny*a+nx*b))),r=p+int2(round(float2(-nx*a-ny*b,-ny*a+nx*b)));
  float3 gq=GameRgb(q),gr=GameRgb(r),nq=NeuralRgb(q),nr=NeuralRgb(r);
  float u=Code(dot(gq,luma),scale),v=Code(dot(gr,luma),scale),m=Code(dot(nq,luma),scale),n=Code(dot(nr,luma),scale);
  float i=1-smoothstep(.15,.7,abs(u-flatB)/flat),j=1-smoothstep(.15,.7,abs(v-flatD)/flat);
  gameB+=i*u;nrB+=i*m;wB+=i;colourB+=Code3(gq,scale)*i;paintB+=Code3(nq,scale)*i;gameD+=j*v;nrD+=j*n;wD+=j;colourD+=Code3(gr,scale)*j;paintD+=Code3(nr,scale)*j;
  if(i>.5){loNB=min(loNB,m);hiNB=max(hiNB,m);}
  if(j>.5){loND=min(loND,n);hiND=max(hiND,n);}
 }
 gameB/=wB;nrB/=wB;gameD/=wD;nrD/=wD;
 float step_=gameB-gameD;
 [branch]if(!(step_>20./255.&&min(wB,wD)>.5))return e;
 // Nor does a step NR has turned around, or a side NR has split into two.
 const float c=8./255.;
 float whole=(1-smoothstep(2.25,3.,arcs))*smoothstep(20./255.,36./255.,step_)*smoothstep(.5,2.5,min(wB,wD))*
             (1-smoothstep(.35,.7,max(hiNB-loNB,hiND-loND)/step_))*smoothstep(.25,.5,(nrB-nrD)/step_);
 float over=Above(y,z,gameB,gameD,nrB,nrD);
 [branch]if(!(over>0&&whole>0))return e;
 // The line runs along the outline. A glint NR sets on one spot of it stays.
 float along=0;
 [loop]for(int way=0;way<4;++way)[unroll]for(k=-3;k<=3;++k){
  float a=way==0?-6.:way==1?-4.:way==2?4.:6.,b=float(k);
  int2 q=p+int2(round(float2(nx*b-ny*a,ny*b+nx*a)));
  along=max(along,Above(Code(Game(q),scale),Code(Neural(q),scale),gameB,gameD,nrB,nrD));
 }
 // So does a thin detail the game itself draws beside the outline.
 float thin=0,toB=0,toD=0;
 [unroll]for(k=1;k<3;++k){
  int2 o=int2(round(float2(nx,ny)*float(k)));
  float u=Code(Game(p+o),scale),v=Code(Game(p-o),scale);
  thin=max(thin,max(y-max(u,v),min(u,v)-y));toB=u;toD=v;
 }
 whole*=1-smoothstep(.08,.2,thin/max(step_,60./255.));
 // And a level between the two surfaces that is not the outline's own soft pixel: a joint in the wall, a strap, a stripe.
 whole*=1-min(smoothstep(.15,.35,(y-gameD)/step_),smoothstep(.08,.2,(gameB-y)/step_))*
        (1-(1-smoothstep(.2,.4,(toD-gameD)/step_))*(1-smoothstep(.2,.4,(gameB-toB)/step_)));
 float most=over;
 over=min(over,2*along);
 over*=whole*smoothstep(0.,4./255.,over);
 // Less than a quarter of an 8-bit step is no line: the pixel stays NR's, bit for bit. An infinite highlight stays as it is too:
 // scaling it to zero would make an invalid pixel for the upscaler.
 [branch]if(!(over>1./1024.&&over<1e30))return e;
 // Towards the surface's own colour: what NR's edit of the two surfaces makes of the game's pixel in every channel, at the light the
 // rule allows. No channel gets brighter than NR made it.
 float part=saturate((y-gameD)/step_),allow=z-most;
 float3 here=Code3(e,scale);
 float3 own=max((Code3(f,scale)+c)*(lerp(paintD/wD,paintB/wB,part)+c)/(lerp(colourD/wD,colourB/wB,part)+c)-c,float3(0,0,0));
 float light=hdr?Code(dot(Decode3(own,scale),luma),scale):dot(own,luma);
 own=own*min(1,allow/max(light,1e-6))+max(0.,allow-light);
 here=min(here,lerp(here,own,over/most));
 // A write to a half-float texture cuts the value off. Without this nudge a pixel back at the game's level would land one step below it.
 return hdr?min(e,Decode3(here,scale)*(1.+1./8192.)):here;
}
// EDGELINE_END
)"
    R"(// Preserve NR's alpha and padding. Only the top-left active rect is a valid image.
[numthreads(8,8,1)]
void Surface(uint3 id:SV_DispatchThreadID){
 if(id.x>=bw||id.y>=bh)return;
 float4 a=answer.Load(int3(id.xy,0));
 if(id.x<w&&id.y<h)a.rgb=EdgeLine(int2(id.xy),frame.Load(int3(id.xy,0)).rgb,a.rgb,(flags&1)!=0);
 output[id.xy]=a;
}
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
// 2.1.14: a frame that starts the HUD history again (flags & 8) has no valid previous frame; on the first frame after
// the textures are made nothing has written it yet. Nothing reads the changed share on such a frame (Apply resets the
// mask and skips widening and the temporal filter), so it is not read there: every pixel counts as changed.
float3 Previous(int2 p){float3 v=0;[branch]if(!(flags&8))v=previous.Load(int3(p,0)).rgb;return v;}
bool Changed(uint2 p){bool c=true;[branch]if(!(flags&8))c=any(abs(frame.Load(int3(p,0)).rgb-previous.Load(int3(p,0)).rgb)>=.5/255);return c;}
#ifdef LEMMY_SCENE_SDR
// All distances are in RGB8 levels. The source can be locally still while the network
// reverses a residual, e.g. just after a moving silhouette uncovers a flat surface.
float SceneHistoryWeight(float jump,float oldError,float newError,float sourcePeak,float hudMix,bool shadows){
 float keep=1.f-smoothstep(4.f,10.f,jump);
 // If NR has recovered the original near-black detail, do not lift it from history.
 if(shadows)keep*=1.f-(1.f-smoothstep(12.f,24.f,sourcePeak))*
    (1.f-smoothstep(.25f,1.5f,newError))*smoothstep(1.5f,4.f,oldError);
 return .85f*keep*(1.f-hudMix);
}
float MaxRGB211(float3 v){return max(v.r,max(v.g,v.b));}
// A stationary fog pixel can outlive a nearby particle or a disappearing HUD stroke.
// Keep a two-code hysteresis band for antialiased strokes but release a vanished edge
// even if the camera has stopped. Apply the same test before widening last frame's mask.
float SceneMaskUpdate(float m,float edge,bool moving){
 if(edge<3.5f)return 0.f;
 return moving&&edge>=5.5f?min(m+.125f,1.f):m;
}
// Require support in the same direction twice. A particle circling a still fog
// pixel can present a strong edge every frame, but at a different neighbour.
float SceneStableEdge213(float currentEdge,float oldEdge){
 return oldEdge>=3.5f?currentEdge:0.f;
}
float SceneEdge(int2 p,float3 f){
 float peak=0;
 [unroll]for(int k=0;k<4;++k){
  int2 o=k==0?int2(1,0):k==1?int2(-1,0):k==2?int2(0,1):int2(0,-1);
  int2 q=clamp(p+o,0,int2(w-1,h-1));
  float edge=MaxRGB211(abs(frame.Load(int3(q,0)).rgb-f))*255.;
  [branch]if(edge>peak&&edge>=3.5){
   // The caller already checked that the centre was unchanged.
   float oldEdge=MaxRGB211(abs(Previous(q)-f))*255.;
   peak=max(peak,SceneStableEdge213(edge,oldEdge));
  }
 }
 return peak;
}
// The central 5x5 can be unchanged while motion uncovers a wider patch. Interpolate
// the existing block change fractions to avoid a hard decision on a 16-pixel grid.
float SceneLocalMotion(uint2 p){
 float2 b=(float2(p)+.5)/blockSize-.5;
 int2 base=int2(floor(b));float2 t=b-base;
 float activity=0;
 [unroll]for(int j=0;j<2;++j)[unroll]for(int i=0;i<2;++i){
  int2 q=clamp(base+int2(i,j),0,int2(bw-1,bh-1));
  activity+=(i?t.x:1-t.x)*(j?t.y:1-t.y)*blockFrame.Load(int3(q,0)).w;
 }
 return activity;
}
// Only suppress a residual that returned to the source or reversed its RGB direction.
// Quiet jitter, aligned detail and stationary regions during distant motion keep their filter.
float SceneMotionKeep(float jump,float oldError,float newError,float opposition,float localActivity,float shareChanged){
 float motion=smoothstep(.2f,.4f,shareChanged)*smoothstep(.15f,.45f,localActivity);
 float reverse=max(1.f-smoothstep(.25f,.75f,newError),smoothstep(.5f,2.5f,opposition));
 return 1.f-motion*reverse*smoothstep(2.25f,3.75f,jump)*smoothstep(2.25f,2.9f,oldError);
}
// A small moving object may not trip the camera-wide motion gate. Require both
// strong local activity and changes on three sides just outside the still 5x5.
float SceneMotionEvidence213(float shareChanged,float localActivity,float nearChanges){
 return nearChanges>=3.f?max(shareChanged,.4f*smoothstep(.35f,.6f,localActivity)):shareChanged;
}
#endif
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
// Without tone or colour the HUD and temporal paths need only the changed pixel count.
// A block contains min(16,remaining width) * min(16,remaining height) pixels. Both
// counts are exact in float, including the last partial block. Keep both output layouts.
groupshared float gS[256];
[numthreads(16,16,1)]void Changes(uint3 g:SV_GroupID,uint t:SV_GroupIndex,uint3 id:SV_DispatchThreadID){
 bool inside=id.x<w&&id.y<h;
 gS[t]=inside?(Changed(id.xy)?1:0):0;
 GroupMemoryBarrierWithGroupSync();
 [unroll]for(uint s=128;s>0;s>>=1){if(t<s)gS[t]+=gS[t+s];GroupMemoryBarrierWithGroupSync();}
 if(t==0){
  float n=min(16u,w-g.x*16)*min(16u,h-g.y*16);
  blockFrameW[g.xy]=float4(0,0,0,gS[0]/n);
  blockAnswerW[g.xy]=float4(0,0,0,n);
 }
}
[numthreads(16,16,1)]void Share(uint t:SV_GroupIndex){
 float s=0;for(uint i=t;i<bw*bh;i+=256){uint2 b=uint2(i%bw,i/bw);s+=blockFrame.Load(int3(b,0)).w>.25?1:0;}
 gS[t]=s;GroupMemoryBarrierWithGroupSync();
 [unroll]for(uint k=128;k>0;k>>=1){if(t<k)gS[t]+=gS[t+k];GroupMemoryBarrierWithGroupSync();}
 if(t==0)shareW[uint2(0,0)]=gS[0]/max(bw*bh,1);
}
)"
    R"([numthreads(8,8,1)]void Apply(uint3 id:SV_DispatchThreadID,uint3 g:SV_GroupID){
 if(id.x>=w||id.y>=h)return;
 float4 a=answer.Load(int3(id.xy,0));float4 original=frame.Load(int3(id.xy,0));float3 f=original.rgb;
 [branch]if((flags&8192)&&original.a<.5){output[id.xy]=a;return;}
 float3 lf=S2L(f),la=S2L(a.rgb),res=la;
 float hudMix=0;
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
#ifdef LEMMY_SCENE_SDR
  else if(moving||m>0)m=SceneMaskUpdate(m,SceneEdge(int2(id.xy),f),moving);
#else
  else if(moving){
   // Only a still pixel on an edge counts: flat areas (sky, a plain wall) stay the same between frames as well.
   float e=0;int2 p=int2(id.xy);
   [unroll]for(int k=0;k<4;++k){int2 o=k==0?int2(1,0):k==1?int2(-1,0):k==2?int2(0,1):int2(0,-1);
    float3 n=frame.Load(int3(clamp(p+o,0,int2(w-1,h-1)),0)).rgb;e=max(e,max(abs(n.r-f.r),max(abs(n.g-f.g),abs(n.b-f.b))));}
   m=e>=5.5/255?min(m+.125,1):m;}
#endif
  maskOut[id.xy]=m;
  float wide=m;
#ifdef LEMMY_SCENE_SDR
  // Temporal-only mode still writes maskOut, but never consumes the widened mask.
  [branch]if(hud>0){
#endif
  if(!(flags&8)&&!Changed(id.xy))[unroll]for(int j=-1;j<=1;++j)[unroll]for(int i=-1;i<=1;++i){
   int2 q=clamp(int2(id.xy)+int2(i,j),0,int2(w-1,h-1));
   float adjacent=maskIn.Load(int3(q,0));
#ifdef LEMMY_SCENE_SDR
   // An old HUD edge that moved must not restore the game pixel one position away.
   // Restrict the extra reads to mask candidates that could affect this output.
   [branch]if(adjacent>max(wide,.5)){
    float3 n=frame.Load(int3(q,0)).rgb;
    if(any(abs(n-Previous(q))>=.5/255))adjacent=0;
    else adjacent=SceneMaskUpdate(adjacent,SceneEdge(q,n),false);
   }
#endif
   wide=max(wide,adjacent);
  }
#ifdef LEMMY_SCENE_SDR
  }
#endif
  hudMix=hud*smoothstep(.5,1,wide);
  res=lerp(res,lf,hudMix);
  previousW[id.xy]=float4(f,1);
 }
 float3 e=L2S(res);
 // The halo rule is judged on NR's own answer, as its neighbours are, and applied to what the steps above made of it. Not on the HUD.
 [branch]if(flags&128)e*=lerp((EdgeLine(int2(id.xy),f,a.rgb,false)+1e-3)/(a.rgb+1e-3),1,hudMix);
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
  // Preserve flat source black through temporal feedback and dither. Only accept
  // a one-code residual (with rounding tolerance) on an all-zero 3x3 source.
  if((flags&512)&&max(hi.r,max(hi.g,hi.b))==0){
   float3 residual=max(a.rgb,avgA);
   if(max(residual.r,max(residual.g,residual.b))<=1.01/255){
    if(flags&256)historyOut[id.xy]=float4(0,0,0,1);
    output[id.xy]=float4(0,0,0,a.a);
    return;
   }
  }
  float3 span=hi-lo;
  float uniformity=1-smoothstep(12./255,36./255,max(span.r,max(span.g,span.b)));
  float y=dot(f,luma),z=dot(e,luma);
  float drift=dot(avgF-avgA,luma),delta=y-z;
  // Do not undo detail that differs from the neighborhood, or overshoot after older guards.
  float detailFloor=2./255;
  float cap=0;
  // A clipped black plateau must not get darker as the actual game ramp rises.
  if(flags&512){
   // Use the 3x3 mean for large drifts so neighbours get nearly the same correction even
   // when the centre carries fine NR detail. The seven-code detail veto and edge gate still apply.
   float strong=saturate((abs(drift)-12./255)*(255./10));
   float baseCap=(1-smoothstep(18./255,60./255,min(y,z+18./255)))*5./255;
   float strongCap=(1-smoothstep(18./255,60./255,min(y,dot(avgA,luma)+18./255)))*5./255;
   cap=lerp(baseCap,strongCap,uniformity*strong);
   if(y<60./255)detailFloor+=strong*2./255;
  }
  if((flags&1024)&&delta>0){
   cap+=smoothstep(155./255,210./255,y)*10./255;
   // Extra headroom only for a coherent loss above 24 codes in bright areas.
   // Keep the existing detail veto, per-channel headroom and chroma safeguards.
   float extra=smoothstep(192./255,224./255,y)*clamp((drift-24./255)*.5,0.,16./255);
   cap=min(26./255,cap+extra);
  }
  float support=uniformity*(1-smoothstep(detailFloor,7./255,abs(dot(f-a.rgb,luma)-drift)));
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
   // Follow the missing chroma rather than amplifying a hue error. Blend into
   // that direction above the shadow range even on the RGB8 lattice path.
   float3 direction=finalRGB?lerp(now,src-now,smoothstep(64./255,80./255,y)):src-now;
   float3 d=direction/max(length(direction),1e-5)*(min(7./255,.55*max(0,loss-1./255))*gain);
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
   // Once a HUD pixel is fully protected, do not reintroduce the previous NR colour.
#ifdef LEMMY_SCENE_SDR
   if(still&&hudMix<1.){
    float3 prior=historyIn.Load(int3(id.xy,0)).rgb;
    float jump=MaxRGB211(abs(prior-e))*255.,oldError=MaxRGB211(abs(prior-f))*255.;
    float newError=MaxRGB211(abs(e-f))*255.;
    float k=SceneHistoryWeight(jump,oldError,newError,MaxRGB211(f)*255.,hudMix,(flags&512)!=0);
    float activeShare=share.Load(int3(0,0,0));
    [branch]if(k>0&&jump>2.25&&oldError>2.25&&activeShare>0){
     float opposition=-dot(prior-f,e-f)*(255.*255.);
     [branch]if(opposition>.5||newError<.75){
      float localActivity=SceneLocalMotion(id.xy),nearChanges=0;
      [branch]if(activeShare<.4&&localActivity>.35){
       [unroll]for(int d=0;d<4;++d){
        int2 o=d==0?int2(3,0):d==1?int2(-3,0):d==2?int2(0,3):int2(0,-3);
        nearChanges+=Changed(uint2(clamp(int2(id.xy)+o,0,int2(w-1,h-1))))?1.f:0.f;
       }
      }
      float evidence=SceneMotionEvidence213(activeShare,localActivity,nearChanges);
      k*=SceneMotionKeep(jump,oldError,newError,opposition,localActivity,evidence);
     }
    }
    e+=k*clamp(prior-e,-4./255,4./255);
   }
#else
   if(still&&hudMix<1.){
    float3 prior=historyIn.Load(int3(id.xy,0)).rgb;
    e+=.85*clamp(prior-e,-4./255,4./255);
   }
#endif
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
    struct Settings
    {
        float tone = 0, colour = 0, hud = 0;
        bool dither = false, temporal = false, halo = false;
        bool adaptiveBlack = false, lightColour = false;
        // Tone and colour match 0..1 (0 off), ToneMatch.h. With it the adaptive black and highlight steps do not run.
        float levelMatch = 0;
        bool lateReference = false;
        bool Scene() const { return adaptiveBlack || lightColour; }
        bool Any() const { return tone > 0 || colour > 0 || hud > 0 || dither || temporal || halo || Scene(); }
    };

  private:
    Microsoft::WRL::ComPtr<ID3D12Device> device;
    Microsoft::WRL::ComPtr<ID3D12RootSignature> root;
    Microsoft::WRL::ComPtr<ID3D12PipelineState> blocks, shares, apply, sceneApply, surface;
    // 2.1.14: made on first use, when HUD or temporal history runs without tone and colour. Only an optimization:
    // Blocks writes the same changed share (and the OKLab means nothing reads then). A Changes program or pipeline
    // that cannot be made is tried once per guard; the guard keeps running with Blocks from that same frame on.
    Microsoft::WRL::ComPtr<ID3D12PipelineState> changes;
    bool changesFailed = false;
    std::string changesError;
    D3D12_CPU_DESCRIPTOR_HANDLE lateSlot {};
    // Made on first use. It has its own textures, programs and failure: without it the rest of the guard runs as
    // before.
    std::unique_ptr<ToneMatch> toneMatch;
    bool matchFailed = false, sceneFailed = false;
    std::string matchError;
    Resource retired[kSets];
    Microsoft::WRL::ComPtr<ID3D12DescriptorHeap> heap;
    // 2.1.15: the views Record writes that stay the same while the heap and the block, share and output textures do
    // (t3 t4 t6 u0 u1 u2 u3 u6) are written once per descriptor set and generation. A new heap, new textures,
    // released textures or RecordSurface (it replaces `output`) start a new generation, so every set is rewritten.
    UINT64 viewGeneration = 1;
    UINT64 setGeneration[kSets] {};
    UINT64 viewWrites = 0; // views Record and RecordSurface wrote, for the tests
    Resource blockFrame, blockAnswer, share, output, mask[2], previous[2], history[2];
    Settings last {};
    static constexpr UINT kBlock = 16;
    UINT current = 0, set = 0, idle = 0, frameIndex = 0, width = 0, height = 0;
    bool hudHistory = false;
    bool broken = false;
    std::atomic<bool> invalid { false };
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
    Resource Make(UINT w, UINT h, DXGI_FORMAT f, D3D12_RESOURCE_STATES initial = kRead)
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
        Check(device->CreateCommittedResource(&hp, D3D12_HEAP_FLAG_NONE, &rd, initial, nullptr, IID_PPV_ARGS(&r)));
        return r;
    }
    Microsoft::WRL::ComPtr<ID3D12PipelineState> Compile(const char* entry, const char* name, bool scene = false)
    {
        D3D12_COMPUTE_PIPELINE_STATE_DESC pd {};
        pd.pRootSignature = root.Get();
#ifdef LEMMY_GUARD_DXBC
        // MSBuild embeds the six variants. Driver-specific pipeline creation still runs on the game device.
        auto use = [&](const auto& code) { pd.CS = { code, sizeof(code) }; };
        if (scene)
            use(LemmyGuardDxbc::Scene);
        else if (std::strcmp(entry, "Apply") == 0)
            use(LemmyGuardDxbc::Apply);
        else if (std::strcmp(entry, "Surface") == 0)
            use(LemmyGuardDxbc::Surface);
        else if (std::strcmp(entry, "Blocks") == 0)
            use(LemmyGuardDxbc::Blocks);
        else if (std::strcmp(entry, "Changes") == 0)
            use(LemmyGuardDxbc::Changes);
        else if (std::strcmp(entry, "Share") == 0)
            use(LemmyGuardDxbc::Share);
        else
            throw std::runtime_error(name);
#endif
#if !defined(LEMMY_GUARD_DXBC) || defined(LEMMY_VERIFY_GUARD_DXBC)
        // Standalone source tests and the WARP equivalence check use the same reference compiler.
        Microsoft::WRL::ComPtr<ID3DBlob> b, e;
        const D3D_SHADER_MACRO defines[] = { { "LEMMY_SCENE_SDR", "1" }, { nullptr, nullptr } };
        const HRESULT hr = D3DCompile(GoruntuKorumaShader, sizeof(GoruntuKorumaShader), name, scene ? defines : nullptr,
                                      nullptr, entry, "cs_5_0", 0, 0, &b, &e);
        if (FAILED(hr))
            throw std::runtime_error(std::string("Lemmylevni image guard shader ") + entry + ": " +
                                     (e ? static_cast<const char*>(e->GetBufferPointer()) : "error"));
#ifdef LEMMY_GUARD_DXBC
        if (pd.CS.BytecodeLength != b->GetBufferSize() ||
            std::memcmp(pd.CS.pShaderBytecode, b->GetBufferPointer(), b->GetBufferSize()) != 0)
            throw std::runtime_error(std::string("Guard bytecode differs: ") + name);
#else
        pd.CS = { b->GetBufferPointer(), b->GetBufferSize() };
#endif
#endif
        Microsoft::WRL::ComPtr<ID3D12PipelineState> p;
        Check(device->CreateComputePipelineState(&pd, IID_PPV_ARGS(&p)));
        return p;
    }
    void BuildRoot(bool sr)
    {
        D3D12_DESCRIPTOR_RANGE ranges[2] = { { D3D12_DESCRIPTOR_RANGE_TYPE_SRV, 8, 0, 0, 0 },
                                             { D3D12_DESCRIPTOR_RANGE_TYPE_UAV, 8, 0, 0, 8 } };
        if (sr)
        {
            ranges[0] = { D3D12_DESCRIPTOR_RANGE_TYPE_SRV, 2, 0, 0, 0 };
            ranges[1] = { D3D12_DESCRIPTOR_RANGE_TYPE_UAV, 1, 3, 0, 2 };
        }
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
    }

#ifdef LEMMY_GUARD_DXBC
    // The worker owns a separate guard on this same device. It can only construct an immutable root and PSOs.
    // No descriptor heap, textures, context pointer, config, command list or logging crosses threads.
    enum Part : unsigned
    {
        Root = 1,
        Surface = 2,
        Blocks = 4,
        Share = 8,
        Apply = 16,
        Changes = 32,
        Scene = 64,
        Stop = 1024
    };
    struct Preparation
    {
        const unsigned plan;
        explicit Preparation(unsigned requested) : plan(requested) {}
        std::unique_ptr<GoruntuKoruma> staging;
        std::atomic<unsigned> published { 0 };
        const ULONGLONG start = GetTickCount64();

        // A time budget for starting new work. A driver call already in progress cannot be interrupted.
        bool Open() const
        {
            return !(published.load(std::memory_order_acquire) & Stop) && GetTickCount64() - start < 64;
        }
    };
    std::shared_ptr<Preparation> pending;

    void Fill(Preparation& job)
    {
        if (!job.Open())
            return;
        BuildRoot((job.plan & Surface) != 0);
        job.published.fetch_or(Root, std::memory_order_release);
        auto step = [&](Part bit, auto& slot, const char* entry, const char* name, bool scene = false)
        {
            if ((job.plan & bit) && job.Open())
            {
                slot = Compile(entry, name, scene);
                job.published.fetch_or(bit, std::memory_order_release);
            }
        };
        step(Surface, surface, "Surface", "Lemmylevni NR bright edge guard");
        step(Blocks, blocks, "Blocks", "Lemmylevni image guard: blocks");
        step(Share, shares, "Share", "Lemmylevni image guard: share");
        step(Apply, apply, "Apply", "Lemmylevni image guard: apply");
        step(Changes, changes, "Changes", "Lemmylevni image guard: changes");
        step(Scene, sceneApply, "Apply", "Lemmylevni image guard: scene SDR", true);
    }
    // There is one preparation slot per module: the tone match's programs follow the guard's own in the same task.
    void Prepare(unsigned plan, bool match = false) noexcept
    {
        if (!device || !Warm217::Enabled())
            return;
        if (root || pending)
            plan = 0;
        try
        {
            const auto tone = match && EnsureToneMatch() ? toneMatch->Reserve() : nullptr;
            if (!plan && !tone)
                return;
            std::shared_ptr<Preparation> job;
            if (plan)
            {
                job = std::make_shared<Preparation>(plan);
                job->staging = std::make_unique<GoruntuKoruma>(device.Get());
            }
            const auto work = [job, tone]
            {
                if (job)
                    job->staging->Fill(*job);
                if (tone)
                    tone->Run();
            };
            if (Warm217::Submit(work) && job)
                pending = std::move(job);
        }
        catch (...)
        {
            // Optional work. Even an allocation failure leaves the normal Build path untouched.
        }
    }
    bool Adopt(bool sr)
    {
        auto job = std::move(pending);
        if (!job)
            return false;
        const unsigned ready = job->published.fetch_or(Stop, std::memory_order_acq_rel);
        const auto& g = *job->staging;
        // The worker may still be compiling against this root. Copy only immutable, published references.
        if (!(ready & Root) || sr != bool(job->plan & Surface))
            return false;
        root = g.root;
        if (ready & Surface)
            surface = g.surface;
        if (ready & Blocks)
            blocks = g.blocks;
        if (ready & Share)
            shares = g.shares;
        if (ready & Apply)
            apply = g.apply;
        if (ready & Changes)
            changes = g.changes;
        if (ready & Scene)
            sceneApply = g.sceneApply;
        return true;
    }
#endif
    void Build(bool sr = false)
    {
        bool prepared = false;
#ifdef LEMMY_GUARD_DXBC
        prepared = Adopt(sr);
#endif
        if (!prepared)
            BuildRoot(sr);
        if (sr)
        {
            if (!prepared || !surface)
                surface = Compile("Surface", "Lemmylevni NR bright edge guard");
        }
        else
        {
            if (!prepared || !blocks)
                blocks = Compile("Blocks", "Lemmylevni image guard: blocks");
            if (!prepared || !shares)
                shares = Compile("Share", "Lemmylevni image guard: share");
            if (!prepared || !apply)
                apply = Compile("Apply", "Lemmylevni image guard: apply");
        }
        D3D12_DESCRIPTOR_HEAP_DESC hd {};
        hd.Type = D3D12_DESCRIPTOR_HEAP_TYPE_CBV_SRV_UAV;
        hd.NumDescriptors = kSets * kViews;
        hd.Flags = D3D12_DESCRIPTOR_HEAP_FLAG_SHADER_VISIBLE;
        Check(device->CreateDescriptorHeap(&hd, IID_PPV_ARGS(&heap)));
        ++viewGeneration;
    }
    // Context::Frame has already waited for the preceding submission.
    void Size(UINT w, UINT h)
    {
        if (output && width == w && height == h)
            return;
        ReleaseTextures();
        share = Make(1, 1, DXGI_FORMAT_R32_FLOAT);
        output = Make(w, h, DXGI_FORMAT_R16G16B16A16_FLOAT);
        width = w;
        height = h;
        const UINT bw = (w + kBlock - 1) / kBlock, bh = (h + kBlock - 1) / kBlock;
        blockFrame = Make(bw, bh, DXGI_FORMAT_R32G32B32A32_FLOAT);
        blockAnswer = Make(bw, bh, DXGI_FORMAT_R32G32B32A32_FLOAT);
        hudHistory = false;
        ++viewGeneration;
    }
    void ReleaseTextures()
    {
        blockFrame.Reset();
        blockAnswer.Reset();
        share.Reset();
        output.Reset();
        for (auto& old : retired)
            old.Reset();
        ReleaseHistory(false, false);
        width = height = current = 0;
        ++viewGeneration;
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

  public:
    ID3D12Resource* HudMask(UINT w, UINT h) const
    {
        return hudHistory && !invalid.load() && width == w && height == h ? mask[current].Get() : nullptr;
    }
    explicit GoruntuKoruma(ID3D12Device* d) : device(d) {}

  private:
    bool EnsureToneMatch() noexcept
    {
        if (!toneMatch && !matchFailed)
            try
            {
                toneMatch = std::make_unique<ToneMatch>(device.Get());
            }
            catch (const std::exception& e)
            {
                matchFailed = true;
                matchError = e.what();
            }
        return toneMatch != nullptr;
    }

  public:
    void PrepareSurface() noexcept
    {
#ifdef LEMMY_GUARD_DXBC
        Prepare(Surface);
#endif
    }
#ifdef LEMMY_GUARD_DXBC
    ~GoruntuKoruma()
    {
        if (pending)
            pending->published.fetch_or(Stop, std::memory_order_release);
    }
    template <class Options> void PreparePresent(const Options& cfg, DXGI_FORMAT format) noexcept
    {
        if (!Warm217::Enabled())
            return;
        const bool sdr8 = format == DXGI_FORMAT_R8G8B8A8_UNORM || format == DXGI_FORMAT_B8G8R8A8_UNORM;
        const bool sdr = cfg.MochizukiRenoSourceEncoding.value_or_default() <= 1u;
        const bool legacy = cfg.LemmyMatchMigrated;
        const bool tone =
            legacy && (cfg.LemmyToneFidelity.value_or_default() > 0 || cfg.LemmyColourFidelity.value_or_default() > 0);
        const bool scene = legacy && sdr && sdr8 &&
                           (cfg.LemmyAdaptiveBlack.value_or_default() || cfg.LemmyLightColour.value_or_default());
        const bool history =
            cfg.LemmyHudGuard.value_or_default() > 0 || (sdr8 && cfg.LemmyGuardTemporal.value_or_default());
        const bool other = tone || scene || history || cfg.LemmyDither.value_or_default() ||
                           (sdr && cfg.LemmyGuardHalo.value_or_default());
        const bool match = !legacy && sdr && cfg.LemmyLevelMatch.value_or_default() > 0;
        if (!other && !match)
            return;
        unsigned plan = other ? Blocks | Share | Apply : 0u;
        if (history && !tone)
            plan |= Changes;
        if (scene)
            plan |= Scene;
        Prepare(plan, match);
    }
#endif
    // Separate instance from Present. Both inputs describe the same render rect at (0,0).
    // The result is already readable. As in ResidualStabilizer, retain old allocations for pending lists.
    ID3D12Resource* RecordSurface(ID3D12GraphicsCommandList* c, const Frame& f, ID3D12Resource* result, UINT encoding)
    {
        if (!c || !result || !f.colour || result == f.colour || !f.width || !f.height || f.terminalImage ||
            encoding > 2u || broken || apply)
            return result;
        const auto src = f.colour->GetDesc(), dst = result->GetDesc();
        const auto usable = [&](const D3D12_RESOURCE_DESC& d)
        {
            if (d.Dimension != D3D12_RESOURCE_DIMENSION_TEXTURE2D || d.SampleDesc.Count != 1 ||
                d.DepthOrArraySize != 1 || (d.Flags & D3D12_RESOURCE_FLAG_DENY_SHADER_RESOURCE) || d.Width < f.width ||
                d.Height < f.height)
                return false;
            switch (ReadFormat(d.Format))
            {
            case DXGI_FORMAT_R16G16B16A16_FLOAT:
            case DXGI_FORMAT_R11G11B10_FLOAT:
            case DXGI_FORMAT_R8G8B8A8_UNORM:
            case DXGI_FORMAT_B8G8R8A8_UNORM:
                return true;
            case DXGI_FORMAT_R9G9B9E5_SHAREDEXP:
                return encoding == 0u || encoding == 2u; // RE Engine RGB9E5 is a linear SRV. Output remains FP16.
            case DXGI_FORMAT_R10G10B10A2_UNORM:
                return encoding == 1u; // Only when explicitly identified as SDR. Auto cannot exclude PQ here.
            default:
                return false;
            }
        };
        if (!usable(src) || !usable(dst))
            return result;
        const auto format = ReadFormat(src.Format);
        const bool hdr =
            encoding == 2u ||
            (!encoding && (format == DXGI_FORMAT_R16G16B16A16_FLOAT || format == DXGI_FORMAT_R11G11B10_FLOAT ||
                           format == DXGI_FORMAT_R9G9B9E5_SHAREDEXP));
        constexpr auto read = D3D12_RESOURCE_STATE_NON_PIXEL_SHADER_RESOURCE;
        constexpr auto write = D3D12_RESOURCE_STATE_UNORDERED_ACCESS;
        constexpr auto fp16 = DXGI_FORMAT_R16G16B16A16_FLOAT;
        if (!surface)
            Build(true);
        if (!output || width != dst.Width || height != dst.Height)
        {
            // Search the expiring slot too. A cycle of kSets + 1 different sizes needs exactly that texture.
            Resource next;
            for (auto& old : retired)
                if (old && old->GetDesc().Width == dst.Width && old->GetDesc().Height == dst.Height)
                {
                    next = std::move(old);
                    break;
                }
            retired[set].Reset();
            if (!next)
                next = Make(UINT(dst.Width), dst.Height, fp16, read);
            retired[set] = std::move(output);
            output = std::move(next);
            width = UINT(dst.Width);
            height = dst.Height;
        }
        else
            retired[set].Reset();
        const UINT stride = device->GetDescriptorHandleIncrementSize(D3D12_DESCRIPTOR_HEAP_TYPE_CBV_SRV_UAV);
        auto cpu = heap->GetCPUDescriptorHandleForHeapStart();
        auto gpu = heap->GetGPUDescriptorHandleForHeapStart();
        cpu.ptr += SIZE_T(set) * kViews * stride;
        gpu.ptr += UINT64(set) * kViews * stride;
        set = (set + 1) % kSets;
        ++viewGeneration; // this path writes its own layout and may replace `output`
        viewWrites += 3;
        auto view = [&](ID3D12Resource* r, DXGI_FORMAT fmt)
        {
            D3D12_SHADER_RESOURCE_VIEW_DESC v {};
            v.Format = fmt;
            v.Shader4ComponentMapping = D3D12_DEFAULT_SHADER_4_COMPONENT_MAPPING;
            v.ViewDimension = D3D12_SRV_DIMENSION_TEXTURE2D;
            v.Texture2D.MipLevels = 1;
            device->CreateShaderResourceView(r, &v, cpu);
            cpu.ptr += stride;
        };
        view(f.colour, format);
        view(result, ReadFormat(dst.Format));
        D3D12_UNORDERED_ACCESS_VIEW_DESC u {};
        u.Format = fp16;
        u.ViewDimension = D3D12_UAV_DIMENSION_TEXTURE2D;
        device->CreateUnorderedAccessView(output.Get(), nullptr, &u, cpu);
        UINT k[12] = { f.width, f.height, width, height, 0, 0, 0, 0, hdr ? 1u : 0u };
        ID3D12DescriptorHeap* heaps[] = { heap.Get() };
        Barrier(c, f.colour, f.colourState, read);
        Barrier(c, output.Get(), read, write);
        c->SetDescriptorHeaps(1, heaps);
        c->SetComputeRootSignature(root.Get());
        c->SetComputeRootDescriptorTable(0, gpu);
        c->SetComputeRoot32BitConstants(1, 12, k, 0);
        c->SetPipelineState(surface.Get());
        c->Dispatch((width + 7) / 8, (height + 7) / 8, 1);
        Barrier(c, output.Get(), write, read);
        Barrier(c, f.colour, read, f.colourState);
        idle = 0;
        return output.Get();
    }
    // Records the guard over result (read in a shader-readable state, as the compose reads it) and returns an FP16
    // texture of the frame's size in NON_PIXEL | PIXEL_SHADER_RESOURCE, or result itself when nothing is on. frame is
    // the game's frame in NON_PIXEL_SHADER_RESOURCE. bits10: the backbuffer has 10-bit channels.
    ID3D12Resource* Record(ID3D12GraphicsCommandList* c, ID3D12Resource* frame, ID3D12Resource* result, UINT w, UINT h,
                           Settings s, bool reset, bool bits10)
    {
        // The match comes first: the HUD, halo and history steps below then compare the game's frame with the corrected
        // picture, so nothing they give back to the game is corrected twice.
        if (s.levelMatch > 0)
        {
            s.adaptiveBlack = s.lightColour = false;
            if (EnsureToneMatch())
                result = toneMatch->Record(c, frame, result, w, h, s.levelMatch, s.lateReference);
        }
        else if (toneMatch)
            toneMatch->Idle();
        return RecordGuards(c, frame, result, w, h, s, reset, bits10);
    }

    // Root signature 1.0 uses volatile descriptors. Only t0 in the unsubmitted consumer list may change.
    // Its alpha is forced to 1 on verified input and 0 on fallback. The answer supplies the displayed alpha.
    void RebindFrame(ID3D12Resource* source) noexcept
    {
        if (lateSlot.ptr)
        {
            if (source)
            {
                D3D12_SHADER_RESOURCE_VIEW_DESC v {};
                v.Format = ReadFormat(source->GetDesc().Format);
                v.ViewDimension = D3D12_SRV_DIMENSION_TEXTURE2D;
                v.Shader4ComponentMapping =
                    D3D12_ENCODE_SHADER_4_COMPONENT_MAPPING(0, 1, 2, D3D12_SHADER_COMPONENT_MAPPING_FORCE_VALUE_1);
                v.Texture2D.MipLevels = 1;
                device->CreateShaderResourceView(source, &v, lateSlot);
                ++viewWrites;
            }
            else
                Invalidate();
            lateSlot = {};
        }
        if (toneMatch)
            toneMatch->RebindFrame(source);
    }

  private:
    ID3D12Resource* RecordGuards(ID3D12GraphicsCommandList* c, ID3D12Resource* frame, ID3D12Resource* result, UINT w,
                                 UINT h, Settings s, bool reset, bool bits10)
    {
        lateSlot = {};
        // Never retry a failed allocation every frame.
        if (sceneFailed)
            s.adaptiveBlack = s.lightColour = false;
        if (broken || !s.Any())
        {
            IdleGuards();
            return result;
        }
        // Everything that can fail comes before the first command: a failure leaves the list as it was.
        try
        {
            if (!pipeline())
                Build();
            if ((s.hud > 0 || s.temporal) && !(s.tone > 0 || s.colour > 0) && !changes && !changesFailed)
            {
                // Its own failure path: never `broken`, never retried. Nothing is recorded yet.
                try
                {
                    changes = Compile("Changes", "Lemmylevni image guard: changes");
                }
                catch (const std::exception& e)
                {
                    changes.Reset();
                    changesFailed = true;
                    changesError = e.what();
                }
                catch (...)
                {
                    changes.Reset();
                    changesFailed = true;
                    changesError = "unknown error";
                }
            }
            ReleaseHistory(s.hud > 0 || s.temporal, s.temporal);
            Size(w, h);
            // The adaptive black and highlight steps: their own failure path, like Changes (never `broken`, never
            // retried). Nothing is recorded yet.
            if (s.Scene() && !sceneApply)
            {
                try
                {
                    sceneApply = Compile("Apply", "Lemmylevni image guard: scene SDR", true);
                }
                catch (const std::exception& e)
                {
                    sceneFailed = true;
                    matchError = e.what();
                }
                catch (...)
                {
                    sceneFailed = true;
                    matchError = "unknown error";
                }
                if (sceneFailed)
                {
                    s.adaptiveBlack = s.lightColour = false;
                    if (!s.Any())
                    {
                        IdleGuards();
                        return result;
                    }
                }
            }
            if (s.temporal && !history[0])
            {
                history[0] = Make(w, h, DXGI_FORMAT_R16G16B16A16_FLOAT);
                history[1] = Make(w, h, DXGI_FORMAT_R16G16B16A16_FLOAT);
            }
            if (s.hud > 0 || s.temporal)
                EnsureHud();
        }
        catch (...)
        {
            ReleaseTextures();
            broken = true;
            throw;
        }
        const bool hudOn = s.hud > 0 || s.temporal;
        const bool invalidated = invalid.exchange(false);
        const bool hudReset = invalidated || !hudHistory || reset || last.temporal != s.temporal ||
                              last.tone != s.tone || last.colour != s.colour || last.hud != s.hud ||
                              last.adaptiveBlack != s.adaptiveBlack || last.lightColour != s.lightColour ||
                              last.halo != s.halo || last.dither != s.dither || last.levelMatch != s.levelMatch ||
                              last.lateReference != s.lateReference;
        last = s;
        hudHistory = hudOn;
        const UINT stride = device->GetDescriptorHandleIncrementSize(D3D12_DESCRIPTOR_HEAP_TYPE_CBV_SRV_UAV);
        auto cpu = heap->GetCPUDescriptorHandleForHeapStart();
        auto gpu = heap->GetGPUDescriptorHandleForHeapStart();
        cpu.ptr += SIZE_T(set) * kViews * stride;
        gpu.ptr += UINT64(set) * kViews * stride;
        // 2.1.15: the set's constant views are still this generation's: skip them, the address still moves on.
        const bool constants = setGeneration[set] != viewGeneration;
        setGeneration[set] = viewGeneration;
        set = (set + 1) % kSets;
        auto skip = [&](UINT views) { cpu.ptr += SIZE_T(views) * stride; };
        auto srv = [&](ID3D12Resource* r, DXGI_FORMAT format)
        {
            ++viewWrites;
            D3D12_SHADER_RESOURCE_VIEW_DESC v {};
            v.Format = format;
            v.ViewDimension = D3D12_SRV_DIMENSION_TEXTURE2D;
            v.Shader4ComponentMapping = D3D12_DEFAULT_SHADER_4_COMPONENT_MAPPING;
            if (lateSlot.ptr && lateSlot.ptr == cpu.ptr)
                v.Shader4ComponentMapping =
                    D3D12_ENCODE_SHADER_4_COMPONENT_MAPPING(0, 1, 2, D3D12_SHADER_COMPONENT_MAPPING_FORCE_VALUE_0);
            v.Texture2D.MipLevels = 1;
            device->CreateShaderResourceView(r, &v, cpu);
            cpu.ptr += stride;
        };
        auto uav = [&](ID3D12Resource* r, DXGI_FORMAT format)
        {
            ++viewWrites;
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
        if (s.lateReference)
            lateSlot = cpu;
        srv(frame, ReadFormat(frame->GetDesc().Format));
        srv(result, ReadFormat(result->GetDesc().Format));
        srv(prevIn, DXGI_FORMAT_R8G8B8A8_UNORM);
        if (constants)
        {
            srv(blockFrame.Get(), DXGI_FORMAT_R32G32B32A32_FLOAT);
            srv(blockAnswer.Get(), DXGI_FORMAT_R32G32B32A32_FLOAT);
        }
        else
            skip(2);
        srv(maskIn, DXGI_FORMAT_R16_FLOAT);
        if (constants)
            srv(share.Get(), DXGI_FORMAT_R32_FLOAT);
        else
            skip(1);
        srv(s.temporal ? history[current].Get() : nullptr, DXGI_FORMAT_R16G16B16A16_FLOAT);
        if (constants)
        {
            uav(blockFrame.Get(), DXGI_FORMAT_R32G32B32A32_FLOAT);
            uav(blockAnswer.Get(), DXGI_FORMAT_R32G32B32A32_FLOAT);
            uav(share.Get(), DXGI_FORMAT_R32_FLOAT);
            uav(output.Get(), DXGI_FORMAT_R16G16B16A16_FLOAT);
        }
        else
            skip(4);
        uav(maskNext, DXGI_FORMAT_R16_FLOAT);
        uav(prevNext, DXGI_FORMAT_R8G8B8A8_UNORM);
        if (constants)
            uav(nullptr, DXGI_FORMAT_R32_FLOAT); // u6: free
        else
            skip(1);
        auto* nextHistory = s.temporal ? history[1 - current].Get() : nullptr;
        uav(nextHistory, DXGI_FORMAT_R16G16B16A16_FLOAT);
        const UINT bw = (w + kBlock - 1) / kBlock, bh = (h + kBlock - 1) / kBlock;
        const UINT flags = (s.tone > 0 || s.colour > 0 ? 1u : 0u) | (s.dither ? 2u : 0u) | (hudOn ? 4u : 0u) |
                           (hudOn && hudReset ? 8u : 0u) | (bits10 ? 32u : 0u) | (s.halo ? 128u : 0u) |
                           (s.temporal ? 256u : 0u) | (s.adaptiveBlack ? 512u : 0u) | (s.lightColour ? 1024u : 0u) |
                           (s.lateReference ? 8192u : 0u);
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
        // Apply reads block means for tone/colour and Share needs them for HUD/history only. Without tone and colour
        // only the share of changed pixels is read (blockFrame.w): Changes computes it alone, the same way (2.1.14).
        // Blocks stands in when Changes could not be made.
        if ((flags & 1u) || hudOn)
        {
            Barrier(c, blockFrame.Get(), kRead, write);
            Barrier(c, blockAnswer.Get(), kRead, write);
            c->SetPipelineState((flags & 1u) || !changes ? blocks.Get() : changes.Get());
            c->Dispatch(bw, bh, 1);
            Barrier(c, blockFrame.Get(), write, kRead);
            Barrier(c, blockAnswer.Get(), write, kRead);
        }
        if (hudOn)
        {
            Barrier(c, share.Get(), kRead, write);
            c->SetPipelineState(shares.Get());
            c->Dispatch(1, 1, 1);
            Barrier(c, share.Get(), write, kRead);
        }
        Barrier(c, output.Get(), kRead, write);
        if (hudOn)
        {
            Barrier(c, maskNext, kRead, write);
            Barrier(c, prevNext, kRead, write);
        }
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
        idle = 0;
        return shown;
    }

  public:
    bool pipeline() const { return apply != nullptr; }
    // 2.1.14: the light HUD pass could not be made and Blocks runs in its place (same image). For a one-time log line.
    bool ChangesUnavailable() const { return changesFailed; }
    const std::string& ChangesError() const { return changesError; }
    // The tone and colour match could not be made (its programs or textures); the rest of the guard runs.
    bool MatchUnavailable() const { return matchFailed || (toneMatch && toneMatch->Failed()); }
    const std::string& MatchError() const { return !matchFailed && toneMatch ? toneMatch->Error() : matchError; }
    // Any thread: the HUD mask starts again.
    void Invalidate() { invalid = true; }
    // Only after the previous GPU submission has finished. Keep short interruptions cheap.
    void Idle()
    {
        if (toneMatch)
            toneMatch->Idle();
        IdleGuards();
    }

  private:
    void IdleGuards()
    {
        lateSlot = {};
        hudHistory = false;
        if (output && ++idle > kSets)
            ReleaseTextures();
    }
};
} // namespace AmdPreSr
