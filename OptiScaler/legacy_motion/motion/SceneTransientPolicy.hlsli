#ifndef NR_SCENE_TRANSIENT_POLICY
#define NR_SCENE_TRANSIENT_POLICY

// Shared by HLSL and CPU regression tests. A histogram cut can be vetoed only
// with positive spatial evidence, never just because the average got brighter.
#ifdef __cplusplus
#include <cmath>
#define NR_FINITE(x) std::isfinite(x)
#define NR_INLINE inline
#define NR_UINT unsigned
#else
#define NR_FINITE(x) isfinite(x)
#define NR_INLINE
#define NR_UINT uint
#endif

NR_INLINE bool NrTransientStable(float a, float b, float aa, float bb, float ab, float invalid)
{
    if (!(invalid == 0.0f) || !NR_FINITE(a) || !NR_FINITE(b) ||
        !NR_FINITE(aa) || !NR_FINITE(bb) || !NR_FINITE(ab))
        return false;
    const float va = aa - a * a;
    const float vb = bb - b * b;
    const float cov = ab - a * b;
    // Opaque/flat/clipped images cannot establish correspondence. These bounds
    // also keep cancellation in float moments from accepting near-zero variance.
    if (!(va >= 0.0004f && vb >= 0.0001f && cov > 0.0f))
        return false;
    const float slope = cov / va;
    return slope >= 0.25f && slope <= 4.0f && cov * cov >= 0.985f * va * vb;
}

NR_INLINE bool NrTransientSuppress(NR_UINT stableTiles, bool globalFit, bool hasPrevious)
{
    return hasPrevious && globalFit && stableTiles >= 8u;
}

#undef NR_FINITE
#undef NR_INLINE
#undef NR_UINT
#endif
