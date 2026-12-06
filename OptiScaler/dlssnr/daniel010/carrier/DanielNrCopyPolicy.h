#pragma once
#include <cstdint>
namespace LemmyFfxCopy
{
struct Shape
{
    std::uint32_t width, height, format, mips, layers, samples;
};
enum class Admission
{
    Copy,
    InvalidShape,
    Scaling,
    DifferentFormat
};
inline Admission Admit(const Shape& source, const Shape& target, std::uint32_t rw, std::uint32_t rh, std::uint32_t ow,
                       std::uint32_t oh)
{
    if (!rw || !rh || !ow || !oh || rw > 16384 || rh > 16384 || ow > 16384 || oh > 16384 || source.mips != 1 ||
        target.mips != 1 || source.layers != 1 || target.layers != 1 || source.samples != 1 || target.samples != 1 ||
        rw > source.width || rh > source.height || ow > target.width || oh > target.height)
        return Admission::InvalidShape;
    if (rw != ow || rh != oh)
        return Admission::Scaling;
    if (source.format != target.format)
        return Admission::DifferentFormat;
    return Admission::Copy;
}
} // namespace LemmyFfxCopy
