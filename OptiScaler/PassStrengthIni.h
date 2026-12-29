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

// 0 disables the cap. FrameLimit already caps each interval at 100 s.
// The same rate feeds 32-bit microsecond timers, including frame generation batches.
inline bool ValidCap(float value)
{
    // Keep the zero check integer-only. Under fast math Clang can otherwise emit
    // an unordered float compare and treat NaN or a subnormal menu input as zero.
    const volatile auto raw = std::bit_cast<uint32_t>(value);
    const uint32_t bits = raw;
    return (bits & 0x7fffffffu) == 0 || (bits >= std::bit_cast<uint32_t>(0.01f) && bits < 0x7f800000u);
}

inline std::optional<float> Parse(std::string text, bool fpsLimit = false)
{
    // Legacy std::to_string could emit a comma. These INI values have no digit grouping.
    // Accept one decimal point or comma, never a mixed or repeated separator.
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

    if (fpsLimit && !ValidCap(value))
        return std::nullopt;

    return value;
}

inline bool TryParse(const std::string& text, float& value)
{
    if (const auto number = Parse(text))
    {
        value = *number;
        return true;
    }
    return false;
}

// Match the six fractional digits used by the old writer, without inheriting LC_NUMERIC.
inline std::string Fixed(float value)
{
    if ((std::bit_cast<uint32_t>(value) & 0x7f800000u) == 0x7f800000u)
        return "auto";
    char text[64];
    const auto result = std::to_chars(text, text + sizeof(text), value, std::chars_format::fixed, 6);
    return result.ec == std::errc {} ? std::string(text, result.ptr) : "auto";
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
    const bool fpsLimit = std::string_view(key) == "FramerateLimit";
    if (chosen == (old ? Parse(old, fpsLimit) : std::nullopt))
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
