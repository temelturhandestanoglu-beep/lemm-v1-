// legacy_decode with the near-black lift taken back in the same pass (legacy_dark.hlsli). A pixel the game drew at or above
// the gate comes out exactly as legacy_decode writes it.
#include "legacy_dark.hlsli"

VK_BINDING(5) RWTexture2D<float4> BlockMean : register(u1);

[numthreads(16, 16, 1)]
void main(uint3 dispatch_id : SV_DispatchThreadID) {
  const uint2 pixel = dispatch_id.xy;
  if (any(pixel >= Size)) return;
  const float4 source = OutputOriginal.Load(int3(pixel, 0));
  float3 result = ResolvePixel(pixel, source.rgb);
  const float untouched = Luminance(max(Original.Load(int3(pixel, 0)).rgb, 0.0));
  const float weight = DarkWeight(untouched);
  if (weight > 0.0) {
    // Bilinear between the block centres, as legacy_apply's: the sums first, their quotient after, so a block with few
    // near-black pixels counts for as little as it has.
    const int2 block_max = int2((Size + 31u) / 32u) - int2(1, 1);
    const float2 block_pos = (float2(pixel) + 0.5) / 32.0 - 0.5;
    const int2 b0 = clamp(int2(floor(block_pos)), int2(0, 0), block_max);
    const int2 b1 = min(b0 + int2(1, 1), block_max);
    const float2 f = saturate(block_pos - float2(b0));
    const float2 m = lerp(lerp(BlockMean.Load((int2)b0).xy, BlockMean.Load((int2)int2(b1.x, b0.y)).xy, f.x),
                          lerp(BlockMean.Load((int2)int2(b0.x, b1.y)).xy, BlockMean.Load((int2)b1).xy, f.x), f.y);
    const float lift = clamp(m.x / max(m.y, DarkShare), 0.0, DarkCap()) * weight;
    const float shown = Luminance(result);
    const float kept = max(shown - lift, min(shown, max(untouched - DarkSlack, 0.0)));
    // Its colour stays the model's own: every channel by the same share. But in a deep blue or red the strong channel is many
    // times the luminance, and its share would be many times the lift: there it gives DarkChannel times the lift and no more.
    if (kept < shown) {
      const float taken = shown - kept;
      result -= min(result * (taken / shown), DarkChannel * taken);
    }
  }
  Output[VK_OUTPUT_PIXEL(pixel)] = float4(result, source.a);
}
