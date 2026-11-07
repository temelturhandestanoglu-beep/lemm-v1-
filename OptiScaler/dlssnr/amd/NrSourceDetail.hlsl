// Original Lemmylevni spatial composition, native D3D12 Present SDR only.
// Inputs are same-frame sRGB-coded source and already-resolved Mochizuki result.
// The network and its colour/exposure codec remain unchanged.
#include "NrSourceDetailCore.h"
Texture2D<float4> sourcePicture : register(t0);
Texture2D<float4> modelPicture : register(t1);
RWTexture2D<float4> composed : register(u0);
cbuffer Parameters : register(b0) { uint width,height; float strength; uint reserved; }
bool ValidPixel(float3 c){return NrSourceDetailValidSdr(c.r)&&NrSourceDetailValidSdr(c.g)&&NrSourceDetailValidSdr(c.b);}
float3 LinearPixel(float3 c){return float3(NrSourceDetailToLinear(c.r),NrSourceDetailToLinear(c.g),NrSourceDetailToLinear(c.b));}
float Luminance(float3 c){return dot(c,float3(.2126,.7152,.0722));}
[numthreads(8,8,1)]
void main(uint3 id:SV_DispatchThreadID)
{
    if(id.x>=width||id.y>=height)return;
    const int2 p=int2(id.xy);
    float4 model=modelPicture.Load(int3(p,0));
    if(!NrSourceDetailFinite(strength)||strength<=0.f||strength>1.f||!ValidPixel(model.rgb)){
        composed[id.xy]=model;return;
    }
    float s[9],n[9];int k=0;
    for(int y=-1;y<=1;++y)for(int x=-1;x<=1;++x){
        int2 q=clamp(p+int2(x,y),int2(0,0),int2(width-1,height-1));
        float3 a=sourcePicture.Load(int3(q,0)).rgb,b=modelPicture.Load(int3(q,0)).rgb;
        // Unsupported current-frame data rejects this correction; it is never
        // silently clamped or mislabelled as valid depth/motion guidance.
        if(!ValidPixel(a)||!ValidPixel(b)){composed[id.xy]=model;return;}
        s[k]=NrSourceDetailLog(Luminance(LinearPixel(a)));
        n[k]=NrSourceDetailLog(Luminance(LinearPixel(b)));++k;
    }
    float3 linearModel=LinearPixel(model.rgb);
    float stops=NrSourceDetailStops(s,n,strength);
    // Log-floor avoidance: near-black pixels keep their original model value.
    stops*=NrSourceDetailSmooth(1.f/4096.f,1.f/256.f,Luminance(linearModel));
    // Saturated highlights do not contain reliable source detail evidence.
    // Fade to identity near white rather than darkening a flat white model area.
    stops*=1.f-NrSourceDetailSmooth(.85f,1.f,max(linearModel.r,max(linearModel.g,linearModel.b)));
    if(abs(stops)<=1e-7f){composed[id.xy]=model;return;}
    float gain=NrSourceDetailGain(stops,max(linearModel.r,max(linearModel.g,linearModel.b)));
    if(gain==1.f){composed[id.xy]=model;return;}
    linearModel*=gain;
    float3 encoded=float3(NrSourceDetailToSrgb(linearModel.r),NrSourceDetailToSrgb(linearModel.g),NrSourceDetailToSrgb(linearModel.b));
    composed[id.xy]=float4(saturate(encoded),model.a);
}
