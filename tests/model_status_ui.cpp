#include "../OptiScaler/menu/ModelComparisonMenu.h"
#include "../OptiScaler/menu/LemmylevniFont.h"
#include "../OptiScaler/include/imgui/imgui_internal.h"
#include <cassert>
#include <cstring>
#include <iostream>
#include <string>
int main()
{
    ImGui::CreateContext();auto&io=ImGui::GetIO();io.IniFilename=nullptr;io.DisplaySize={1280,1000};io.DeltaTime=1.f/60;
    io.BackendFlags|=ImGuiBackendFlags_RendererHasTextures;io.FontDefault=Lemmylevni::UI::AddMenuFont(*io.Fonts,17);
    auto draw=[&](const MochizukiNrInfo* info,float width=800.f){
        ImGui::NewFrame();ImGui::SetNextWindowPos({10,10});ImGui::SetNextWindowSize({width,960});
        ImGui::Begin("Model ve bellek");ImGui::LogToBuffer();ImGui::SetNextItemOpen(true,ImGuiCond_Always);
        Lemmylevni::UI::DrawRuntimeModel(info,10000);
        std::string text=ImGui::GetCurrentContext()->LogBuffer.c_str();
        const auto* window=ImGui::GetCurrentWindow();
        assert(window->DC.CursorMaxPos.x<=window->WorkRect.Max.x+1.f);
        ImGui::LogFinish();ImGui::End();ImGui::Render();return text;
    };
    draw(nullptr);auto text=draw(nullptr);assert(text.find("Doğrulanamadı")!=text.npos);
    MochizukiNrInfo i{};i.struct_size=392;assert(draw(&i).find("VRAM bütçe ölçümü: Ölçülemedi")!=text.npos);
    i.struct_size=sizeof i;i.active_model=MOCHIZUKI_NR_MODEL_INT4;i.model_generation=1;i.model_identity_flags=7;
    i.model_bytes=3;i.auxiliary_bytes=3;i.frame_w=3840;i.frame_h=2160;i.model_w=2560;i.model_h=1440;i.max_passes=3;
    std::strcpy(i.model_sha256,"ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad");
    std::strcpy(i.auxiliary_sha256,i.model_sha256);
    i.memory_flags=1;i.memory_usage_bytes=1024ull*1024*512;i.memory_budget_bytes=1024ull*1024*1024;
    i.memory_required_bytes=1024ull*1024*1024;i.memory_observed_tick=9000;i.memory_retry_tick=12000;i.memory_reason=1;
    for(float width:{480.f,800.f,1200.f}){
        text=draw(&i,width);assert(text.find("Karma INT4 modeli")!=text.npos&&text.find(i.model_sha256)!=text.npos);
        assert(text.find("Bir sonraki denemeye en az 2.0 sn kaldı.")!=text.npos);
        assert(text.find("Kullanıcı ayarları korunur")!=text.npos);
    }
    i.memory_flags=2;text=draw(&i);assert(text.find("yapay bellek bütçesi")!=text.npos&&text.find("Son VRAM kabul kontrolü")==text.npos);
    i.memory_flags=1;i.memory_reason=2;i.memory_retry_tick=0;text=draw(&i);assert(text.find("yeniden denemeler durdu")!=text.npos);
    i.memory_reason=3;text=draw(&i,480.f);
    assert(text.find("kararlı boş alan")!=text.npos && text.find("yeniden denemeler durdu")==text.npos);
    i.memory_reason=2;i.memory_flags=0;i.memory_retry_tick=12000;text=draw(&i);
    assert(text.find("VRAM bütçe ölçümü: Ölçülemedi")!=text.npos&&text.find("GPU bellek ayırma işlemi başarısız oldu.")!=text.npos);
    assert(text.find("Bir sonraki denemeye en az 2.0 sn kaldı.")!=text.npos);
    i.failed=1;text=draw(&i);assert(text.find("Çalışan model: Doğrulanamadı")!=text.npos);
    ImGui::DestroyContext();std::cout<<"PASS CPU ImGui: model identity, memory evidence, retry states and wrapped layout at 480/800/1200 px; no Windows/GPU rendering\n";
}
