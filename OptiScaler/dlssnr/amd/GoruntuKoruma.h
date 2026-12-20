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
// frame, u6 the tone and colour match cells (2.1.16; R32_FLOAT, typed loads of which every D3D12 device supports;
// unused and a null view before 2.1.16 and while the match is off).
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
RWTexture2D<float> matchGrid:register(u6);
// pad1: strength x 1024 for strict matching, and for the preceding RGB8 halo pass when both are enabled.
cbuffer Params:register(b0){uint w,h,bw,bh;float tone,colour,hud,sigma;uint flags,frameIndex,blockSize,pad1;}
// HALO_BEGIN
// Fit the NR edit between opposite sides of the original edge. A normal exposure or colour change
// follows that fit. An added bright fringe rises above it. Never blend neighbouring pixels into the image.
float3 ReduceHalo(int2 p,float3 f,float3 e,bool hdr){
 const float3 luma=float3(.2126,.7152,.0722);
 float y=dot(f,luma),z=dot(e,luma),lift=z-y;
 if(!(lift>(hdr?max(y*.012,1e-7):4./255.))||y<0)return e;
 float best=0,base=0,peak=0; uint axes=0;
 float gx=0,gy=0,support=0;bool onSide=false,flatAxis=false;
 // A softer edge needs two independent crossings AND evidence of a narrow band
 // continuing on both sides along the edge. Reuse this pass's existing samples.
 float softMax=0,softPair=0,bandError=1;
 float flatTolerance=hdr?max(y*.058,1e-6):5./255.;
 [unroll]for(int k=0;k<4;++k){
  int2 d=k==0?int2(4,0):k==1?int2(0,4):k==2?int2(4,4):int2(4,-4);
  int2 q=clamp(p+d,0,int2(w-1,h-1));
  int2 r=clamp(p-d,0,int2(w-1,h-1));
  float a=dot(frame.Load(int3(q,0)).rgb,luma),b=dot(frame.Load(int3(r,0)).rgb,luma);
  float da=dot(answer.Load(int3(q,0)).rgb,luma)-a,db=dot(answer.Load(int3(r,0)).rgb,luma)-b;
  if(k<2&&max(abs(a-y),abs(b-y))<flatTolerance)flatAxis=true;
  float gap=abs(a-b),top=max(a,b);
  // Do not remove an existing local peak, e.g. a lit hair or a title stroke.
  float reach=max(y-top,min(a,b)-y);
  float score=gap*(1-smoothstep(.025,.12,max(0.,reach)/max(gap,1e-7)));
  // A small highlight already above the brighter side can be a real reflection on a hard rim.
  score*=1-smoothstep(.003,.014,(y-top)/(hdr?max(top,1e-6):1.));
  bool crossing=score>(hdr?top*0.53:.14);
  bool clean=abs(da)<(hdr?max(a*0.027,top*0.0035):3.5/255.)&&abs(db)<(hdr?max(b*0.027,top*0.0035):3.5/255.);
  // For a common offset or gain accept only a centre on one side of the edge.
  // A clipped white endpoint alone cannot predict the edit on an anti-aliased edge.
  bool shift=min(da,db)>(hdr?top*.01:3.5/255.)&&max(da,db)<(hdr?top*.04:8.5/255.)&&abs(da-db)<=(hdr?top*.01:2.001/255.);
  bool gain=min(da,db)>(hdr?top*.0002:.5/255.)&&max(da,db)>top*.06&&max(da,db)<top*.125&&
    abs(da*b-db*a)<=(hdr?a*b*.01:top*.75/255.);
  bool side=min(abs(y-a),abs(y-b))<(hdr?max(.025*y,.0005*top):2./255.);
  if(!crossing&&side&&clean&&score>(hdr?top*.23:.068)){
   float soft=smoothstep(hdr?max(top*.23,1e-6):.068,hdr?max(top*.43,2e-6):.12,score);
   // Retain isolated highlights and edits larger than the underlying contrast.
   soft*=1-smoothstep(.78,1.25,lift/max(gap,1e-7));
   softPair=max(softPair,min(softMax,soft));softMax=max(softMax,soft);
  }
  // A clamped endpoint must not count the centre as its own supporting pixel.
  bool plus=q.x!=p.x||q.y!=p.y,minus=r.x!=p.x||r.y!=p.y;
  support=max(support,max(plus?da:0.,minus?db:0.));
  // Sobel normal from the same eight source samples.
  float slope=(a-b)*(k<2?2.:1.);
  gx+=slope*d.x;gy+=slope*d.y;
  if(plus&&minus){
   // At a staircase step one endpoint may cross the edge. Both must still match the lift.
   float spread=min(abs(a-y),abs(b-y));
   float mismatch=max(abs(da-lift),abs(db-lift));
   bandError=min(bandError,max(spread/flatTolerance,mismatch/lift));
  }
  clean=(clean&&(hdr||max(a+da,b+db)<.99))||(side&&(shift||gain||clean));
  if(crossing&&clean)++axes;
  if(crossing&&clean&&score>best){
   best=score;peak=top;onSide=side;
   float t=saturate((y-min(a,b))/max(gap,1e-7));
   base=a<b?lerp(da,db,t):lerp(db,da,t);
  }
 }
 bool hard=axes>=2&&best>0;
 float floorLift=hdr?max(y*.035,1e-6):3.5/255.;
 // At a bend, the true tangent can lie between the original four directions.
 // Check it at shorter range only for an unresolved bright edge candidate.
 bool unresolved=hard?support<.25*lift:(softPair>0&&bandError>.24&&lift>1.6*floorLift);
 [branch]if(unresolved&&max(abs(gx),abs(gy))>1e-7){
  float scale=(hard?3.:2.)/max(max(abs(gx),abs(gy)),1e-7);
  // For a hard edge, look three pixels along the contour with a subpixel bias
  // toward its boundary. A 3x3 glint alone cannot extend that far.
  int2 n=abs(gx)>=abs(gy)?int2(gx>0?1:-1,0):int2(0,gy>0?1:-1);
  float bias=hard?(y<peak-.5*best?.67:-.67):0.;
  int2 left=int2(round(-gy*scale+bias*n.x),round(gx*scale+bias*n.y));
  int2 right=int2(round(gy*scale+bias*n.x),round(-gx*scale+bias*n.y));
  int2 l=clamp(p+left,0,int2(w-1,h-1)),r=clamp(p+right,0,int2(w-1,h-1));
  if((l.x!=p.x||l.y!=p.y)&&(r.x!=p.x||r.y!=p.y)){
   float a=dot(frame.Load(int3(l,0)).rgb,luma),b=dot(frame.Load(int3(r,0)).rgb,luma);
   float da=dot(answer.Load(int3(l,0)).rgb,luma)-a,db=dot(answer.Load(int3(r,0)).rgb,luma)-b;
   support=max(support,max(da,db));
   // A one-pixel fringe can fall on the other side of a rounded sample.
   // Revisit only hard candidates that still look like isolated glints.
   [branch]if(hard&&support<.25*lift){
    int2 o=bias>0?p-n:p+n;
    // A shallow, one-pixel staircase can miss both rounded tangents. Where
    // the short sample still matches the centre (or the normal is axial),
    // try that one-pixel step over twice the distance, with the same two taps.
    int2 t=int2(-3*n.y,3*n.x);
    bool axial=flatAxis&&min(abs(gx),abs(gy))<.1*max(abs(gx),abs(gy));
    bool farL=onSide&&abs(n.x!=0?left.x:left.y)==1&&(axial||abs(a-y)<flatTolerance);
    bool farR=onSide&&abs(n.x!=0?right.x:right.y)==1&&(axial||abs(b-y)<flatTolerance);
    int2 u=clamp((farL?p+t:o)+left,0,int2(w-1,h-1));
    int2 v=clamp((farR?p-t:o)+right,0,int2(w-1,h-1));
    float du=dot(answer.Load(int3(u,0)).rgb-frame.Load(int3(u,0)).rgb,luma);
    float dv=dot(answer.Load(int3(v,0)).rgb-frame.Load(int3(v,0)).rgb,luma);
    // Ignore an unrelated glint or a partial sample at the active boundary.
    if(farL&&(abs(du-lift)>.25*lift||abs(n.x!=0?u.y-p.y:u.x-p.x)<6))du=0;
    if(farR&&(abs(dv-lift)>.25*lift||abs(n.x!=0?v.y-p.y:v.x-p.x)<6))dv=0;
    support=max((u.x!=p.x||u.y!=p.y)?du:0.,(v.x!=p.x||v.y!=p.y)?dv:0.);
   }
   float spread=min(abs(a-y),abs(b-y)),mismatch=max(abs(da-lift),abs(db-lift));
   bandError=min(bandError,max(spread/flatTolerance,mismatch/lift));
  }
 }
 if(!hard){
  float coherent=softPair*(1-smoothstep(.24,.60,bandError))*smoothstep(1.6,3.,lift/floorLift);
  [branch]if(coherent>0)
   return e+(f-e)*(.80*coherent*saturate(1-floorLift/lift));
  // A diffuse fringe can lift the entire near neighbourhood. Look across the silhouette for
  // a flat continuation of the darker side whose added light falls off with distance.
  float minLift=hdr?max(y*.45,1e-6):max(.18*y,8./255.);
  [branch]if(!(lift>minLift))return e;
  float safe=hdr?1.-smoothstep(.94,.995,lift/max(z,1e-7)):1.-smoothstep(.25,.45,lift);
  float first=0,second=0; float nx=0,ny=0,radial=0,weight=0;
  [unroll]for(int i=0;i<4;++i){
   int2 d=i==0?int2(16,0):i==1?int2(0,16):i==2?int2(12,12):int2(12,-12);
   int2 q=clamp(p+d,0,int2(w-1,h-1)),r=clamp(p-d,0,int2(w-1,h-1));
   float a=dot(frame.Load(int3(q,0)).rgb,luma),b=dot(frame.Load(int3(r,0)).rgb,luma);
   float lo=min(a,b),hi=max(a,b);
   float range=hdr?max(y*.65,1e-6):max(.42*y,15./255.);
   float agree=hdr?max(.44*y,.05*z):max(5./255.,.09*y);
   float edge=smoothstep(range,range*2.,hi-y)*(1-smoothstep(.55,1.8,abs(lo-y)/agree));
   int2 farPt=a<b?q:r;
   int2 step4=i==0?int2(4,0):i==1?int2(0,4):i==2?int2(3,3):int2(3,-3);
   int2 nearPt=clamp(a<b?p+step4:p-step4,0,int2(w-1,h-1));
   float m=dot(frame.Load(int3(nearPt,0)).rgb,luma);
   float dm=dot(answer.Load(int3(nearPt,0)).rgb,luma)-m;
   float df=dot(answer.Load(int3(farPt,0)).rgb,luma)-lo;
   float fall=lift-max(df,0.);
   float shape=smoothstep(.05,.3,dm/lift)*(1-smoothstep(1.2,1.75,dm/lift));
   float score=edge*shape*(1-smoothstep(.65,2.1,abs(m-y)/agree))*(1-smoothstep(.1,.24,abs(df)/lift));
   score*=smoothstep(.8,1.42,fall/minLift)*saturate((fall-.35*minLift)/lift);
   float orient=a>b?score:-score; nx+=orient*d.x;ny+=orient*d.y; radial+=score*dm;weight+=score;
   second=max(second,min(first,score));first=max(first,score);
  }
  [branch]if(!(second>0&&safe>0))return e;
  // A fringe continues along the edge and decays across it. A round point light tends
  // to decay in both directions. Only sample the tangent for a two-axis candidate.
  float norm=3./max(sqrt(nx*nx+ny*ny),1e-7);
  int2 along=int2(round(-ny*norm),round(nx*norm));
  int2 u=clamp(p+along,0,int2(w-1,h-1)),v=clamp(p-along,0,int2(w-1,h-1));
  float au=dot(frame.Load(int3(u,0)).rgb,luma),av=dot(frame.Load(int3(v,0)).rgb,luma);
  float du=dot(answer.Load(int3(u,0)).rgb,luma)-au,dv=dot(answer.Load(int3(v,0)).rgb,luma)-av;
  float match=smoothstep(.24,.62,min(du,dv)/lift)*smoothstep(.04,.35,((du+dv)*.5-radial/max(weight,1e-6))/lift);
  return e+(f-e)*safe*match*(.69*second+.22*min(first,second*4.));
 }

 // A small particle can lie right on a silhouette without continuing along it.
 if(support<.25*lift)return e;
 // The distant endpoints can straddle a wire close to a brighter background.
 // If the source is between the two levels, check for a genuine local extremum.
 [branch]if(!onSide){
  int2 across=abs(gx)>abs(gy)?int2(1,0):int2(0,1);
  int2 l=clamp(p+across,0,int2(w-1,h-1)),r=clamp(p-across,0,int2(w-1,h-1));
  float a=dot(frame.Load(int3(l,0)).rgb,luma),b=dot(frame.Load(int3(r,0)).rgb,luma);
  if(max(y-max(a,b),min(a,b)-y)>flatTolerance)return e;
 }
 float unit=hdr?max(peak,1e-6):1.;
 float edge=smoothstep(.09,.28,best/unit);
 float noise=hdr?max(y*.02,unit*.002):2./255.;
 float excess=lift-max(0.,base);
 float mix=edge*smoothstep(noise*2.5,noise*4.5,excess);
 // Only retract an increase toward the unmodified centre, never below it. No SDR clamp in linear light.
 return e+(f-e)*saturate(mix*max(0.,excess-noise)/max(lift,1e-7));
}
// HALO_END
)"
    R"(// Preserve NR's alpha and padding. Only the top-left active rect is a valid image.
