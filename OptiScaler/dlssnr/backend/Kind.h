#pragma once
#include <string_view>

namespace DlssNr::Backend
{
enum class Kind { Mochizuki, Off, Daniel };

// Selection does not establish asset availability or running model work.
// Unknown/retired engine names fail closed; the default remains Mochizuki.
inline Kind ParseKind(std::string_view raw)
{
    const auto equal = [](std::string_view a, std::string_view b)
    {
        if (a.size() != b.size()) return false;
        for (size_t i = 0; i < a.size(); ++i)
        {
            auto c = static_cast<unsigned char>(a[i]);
            if (c >= 'A' && c <= 'Z') c += 'a' - 'A';
            if (c != static_cast<unsigned char>(b[i])) return false;
        }
        return true;
    };
    if (raw.empty() || equal(raw, "auto") || equal(raw, "mochizuki") || equal(raw, "lmxxf")) return Kind::Mochizuki;
    if (equal(raw, "daniel") || equal(raw, "neuralhub")) return Kind::Daniel;
    return Kind::Off;
}
inline Kind ActiveKind(Kind requested) { return requested; }
inline bool HasFrameRoute(Kind selected) { return selected == Kind::Mochizuki || selected == Kind::Daniel; }
}
