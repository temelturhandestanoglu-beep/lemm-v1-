#pragma once
// Single source for the package generator and standalone builds. The vertex shader is shared by
// the BGRA output pass and D3D11 depth capture. These are mod-owned programs, not game shaders.
namespace LemmyPresentSource
{
inline constexpr char PresentCompose[] =
    R"(Texture2D<float4> src:register(t0); RWTexture2D<float4> dst:register(u0); cbuffer C:register(b0){uint w,h;} [numthreads(8,8,1)] void main(uint3 p:SV_DispatchThreadID){if(p.x<w&&p.y<h)dst[p.xy]=src.Load(int3(p.xy,0));})";
inline constexpr char PresentDensify[] = R"(Texture2D<int2> src:register(t0); Texture2D<float> depth:register(t1);
                RWTexture2D<float2> dst:register(u0); Texture2D<uint> scd:register(t2);
                RWTexture2D<uint> held:register(u1); cbuffer C:register(b0){uint w,h,useDepth,hold;}
                [numthreads(8,8,1)] void main(uint3 p:SV_DispatchThreadID){
                if(p.x>=w||p.y>=h)return; float2 q=(float2(p.xy)+0.5)/8.0-0.5;
                int2 a=int2(floor(q)); float2 t=frac(q); uint sw,sh; src.GetDimensions(sw,sh);
                float zp=useDepth!=0?depth.Load(int3(p.xy,0)):0; float2 v=0; float sum=0;
                [unroll] for(int i=0;i<4;i++){int2 o=int2(i&1,i>>1);
                int2 b=clamp(a+o,int2(0,0),int2(sw-1,sh-1));
                float k=(o.x?t.x:1-t.x)*(o.y?t.y:1-t.y);
                if(useDepth!=0){int2 z=clamp(b*8+4,int2(0,0),int2(w-1,h-1));
                float zb=depth.Load(int3(z,0)); float r=abs(zp-zb)/max(max(zp,zb),1e-6)/0.1;
                k*=1.0/(1.0+r*r)+1e-3;}
                v+=k*float2(src.Load(int3(b,0)));sum+=k;}
                uint hv=held[p.xy];
                float2 m=hold!=0&&(scd.Load(int3(1,0,0))&1)!=0?f16tof32(uint2(hv,hv>>16)):v/max(sum,1e-9);
                dst[p.xy]=m;held[p.xy]=f32tof16(m.x)|(f32tof16(m.y)<<16);})";
inline constexpr char PresentVS[] =
    R"(float4 main(uint id:SV_VertexID):SV_Position {float2 p=float2((id<<1)&2,id&2);return float4(p*float2(2,-2)+float2(-1,1),0,1);})";
inline constexpr char PresentPS[] =
    R"(Texture2D<float4> src:register(t0);float4 main(float4 p:SV_Position):SV_Target {return src.Load(int3(p.xy,0));})";
inline constexpr char PresentDepth[] =
    R"(Texture2D<float> z:register(t0);float main(float4 p:SV_Position):SV_Target{return z.Load(int3(p.xy,0));})";
} // namespace LemmyPresentSource