[numthreads(8,8,1)]
void Surface(uint3 id:SV_DispatchThreadID){
 if(id.x>=bw||id.y>=bh)return;
 float4 a=answer.Load(int3(id.xy,0));
 if(id.x<w&&id.y<h){
  float3 f=frame.Load(int3(id.xy,0)).rgb;
  a.rgb=ReduceHalo(int2(id.xy),f,a.rgb,(flags&1)!=0);
 }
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
// Strict SDR. Given source F and NR answer A, intersect the closed integer intervals
// [min(0,F-A),max(0,F-A)] of EVERY pixel per channel. The largest common translation
// moves each pixel toward its reference without crossing it. A single right colour
// vetoes that component. All signed spatial RGB steps, even 1 code, stay identical.
// No temporal colour state, smoothing, subsampling, per-material or per-tile seams.
groupshared int3 gmLo[256],gmHi[256];
float Codes(){return (flags&32)?1023.:255.;}
void MergeRanges(uint t,int3 lo,int3 hi){
 gmLo[t]=lo;gmHi[t]=hi;
 GroupMemoryBarrierWithGroupSync();
 [unroll]for(uint n=128;n>0;n>>=1){
  if(t<n){gmLo[t]=min(gmLo[t],gmLo[t+n]);gmHi[t]=max(gmHi[t],gmHi[t+n]);}
  GroupMemoryBarrierWithGroupSync();
 }
}
// 16x16 lanes read four 16x16 quadrants. Inactive lanes cannot bias a partial tile.
[numthreads(16,16,1)]void Grid(uint3 g:SV_GroupID,uint t:SV_GroupIndex,uint3 gt:SV_GroupThreadID){
 int3 lo=1024,hi=-1024;
 [unroll]for(uint j=0;j<2;++j)[unroll]for(uint i=0;i<2;++i){
  uint2 p=g.xy*32+gt.xy+uint2(i,j)*16;
  if(all(p<uint2(w,h))){
   float4 f=frame.Load(int3(p,0));
   float3 a=answer.Load(int3(p,0)).rgb;
   int3 d=int3(round(saturate(f.rgb)*Codes()))-int3(round(saturate(a)*Codes()));
   // The late SRV carries validity in its forced alpha, independent of game alpha.
   if((flags&8192)&&f.a<.5)d=0;
   lo=min(lo,d);hi=max(hi,d);
  }
 }
 MergeRanges(t,lo,hi);
 if(t==0){
  [unroll]for(uint k=0;k<3;k++){
   matchGrid[uint2(g.x*6+k,g.y)]=gmLo[0][k];
   matchGrid[uint2(g.x*6+3+k,g.y)]=gmHi[0][k];
  }
 }
}
// One workgroup. The final row is disjoint from the tile ranges. No inter-group atomics.
[numthreads(256,1,1)]void Cells(uint t:SV_GroupIndex){
 uint nx=(w+31)/32,ny=(h+31)/32;
 int3 lo=1024,hi=-1024;
 [loop]for(uint tile=t;tile<nx*ny;tile+=256){
  uint2 p=uint2((tile%nx)*6,tile/nx);
  [unroll]for(uint k=0;k<3;k++){
   lo[k]=min(lo[k],(int)matchGrid[p+uint2(k,0)]);
   hi[k]=max(hi[k],(int)matchGrid[p+uint2(3+k,0)]);
  }
 }
 MergeRanges(t,lo,hi);
 if(t<3){
  int delta=max(0,gmLo[0][t])+min(0,gmHi[0][t]);
  // Round the common increment once. Rounding absolute pixels would erase odd steps.
  matchGrid[uint2(t,ny)]=round(float(delta)*(pad1/1024.));
 }
}
)"
    R"(// The legacy Scene entry must never run a group barrier or access the optional u6.
