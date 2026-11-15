#pragma once
#include <cstdint>
#include <cstring>
#include <limits>

namespace AmdPreSr::ResidualMath
{
// /fp:fast can remove isfinite and flush a floating comparison's subnormal
// input. Inspect IEEE bits so every positive finite value is kept unchanged.
inline float SanitizePreExposure(float value) noexcept
{
    static_assert(sizeof(float) == sizeof(std::uint32_t) && std::numeric_limits<float>::is_iec559);
    std::uint32_t bits = 0;
    std::memcpy(&bits, &value, sizeof(bits));
    const bool positiveFinite = (bits & 0x80000000u) == 0 && (bits & 0x7fffffffu) != 0 &&
                                (bits & 0x7f800000u) != 0x7f800000u;
    return positiveFinite ? value : 1.f;
}
}
