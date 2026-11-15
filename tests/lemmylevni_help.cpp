#include <cassert>
#include <cstring>
#include <iostream>
#include <string>
#if __has_include("../OptiScaler/menu/LemmylevniHelp.h")
#include "../OptiScaler/menu/LemmylevniHelp.h"
#include "../OptiScaler/include/imgui/imgui_internal.h"
int main()
{
    ImGui::CreateContext();
    auto& io = ImGui::GetIO(); io.IniFilename = nullptr;
    io.DisplaySize = ImVec2(1000, 800); io.DeltaTime = 1.f / 60;
    io.BackendFlags |= ImGuiBackendFlags_RendererHasTextures; io.Fonts->AddFontDefault();
    ImVec2 target; std::string text;
    auto frame = [&](bool disabled) {
        ImGui::NewFrame(); ImGui::LogToBuffer(); ImGui::SetNextWindowPos(ImVec2(20, 20)); ImGui::SetNextWindowSize(ImVec2(700, 500));
        ImGui::Begin("Lemmylevni Edition", nullptr, ImGuiWindowFlags_NoSavedSettings);
        ImGui::BeginDisabled(disabled); bool value = false; ImGui::Checkbox("100% test control", &value);
        const auto a = ImGui::GetItemRectMin(), b = ImGui::GetItemRectMax(); target = ImVec2((a.x+b.x)/2, (a.y+b.y)/2);
        Lemmylevni::UI::HelpMarker("100% literal text: %s stays text. Restart is required.");
        ImGui::EndDisabled(); ImGui::End();
        text = ImGui::GetCurrentContext()->LogBuffer.c_str(); ImGui::LogFinish(); ImGui::Render();
    };
    auto tooltipActive = [&] {
        for (auto* w : ImGui::GetCurrentContext()->Windows)
            if (w->Active && !w->Hidden && (w->Flags & ImGuiWindowFlags_Tooltip)) return true;
        return false;
    };
    frame(false); frame(false);
    io.AddMousePosEvent(target.x, target.y); frame(false); frame(false);
    assert(text.find("100% literal text: %s stays text.") != std::string::npos && "Tooltip must render percent characters literally");
    assert(tooltipActive() && "Hovering the control must show help, not just the (?) marker");
    frame(true); frame(true);
    assert(tooltipActive() && "Disabled controls must explain their prerequisites too");
    io.AddMousePosEvent(-100,-100); frame(false); frame(false);
    assert(!tooltipActive());
    ImGui::DestroyContext(); std::cout << "Control hover, disabled help and literal-percent tooltip rendering passed\n";
}
#else
int main() { assert(false && "Shared Lemmylevni control-hover help is missing"); }
#endif
