#pragma once
#include <string_view>

namespace DlssNr::Backend
{
enum class Kind
{
    Mochizuki,
    Off,
};

// Legacy and automatic selections use the sole NR engine. Explicit opt-out survives upgrades.
inline Kind ParseKind(std::string_view raw)
{
    auto eq = [](std::string_view a, std::string_view b)
    {
        if (a.size() != b.size())
            return false;
        for (size_t i = 0; i < a.size(); ++i)
        {
            const unsigned char ca = static_cast<unsigned char>(a[i]);
            const unsigned char cb = static_cast<unsigned char>(b[i]);
            const auto lo = [](unsigned char c)
            { return (c >= 'A' && c <= 'Z') ? static_cast<char>(c - 'A' + 'a') : static_cast<char>(c); };
            if (lo(ca) != lo(cb))
                return false;
        }
        return true;
    };
    return eq(raw, "off") || eq(raw, "none") ? Kind::Off : Kind::Mochizuki;
}
} // namespace DlssNr::Backend
