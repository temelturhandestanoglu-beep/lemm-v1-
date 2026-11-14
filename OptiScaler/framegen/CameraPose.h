#pragma once

#include <bit>
#include <cmath>
#include <cstdint>

namespace CameraPose
{
// Streamline initializes missing position and basis components to FLT_MAX.
// Compare bits because the host is built with fast floating-point math.
inline bool Supplied(float value)
{
    return (std::bit_cast<uint32_t>(value) & 0x7fffffffu) < 0x7f7fffffu;
}

inline bool Usable(const float (&position)[3], const float (&right)[3],
                   const float (&up)[3], const float (&forward)[3])
{
    for (unsigned i = 0; i < 3; ++i)
        if (!Supplied(position[i]) || !Supplied(right[i]) || !Supplied(up[i]) || !Supplied(forward[i]))
            return false;

    // Either handedness is valid. The position itself can be the world origin.
    const float determinant = right[0] * (up[1] * forward[2] - up[2] * forward[1]) +
                              right[1] * (up[2] * forward[0] - up[0] * forward[2]) +
                              right[2] * (up[0] * forward[1] - up[1] * forward[0]);
    return Supplied(determinant) && std::abs(determinant) > 0.00001f;
}
}
