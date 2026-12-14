#pragma once
#include <cstddef>
#include <cstdint>
#include <optional>
#include <vector>

namespace FsrProvider
{
// Keep the SDK's original order: saved indices, including zero, are user choices.
// The driver version ID is queried, never inferred from a star or a list position.
inline int Select(const std::vector<uint64_t>& ids, uint64_t driver, bool nativeFp8, std::optional<int> manual,
                  int fallback)
{
    if (manual && *manual >= 0 && static_cast<std::size_t>(*manual) < ids.size())
        return *manual;
    const uint32_t version = static_cast<uint32_t>(driver) & 0x7fffffffu;
    if (nativeFp8 && version >> 22 == 4 && version >= ((4u << 22) | (1u << 12) | 2u))
        for (std::size_t i = 0; i < ids.size(); ++i)
            if (ids[i] == driver)
                return static_cast<int>(i);
    return fallback;
}
} // namespace FsrProvider
