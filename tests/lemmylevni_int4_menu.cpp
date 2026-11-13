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
    bool oldAvailable = true, int4Available = true;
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
        // Third argument enables INT4 availability in the new renderer. The old
        // renderer treats it as a model lock: the behavior under regression.
        DrawControls(options, oldAvailable, int4Available);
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
    assert(ImGui::IsPopupOpen("", ImGuiPopupFlags_AnyPopupId | ImGuiPopupFlags_AnyPopupLevel) && "Network must open even when INT4 is available");
    auto* popup = ImGui::FindWindowByName("##Combo_00");
    assert(popup && popup->Active);
    auto row = [&](int index) {
        return ImVec2(popup->DC.CursorStartPos.x + 50.f, popup->DC.CursorStartPos.y +
            index * lineAdvance + lineHeight * .5f);
    };
    click(row(3));
    assert(options.model == 3 && "INT4 Mixed must be the fourth selectable Network option");
    click(networkButton);
    click(row(0));
    assert(options.model == 0 && "INT4 selection must allow switching back to FP8");
    int4Available = false;
    click(networkButton); click(row(3));
    assert(options.model == 0 && "Unavailable INT4 must not activate");
    click(row(0));
    oldAvailable = false;
    click(networkButton); click(row(2));
    assert(options.model == 0 && "Missing old model must not activate");
    click(row(1));
    assert(options.model == 1 && "EXPERIMENTAL remains selectable without old weights");
    unsigned int visible = 0;
    for (const auto* window : ImGui::GetCurrentContext()->Windows)
        if (window->Active && !window->Hidden && !window->IsFallbackWindow && !(window->Flags & ImGuiWindowFlags_Tooltip)) ++visible;
    assert(visible == 1 && "Lemmylevni must remain in the existing window");
    ImGui::DestroyContext();
    std::cout << "INT4 network choice and return to FP8: real ImGui mouse input passed\n";
}
