#include <cassert>
#include <iostream>
#include <string>
#include "../OptiScaler/include/imgui/imgui_internal.h"
#include "../OptiScaler/dlssnr/backend/LemmylevniControlsMenu.h"
using namespace DlssNr::LemmylevniControls;
int main()
{
    ImGui::CreateContext(); auto& io=ImGui::GetIO(); io.IniFilename=nullptr;
    io.DisplaySize=ImVec2(1000,800); io.DeltaTime=1.f/60;
    io.BackendFlags|=ImGuiBackendFlags_RendererHasTextures; io.Fonts->AddFontDefault();
    Options o; o.fast.on=true; bool real=false; ImVec2 target;
    auto frame=[&] {
        ImGui::NewFrame(); ImGui::SetNextWindowPos(ImVec2(20,20)); ImGui::SetNextWindowSize(ImVec2(800,500));
        ImGui::Begin("Lemmylevni");
        ImGui::LogToBuffer();
        DrawRealPassControls(o,[&]{
            ImGui::Checkbox("Real pass setting",&real);
            auto a=ImGui::GetItemRectMin(),b=ImGui::GetItemRectMax(); target=ImVec2((a.x+b.x)/2,(a.y+b.y)/2);
        });
        const std::string text=ImGui::GetCurrentContext()->LogBuffer.c_str();
        // A requested setting alone cannot prove that the runtime admitted or submitted Fast.
        assert(text.find("Fast mode: one real model pass.")==std::string::npos);
        ImGui::LogFinish();
        ImGui::End(); ImGui::Render();
    };
    auto click=[&] {frame();frame();io.AddMousePosEvent(target.x,target.y);frame();io.AddMouseButtonEvent(0,true);frame();io.AddMouseButtonEvent(0,false);frame();};
    o.fast.passes=2;click();assert(!real); // Active fast path prevents real-pass edits.
    o.fast.passes=1;click();assert(real); // Runtime falls back to real passes at strength 1.
    o.fast.method=nr::lemmy_fast::kEditStrength; o.fast.edit_strength=2;click();assert(real);
    o.fast.edit_strength=1;click();assert(!real); // Legacy INI method uses the same predicate.
    o.fast.on=false;o.fast.edit_strength=2;click();assert(real);
    o.fast.on=true;o.fast.method=nr::lemmy_fast::kNeuralDetail;o.fast.detail_strength=0;click();assert(real);
    o.fast.detail_strength=.25f;click();assert(real); // New method owns one pass even at neutral strength.
    o.fast.on=false;click();assert(!real); // Off restores editable ordinary pass preferences.
    ImGui::DestroyContext(); std::cout<<"Real-pass mouse edits follow runtime fast activity, strength-1 fallback and legacy method\n";
}
