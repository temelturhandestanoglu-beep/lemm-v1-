#pragma once

static const char* aeFallbackShader104 = R"(
// Failure-only current real-frame output. Source bounds are the active render
// rectangle, not the texture allocation (which can contain uninitialized padding).
cbuffer Params : register(b0)
{
    uint2 RenderSize;
    uint OutputWidth;
    uint OutputHeight;
    float DeltaTime;
    uint Reset;
    uint PassIndex;
    float PreExposure;
};
Texture2D<float4> Color : register(t0);
RWTexture2D<float4> Output : register(u1);
[numthreads(16, 16, 1)]
void CSMain(uint3 id : SV_DispatchThreadID)
{
    if (id.x >= OutputWidth || id.y >= OutputHeight) return;
    const float2 position = (float2(id.xy) + 0.5f) * float2(RenderSize) / float2(OutputWidth, OutputHeight) - 0.5f;
    const int2 base = int2(floor(position));
    const float2 fraction = frac(position);
    const int2 limit = int2(RenderSize) - 1;
    const float4 a = Color.Load(int3(clamp(base, int2(0, 0), limit), 0));
    const float4 b = Color.Load(int3(clamp(base + int2(1, 0), int2(0, 0), limit), 0));
    const float4 c = Color.Load(int3(clamp(base + int2(0, 1), int2(0, 0), limit), 0));
    const float4 d = Color.Load(int3(clamp(base + int2(1, 1), int2(0, 0), limit), 0));
    Output[id.xy] = lerp(lerp(a, b, fraction.x), lerp(c, d, fraction.x), fraction.y);
}
)";
