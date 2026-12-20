#pragma once
#include <cstdint>

// The pinned signed SDK was audited for this provider. Never treat a position
// in ffxQuery's result list, or a marketing version string, as an ABI.
namespace LemmyAmd22
{
inline constexpr uint64_t Native402 = 0xf600000001000002ULL;
inline constexpr bool Eligible(bool requested, bool nativeDx12, bool exclusive, unsigned vendor, unsigned device)
{
    return requested && nativeDx12 && exclusive && vendor == 0x1002 && device >= 0x7550 && device <= 0x759f;
}
inline constexpr bool ValidCount(uint64_t count) { return count > 0 && count <= 256; }
inline int Select(const uint64_t* ids, const char* const* names, uint64_t count, bool amd, int configured)
{
    if (!ValidCount(count) || !ids || !names)
        return -1;
    if (amd)
    {
        for (uint64_t i = 0; i < count; ++i)
            if (ids[i] == Native402 && names[i] && *names[i])
                return static_cast<int>(i);
        return -1;
    }
    const int index = configured >= 0 && static_cast<uint64_t>(configured) < count ? configured : 0;
    return names[index] && *names[index] ? index : -1;
}
}
