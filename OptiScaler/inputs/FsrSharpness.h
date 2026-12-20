#pragma once

#include <algorithm>
#include <bit>
#include <cstdint>

namespace FsrInput
{
// NGX has a single strength field. When sharpening is disabled the game may
// leave the strength untouched, so clear the old value without reading it.
template <class Dispatch> inline float Sharpness(const Dispatch& desc)
{
    if (!desc.enableSharpening)
        return 0.0f;

    // Check the IEEE-754 exponent directly, including in /fp:fast builds.
    const float value = desc.sharpness;
    if ((std::bit_cast<std::uint32_t>(value) & 0x7F800000u) == 0x7F800000u)
        return 0.0f;

    return std::clamp(value, 0.0f, 1.0f);
}
} // namespace FsrInput
