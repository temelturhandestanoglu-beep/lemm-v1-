#pragma once
// DLSSG camera convention adapted from OptiScaler 51092dba. The projection can
// disagree with the game-supplied planes and horizontal FOV, especially on UE.
#include <bit>
#include <cmath>
#include <cstdint>
#include <cstring>
#include <limits>
#include <numbers>
#include <utility>

namespace CameraProjection
{
// Release builds use /fp:fast. Classify sentinels before doing floating point arithmetic.
inline bool Finite(float v) { return (std::bit_cast<uint32_t>(v) & 0x7f800000u) != 0x7f800000u; }
inline bool Positive(float v) { return Finite(v) && v > 0.f && v < 1.e30f; }
inline constexpr float Infinity = std::numeric_limits<float>::infinity();
inline constexpr double FarRatio = 1.e6;

struct Frustum
{
    float nearPlane, farPlane, verticalFov;
    bool Infinite() const { return std::bit_cast<uint32_t>(farPlane) == 0x7f800000u; }
    // FFX requires two ordered finite distances even with its infinite-depth flag.
    float DispatchFar(bool xe) const
    {
        if (xe || !Infinite())
            return farPlane;
        return nearPlane < 1.e6f ? nearPlane + 1.f : nearPlane * 2.f;
    }
};

inline bool GetFrustum(const void* viewToClip, Frustum& out)
{
    if (!viewToClip)
        return false;
    float m[4][4];
    std::memcpy(m, viewToClip, sizeof m);
    for (const auto& row : m)
        for (float v : row)
            if (!Finite(v))
                return false;

    // Row-vector perspective, including off-axis jitter in row 2. Orthographic,
    // identity, empty and oblique projections retain the game's separate values.
    const double b = m[1][1], c = m[2][2], d = m[3][2], e = m[2][3];
    if (m[0][0] == 0 || b == 0 || d == 0 || std::abs(e) != 1 || m[3][3] != 0 ||
        m[0][2] != 0 || m[1][2] != 0 || m[0][3] != 0 || m[1][3] != 0)
        return false;

    // Solve z_ndc = c*e + d/distance at 0 and 1. Determine geometric order
    // independently of the reported depth direction, which still controls FG.
    constexpr double unbounded = std::numeric_limits<double>::max();
    const double atZero = c == 0 ? unbounded : -d / (c * e);
    const double atOne = c * e == 1 ? unbounded : d / (1 - c * e);
    const bool reverse = std::abs(atOne) < std::abs(atZero);
    const double n = reverse ? atOne : atZero, f = reverse ? atZero : atOne;
    if (!(n > 0 && n < 1.e30))
        return false;
    const bool infinite = std::abs(f) > n * FarRatio;
    if (!infinite && (f <= n || f >= 1.e30))
        return false;
    const float vfov = float(2. * std::atan(1. / std::abs(b)));
    if (!Positive(float(n)) || vfov <= 1.e-5f || vfov >= std::numbers::pi_v<float> ||
        (!infinite && float(f) <= float(n)))
        return false;
    out = { float(n), infinite ? Infinity : float(f), vfov };
    return true;
}

inline Frustum Resolve(const void* matrix, bool orthographic, float n, float f, float vfov)
{
    Frustum result {};
    if (!orthographic && GetFrustum(matrix, result))
        return result;
    if (Positive(f) && ((Positive(n) && n > f) || std::bit_cast<uint32_t>(n) == 0x7f800000u))
        std::swap(n, f);
    if (!Positive(n))
        n = 0.1f;
    if (!Positive(f) || f <= n || double(f) > double(n) * FarRatio)
        f = Infinity;
    if (Positive(vfov) && vfov > 10.f)
        vfov *= std::numbers::pi_v<float> / 180.f;
    if (!Positive(vfov) || vfov <= 1.e-5f || vfov >= std::numbers::pi_v<float>)
        vfov = std::numbers::pi_v<float> / 2.f;
    return { n, f, vfov };
}
} // namespace CameraProjection
