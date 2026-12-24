// The model's lift on the near-black pixels of each 32 x 32 block, weighted by their darkness, and their share of the block
// (legacy_dark.hlsli). It reads the untouched frame and the model's own answer, never the output: it runs before the
// decode, also when the frame is written where it lies.
#include "legacy_dark.hlsli"

VK_BINDING(5) RWTexture2D<float4> BlockMean : register(u1);

groupshared float2 BlockPart[256];

[numthreads(16, 16, 1)]
void main(uint3 group_id : SV_GroupID, uint3 group_thread : SV_GroupThreadID) {
  const uint thread_index = group_thread.y * 16u + group_thread.x;
  const uint2 base = group_id.xy * 32u + group_thread.xy * 2u;
  float2 sum = 0.0;
  for (uint y = 0u; y < 2u; ++y) {
    for (uint x = 0u; x < 2u; ++x) {
      const uint2 pixel = base + uint2(x, y);
      if (all(pixel < Size)) {
        const float3 original = OutputOriginal.Load(int3(pixel, 0)).rgb;
        const float untouched = Luminance(max(Original.Load(int3(pixel, 0)).rgb, 0.0));
        const float weight = DarkWeight(untouched);
        if (weight > 0.0) {
          const float lift = Luminance(ResolvePixel(pixel, original)) - untouched;
          sum += float2(clamp(lift, -DarkCap(), DarkCap()), 1.0) * weight;
        }
      }
    }
  }
  BlockPart[thread_index] = sum;
  GroupMemoryBarrierWithGroupSync();
  if (thread_index == 0u) {
    float2 total = 0.0;
    [unroll(16)]
    for (uint i = 0u; i < 256u; ++i) total += BlockPart[i];
    const uint2 span = min(uint2(32u, 32u), Size - group_id.xy * 32u);
    BlockMean[group_id.xy] = float4(total / float(span.x * span.y), 0.0, 0.0);
  }
}
