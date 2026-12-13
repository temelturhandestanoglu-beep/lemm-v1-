// Lab-only meter. All three sources are read-only SDR code values at the same pixel.
// A maximum of 36,864 samples keeps even the largest fixed-point sum in uint32.
Texture2D<float4> source : register(t0);
Texture2D<float4> neural : register(t1);
Texture2D<float4> guarded : register(t2);
RWStructuredBuffer<uint> stats : register(u0);
cbuffer Grid : register(b0) { uint2 size; uint2 grid; uint seed; }

float y255(float3 v) { return dot(saturate(v), float3(.2126,.7152,.0722))*255; }
float3 lab(float3 v)
{
    v = saturate(v);
    v = v <= .04045 ? v/12.92 : pow((v+.055)/1.055, 2.4);
    float3 lms = float3(dot(v,float3(.4122214708,.5363325363,.0514459929)),
                        dot(v,float3(.2119034982,.6806995451,.1073969566)),
                        dot(v,float3(.0883024619,.2817188376,.6299787005)));
    lms = pow(max(lms,0), 1./3.);
    return float3(dot(lms,float3(.2104542553,.7936177850,-.0040720468)),
                  dot(lms,float3(1.9779984951,-2.4285922050,.4505937099)),
                  dot(lms,float3(.0259040371,.7827717662,-.8086757660)));
}

void count(uint offset, float3 rgb, float3 original, float baseY, float leftY, float lo, float hi)
{
    float y = y255(rgb);
    float3 value = lab(rgb);
    float c = length(value.yz);
    float c0 = length(original.yz);
    InterlockedAdd(stats[offset+(uint)round(y)], 1u);
    InterlockedAdd(stats[offset+256], (uint)round(y*256));
    InterlockedAdd(stats[offset+257], (uint)round(c*65536));
    InterlockedAdd(stats[offset+258], (uint)round(length(value-original)*32768));
    if (c > .03 && c0 > .03) {
        float angle = abs(atan2(original.y*value.z-original.z*value.y, dot(original.yz,value.yz)));
        InterlockedAdd(stats[offset+259], (uint)round(degrees(angle)*256));
        InterlockedAdd(stats[offset+260], 1u);
    }
    if (baseY <= 32) {
        InterlockedAdd(stats[offset+261], (uint)round(y*256));
        InterlockedAdd(stats[offset+262], 1u);
    }
    if (hi-lo > 40) {
        float excess = max(0,max(lo-y,y-hi));
        InterlockedAdd(stats[offset+263], (uint)round(excess*256));
        InterlockedAdd(stats[offset+264], 1u);
    }
    if (hi-lo > 0.5 && hi-lo < 8) {
        InterlockedAdd(stats[offset+265], abs(round(y)-round(leftY))==1 ? 1u : 0u);
        InterlockedAdd(stats[offset+266], 1u);
    }
}

[numthreads(8,8,1)]
void Meter(uint3 tid : SV_DispatchThreadID)
{
    if (any(tid.xy>=grid)) return;
    uint2 a = tid.xy * size / grid;
    uint2 b = (tid.xy + 1) * size / grid;
    uint h = (tid.x + tid.y*grid.x + seed*7919u) * 747796405u + 2891336453u;
    h = ((h >> ((h >> 28u) + 4u)) ^ h) * 277803737u;
    h = (h >> 22u) ^ h;
    int2 p = int2(a + uint2(h & 65535u, h >> 16u) % (b-a));
    int2 left = max(p-int2(1,0),int2(0,0));
    float3 s = source.Load(int3(p,0)).rgb;
    float3 base = lab(s);
    float sy = y255(s);
    float lo = sy, hi = sy;
    [loop] for (int j=-2;j<=2;j++)
    [loop] for (int i=-2;i<=2;i++) {
        int2 q = clamp(p+int2(i,j),int2(0,0),int2(size)-1);
        float y = y255(source.Load(int3(q,0)).rgb);
        lo=min(lo,y); hi=max(hi,y);
    }
    count(0, s,base,sy,y255(source.Load(int3(left,0)).rgb),lo,hi);
    count(268, neural.Load(int3(p,0)).rgb,base,sy,y255(neural.Load(int3(left,0)).rgb),lo,hi);
    count(536, guarded.Load(int3(p,0)).rgb,base,sy,y255(guarded.Load(int3(left,0)).rgb),lo,hi);
}
