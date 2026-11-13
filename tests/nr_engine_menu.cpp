#include "../OptiScaler/dlssnr/backend/NrEngineMenu.h"
#include "../OptiScaler/include/imgui/imgui_internal.h"
#include <cassert>
#include <iostream>
using namespace DlssNr::Backend;
int main(){
 ImGui::CreateContext(); auto& io=ImGui::GetIO();io.IniFilename=nullptr;io.DisplaySize=ImVec2(1280,900);io.DeltaTime=1.f/60;
 io.BackendFlags|=ImGuiBackendFlags_RendererHasTextures;io.Fonts->AddFontDefault();
 Kind running=Kind::Mochizuki,pending=running;EngineMenu::Availability files;bool modelReady=false;
 int checks=0,queued=0;ImVec2 button;
 auto frame=[&]{
  ImGui::NewFrame();ImGui::SetNextWindowPos(ImVec2(30,30));ImGui::SetNextWindowSize(ImVec2(900,700));ImGui::Begin("OptiScaler");
  const auto start=ImGui::GetCursorScreenPos();button=ImVec2(start.x+70,start.y+ImGui::GetTextLineHeightWithSpacing()+10);
  EngineMenu::Draw(files,running,pending,true,[&]{++checks;return EngineMenu::Availability{true,modelReady};},
    [&](Kind,bool){++queued;});
  ImGui::End();ImGui::Render();
 };
 auto click=[&](ImVec2 p){io.AddMousePosEvent(p.x,p.y);frame();io.AddMouseButtonEvent(0,true);frame();io.AddMouseButtonEvent(0,false);frame();};
 frame();frame();assert(checks==0&&!files.checked);click(button);assert(checks==1&&files.checked&&!files.mochi);
 for(int i=0;i<10;++i)frame();assert(checks==1&&queued==0);
 modelReady=true;click(button);assert(checks==2&&files.mochi&&queued==0);
 running=Kind::Off;frame();assert(queued==0&&pending==Kind::Mochizuki);
 assert(ImGui::FindWindowByName("##Combo_00")==nullptr);
 ImGui::DestroyContext();
 std::cout<<"Actual ImGui NR panel: cached validation, explicit recheck, fixed Mochi engine, unavailable session PASS\n";
}
