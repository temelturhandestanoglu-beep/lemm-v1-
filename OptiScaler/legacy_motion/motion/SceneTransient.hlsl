// Optional spatial confirmation of an EXISTING histogram cut. Same root and
// resources as SceneCut_Hlsl.h. Rows 19..27 hold prior samples; scratch 128..190
// is disjoint from divergence's row18 columns0..96 and counter255.
#include "SceneTransientPolicy.hlsli"
cbuffer Constants : register(b0)
{
    uint sizeX, sizeY, hasPrevious;
    float threshold;
    uint colorX, colorY, step;
    float whiteNits;
};
Texture2D<float> Luma : register(t0);
RWTexture2D<uint> State : register(u0);
RWTexture2D<uint> Cut : register(u1);
RWTexture2D<float> Distrust : register(u2);
groupshared float4 Moments[256]; // a,b,aa,bb
groupshared float2 Products[256]; // ab,invalid

[numthreads(256,1,1)]
void SceneTransientSample(uint3 group : SV_GroupID, uint i : SV_GroupIndex)
{
    uint2 tile = uint2(group.x % 3, group.x / 3);
    uint2 size = uint2(sizeX, sizeY);
    uint2 lo = tile * size / 3, hi = (tile + 1) * size / 3;
    uint2 xy = lo + ((uint2(i % 16, i / 16) * 2 + 1) * (hi - lo)) / 32;
    xy = min(xy, hi - 1);
    float b = Luma.Load(int3(xy,0));
    float a = hasPrevious != 0 ? asfloat(State[uint2(i,19+group.x)]) : b;
    State[uint2(i,19+group.x)] = asuint(b);
    bool valid = isfinite(a) && isfinite(b) && a >= 0 && b >= 0 && a <= 4 && b <= 4;
    // Do not let one invalid sample poison every group sum. It vetoes the fit.
    if (!valid) { a = 0; b = 0; }
    Moments[i] = float4(a,b,a*a,b*b) / 256.0;
    Products[i] = float2(a*b/256.0, valid ? 0.0 : 1.0);
    GroupMemoryBarrierWithGroupSync();
    for (uint stride = 128; stride > 0; stride >>= 1)
    {
        if (i < stride) { Moments[i] += Moments[i+stride]; Products[i] += Products[i+stride]; }
        GroupMemoryBarrierWithGroupSync();
    }
    if (i == 0)
    {
        uint x = 128 + group.x * 7;
        State[uint2(x,18)] = asuint(Moments[0].x);
        State[uint2(x+1,18)] = asuint(Moments[0].y);
        State[uint2(x+2,18)] = asuint(Moments[0].z);
        State[uint2(x+3,18)] = asuint(Moments[0].w);
        State[uint2(x+4,18)] = asuint(Products[0].x);
        State[uint2(x+5,18)] = asuint(Products[0].y);
        State[uint2(x+6,18)] = NrTransientStable(Moments[0].x,Moments[0].y,
            Moments[0].z,Moments[0].w,Products[0].x,Products[0].y) ? 1 : 0;
    }
}

[numthreads(1,1,1)]
void SceneTransientApply()
{
    if (hasPrevious == 0 || Cut[uint2(0,0)] == 0) return;
    float a=0,b=0,aa=0,bb=0,ab=0,invalid=0;
    uint stable=0;
    for (uint tile=0; tile<9; ++tile)
    {
        uint x=128+tile*7;
        a += asfloat(State[uint2(x,18)]) / 9.0;
        b += asfloat(State[uint2(x+1,18)]) / 9.0;
        aa += asfloat(State[uint2(x+2,18)]) / 9.0;
        bb += asfloat(State[uint2(x+3,18)]) / 9.0;
        ab += asfloat(State[uint2(x+4,18)]) / 9.0;
        invalid += asfloat(State[uint2(x+5,18)]);
        stable += State[uint2(x+6,18)];
    }
    if (NrTransientSuppress(stable, NrTransientStable(a,b,aa,bb,ab,invalid), true))
    {
        Cut[uint2(0,0)] = 0;
        Distrust[uint2(0,0)] = 0;
        // Cut[1] retains the unmodified histogram divergence for diagnostics.
    }
}
