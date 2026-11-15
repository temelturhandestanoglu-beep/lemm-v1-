#pragma once
#include <bit>
#include <cmath>
#include <cstdint>

namespace StreamlineProjection
{
// Streamline reserves FLT_MAX for missing values. Keep this check under /fp:fast.
inline bool PositiveDistance(float value)
{
    const auto bits = std::bit_cast<uint32_t>(value);
    return bits > 0 && bits < 0x7f7fffffu;
}

inline bool InfiniteFar(float nearPlane, float farPlane)
{
    return PositiveDistance(nearPlane) &&
           (farPlane == 0.f || std::bit_cast<uint32_t>(farPlane) == 0x7f800000u);
}

// For a positive distance s, NDC depth is e*c + d/s (e is the handedness sign).
// Commit the complete result only for a supported perspective projection.
template<class Constants>
void Recover(Constants& data, bool reversed)
{
    const auto& m = data.cameraViewToClip;
    const float sign = m[2].w;
    if ((sign != 1.f && sign != -1.f) || m[3].w != 0.f || m[0].z != 0.f || m[1].z != 0.f ||
        m[0].w != 0.f || m[1].w != 0.f || !PositiveDistance(m[1].y))
        return;

    if ((std::bit_cast<uint32_t>(m[2].z) & 0x7fffffffu) >= 0x7f7fffffu ||
        (std::bit_cast<uint32_t>(m[3].z) & 0x7fffffffu) >= 0x7f7fffffu)
        return;

    const double a = double(sign) * m[2].z;
    const double d = m[3].z;
    const double nearDen = (reversed ? 1.0 : 0.0) - a;
    const double farDen = (reversed ? 0.0 : 1.0) - a;
    if (nearDen == 0.0)
        return;
    const auto nearPlane = static_cast<float>(d / nearDen);
    const auto farPlane = farDen == 0.0 ? 0.f : static_cast<float>(d / farDen);
    if (!PositiveDistance(nearPlane) ||
        (farDen != 0.0 && (!PositiveDistance(farPlane) || farPlane <= nearPlane)))
        return;
    data.cameraNear = nearPlane;
    data.cameraFar = farPlane;
    data.cameraFOV = static_cast<float>(2.0 * std::atan(1.0 / m[1].y));
}
}
