#pragma once
#include <bit>
#include <cstdint>

namespace xefg
{
// Also valid under /fp:fast and -ffast-math: a NaN must never become evidence.
inline bool DynamicFinite(double value)
{
    return (std::bit_cast<std::uint64_t>(value) & UINT64_C(0x7ff0000000000000)) !=
           UINT64_C(0x7ff0000000000000);
}

class DynamicFrameFilter
{
    unsigned run_ = 0;
  public:
    // Ignore up to two isolated stalls. From the third consecutive long frame
    // every sample is admitted, including sustained intervals above 250 ms.
    // Resetting the run on its third frame would misclassify sustained load.
    bool Accept(double frameMs, double averageMs)
    {
        const bool longFrame = frameMs > 250.0 || (averageMs > 0 && frameMs > averageMs * 2.5);
        if (!longFrame) { run_ = 0; return true; }
        if (run_ < 3) ++run_;
        return run_ >= 3;
    }
    void Reset() { run_ = 0; }
};
} // namespace xefg
