#include "../OptiScaler/menu/MfgTelemetryMenu.h"
#include "../OptiScaler/menu/LemmylevniFont.h"
#include "../OptiScaler/include/imgui/imgui_internal.h"
#include <cassert>
#include <iostream>
#include <string>
int main(){
    ImGui::CreateContext();auto& io=ImGui::GetIO();io.IniFilename=nullptr;
    io.DisplaySize={1280,960};io.DeltaTime=1.f/60;io.BackendFlags|=ImGuiBackendFlags_RendererHasTextures;
    io.FontDefault=Lemmylevni::UI::AddMenuFont(*io.Fonts,17);
    bool enabled=true;Lemmylevni::Telemetry::SetEnabled(true);
    auto& recorder=Lemmylevni::Telemetry::For(Lemmylevni::Telemetry::Route::Native);
    recorder.SetContext(1);recorder.SetCounts(1,6,6,6);
    auto& neural=Lemmylevni::Telemetry::For(Lemmylevni::Telemetry::Route::Neural);
    neural.SetContext(2);neural.SetMotion(2,Lemmylevni::Telemetry::Motion::Estimated,100);
    auto draw=[&]{
        ImGui::NewFrame();ImGui::SetNextWindowPos({10,10});ImGui::SetNextWindowSize({1200,920});
        ImGui::Begin("Lemmylevni 1.1 — Telemetri");ImGui::LogToBuffer();
        Lemmylevni::UI::DrawMfgTelemetry(enabled,100);
        const std::string text=ImGui::GetCurrentContext()->LogBuffer.c_str();
        auto* baked=ImGui::GetFontBaked();
        for(ImWchar point:{0x00C7,0x00E7,0x011E,0x011F,0x0130,0x0131,0x00D6,0x00F6,0x015E,0x015F,0x00DC,0x00FC,0x00D7}){
            auto* glyph=baked->FindGlyph(point);assert(glyph&&glyph->Codepoint==point);
        }
        ImGui::LogFinish();ImGui::End();ImGui::Render();return text;
    };
    draw();auto text=draw();
    assert(text.find("SDK tarafından kabul edilen çarpan: 6×")!=text.npos);
    assert(text.find("Gerçekte uygulanan MFG çarpanı: Doğrulanamadı")!=text.npos);
    assert(text.find("Ölçülemedi")!=text.npos&&text.find("Girişten ekrana toplam gecikme")!=text.npos);
    assert(text.find("XeFG hareket verileri: Doğrulanamadı")!=text.npos);
    assert(text.find("NR/optik akış hareket verileri (ayrı bağlam): Optik akışla tahmin edildi")!=text.npos);
    for(int i=0;i<=10;++i)recorder.Present(1,i*10.,true,true,6,true,true,0);
    text=draw();assert(text.find("600.00 FPS")!=text.npos);
    assert(text.find("Fiziksel ekran sunumu ölçümü bağlı değil")!=text.npos);
    assert(text.find("Doğrulanamadı")!=text.npos);
    enabled=false;text=draw();assert(text.find("MFG/GPU süre telemetrisi kapalı; önceki ölçümleri temizlendi")!=text.npos);
    assert(text.find("NR sürekliliği tanılaması bu önizlemede ayrı çalışır")!=text.npos);
    assert(!recorder.Read(100).lastSdkQueued.known);
    ImGui::DestroyContext();
    std::cout<<"PASS actual ImGui CPU rendering: Turkish panel, glyphs, unknown physical metrics, queued rate labels, disable reset; no GPU display test\n";
}
