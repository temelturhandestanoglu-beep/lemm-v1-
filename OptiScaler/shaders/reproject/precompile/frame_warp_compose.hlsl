// The target already contains an exact copy of the game back buffer. On rejection leave it untouched.
cbuffer Params : register(b0)
{
    uint2 Size;
    float2 InvSize;
    uint2 DepthSize;
    float2 Padding;
    float UiDiffThreshold;
    float3 Reserved;
    uint4 Flags;
    float2 TanHalfFov;
    float2 InvTanHalfFov;
};
Texture2D<float4> Hudless : register(t0);
Texture2D<float4> PresentCopy : register(t1);
Texture2D<float> DepthMask : register(t4);
SamplerState BilinearClamp : register(s1);
RWTexture2D<float4> Present : register(u0);
RWStructuredBuffer<float4> Latched : register(u3);

[numthreads(16, 16, 1)]
void CSMain(uint3 tid : SV_DispatchThreadID)
{
    if (any(tid.xy >= Size) || all(Latched[3].xy == 0))
        return;

    float2 uv = (float2(tid.xy) + 0.5f) * InvSize;
    float4 original = PresentCopy.Load(int3(tid.xy, 0));
    float3 base = Hudless.Load(int3(tid.xy, 0)).rgb;
    if (any(abs(base - original.rgb) >= UiDiffThreshold) ||
        DepthMask.Load(int3(uint2(uv * DepthSize), 0)) > 0.0f)
        return;

    float2 ray = (uv - 0.5f) * float2(2, -2) * TanHalfFov;
    float3 rotated = ray.x * Latched[0].xyz + ray.y * Latched[1].xyz + Latched[2].xyz;
    if (rotated.z <= 0.0f)
        return;

    // Reduce the angular correction near the border, without borrowing from a previous frame.
    float2 margin = min(uv, 1.0f - uv);
    float weight = smoothstep(0.0f, 0.08f, min(margin.x, margin.y));
    float2 projected = 0.5f + rotated.xy * InvTanHalfFov * float2(0.5f, -0.5f) / rotated.z;
    float2 src = lerp(uv, projected, weight);
    if (any(min(src, 1.0f - src) < 0.5f * InvSize) ||
        DepthMask.SampleLevel(BilinearClamp, src, 0) > 0.0f)
        return;

    float3 colour = Hudless.SampleLevel(BilinearClamp, src, 0).rgb;
    Present[tid.xy] = float4(colour, original.a);
}
