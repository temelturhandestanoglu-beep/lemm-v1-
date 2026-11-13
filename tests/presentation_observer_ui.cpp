#include "../OptiScaler/menu/PresentationObserverMenu.h"
#include "../OptiScaler/menu/LemmylevniFont.h"
#include "../OptiScaler/include/imgui/imgui_internal.h"
#include <cassert>
#include <iostream>
#include <string>
using namespace Lemmylevni;
int main()
{
    ImGui::CreateContext();auto&io=ImGui::GetIO();io.IniFilename=nullptr;io.DisplaySize={1400,1600};io.DeltaTime=1.f/60;
    io.BackendFlags|=ImGuiBackendFlags_RendererHasTextures;io.FontDefault=UI::AddMenuFont(*io.Fonts,17);
    UI::PresentationPanelState view;
    auto draw=[&](float width=800.f){
        ImGui::NewFrame();ImGui::SetNextWindowPos({10,10});ImGui::SetNextWindowSize({width,1500});
        ImGui::Begin("Sunum ölçümü");ImGui::LogToBuffer();
        UI::DrawPresentationObserver(view);
        std::string text=ImGui::GetCurrentContext()->LogBuffer.c_str();
        const auto*w=ImGui::GetCurrentWindow();assert(w->DC.CursorMaxPos.x<=w->WorkRect.Max.x+1.f);
        ImGui::LogFinish();ImGui::End();ImGui::Render();return text;
    };
    draw();auto text=draw();assert(text.find("Ölçülemedi")!=text.npos);
    assert(text.find("Süreç ve pencere kimliği henüz doğrulanmadı")!=text.npos);
    view.targetAvailable=true;view.active=true;view.hasSnapshot=true;view.statusText="Gözleniyor";
    auto&s=view.snapshot;s.source={123,0,99,456,789,2};s.state=Telemetry::Presentation::ObserverState::Running;
    s.producedAtQpc=3000;s.qpcFrequency=1000;s.windowStartQpc=1000;s.windowEndQpc=3000;s.lastEventQpc=3000;
    s.counts.displayedOriginal=60;s.counts.displayedXeFG=300;s.counts.taggedOriginal=60;s.counts.taggedXeFG=300;
    s.displayedFps={180,360,1,0};s.originalFps={30,60,1,0};s.xeFGFps={150,300,1,0};s.observedMultiplier={6,60,1,0};
    s.inputToDisplayMs={19.25,60,1,0};s.frameStartToDisplayMs={13.5,60,1,0};
    for(float width:{480.f,800.f,1200.f}){
        text=draw(width);assert(text.find("180.00 FPS")!=text.npos);
        assert(text.find("19.25 ms")!=text.npos&&text.find("6.00 ×")!=text.npos);
        assert(text.find("Her kare grubu için kesin MFG çarpanı: Doğrulanamadı")!=text.npos);
        assert(text.find("Fiziksel ekranın ışık çıkışı ölçülmez")!=text.npos);
    }
    for(auto flag:{Telemetry::Presentation::WindowEventLoss,Telemetry::Presentation::Stale,
                   Telemetry::Presentation::StreamAmbiguous,Telemetry::Presentation::WindowInvalidRecord}){
        s.flags=flag;text=draw();assert(text.find("180.00 FPS")==text.npos&&text.find("19.25 ms")==text.npos);
        assert(text.find("Ölçülemedi")!=text.npos);
    }
    s.flags=0;s.state=Telemetry::Presentation::ObserverState::Stopped;text=draw();assert(text.find("180.00 FPS")==text.npos);
    s.state=Telemetry::Presentation::ObserverState::Running;s.flags=Telemetry::Presentation::HasUnknownFrameType;
    s.counts.displayedUnknown=10;s.observedMultiplier={};s.originalFps={};s.xeFGFps={};
    text=draw();assert(text.find("180.00 FPS")!=text.npos&&text.find("6.00 ×")==text.npos);
    view.hasSnapshot=false;text=draw();assert(text.find("180.00 FPS")==text.npos);
    ImGui::DestroyContext();
    std::cout<<"PASS CPU ImGui: unknown/live/loss/stale/ambiguous/stopped/type-unknown presentation evidence, latency scope, 480/800/1200 px layout; synthetic observations, no Windows/ETW/GPU run\n";
}
