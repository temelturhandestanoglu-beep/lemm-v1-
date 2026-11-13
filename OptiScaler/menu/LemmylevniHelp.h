#pragma once
#include <imgui/imgui.h>

namespace Lemmylevni::UI
{
inline void Tooltip(const char* text, bool controlHovered = false)
{
    if (!text || !*text || (!controlHovered && !ImGui::IsItemHovered(ImGuiHoveredFlags_AllowWhenDisabled))) return;
    ImGui::BeginTooltip();
    ImGui::PushTextWrapPos(ImGui::GetFontSize() * 40.f);
    ImGui::TextUnformatted(text);
    ImGui::PopTextWrapPos();
    ImGui::EndTooltip();
}
inline void HelpMarker(const char* text)
{
    const bool controlHovered = ImGui::IsItemHovered(ImGuiHoveredFlags_AllowWhenDisabled);
    ImGui::SameLine();
    ImGui::TextDisabled("(?)");
    Tooltip(text, controlHovered);
}
} // namespace Lemmylevni::UI
