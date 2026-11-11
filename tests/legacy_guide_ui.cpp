#include "../OptiScaler/menu/LegacyGuideSafetyMenu.h"
#include "../OptiScaler/menu/LemmylevniFont.h"
#include "../OptiScaler/include/imgui/imgui_internal.h"
#include <cassert>
#include <iostream>
#include <string>
using namespace Lemmylevni;
int main(){
    ImGui::CreateContext();auto&io=ImGui::GetIO();io.IniFilename=nullptr;io.DisplaySize={1400,1200};io.DeltaTime=1.f/60;
    io.BackendFlags|=ImGuiBackendFlags_RendererHasTextures;io.FontDefault=UI::AddMenuFont(*io.Fonts,17);
    UI::LegacyGuidePanelState v;
    auto draw=[&](float width=800.f){
        ImGui::NewFrame();ImGui::SetNextWindowPos({10,10});ImGui::SetNextWindowSize({width,1100});
        ImGui::Begin("Hareket güveni");ImGui::LogToBuffer();ImGui::SetNextItemOpen(true,ImGuiCond_Always);
        UI::DrawLegacyGuideSafety(v,10000);
        std::string s=ImGui::GetCurrentContext()->LogBuffer.c_str();const auto*w=ImGui::GetCurrentWindow();
        assert(w->DC.CursorMaxPos.x<=w->WorkRect.Max.x+1.f);
        ImGui::LogFinish();ImGui::End();ImGui::Render();return s;
    };
    draw();auto text=draw();assert(text.find("Doğrulanamadı")!=text.npos);
    v.observed=true;v.observedTick=9900;v.usingF5=true;v.mfgEligible=true;v.width=100;v.height=100;
    v.safety.eligible=true;v.safety.reason=AmdPresentExperimental::LegacyGuideSafety::Reason::Ready;
    v.safety.sampleSerial=10;v.safety.ageFrames=1;v.safety.cleanSamples=2;v.safety.counters={10000,0,1000,500,300,200};
    for(float width:{480.f,800.f,1200.f}){
        text=draw(width);assert(text.find("1 kare önce")!=text.npos);
        assert(text.find("XeFG'ye kılavuz aktarımı: Açık")!=text.npos);
        assert(text.find("3.00%")!=text.npos&&text.find("2.00%")!=text.npos);
    }
    v.safety.reason=AmdPresentExperimental::LegacyGuideSafety::Reason::LowConfidence;v.mfgEligible=false;
    text=draw();assert(text.find("Düşük güven")!=text.npos&&text.find("XeFG'ye kılavuz aktarımı: Kapalı")!=text.npos);
    v.safety.reason=AmdPresentExperimental::LegacyGuideSafety::Reason::InvalidStatistics;text=draw();assert(text.find("3.00%")==text.npos);
    v.observedTick=7000;text=draw();assert(text.find("Güncel güven ölçümü: Doğrulanamadı")!=text.npos);
    assert(text.find("XeFG'ye kılavuz aktarımı: Kapalı")==text.npos);
    v.observedTick=11000;text=draw();assert(text.find("Doğrulanamadı")!=text.npos);
    v.observedTick=9900;v.usingF5=false;v.mfgEligible=true;text=draw();assert(text.find("FidelityFX")!=text.npos&&text.find("Güven sayaçları: Ölçülemedi")!=text.npos);
    ImGui::DestroyContext();std::cout<<"PASS CPU ImGui: legacy guide unknown/current/delayed/refused/stale/FFX evidence and wrapped layout; no GPU quality measurement\n";
}
