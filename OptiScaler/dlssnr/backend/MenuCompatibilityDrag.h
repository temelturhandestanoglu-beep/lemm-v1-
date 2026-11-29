#pragma once
#include "ObservedNrOptions.h"
#include <imgui/imgui_internal.h>

namespace DlssNr::LemmylevniControls {
// Owned by one menu thread. Retain an existing gesture while its watcher
// publishes the matching revision. The draft is never a settings readout.
class CompatibilityDrag {
    using Widget = bool (*)(Options&);
    Widget widget = nullptr;
    ImGuiContext* context = nullptr;
    ImGuiID item = 0, window = 0;
    ImVec2 cursor{};
    int frame = -2;
    std::optional<MenuReadout> origin;
    Options draft{};
    bool changed = false;

    void Cancel() {
        if (item && context == ImGui::GetCurrentContext() && item == ImGui::GetActiveID())
            ImGui::ClearActiveID();
        *this = {};
    }
public:
    bool Draw(Widget draw, Options& options) {
        const auto position = ImGui::GetCursorPos();
        const bool edited = draw(options);
        const auto active = ImGui::GetActiveID();
        if (active && ImGui::IsMouseDown(0) && (edited || (item == active && widget == draw))) {
            widget = draw;
            item = active;
            context = ImGui::GetCurrentContext();
            window = ImGui::GetCurrentWindow()->ID;
            cursor = position;
            frame = ImGui::GetFrameCount();
        }
        return edited;
    }

    bool Prepare(std::shared_ptr<const MenuSettings>& current, bool selected, bool official) {
        const int now = ImGui::GetFrameCount();
        if (!selected || (current && official) || frame + 1 != now ||
            context != ImGui::GetCurrentContext() || window != ImGui::GetCurrentWindow()->ID) {
            *this = {};
            return current && !official;
        }
        const bool held = widget && item == ImGui::GetActiveID() && ImGui::IsMouseDown(0);
        if (!origin && !current && held) {
            const auto& visible = DisplayedMenu();
            if (ValidateMenuDrag(visible, current) == DragValidation::Waiting) {
                origin = visible;
                draft = visible.settings->options;
                changed = false;
            }
        }
        if (!origin)
            return current && !official;

        switch (ValidateMenuDrag(*origin, current)) {
        case DragValidation::Confirmed:
            // Flush before the caller copies this frame's baseline, including
            // a release that arrived while the watcher was still publishing.
            if (changed) {
                if (!SaveMenuDrag(*origin, draft)) {
                    Cancel();
                    ImGui::TextDisabled("Bekleyen Mochi ayarı kaydedilemedi.");
                    return false;
                }
                current = ObserveMenuSettings();
            }
            origin.reset();
            changed = false;
            return bool(current);
        case DragValidation::Waiting:
            if (held) {
                ImGui::SetCursorPos(cursor);
                changed |= widget(draft);
            } else if (ImGui::IsMouseDown(0) || !changed) {
                *this = {};
                return false;
            }
            frame = now;
            ImGui::TextDisabled("Mochi ayar değişikliği doğrulanıyor.");
            return false;
        case DragValidation::Rejected:
            Cancel();
            return false;
        }
        return false;
    }
};
}
