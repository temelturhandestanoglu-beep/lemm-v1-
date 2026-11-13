#pragma once
#include "LemmylevniTurkish.h"
#include <algorithm>
#include <array>
#include <cstring>
#include <iterator>
#include <string>
#include <string_view>

namespace Lemmylevni::Locale
{
inline const Entry* FindEntry(std::string_view english)
{
    const auto found = std::lower_bound(std::begin(Catalogue), std::end(Catalogue), english,
        [](const Entry& entry, std::string_view key) { return entry.english < key; });
    return found != std::end(Catalogue) && found->english == english ? found : nullptr;
}
inline const char* Translate(const char* english)
{
    if (!english) return english;
    const auto* entry = FindEntry(english);
    return entry ? entry->turkish : english;
}

namespace Detail
{
// Render-time formatting cannot recover varargs. Match only authored templates,
// keep their captured bytes, and translate string captures recursively. This is
// display-only: neither the caller's buffer nor any ImGui ID is ever changed.
using Captures = std::array<std::string_view, 12>;
inline bool ValidCapture(std::string_view value, char kind)
{
    if (kind == 's') return true;
    if (kind == 'c') return value.size() == 1;
    if (value.empty()) return false;
    bool digit = false;
    for (char ch : value) {
        if (ch >= '0' && ch <= '9') { digit = true; continue; }
        if (ch == ' ') continue;
        if (kind == 'i' && (ch == '-' || ch == '+')) continue;
        if (kind == 'f' && (ch == '-' || ch == '+' || ch == '.' || ch == 'e' || ch == 'E')) continue;
        if (kind == 'x' && ((ch >= 'a' && ch <= 'f') || (ch >= 'A' && ch <= 'F') || ch == 'x' || ch == 'X')) continue;
        return false;
    }
    return digit;
}

inline bool Match(const PatternPart* parts, std::size_t count, std::size_t index,
                  std::string_view text, std::size_t offset, Captures& captures,
                  std::size_t& consumed, bool full, unsigned& budget)
{
    if (!budget) return false;
    --budget;
    if (index == count) {
        consumed = offset;
        return !full || offset == text.size();
    }
    const auto& part = parts[index];
    if (part.slot < 0) {
        if (!text.substr(offset).starts_with(part.literal)) return false;
        return Match(parts, count, index + 1, text, offset + part.literal.size(), captures, consumed, full, budget);
    }
    if (index + 1 == count) {
        const auto value = text.substr(offset);
        if (!ValidCapture(value, part.kind)) return false;
        captures[part.slot] = value;
        consumed = text.size();
        return true;
    }
    const auto& next = parts[index + 1];
    // A numeric field followed directly by %s must consume its whole number.
    // Otherwise 1080 could become 1 + "080...", hiding the nested status text.
    if (next.slot >= 0 && part.kind != 's') {
        std::size_t end = offset;
        while (end < text.size() && ValidCapture(text.substr(offset, end + 1 - offset), part.kind)) ++end;
        while (end > offset && text[end - 1] == ' ') --end;
        if (end == offset) return false;
        captures[part.slot] = text.substr(offset, end - offset);
        return Match(parts, count, index + 1, text, end, captures, consumed, full, budget);
    }
    std::size_t end = offset;
    while (end <= text.size() && budget) {
        if (next.slot < 0) {
            end = text.find(next.literal, end);
            if (end == std::string_view::npos) return false;
        }
        const auto value = text.substr(offset, end - offset);
        if (ValidCapture(value, part.kind)) {
            captures[part.slot] = value;
            if (Match(parts, count, index + 1, text, end, captures, consumed, full, budget)) return true;
        }
        ++end;
        if (budget) --budget;
    }
    return false;
}

inline std::string TranslateValue(std::string_view text, unsigned depth, unsigned& budget);

inline std::string Render(const PatternEntry& pattern, const Captures& captures,
                          unsigned depth, unsigned& budget)
{
    std::string result;
    for (std::size_t i = 0; i < pattern.targetCount; ++i) {
        const auto& part = PatternParts[pattern.target + i];
        if (part.slot < 0) result.append(part.literal);
        else if (part.kind == 's' && depth < 5)
            result.append(TranslateValue(captures[part.slot], depth + 1, budget));
        else result.append(captures[part.slot]);
    }
    return result;
}

inline std::string TranslateValue(std::string_view text, unsigned depth, unsigned& budget)
{
    if (const auto* entry = FindEntry(text)) return entry->turkish;
    if (depth > 5 || text.empty() || text.size() > 4096 || !budget) return std::string(text);
    for (bool full : {true, false}) {
        for (const auto& pattern : Patterns) {
            if (!budget) return std::string(text);
            const auto* parts = PatternParts + pattern.source;
            if (parts[0].slot < 0 && !text.starts_with(parts[0].literal)) continue;
            // Composite fragments must have both literal boundaries. Otherwise
            // a wildcard could consume unknown vendor diagnostics or a path.
            if (!full && (parts[0].slot >= 0 || parts[pattern.sourceCount - 1].slot >= 0)) continue;
            Captures captures {};
            std::size_t consumed = 0;
            if (!Match(parts, pattern.sourceCount, 0, text, 0, captures, consumed, full, budget)) continue;
            if (!consumed) continue;
            auto result = Render(pattern, captures, depth, budget);
            if (consumed < text.size()) result += TranslateValue(text.substr(consumed), depth + 1, budget);
            return result;
        }
    }
    return std::string(text);
}
} // namespace Detail

inline std::string TranslateDisplay(std::string_view text)
{
    unsigned budget = 16384;
    return Detail::TranslateValue(text, 0, budget);
}
} // namespace Lemmylevni::Locale
