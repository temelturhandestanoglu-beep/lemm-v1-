#include "dlssnr/backend/NrEngineMenu.h"
#include <imgui/imgui_internal.h>
#include <iostream>
#include <stdexcept>
#include <string>
#include <unordered_map>

static std::unordered_map<ImGuiID,ImRect> itemBounds;
static std::unordered_map<std::string,ImRect> labelBounds;
void ImGuiTestEngineHook_ItemAdd(ImGuiContext*,ImGuiID id,const ImRect& box,const ImGuiLastItemData*){itemBounds[id]=box;}
void ImGuiTestEngineHook_ItemInfo(ImGuiContext*,ImGuiID id,const char* label,ImGuiItemStatusFlags){
    if(label&&itemBounds.contains(id))labelBounds[label]=itemBounds[id];
}
void ImGuiTestEngineHook_Log(ImGuiContext*,const char*,...){}
const char* ImGuiTestEngine_FindItemDebugLabel(ImGuiContext*,ImGuiID){return nullptr;}

namespace B=DlssNr::Backend;
void Need(bool v,const char* why){if(!v)throw std::runtime_error(why);}
template<class T>void Daniel(T& value,bool ready){if constexpr(requires{value.daniel;})value.daniel=ready;}
struct Panel {
    B::Kind running=B::Kind::Mochizuki,pending=running;
    B::EngineMenu::Availability files;
    bool mochiReady=false,danielReady=false,selectable=true;
    unsigned checks=0,queued=0;bool lastAvailable=false;
    ImVec2 validate{},combo{};
    void Frame(){
        itemBounds.clear();labelBounds.clear();
        ImGui::NewFrame();ImGui::SetNextWindowPos(ImVec2(30,30));ImGui::SetNextWindowSize(ImVec2(900,700));
        ImGui::Begin("NR engine regression");const auto start=ImGui::GetCursorScreenPos();
        validate=ImVec2(start.x+80,start.y+ImGui::GetTextLineHeightWithSpacing()+10);
        B::EngineMenu::Draw(files,running,pending,selectable,[&]{++checks;
            B::EngineMenu::Availability value{true,mochiReady};Daniel(value,danielReady);return value;},
            [&](B::Kind kind,bool available){++queued;lastAvailable=available;pending=kind;});
        if(labelBounds.contains("Yerel model dosyalarını denetle"))validate=labelBounds.at("Yerel model dosyalarını denetle").GetCenter();
        if(GImGui->OpenPopupStack.Size==0){const auto r=GImGui->LastItemData.Rect;combo=r.GetCenter();}
        ImGui::End();ImGui::Render();
    }
    void Click(ImVec2 point){auto& io=ImGui::GetIO();io.AddMousePosEvent(point.x,point.y);Frame();
        io.AddMouseButtonEvent(0,true);Frame();io.AddMouseButtonEvent(0,false);Frame();}
    bool Open(){Click(combo);Frame();return GImGui->OpenPopupStack.Size!=0;}
    void Choose(int index){auto* window=ImGui::FindWindowByName("##Combo_00");
        Need(window&&window->Active,"engine choice popup not drawn");
        const char* label=index==0?"Mochizuki NR":index==1?"Daniel NR":"Kapalı";
        Need(labelBounds.contains(label),"real selectable item was not submitted");
        const ImVec2 point=labelBounds.at(label).GetCenter();
        Click(point);Frame();
    }
};
int main(int argc,char** argv){
 try{
    Need(argc==2,"case required");const std::string name=argv[1];
    ImGui::CreateContext();auto& io=ImGui::GetIO();io.IniFilename=nullptr;
    GImGui->TestEngineHookItems=true;
    io.DisplaySize=ImVec2(1280,900);io.DeltaTime=1.f/60;
    io.BackendFlags|=ImGuiBackendFlags_RendererHasTextures;io.Fonts->AddFontDefault();
    Panel p;p.Frame();p.Frame();
    if(name=="name"){
        Need(std::string(B::EngineMenu::Name(B::ParseKind("daniel")))=="Daniel NR","Daniel is presented as Off");
    }else if(name=="explicit_validation"){
        Need(p.checks==0&&!p.files.checked,"draw performed implicit asset work");
        p.Click(p.validate);Need(p.checks==1&&p.files.checked,"explicit validation action did not run");
        for(int i=0;i<12;++i)p.Frame();Need(p.checks==1&&p.queued==0,"ordinary draw repeated asset work or queued selection");
        p.mochiReady=p.danielReady=true;p.Click(p.validate);Need(p.checks==2&&p.files.mochi,"recheck did not refresh availability");
    }else if(name=="not_checked"){
        Need(p.Open()&&p.queued==0,"Off choice unavailable before optional asset validation");
        p.Choose(1);Need(p.queued==0,"unverified Daniel selection was admitted");
    }else if(name=="choose_off"){
        Need(p.Open(),"Off choice unavailable");p.Choose(2);
        Need(p.queued==1&&p.lastAvailable&&p.pending==B::Kind::Off,"Off request requires models");
        Need(p.running==B::Kind::Mochizuki,"request falsely changed the observed active owner");
    }else if(name=="future_schema"){
        p.selectable=false;p.mochiReady=p.danielReady=true;p.Click(p.validate);
        Need(!p.Open()&&p.queued==0,"unsupported profile schema accepted selection");
    }else if(name=="choose_daniel"||name=="independent_availability"){
        p.danielReady=true;p.mochiReady=name=="choose_daniel";p.Click(p.validate);
        Need(p.Open(),"two-engine chooser unavailable");p.Choose(1);
        Need(p.queued==1&&p.lastAvailable&&p.pending==B::ParseKind("daniel"),"Daniel request was not queued from its own availability");
        Need(p.running==B::Kind::Mochizuki&&p.checks==1,"selection changed live owner or reran validation");
    }else if(name=="unavailable_daniel"){
        p.mochiReady=true;p.Click(p.validate);Need(p.Open(),"chooser missing for verified Mochizuki");p.Choose(1);
        Need(p.queued==0&&p.pending==B::Kind::Mochizuki,"unavailable Daniel changed the request");
    }else if(name=="return_mochi"){
        p.running=p.pending=B::ParseKind("daniel");p.mochiReady=p.danielReady=true;p.Click(p.validate);
        Need(p.Open(),"chooser missing in Daniel session");p.Choose(0);
        Need(p.queued==1&&p.lastAvailable&&p.pending==B::Kind::Mochizuki,"return to Mochizuki was not queued");
        Need(p.running==B::ParseKind("daniel"),"queued request mutated live Daniel owner");
    }else throw std::runtime_error("unknown case");
    ImGui::DestroyContext();std::cout<<"PASS "<<name<<" actual_imgui=true windows=false\n";return 0;
 }catch(const std::exception& e){if(ImGui::GetCurrentContext())ImGui::DestroyContext();std::cerr<<"FAIL "<<e.what()<<'\n';return 1;}
}
