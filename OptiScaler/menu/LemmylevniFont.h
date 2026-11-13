#pragma once
#include <imgui/imgui.h>
#include "font/Hack_Compressed.h"
#include <filesystem>

namespace Lemmylevni::UI {
inline ImFont* AddMenuFont(ImFontAtlas& atlas, float size, const char* customPath = nullptr)
{
    // Latin Extended-A covers every Turkish letter; punctuation is embedded too.
    static const ImWchar glyphs[] = {0x0020, 0x017F, 0x2010, 0x2026, 0};
    ImFontConfig config;
    ImFont* font = nullptr;
    std::error_code error;
    if (customPath && *customPath && std::filesystem::is_regular_file(
            std::filesystem::path(reinterpret_cast<const char8_t*>(customPath)), error))
        font = atlas.AddFontFromFileTTF(customPath, size, &config, glyphs);
    if (font)
    {
        // Keep the chosen face; supply glyphs it lacks from the embedded font.
        config.MergeMode = true;
        atlas.AddFontFromMemoryCompressedBase85TTF(hack_compressed_compressed_data_base85, size, &config, glyphs);
        return font;
    }
    return atlas.AddFontFromMemoryCompressedBase85TTF(hack_compressed_compressed_data_base85, size, &config, glyphs);
}
} // namespace Lemmylevni::UI
