#pragma once
#include <imgui/imgui.h>
#include "LemmylevniTranslation.h"
#include <algorithm>
#include <cstring>
#include <cstdio>
#include <string>
#include <iterator>
#include <map>
#include <string_view>

namespace Lemmylevni::Locale
{
inline std::string_view Normalize(std::string_view)
{
    return "tr";
}

using DynamicCatalogue = std::map<std::string, std::string, std::less<>>;
inline thread_local DynamicCatalogue* ActiveDynamicCatalogue = nullptr;

// Immutable exact catalogue plus bounded display-only template matching. The
// render scope owns all translated storage, preserving caller buffers and IDs.
inline void TranslateSpan(const char*& text, const char*& end)
{
    if (!text || text == end) return;
    const auto size = end ? static_cast<size_t>(end - text) : std::strlen(text);
    if (ActiveDynamicCatalogue)
    {
        const auto found = ActiveDynamicCatalogue->find(std::string_view(text, size));
        if (found != ActiveDynamicCatalogue->end())
        {
            text = found->second.c_str();
            end = text + found->second.size();
            return;
        }
    }
    if (const auto* entry = FindEntry(std::string_view(text, size)))
    {
        text = entry->turkish;
        end = text + std::strlen(text);
        return;
    }
    if (ActiveDynamicCatalogue && ActiveDynamicCatalogue->size() < 512 && size <= 4096)
    {
        const auto original = std::string_view(text, size);
        auto translated = TranslateDisplay(original);
        const auto [entry, added] = ActiveDynamicCatalogue->try_emplace(std::string(original), std::move(translated));
        text = entry->second.c_str();
        end = text + entry->second.size();
    }
}
inline const char* TranslateFormat(const char* english)
{
    if (!english) return english;
    const auto* entry = FindEntry(english);
    // Literal percentage prose is valid display text, but not a printf template.
    // Never let translation alter the number/type/order of varargs consumed.
    return entry && entry->formatSafe ? entry->turkish : english;
}
inline bool DrawLanguageSelector(std::string& language)
{
    const bool changed = language != "tr";
    language = "tr";
    ImGui::TextUnformatted("Arayüz dili: Türkçe");
    return changed;
}
// Return the exact original label for hashing. Only display callbacks consult
// its translated span; a ### suffix would itself change the original hash.
template<class... Args>
inline std::string PrintLabel(const char* format, Args... args)
{
    auto print = [&](const char* pattern) {
        const int size = std::snprintf(nullptr, 0, pattern, args...);
        if (size < 0) return std::string(format);
        std::string text(static_cast<size_t>(size), '\0');
        std::snprintf(text.data(), text.size() + 1, pattern, args...);
        return text;
    };
    const auto original = print(format);
    const auto* displayFormat = ImGui::TranslateTextFormat(format);
    const auto visible = print(displayFormat);
    if (ActiveDynamicCatalogue && visible != original)
        ActiveDynamicCatalogue->insert_or_assign(original.substr(0, original.find("##")),
                                                  visible.substr(0, visible.find("##")));
    return original;
}
// The callbacks exist only while this menu is built. All old language values
// normalize to Turkish. Nested scopes restore their caller; engine keys stay raw.
class Scope
{
    DynamicCatalogue dynamicCatalogue;
    DynamicCatalogue* previousDynamic;
    ImGui::DisplayTextTranslator previousDisplay;
    ImGui::TextFormatTranslator previousFormat;
public:
    explicit Scope(std::string_view)
        : previousDynamic(ActiveDynamicCatalogue),
          previousDisplay(ImGui::SetDisplayTextTranslator(TranslateSpan)),
          previousFormat(ImGui::SetTextFormatTranslator(TranslateFormat))
    {
        ActiveDynamicCatalogue = &dynamicCatalogue;
    }
    ~Scope()
    {
        ActiveDynamicCatalogue = previousDynamic;
        ImGui::SetDisplayTextTranslator(previousDisplay);
        ImGui::SetTextFormatTranslator(previousFormat);
    }
    Scope(const Scope&) = delete;
    Scope& operator=(const Scope&) = delete;
};
} // namespace Lemmylevni::Locale
