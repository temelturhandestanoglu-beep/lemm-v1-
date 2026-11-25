#pragma once

#include <cstdint>
#include <string_view>

namespace DlssgOptions
{
// Cache only the explicitly supported providers. Other custom DLLs keep their
// existing per-dispatch calls.
enum class ProviderIdentity : std::uint8_t { Uncached, Daniel, Anr };

constexpr bool IsAnrName(std::string_view name)
{
    constexpr std::string_view expected = "apex neural rendering fg";
    if (name.size() != expected.size())
        return false;
    for (std::size_t i = 0; i < name.size(); ++i)
    {
        const char ch = name[i] >= 'A' && name[i] <= 'Z' ? char(name[i] + ('a' - 'A')) : name[i];
        if (ch != expected[i])
            return false;
    }
    return true;
}

constexpr ProviderIdentity IdentifyProvider(bool daniel, bool custom, std::string_view customName)
{
    if (daniel)
        return ProviderIdentity::Daniel;
    return custom && IsAnrName(customName) ? ProviderIdentity::Anr : ProviderIdentity::Uncached;
}
}
