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
    v.safety.eligible=v.safety.fgUsable=true;v.safety.reason=AmdPresentExperimental::LegacyGuideSafety::Reason::Ready;
    v.safety.sampleSerial=10;v.safety.ageFrames=1;v.safety.cleanSamples=2;v.safety.counters={10000,0,1000,500,300,200};
    for(float width:{480.f,800.f,1200.f}){
        text=draw(width);assert(text.find("1 kare önce")!=text.npos);
        assert(text.find("Kılavuz kalite kapısı: Hazır")!=text.npos);
        assert(text.find("F5 FG aktarım kararı: Kılavuz adayı")!=text.npos);
        assert(text.find("Hedef hareket: 0 | Ham hareket: 0")!=text.npos);
        assert(text.find("Güven verisi: 0 | Ret maskesi: 0")!=text.npos);
        assert(text.find("3.00%")!=text.npos&&text.find("2.00%")!=text.npos);
    }
    v.safety.reason=AmdPresentExperimental::LegacyGuideSafety::Reason::InvalidMotion;v.mfgEligible=v.safety.fgUsable=false;
    v.safety.counters={10000,4,1000,500,300,200,1,2,3,4};
    text=draw();assert(text.find("Geçersiz hareket veya güven verisi: 4 / 10000 piksel")!=text.npos);
    assert(text.find("Hedef hareket: 1 | Ham hareket: 2")!=text.npos);
    assert(text.find("Güven verisi: 3 | Ret maskesi: 4")!=text.npos);
    assert(text.find("Aynı piksel birden fazla alt nedende sayılabilir.")!=text.npos);
    assert(text.find("F5 FG aktarım kararı: Yalnız gerçek kare")!=text.npos);
    v.safety.counters={10000,0,1000,500,300,200};
    v.safety.reason=AmdPresentExperimental::LegacyGuideSafety::Reason::LowConfidence;v.mfgEligible=false;
    v.safety.fgUsable=true;v.safety.confidenceBadFrames=1;
    text=draw();assert(text.find("Kılavuzların güven düzeyi düşük")!=text.npos&&text.find("Kılavuz kalite kapısı: Uyarı")!=text.npos);
    assert(text.find("F5 FG aktarım kararı: Kılavuz adayı")!=text.npos);
    assert(text.find("Art arda düşük güven: 1 / 3")!=text.npos);
    assert(text.find("tek başına tüm FG geçmişini sıfırlamaz")!=text.npos);
    v.safety.fgUsable=false;v.safety.confidenceDegraded=true;v.safety.confidenceBadFrames=3;
    for(float width:{480.f,800.f,1200.f}){
        text=draw(width);assert(text.find("F5 FG aktarım kararı: Yalnız gerçek kare")!=text.npos);
        assert(text.find("Art arda düşük güven: 3 / 3")!=text.npos);
        assert(text.find("Süregelen düşük güven")!=text.npos);
    }
    v.safety.reason=AmdPresentExperimental::LegacyGuideSafety::Reason::InvalidStatistics;text=draw();assert(text.find("3.00%")==text.npos);
    v.observedTick=7000;text=draw();assert(text.find("Güncel güven ölçümü: Doğrulanamadı")!=text.npos);
    assert(text.find("Kılavuz kalite kapısı:")==text.npos);
    v.observedTick=11000;text=draw();assert(text.find("Doğrulanamadı")!=text.npos);
    v.observedTick=9900;v.usingF5=false;v.mfgEligible=true;text=draw();assert(text.find("FidelityFX")!=text.npos&&text.find("Güven sayaçları: Ölçülemedi")!=text.npos);
    ImGui::DestroyContext();std::cout<<"PASS CPU ImGui: legacy guide unknown/current/delayed/refused/stale/FFX evidence and wrapped layout; no GPU quality measurement\n";
}
