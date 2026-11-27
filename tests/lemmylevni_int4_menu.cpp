#include <cassert>
#include <iostream>
#include "../OptiScaler/dlssnr/backend/LemmylevniControlsMenu.h"
#include "../OptiScaler/include/imgui/imgui_internal.h"
using namespace DlssNr::LemmylevniControls;
int main()
{
    ImGui::CreateContext();
    auto& io = ImGui::GetIO();
    io.IniFilename = nullptr;
    io.DisplaySize = ImVec2(1280, 1024);
    io.DeltaTime = 1.f / 60;
    io.ConfigFlags |= ImGuiConfigFlags_NavEnableKeyboard;
    io.BackendFlags |= ImGuiBackendFlags_RendererHasTextures;
    io.Fonts->AddFontDefault();
    Options options;
    bool oldAvailable = true;
    ImVec2 networkButton;
    float lineHeight = 0, lineAdvance = 0;
    auto frame = [&](bool focus = false) {
        ImGui::NewFrame();
        ImGui::SetNextWindowPos(ImVec2(30, 30));
        ImGui::SetNextWindowSize(ImVec2(600, 850));
        ImGui::Begin("OptiScaler", nullptr, ImGuiWindowFlags_NoSavedSettings | ImGuiWindowFlags_NoCollapse);
        (void)focus;
        lineHeight = ImGui::GetTextLineHeight();
        lineAdvance = lineHeight + ImGui::GetStyle().ItemSpacing.y;
        const auto start = ImGui::GetCursorScreenPos();
        networkButton = ImVec2(start.x + 60.f, start.y + ImGui::GetTextLineHeight() +
            2.f * ImGui::GetStyle().SeparatorTextPadding.y + ImGui::GetStyle().ItemSpacing.y +
            ImGui::GetFrameHeight() * .5f);
        DrawControls(options, oldAvailable);
        ImGui::End();
        ImGui::Render();
    };
    auto click = [&](ImVec2 position) {
        io.AddMousePosEvent(position.x, position.y);
        io.AddMouseButtonEvent(0, true); frame();
        io.AddMouseButtonEvent(0, false); frame(); frame();
    };
    frame(); frame();
    click(networkButton);
    assert(ImGui::IsPopupOpen("", ImGuiPopupFlags_AnyPopupId | ImGuiPopupFlags_AnyPopupLevel) && "Network must open");
    auto* popup = ImGui::FindWindowByName("##Combo_00");
    assert(popup && popup->Active);
    auto row = [&](int index) {
        return ImVec2(popup->DC.CursorStartPos.x + 50.f, popup->DC.CursorStartPos.y +
            index * lineAdvance + lineHeight * .5f);
    };
    click(row(1));
    assert(options.model == 2 && "Final selectable row is official Silver");
    click(networkButton);
    click(row(0));
    assert(options.model == 0 && "Silver selection allows switching back to official Small");
    // The actual popup contains exactly two rows. Neither retired model has an
    // item, rather than a disabled entry that can later be re-enabled.
    click(networkButton);
    assert(popup->DC.CursorPos.y - popup->DC.CursorStartPos.y < 3 * lineAdvance);
    click(row(0));
    oldAvailable = false;
    click(networkButton); click(row(1));
    assert(options.model == 0 && "Missing Silver weights must not activate");
    click(row(0));
    unsigned int visible = 0;
    for (const auto* window : ImGui::GetCurrentContext()->Windows)
        if (window->Active && !window->Hidden && !window->IsFallbackWindow && !(window->Flags & ImGuiWindowFlags_Tooltip)) ++visible;
    assert(visible == 1 && "Lemmylevni must remain in the existing window");
    ImGui::DestroyContext();
    std::cout << "Two official model choices, retired rows absent and missing-weight admission: real ImGui mouse input passed\n";
}
