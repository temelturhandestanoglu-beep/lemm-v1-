#pragma once

#include <bit>
#include <charconv>
#include <cstdint>
#include <optional>
#include <string>
#include <string_view>

// Only these three keys represent the same 1..3 preference. Keep other INI policies unchanged.
namespace PassStrengthIni
{
constexpr bool Applies(std::string_view key)
{
    return key == "MochizukiRenoFastStrength" || key == "MochizukiRenoSadeStrength" ||
           key == "MochizukiRenoExtrapolationStrength";
}

inline std::optional<float> Parse(std::string text)
{
    // Legacy std::to_string could emit a comma. There is no thousands grouping for a 1..3
    // strength. Accept one decimal point or comma, never a mixed or repeated separator.
    if (const auto comma = text.find(','); comma != std::string::npos)
        text[comma] = '.';

    const char* first = text.data();
    const char* end = first + text.size();
    if (first != end && *first == '+')
    {
        ++first;
        if (first == end || *first == '-')
            return std::nullopt;
    }

    float value = 0.f;
    const auto result = std::from_chars(first, end, value);
    // Bitwise finiteness also holds under /fp:fast. Existing PassStrength/MzSetting own clamping.
    if (result.ec != std::errc {} || result.ptr != end ||
        (std::bit_cast<uint32_t>(value) & 0x7f800000u) == 0x7f800000u)
        return std::nullopt;

    return value;
}

// Loading a partial profile fills the missing side from the old shared value, and restoring
// the selected method can replace that shared value in memory. Neither is a user edit.
struct Snapshot
{
    std::optional<float> shared, sade, extrapolation;
    bool operator==(const Snapshot&) const = default;
};

template <class Shared, class Separate>
Snapshot Capture(Shared& shared, Separate& sade, Separate& extrapolation)
{
    return { shared.value_as_chosen(), sade.value_as_chosen(), extrapolation.value_as_chosen() };
}

template <class Ini>
void SetValue(const char* section, const char* key, Ini& ini, std::optional<float> chosen)
{
    const auto old = ini.GetValue(section, key, nullptr);
    if (chosen == (old ? Parse(old) : std::nullopt))
        return; // No edit: preserve spelling, including an old comma, explicit default or absent key.

    if (!chosen)
    {
        ini.SetValue(section, key, "auto");
        return;
    }

    char text[32];
    const auto result = std::to_chars(text, text + sizeof(text) - 1, *chosen);
    if (result.ec == std::errc {})
    {
        *result.ptr = '\0';
        ini.SetValue(section, key, text);
    }
}
} // namespace PassStrengthIni
