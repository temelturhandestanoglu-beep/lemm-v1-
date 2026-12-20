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

// Called only after a failed create. AddToVersionList can insert the driver at index zero.
// Keep the SDK's order and skip external providers (bit 31) and unrelated model entries.
inline std::optional<int> SdkRetry(const std::vector<uint64_t>& ids, uint64_t driver, int selected,
                                   std::optional<int> manual, bool hasContext)
{
    if (manual || hasContext || !driver || selected < 0 || static_cast<std::size_t>(selected) >= ids.size() ||
        ids[selected] != driver)
        return std::nullopt;

    for (std::size_t i = 0; i < ids.size(); ++i)
    {
        const auto id = static_cast<uint32_t>(ids[i]);
        const auto major = (id & 0x7fffffffu) >> 22;
        if (ids[i] != driver && !(id & 0x80000000u) && (major == 3 || major == 4))
            return static_cast<int>(i);
    }
    return std::nullopt;
}
} // namespace FsrProvider