groupshared float matchCache[3];
[numthreads(8,8,1)]void MatchApply(uint3 id:SV_DispatchThreadID,uint lane:SV_GroupIndex){
  if(lane<3)matchCache[lane]=matchGrid[uint2(lane,(h+31)/32)];
  GroupMemoryBarrierWithGroupSync();
  if(id.x>=w||id.y>=h)return;
  float4 src=answer.Load(int3(id.xy,0));
  float3 shift=float3(matchCache[0],matchCache[1],matchCache[2]);
  float3 fixedCodes=(round(saturate(src.rgb)*Codes())+shift)/Codes();
  output[id.xy]=float4(shift==0?src.rgb:fixedCodes,src.a);
}
// Combined RGB8 path. Keep the standalone match and HDR / RGB10 routes unchanged.
// Bound the shift in display codes, using a single gain for the estimated RGB residual.
float Recovery217(float y,float drift,float tint,float peak,float mismatch){
 float highlight=28.f*smoothstep(155.f,205.f,y)*smoothstep(5.f,14.f,drift);
 float black=5.f*(1.f-smoothstep(18.f,48.f,y))*smoothstep(.5f,3.f,abs(drift));
 float colourCap=4.f*smoothstep(19.f,60.f,y)*smoothstep(3.f,9.f,tint);
 float cap=max(max(highlight,black),colourCap);
 return min(.625f,cap/max(peak,.0001f))*(1.f-smoothstep(2.f,6.f,mismatch));
}
// A newly recovered background must not inherit a bright rim from the last frame.
// Demand nearby changes for a reversal, or a fringe actually removed on this frame.
float Retention217(float jump,float oldError,float newError,float opposition,float nearby,float removed){
 float reversed=max(1.f-smoothstep(.25f,1.f,newError),smoothstep(.5f,2.5f,opposition));
 float turn=reversed*smoothstep(1.f,3.f,nearby);
 float rim=smoothstep(2.f,5.f,removed)*smoothstep(1.f,4.f,oldError-newError);
 return 1.f-max(turn,rim)*smoothstep(2.f,5.f,jump)*smoothstep(2.f,4.f,oldError);
}
// For a same-material neighbour, skip local recovery on both sides of a fine
// surviving step if their code corrections disagree. Keep uniform shifts eligible.
float Detail217(float sourceStep,float answerStep){
 return abs(sourceStep)>=.5f&&abs(sourceStep)<=4.5f&&abs(answerStep)>=.5f&&
        sourceStep*answerStep>0.f&&abs(sourceStep-answerStep)>=.5f?1.f:0.f;
}
float Black217(float support,float source,float answerCode,float residualCode,float tint){
 return support==4.f&&source<.5f&&answerCode<=5.5f&&residualCode<=5.f&&tint==0.f?1.f:0.f;
}
float Peak217(float3 c){return max(abs(c.x),max(abs(c.y),abs(c.z)));}
float3 Restore217(int2 p,float3 f,float3 a,float3 e){
 const float3 luma=float3(.2126,.7152,.0722);
 float y=dot(f,luma)*255.;
 float3 centre=(f-a)*255.;
 float drift=dot(centre,luma);
 // Avoid neighbour reads for matched areas, ordinary midtone exposure changes and isolated noise.
 if(Peak217(centre)<.5||(y>=48.&&(y<=155.||drift<=5.)&&Peak217(centre-drift)<=3.))return e;
 float3 sum=0;float weight=0,sx=0,sy=0;
 float fine=0,blackSupport=0;
 [unroll]for(int j=0;j<4;++j){
  int2 d=j==0?int2(1,0):j==1?int2(-1,0):j==2?int2(0,1):int2(0,-1);
  int2 q=clamp(p+d,0,int2(w-1,h-1));
  float3 n=frame.Load(int3(q,0)).rgb;
  float k=any(p!=q)?1.-smoothstep(6.,20.,Peak217(n-f)*255.):0.;
  if(j<2)sx=max(sx,k);else sy=max(sy,k);
  float3 other=answer.Load(int3(q,0)).rgb;
  sum+=k*(n-other)*255.;weight+=k;
  if((flags&16384)!=0 && k>0.){
   float3 ds=round(f*255.)-round(n*255.);
   float3 da=round(a*255.)-round(other*255.);
   fine=max(fine,max(Detail217(ds.r,da.r),max(Detail217(ds.g,da.g),Detail217(ds.b,da.b))));
   // Only exact source black and a coherent small neutral lift permit a full black correction.
   if(Peak217(n)<.5/255.&&Peak217(other-a)<.5/255.)blackSupport+=1.;
  }
 }
 // Require same-material support in both axes. Never copy a neighbour into this pixel.
 if(min(sx,sy)<=0.||fine>0.)return e;
 float3 bias=.5*(centre+sum/max(weight,1e-5));
 drift=dot(bias,luma);
 float gain=Recovery217(y,drift,Peak217(bias-drift),Peak217(bias),Peak217(centre-bias));
 float3 residual=round(f*255.)-round(saturate(e)*255.);
 float3 move=round(bias*(gain*min(sx,sy)*(pad1/1024.)));
 if((flags&16384)!=0&&Black217(blackSupport,Peak217(f)*255.,Peak217(a)*255.,
    Peak217(residual),Peak217(residual-residual.gbr))>0.)
  move=round(residual*(pad1/1024.));
 move=clamp(move,min(residual,0.),max(residual,0.));
 // Quantisation must not worsen either luma error or any pairwise channel-difference error.
 float3 left=residual-move;
 if(abs(dot(left,luma))>abs(dot(residual,luma))+.0001||any(abs(left-left.gbr)>abs(residual-residual.gbr)))return e;
 return saturate(e+move/255.);
}
[numthreads(8,8,1)]void Apply(uint3 id:SV_DispatchThreadID,uint3 g:SV_GroupID){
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
 // SDR edge halos only. Shadow correction uses the scene-aware path below.
 if(flags&128){
  float3 luma=float3(.2126,.7152,.0722);
  float y=dot(f,luma),z=dot(e,luma);
  // Measure the source range without flattening dark texture.
  float lo=y,hi=y;
  [unroll]for(int j=-2;j<=2;++j)[unroll]for(int i=-2;i<=2;++i){
   int2 q=clamp(int2(id.xy)+int2(i,j),0,int2(w-1,h-1));
   float v=dot(frame.Load(int3(q,0)).rgb,luma);lo=min(lo,v);hi=max(hi,v);
  }
  float excess=z-clamp(z,lo-3./255,hi+3./255);
  float correction=-smoothstep(.08,.20,hi-lo)*clamp(excess*.5,-.5/255,.5/255);
  e=saturate(e+correction);
  if(dot(a.rgb,luma)>y+7./255.)e=ReduceHalo(int2(id.xy),f,e,false);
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
    float keep=.85;
    [branch]if(pad1>0&&Peak217(prior-e)>2./255.&&Peak217(prior-f)>2./255.){
     float nearby=0;
     [unroll]for(int j=0;j<4;++j){
      int2 d=j==0?int2(3,0):j==1?int2(-3,0):j==2?int2(0,3):int2(0,-3);
      nearby+=Changed(uint2(clamp(int2(id.xy)+d,0,int2(w-1,h-1))))?1.:0.;
     }
     float removed=dot(a.rgb-e,float3(.2126,.7152,.0722))*255.;
     float k=Retention217(Peak217(prior-e)*255.,Peak217(prior-f)*255.,Peak217(e-f)*255.,
                          -dot(prior-f,e-f)*(255.*255.),nearby,removed);
     keep*=lerp(1.,k,pad1/1024.);
    }
    e+=keep*clamp(prior-e,-4./255,4./255);
   }
#endif
  }
  historyOut[id.xy]=float4(e,1);
 }
 // No feedback into either the HUD or the temporal state. Unverified late references returned above.
 [branch]if(pad1>0&&hudMix==0.)e=Restore217(int2(id.xy),f,a.rgb,e);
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
        // 2.1.16 tone and colour match 0..1 (0 off). With it the adaptive black and highlight steps do not run.
        float levelMatch = 0;
        bool lateReference = false;
        bool detail217 = false; // Strong Fast edits only, applied after the last history write.
        bool Scene() const { return adaptiveBlack || lightColour || levelMatch > 0; }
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
    // The last row of matchGrid holds the current frame's three signed offsets. No history is read.
    D3D12_CPU_DESCRIPTOR_HANDLE lateSlot {};
    std::unique_ptr<GoruntuKoruma> finalMatch;
    Microsoft::WRL::ComPtr<ID3D12PipelineState> matchSums, matchCells, matchApply;
    Resource matchGrid;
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
    static void UavBarrier(ID3D12GraphicsCommandList* c, ID3D12Resource* r)
    {
        D3D12_RESOURCE_BARRIER v {};
        v.Type = D3D12_RESOURCE_BARRIER_TYPE_UAV;
        v.UAV.pResource = r;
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
        // MSBuild embeds the nine variants. Driver-specific pipeline creation still runs on the game device.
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
        else if (std::strcmp(entry, "Grid") == 0)
            use(LemmyGuardDxbc::Grid);
        else if (std::strcmp(entry, "Cells") == 0)
            use(LemmyGuardDxbc::Cells);
        else if (std::strcmp(entry, "MatchApply") == 0)
            use(LemmyGuardDxbc::MatchApply);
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
        Match = 128,
        Grid = 256,
        Cells = 512,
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
        step(Match, matchApply, "MatchApply", "Lemmylevni image guard: matchapply");
        step(Grid, matchSums, "Grid", "Lemmylevni image guard: grid");
        step(Cells, matchCells, "Cells", "Lemmylevni image guard: cells");
    }
    void Prepare(unsigned plan) noexcept
    {
        if (!device || root || pending || !plan || !Warm217::Enabled())
            return;
        try
        {
            auto job = std::make_shared<Preparation>(plan);
            job->staging = std::make_unique<GoruntuKoruma>(device.Get());
            if (Warm217::Submit([job] { job->staging->Fill(*job); }))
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
        if (ready & Match)
            matchApply = g.matchApply;
        if (ready & Grid)
            matchSums = g.matchSums;
        if (ready & Cells)
            matchCells = g.matchCells;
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
        matchGrid.Reset();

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
        unsigned plan = Blocks | Share | Apply;
        if (history && !tone)
            plan |= Changes;
        if (scene)
            plan |= Scene;
        // Mixed settings use a second guard for the final match. Never prepare its PSOs on the first one.
        if (match && !other)
            plan |= Match | Grid | Cells;
        Prepare(plan);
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
            (!encoding && (format == DXGI_FORMAT_R16G16B16A16_FLOAT || format == DXGI_FORMAT_R11G11B10_FLOAT));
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
        // If other guards are active, certify against their actual output. Never feed a colour shift into their
        // histories, never overwrite a resource that is still being read. The common match-only path needs one output.
        if (s.levelMatch > 0)
        {
            s.adaptiveBlack = s.lightColour = false;
            const float strength = std::exchange(s.levelMatch, 0.f);
            if (s.Any())
            {
                // Only the SDR8 halo pass has the paired inputs for this combined correction.
                auto* protectedFrame =
                    RecordOne(c, frame, result, w, h, s, reset, bits10, s.halo && !bits10 ? strength : 0.f);
                if (protectedFrame == result || matchFailed)
                    return protectedFrame;
                try
                {
                    if (!finalMatch)
                        finalMatch = std::make_unique<GoruntuKoruma>(device.Get());
                    Settings only;
                    only.levelMatch = strength;
                    only.lateReference = s.lateReference;
                    return finalMatch->RecordOne(c, frame, protectedFrame, w, h, only, reset, bits10);
                }
                catch (const std::exception& e)
                {
                    matchFailed = true;
                    matchError = e.what();
                    return protectedFrame;
                }
            }
            s.levelMatch = strength;
        }
        if (finalMatch)
            finalMatch->Idle();
        return RecordOne(c, frame, result, w, h, s, reset, bits10);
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
        if (finalMatch)
            finalMatch->RebindFrame(source);
    }

  private:
    ID3D12Resource* RecordOne(ID3D12GraphicsCommandList* c, ID3D12Resource* frame, ID3D12Resource* result, UINT w,
                              UINT h, Settings s, bool reset, bool bits10, float combined = 0.f)
    {
        lateSlot = {};
        // Each shader family fails independently. Never retry a failed allocation every frame.
        const bool strict = s.levelMatch > 0;
        bool& failed = strict ? matchFailed : sceneFailed;
        const auto omitScene = [&]
        {
            if (strict)
                s.levelMatch = 0;
            else
                s.adaptiveBlack = s.lightColour = false;
        };
        if (failed)
            omitScene();
        if (broken || !s.Any())
        {
            Idle();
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
            // 2.1.16 tone and colour match: its own failure path, like Changes (never `broken`, never retried, only the
            // match is off). Nothing is recorded yet.
            if (s.Scene() && (strict ? !matchApply || !matchSums || !matchCells || !matchGrid : !sceneApply))
            {
                try
                {
                    if (s.levelMatch > 0 && !matchApply)
                        matchApply = Compile("MatchApply", "Lemmylevni image guard: matchapply");
                    if (s.levelMatch <= 0 && !sceneApply)
                        sceneApply = Compile("Apply", "Lemmylevni image guard: scene SDR", true);
                    if (s.levelMatch > 0 && !matchSums)
                        matchSums = Compile("Grid", "Lemmylevni image guard: grid");
                    if (s.levelMatch > 0 && !matchCells)
                        matchCells = Compile("Cells", "Lemmylevni image guard: cells");
                    if (s.levelMatch > 0 && !matchGrid)
                    {
                        matchGrid = Make((w + 31) / 32 * 6, (h + 31) / 32 + 1, DXGI_FORMAT_R32_FLOAT,
                                         D3D12_RESOURCE_STATE_UNORDERED_ACCESS);

                        ++viewGeneration; // u6 is one of the views written once per set and generation
                    }
                }
                catch (const std::exception& e)
                {
                    failed = true;
                    matchError = e.what();
                }
                catch (...)
                {
                    failed = true;
                    matchError = "unknown error";
                }
                if (failed)
                {
                    omitScene();
                    if (!s.Any())
                    {
                        Idle();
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
        const bool match = s.levelMatch > 0 && !matchFailed && matchApply && matchSums && matchCells && matchGrid;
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
            uav(matchGrid.Get(), DXGI_FORMAT_R32_FLOAT); // u6: the match cells, a null view before the match runs
        else
            skip(1);
        auto* nextHistory = s.temporal ? history[1 - current].Get() : nullptr;
        uav(nextHistory, DXGI_FORMAT_R16G16B16A16_FLOAT);
        const UINT bw = (w + kBlock - 1) / kBlock, bh = (h + kBlock - 1) / kBlock;
        const UINT flags = (s.tone > 0 || s.colour > 0 ? 1u : 0u) | (s.dither ? 2u : 0u) | (hudOn ? 4u : 0u) |
                           (hudOn && hudReset ? 8u : 0u) | (bits10 ? 32u : 0u) | (s.halo ? 128u : 0u) |
                           (s.temporal ? 256u : 0u) | (s.adaptiveBlack && !match ? 512u : 0u) |
                           (s.lightColour && !match ? 1024u : 0u) | (match ? 2048u : 0u) |
                           (s.lateReference ? 8192u : 0u) |
                           (s.detail217 && !bits10 && s.halo && combined > 0.f ? 16384u : 0u);
        const float strength = match ? s.levelMatch : combined;
        const UINT matchStrength = UINT(std::lround(std::clamp(strength, 0.f, 1.f) * 1024.f));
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
              matchStrength };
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
        // Reduce per-tile minima and maxima to three frame-wide certified offsets.
        if (match)
        {
            const UINT tilesX = (w + 31) / 32, tilesY = (h + 31) / 32;
            c->SetPipelineState(matchSums.Get());
            c->Dispatch(tilesX, tilesY, 1);
            UavBarrier(c, matchGrid.Get());
            c->SetPipelineState(matchCells.Get());
            c->Dispatch(1, 1, 1);
            UavBarrier(c, matchGrid.Get());
        }
        c->SetPipelineState(match ? matchApply.Get() : (s.Scene() ? sceneApply.Get() : apply.Get()));
        c->Dispatch((w + 7) / 8, (h + 7) / 8, 1);
        if (match)
            UavBarrier(c, matchGrid.Get());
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
    // 2.1.16: the tone and colour match could not be made (its programs or cells); the rest of the guard runs.
    bool MatchUnavailable() const { return matchFailed || (finalMatch && finalMatch->MatchUnavailable()); }
    const std::string& MatchError() const { return !matchFailed && finalMatch ? finalMatch->MatchError() : matchError; }
    // Any thread: the HUD mask starts again.
    void Invalidate() { invalid = true; }
    // Only after the previous GPU submission has finished. Keep short interruptions cheap.
    void Idle()
    {
        lateSlot = {};
        if (finalMatch)
            finalMatch->Idle();
        hudHistory = false;
        if (output && ++idle > kSets)
            ReleaseTextures();
    }
};
} // namespace AmdPreSr
