Texture2D<float4> Source : register(t0);
RWTexture2D<float4> Destination : register(u0);

[numthreads(16, 16, 1)]
void CSMain(uint3 id : SV_DispatchThreadID)
{
    uint width, height;
    Destination.GetDimensions(width, height);
    if (id.x >= width || id.y >= height)
        return;

    float4 color = Source.Load(int3(id.xy, 0));
    [unroll]
    for (uint channel = 0; channel < 4; ++channel)
        if (asuint(color[channel]) == 0x7f800000u)
            color[channel] = 65504.0f;
    Destination[id.xy] = color;
}
