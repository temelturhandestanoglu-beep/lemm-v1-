#pragma once
#include <cstdint>
#include <limits>

namespace mochi::native {
// D3D12/D3D11 fences report UINT64_MAX after device removal, not GPU completion.
inline constexpr bool fence_reached(uint64_t completed, uint64_t expected) {
    return completed != std::numeric_limits<uint64_t>::max() && completed >= expected;
}
} // namespace mochi::native
