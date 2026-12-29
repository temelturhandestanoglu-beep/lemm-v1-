"""Exercise the real status panel, option semantics and monitor with Dear ImGui, without a GPU."""
import re, tempfile, subprocess
from pathlib import Path
opti=Path(__file__).resolve().parents[2]/'OptiScaler'
imgui=opti/'include/imgui'
config=(opti/'Config.h').read_text(encoding='utf-8-sig')
state=(opti/'State.h').read_text(encoding='utf-8-sig')
types_header=(opti/'OptiTypes.h').read_text(encoding='utf-8-sig')
fsr=(opti/'framegen/ffx/FSRFG_Vk.cpp').read_text(encoding='utf-8-sig')
def extract(src, start, end):
    i=src.index(start)
    return src[i:src.index(end,i)]
decls=[]
types=dict((k,t) for t,k in re.findall(r'^\s*CustomOptional<([^>]+)>\s+(\w+)',config,re.M))
for row in (opti/'dlssnr/backend/MochizukiRenoKeys.inc').read_text(encoding='utf8').splitlines():
    if m:=re.match(r'MZR_([FUB])\((\w+)',row):
        types[m[2]]={'F':'float','B':'bool','U':'uint32_t'}[m[1]]
for field in re.findall(r'OPTION222\((\w+),', (opti/'menu/Inventory222.inc').read_text()):
    t=types[field]
    if t.startswith(('FGInput','FGOutput','FGNvngxReplacement')): t='::'+t
    elif not t.startswith(('bool','uint','int','float','std::','unsigned')): t='int'
    decls.append('CustomOptional<'+t+'> '+field+(';' if 'NoDefault' in t else '{ {} };'))
src=r"""
#include <string>
#include <optional>
#include <cassert>
#include <thread>
#include <bit>
#include <atomic>
#include <imgui.h>
#include <imgui_internal.h>
template<class T> struct EnumConfig;
""" + extract(config,'enum HasDefaultValue','constexpr inline int UnboundKey') + extract(
    config,'enum class LowLatencyMode','enum class ReprojectionFill') + extract(
    state,'enum class FGInput','enum class WorkingMode') + extract(
    types_header,'typedef enum API','enum class Upscaler') + extract(
    state,'enum class SwapchainInteropApi','enum class ColorTransfer')+r"""
#include "dlssnr/person/PersonFiles.h"
#include "dlssnr/backend/Selector.h"
namespace DlssNr::Backend {
 bool PresentRuntimeSupported(){return true;}
 MochizukiPlace MochizukiPlacementNow(){return MochizukiPlace::BeforeSr;}
}
struct Config {
 bool LemmyMatchMigrated=true;
 bool IsFGEnabled(){return true;}
 bool FGFollowsGame(){return false;}
""" + '\n'.join(decls)+r"""
};
struct State {
 std::string gameExe, gameName;
 bool fgSettingsChanged=false,openFgActive=false;
 FGInput activeFgInput=FGInput::Upscaler;
 FGOutput activeFgOutput=FGOutput::XeFG;
 FGNvngxReplacement activeFgNvngx=FGNvngxReplacement::None;
 int dlssgDetectedInterpolationCount=0;
 API swapchainApi=API::DX12;
 SwapchainInteropApi swapchainInteropApi=SwapchainInteropApi::None;
 bool currentFeature=true;
 bool GameDlssgBlocksOwnFG(){return false;}
};
namespace MenuLocale {const char* code="en"; const char* ActiveCode(){return code;}}
namespace OpenFG {std::string Status(){return "C 2160p";}}
namespace Nvngx_OpenFG {bool generating=true;bool Generating(){return generating;} float RealFps(){return 74.5f;}}
namespace InputCommon {auto active_output(){return LowLatencyMode::XeLL;}}
namespace DlssNr::AmdBridge {
 auto health=Person::Availability::MissingWorker;
 Person::Availability PersonAvailability(int,unsigned){return health;}
}
#include <misc/Benchmark222.h>
namespace LemmyBench222 {
""" + extract((opti/'menu/BenchmarkPanel222.h').read_text(),'struct Setup','enum class Phase') + r"""
 enum class Phase {Idle, Armed, Running, Cancelling, Done};
 struct {Phase phase=Phase::Idle; Tick launched=0, finished=0;
   Setup initial{}; uint64_t request=0;
   void Arm(){++request;phase=Phase::Armed;}
   bool Ticking() const{return phase==Phase::Armed || phase==Phase::Running;}
   struct { Report report{}; std::atomic<bool> busy{false}; bool copy=false,success=false;
   std::string summary; } worker; } panel;
}
struct FrameLimit {static float targetFps(){return 120;}};
uint64_t tick=1600;
uint64_t GetTickCount64(){return tick;}
// Windows SDK rpcndr.h defines this legacy macro.
#include <menu/GameAdviceTrial.h>
#define small char
#include "menu/Effective222.h"
#undef small
namespace OpenFG {
bool VkWanted(){return true;}
bool VkEnabled(bool device){return device;}
}
void createSwapchain(bool device){
    int _swapchain=1, delivered=0;
    auto* pSwapchain=&delivered;
""" + extract(fsr, '    *pSwapchain = _swapchain;', '    // OpenFG 3X+') + r"""
    assert(delivered==1);
}
void releaseSwapchain(){
    int _surface=1, VK_NULL_HANDLE=0;
""" + extract(fsr,'    _surface = VK_NULL_HANDLE;', '    _functions = {};') + r"""
    assert(!_surface);
}
int main(){
 using namespace DlssNr::Status222;
 auto epoch=monitor.Ticket();
 Sample s{Path::Before, 3840, 2160, true, false, false, true, false, true};
 assert(!monitor.Read(1000).valid);
 monitor.Publish(epoch,[&]{return View{s,1000};});
 assert(GhostReasons(monitor.Read(1001))==(MissingDepth|NoMotion|Warped));
 monitor.Clear();
 monitor.Publish(epoch,[&]{assert(false);return View{};});
 assert(!monitor.Read(1001).valid);
 epoch=monitor.Ticket();
 s.motion=true;s.foveated=false;s.serial=1099;
 monitor.Publish(epoch,[&]{return View{s,1500};});
 monitor.Observe({epoch,1500,120,0,0,7,1});
 assert(GhostReasons(monitor.Read(1600))==MissingDepth);
 ImGui::CreateContext();
 auto& io=ImGui::GetIO();
 io.DisplaySize={640,960}; io.IniFilename=nullptr;io.ConfigFlags |= ImGuiConfigFlags_NavEnableKeyboard;
 io.BackendFlags |= ImGuiBackendFlags_RendererHasTextures;
 State st;
 Config c;
 c.MochizukiInt4=true; c.MochizukiFrameReuse=true;c.MochizukiRenoPasses=1u;
 c.DlssNrEnabled=true;c.MochizukiGhost503=true;c.MochizukiApplyModel=true;c.MochizukiUseDepth=true;
 c.FGXeFGFramerateTargetDMFG=144.f;c.FramerateLimit=120.f;c.DlssNrPresent=true;
 c.OpenFGPreset=1; c.OpenFGEnabled=false; c.OpenFGEnabled.set_volatile_value(true);
 assert(Effective222::Values(c.OpenFGEnabled)=="Off  ->  On (session)");
 auto draw=[&](bool basic){
   ImGui::NewFrame();
   ImGui::SetNextWindowSize({308,810});ImGui::SetNextWindowPos({0,0});
   ImGui::Begin("Status");ImGui::LogToBuffer();ImGui::SetNextItemOpen(true);
   Effective222::Draw(c,st,basic);
   std::string result=GImGui->LogBuffer.c_str();
   ImGui::LogFinish();ImGui::End();ImGui::Render();return result;
 };
 auto contains=[](const std::string& a,const char* b){if(a.find(b)==a.npos){fprintf(stderr,"Missing %s in %s\n",b,a.c_str());abort();}};
 for(float scale:{1.f,1.75f}){
   io.FontGlobalScale=scale;
   auto text=draw(false);
   for(auto test:{"Standard","Silver Optimized","Sade suspends","real depth","blocks DX12","144.0","120.0","Real FPS unverified","XeLL","final-image motion"})
       contains(text,test);
   io.AddKeyEvent(ImGuiKey_Tab,true); draw(true);io.AddKeyEvent(ImGuiKey_Tab,false);draw(false);
   assert(c.OpenFGEnabled.value_as_chosen()==false && c.OpenFGEnabled.value()==true);
 }
 c.NrPersonPartition=true; c.NrPersonStrength=1.f;c.NrPersonDetailGain=1.f;c.MochizukiRenoPassesMode=1u;
 contains(draw(true),"ineffective");
 c.NrPersonStrength=.8f;
 contains(draw(false),"Missing optional person-model/person-worker.exe.");
 DlssNr::AmdBridge::health=DlssNr::Person::Availability::Ready;
 contains(draw(true),"Waiting for a valid mask.");
 DlssNr::AmdBridge::health=DlssNr::Person::Availability::Failed;
 contains(draw(false),"Person worker failed");
 MenuLocale::code="tr";
 contains(draw(true),"yardımcı süreci durdu");
 c.NrPersonStrength=1.f;
 contains(draw(true),"tek geçişte etkisiz");
 MenuLocale::code="en";
 c.FGInput=FGInput::Upscaler; c.FGOutput=FGOutput::OpenFG;
 contains(draw(false),"FG will be off on the next start");
 contains(draw(false),"OpenFGFinalImage");
 c.FGOutput=FGOutput::XeFG;
 c.NrPersonPartition=false;
 st.openFgActive=true;st.activeFgOutput=FGOutput::FSRFG;contains(draw(false),"A  ->  C 2160p");
 // Real depth and motion but temporal disabled is actionable on every path.
 for(auto path : {Path::Present,Path::Before,Path::After}){
   s.path=path;s.realDepth=true;s.motion=true;s.foveated=false;
   s.eligible=path!=Path::Present;s.accepted=false;s.recorded=false;
   c.MochizukiTemporal=false;
   tick+=250;monitor.Read(tick);
   monitor.Publish(epoch,[&]{return View{s,tick};});
   monitor.Observe({epoch,tick,120,1,0,4,2,3,false});
   for(auto locale:{"en","tr"})for(bool basic:{true,false})for(float scale:{1.f,1.75f}){
      io.FontGlobalScale=scale;
      MenuLocale::code=locale;
      const auto output=draw(basic);
      contains(output,locale[0]=='e'?"Enable temporal history for #503.":"#503 için Zamansal geçmişi açın.");
      for(const char* generic:{"#503 waiting","#503 doğrulanmış","#503 was not accepted","#503 kabul edilmedi"})
          assert(output.find(generic)==output.npos);
   }
 }
 MenuLocale::code="en";c.MochizukiTemporal=true;
 // The sampled frame and the network poll are asynchronous. A fresh #503 command cannot
 // imply an active filter if the model is incompatible or its feedback is no longer usable.
 {
   auto active=s;
   active.requested=active.eligible=active.accepted=active.recorded=active.history=active.combined=true;
   active.Confirm(Result(true,true,false,51,51,51,0));
   tick+=250;
   monitor.Read(tick);
   monitor.Publish(epoch,[&]{return View{active,tick};});
   for(auto locale:{"en","tr"})for(bool basic:{true,false}){
     MenuLocale::code=locale;
     const auto pending=locale[0]=='e'?"#503 waiting for a verified frame.":"#503 doğrulanmış kare bekliyor.";
     const auto check=[&](Network model,const char* expected){
       monitor.Observe(model);
       const auto output=draw(basic);
       contains(output,expected);
       assert(output.find("#503 + Boiling")==output.npos);
     };
     check({epoch,tick,120,0},locale[0]=='e'?"#503 requires Silver Optimized.":"#503 için Silver Optimized gerekir.");
     check({epoch,tick-1000,120,1},pending);
     check({epoch,tick,0,1},pending);
     check({epoch,tick,120,1,0,0,0,0,true,false},pending);
     check({epoch,tick,120,1,0,0,0,0,false,true},pending);
     monitor.Observe({epoch,tick-999,120,1});
     contains(draw(basic),"#503 + Boiling");
   }
   MenuLocale::code="en";
 }
 // Game DLSSG can select the OpenFG provider without changing its input to NvngxFG.
 for(auto input:{FGInput::NvngxFG,FGInput::DLSSG}){
    c.FGInput=input;c.FGOutput=FGOutput::DLSSG;c.FGNvngxReplacement=FGNvngxReplacement::OpenFG;
    const auto route=OpenFG::Resolve(OpenFG::Capture(c,false),API::DX12,SwapchainInteropApi::None,true);
    assert(route.path==OpenFG::Path::Game && route.input==input && route.provider==FGNvngxReplacement::OpenFG);
    st.activeFgInput=route.input;st.activeFgOutput=route.output;st.activeFgNvngx=route.provider;
    for(const auto locale:{"en","tr"})for(bool basic:{false,true}){
       MenuLocale::code=locale;
       st.dlssgDetectedInterpolationCount=2;
       contains(draw(basic),locale[0]=='e'?"Real FPS 74.5":"Gerçek FPS 74.5");
       Nvngx_OpenFG::generating=false;
       assert(draw(basic).find("74.5")==std::string::npos);
       Nvngx_OpenFG::generating=true;
       st.dlssgDetectedInterpolationCount=0;
       assert(draw(basic).find("74.5")==std::string::npos);
    }
 }
 st=State{};MenuLocale::code="en";
 c.FGNvngxReplacement=FGNvngxReplacement::None;
 c.MochizukiAco=true; monitor.Observe({epoch,tick,120,1,0,4,2,3,true});
 contains(draw(true),"Preparing (ACO requested)");
 c.DlssNrEnabled=false; contains(draw(false),"NR off");
 MenuLocale::code="tr";contains(draw(false),"Etkin ayarlar");
 st=State{};st.swapchainApi=API::Vulkan;
 c.FGInput=FGInput::Upscaler;c.FGOutput=FGOutput::OpenFG;c.DlssNrPresent=false;
 c.OpenFGVulkanNative=true;c.OpenFGVulkan=false;OpenFG::Capture(c,false);
 st.openFgActive=true;st.activeFgOutput=FGOutput::FSRFG;
 // FFX accepted its swapchain, but the device was made without OpenFG extensions.
 createSwapchain(false);
 for(const auto language:{"en","tr"})for(bool basic:{false,true}){
   MenuLocale::code=language;
   const auto text=draw(basic);
   contains(text,language[0]=='e'?"FSR FG fallback":"FSR FG yedek");
   assert(text.find(" /  FG OpenFG")==text.npos);
 }
 releaseSwapchain();
 createSwapchain(true);
 contains(draw(false)," /  FG OpenFG");
 releaseSwapchain();
 c.OpenFGVulkanNative.set_volatile_value(false);
 OpenFG::Confirm(c,st,st.swapchainApi,true);
 for(const auto language:{"en","tr"})for(bool basic:{false,true})for(float scale:{1.f,1.75f}){
   MenuLocale::code=language;io.FontGlobalScale=scale;
   const auto text=draw(basic);
   contains(text,language[0]=='e'?"Session FG off.":"Oturumda FG kapalı.");
   contains(text,language[0]=='e'?"Next start":"Sonraki açılış");
   assert(text.find(" /  FG OpenFG")==text.npos);
 }
 // Restart from saved choices, discarding the previous session's volatile NoFG overrides.
 c.FGInput=c.FGInput.value_as_chosen();c.FGOutput=c.FGOutput.value_as_chosen();
 c.OpenFGVulkanNative=true;c.OpenFGFinalImage=true;c.OpenFGVulkanFinalImage=true;c.DlssNrPresent=true;
 OpenFG::Capture(c,false);st.activeFgInput=FGInput::Upscaler;st.activeFgOutput=FGOutput::FSRFG;st.openFgActive=true;
 c.OpenFGVulkanNative.set_volatile_value(false);
 const auto backup=OpenFG::Confirm(c,st,st.swapchainApi,true);
 assert(backup.path==OpenFG::Path::VkChild && backup.open && !backup.blocked);
 for(const auto language:{"en","tr"})for(bool basic:{true,false}){
    MenuLocale::code=language;
    const auto text=draw(basic);
    contains(text,language[0]=='e'?"Vulkan Native unavailable":"Vulkan Native kullanılamıyor");
    contains(text,language[0]=='e'?"D3D12 child":"D3D12 çocuk pencere");
    contains(text,language[0]=='e'?"Next start":"Sonraki açılış");
 }
 // Read-only game advice, real Dear ImGui and actual Status222::View.
 c.MochizukiRenoPassesMode=1u;c.MochizukiRenoFastVariant=0u;c.MochizukiRenoFastUseExtrapolation=false;
 c.DlssNrEnabled=true;c.MochizukiApplyModel=true;c.MochizukiInt4=true;c.MochizukiRenoFastStrength=2.f;
 const auto before=Effective222::Values(c.MochizukiRenoFastStrength);
 View av{};av.valid=av.modelKnown=true;av.model.optimized=1;av.model.pass=7;
 av.model.frames=120;av.model.epoch=av.generation=4;
 av.frame.path=Path::Before;av.frame.realDepth=av.frame.motion=true;av.frame.width=1705;av.frame.height=960;
 auto show=[&](unsigned i, bool tr){
    ImGui::NewFrame();ImGui::Begin("preview");ImGui::LogToBuffer();ImGui::SetNextItemOpen(true);
    av.model.when=av.stamp=i*200;
    av.frame.Confirm(Result(true,true,false,i,i,i,0));
    GameAdvice::Panel(c,st,av,av.stamp,tr);
    std::string result=GImGui->LogBuffer.c_str();
    ImGui::LogFinish();ImGui::End();ImGui::Render();return result;
 };
 st.gameExe="OptiScalerDx9Host.exe";contains(show(1,true),"Ortak oyun");
 contains(show(2,true),"bekleniyor");
 contains(show(3,true),"Sade'yi koruyun");
 st.gameExe="example.exe";av.generation++;av.model.epoch++;
 contains(show(4,false),"Waiting");contains(show(5,false),"example.exe");
 contains(show(6,false),"Keep Sade");
 c.MochizukiRenoFastStrength=3.f;contains(show(7,false),"Waiting");
 show(8,false);contains(show(9,false),"compare Sade 2.00");
 assert(c.MochizukiRenoFastStrength.value_or_default()==3.f && c.MochizukiInt4.value_or_default());
 c.MochizukiRenoFastStrength=2.f;assert(before==Effective222::Values(c.MochizukiRenoFastStrength));
 contains(show(10,false),"Cost");
 contains(show(11,true),"Maliyet");
 contains(show(12,true),"Sade 3.00");
 // Use the production CustomOptional, including absent keys, chosen and session-only values.
 {
    using namespace GameAdvice;
    Trial<Config> ab;
    Scene scene {};
    scene.game=17;
    c.LemmyLookStrength=1.f;
    c.MochizukiRenoExtrapolationStrength=2.6f;
    auto baseline=ReadChoice(c);
    auto edit=Edit{Field::Power,3.f};
    assert(!ab.Start(c,scene,baseline,0,edit,Stop::None,false));
    assert(!ab.Start(c,scene,baseline,0,edit,Stop::Colour,true));
    assert(!ab.Start(c,scene,baseline,Bit(Field::Power),edit,Stop::None,true));
    c.LemmyLookStrength=.5f;
    assert(!ab.Start(c,scene,baseline,0,edit,Stop::None,true));
    c.LemmyLookStrength=1.f;
    for(unsigned i=0;i<100;++i){
       assert(ab.Start(c,scene,baseline,0,edit,Stop::None,true));
       assert(c.MochizukiRenoFastStrength.value_for_config()==2.f);
       assert(c.MochizukiRenoFastStrength.value()==3.f);
       auto other=scene; other.conditions.api=2;
       assert(!ab.Switch(c,other,Stop::None) && !ab.Switch(c,scene,Stop::Waiting));
       assert(ab.Switch(c,scene,Stop::None) && !ab.showingB && ReadChoice(c)==baseline);
       assert(ab.Switch(c,scene,Stop::None) && ab.showingB);
       assert(ab.Undo(c) && ReadChoice(c)==baseline && !c.MochizukiRenoFastStrength.is_session_override());
       assert(!c.MochizukiRenoSadeStrength && c.MochizukiRenoExtrapolationStrength.value()==2.6f);
    }
    c.MochizukiRenoFastStrength.set_volatile_value(2.25f);
    assert(ab.Start(c,scene,ReadChoice(c),0,edit,Stop::None,true));
    c.LemmyLookStrength=.25f; // unrelated edit survives undo
    assert(ab.Undo(c) && c.LemmyLookStrength.value()==.25f);
    assert(c.MochizukiRenoFastStrength.value_as_chosen()==2.f && c.MochizukiRenoFastStrength.value()==2.25f);
    assert(ab.Start(c,scene,ReadChoice(c),0,edit,Stop::None,true));
    c.MochizukiRenoFastStrength=3.f; // same value, explicitly edited
    assert(!ab.Undo(c) && !c.MochizukiRenoFastStrength.is_session_override());
    c.LemmyLookProfile.reset();
    assert(ab.Start(c,scene,ReadChoice(c),0,{Field::Profile,1},Stop::None,true));
    assert(ab.Undo(c) && !c.LemmyLookProfile);
    c.LemmyLookProfile=0u;
    assert(ab.Start(c,scene,ReadChoice(c),0,{Field::Profile,2},Stop::None,true));
    assert(ab.Undo(c) && c.LemmyLookProfile.has_value() && c.LemmyLookProfile.value()==0u);
    c.MochizukiRenoPassesMode=0u;
    c.MochizukiFrameReuse=false;
    c.MochizukiRenoSadeStrength=2.f;
    assert(!ab.Start(c,scene,ReadChoice(c),0,{Field::Pass,1},Stop::None,true));
    c.MochizukiRenoFastStrength=2.f;
    assert(ab.Start(c,scene,ReadChoice(c),0,{Field::Pass,1},Stop::None,true));
    assert(ab.Undo(c) && c.MochizukiRenoPassesMode.value()==0u);
 }
 // Actual ImGui button activation. A missing output transfer must invalidate a pending B.
 {
    using namespace GameAdvice;
    c.MochizukiRenoPassesMode=1u;
    c.MochizukiRenoMVecScaleX=1.f; c.MochizukiRenoMVecScaleY=1.f;
    c.MochizukiTemporal=true; c.MochizukiAco=true; c.MochizukiRenoPasses=1u;
    Probe probe;
    auto& live=probe.snapshot;
    live.key=301; live.identity=9;
    auto& env=live.conditions;
    env.input=Colour::HDR; env.output=Colour::SDR;
    env.runtime=env.focus=true;
    env.api=env.origin=2; env.upscaler=1; env.device=4;
    env.vram=16ull<<30; env.renderW=1705; env.renderH=960; env.outputW=2560; env.outputH=1440;
    io.FontGlobalScale=1.f;
    io.DisplaySize={640,3000};
    unsigned seq=100;
    const auto ui=[&](const char* click=nullptr,bool open=true,bool tr=false){
       ImGui::NewFrame();
       ImGui::SetNextWindowSize({308,2800});ImGui::SetNextWindowPos({0,0});
       ImGui::Begin("approval"); ImGui::LogToBuffer(0); ImGui::SetNextItemOpen(open);
       av.model.when=av.stamp=200*++seq;
       av.frame.Confirm(Result(true,true,false,seq,seq,seq,0));
       GameAdvice::Panel(c,st,av,av.stamp,tr,false,probe);
       if(click){
          ImGui::PushID("Game suggestions (preview)###gameAdvice");
          ImGui::ActivateItemByID(ImGui::GetID(click));ImGui::PopID();
       }
       std::string result=GImGui->LogBuffer.c_str();
       ImGui::LogFinish();ImGui::End();ImGui::Render();
       return result;
    };
    ui();ui();contains(ui(),"Measure A");
    // A measurement-backed preview expires even if the device and option stay identical.
    c.MochizukiRenoFastStrength=3.f;
    ui();ui();ui();
    auto& timed=session.comparison;
    timed.scene=session.scene;
    timed.a=ReadChoice(c);
    timed.first={16.,19.,5625,0,LemmyBench222::Source::Base,LemmyBench222::Now()};
    contains(ui("Preview suggestion"),"Preview suggestion");
    contains(ui(),"Approve and try B");
    ui("Approve and try B");
    timed.first.finished=LemmyBench222::Now()-180000000;
    ui();
    assert(!session.trial.active && c.MochizukiRenoFastStrength.value()==3.f);
    assert(session.draft.field==Field::None);
    c.MochizukiRenoFastStrength=2.f;
    ui();ui();ui();
    session.draft={Field::Power,3.f};
    contains(ui("Approve and try B"),"Approve and try B");
    env.output=Colour::Unknown; ui();
    assert(!session.trial.active && !c.MochizukiRenoFastStrength.is_session_override());
    env.output=Colour::SDR;
    ui();ui();ui();
    session.draft={Field::Power,3.f};
    ui("Approve and try B");ui();
    assert(session.trial.active && c.MochizukiRenoFastStrength.value()==3.f);
    ui("Undo / end A/B");ui();
    assert(!session.trial.active && c.MochizukiRenoFastStrength.value()==2.f);
    session.locks=Bit(Field::Power);
    env.origin=0;live.key=0;ui();
    env.origin=2;live.key=301;ui();
    assert(session.locks==Bit(Field::Power));
    ui();ui();ui(nullptr,false);
    contains(ui(),"Waiting");
    for(float scale:{1.f,1.25f,1.5f,1.75f}){
       io.FontGlobalScale=scale;
       for(bool tr:{false,true}){
          const auto output=ui(nullptr,true,tr);
          contains(output,tr?"Gerçek derinlik":"Real depth");
          contains(output,"1705x960 -> 2560x1440");
          contains(output,"HDR / SDR");
          assert(!session.trial.active && c.MochizukiRenoFastStrength.value()==2.f);
       }
    }
    assert(!profiles.key && !profiles.busy);
    // Model, source, scope, request number and completion time all have to match.
    Comparison cmp;
    auto& meter=LemmyBench222::panel;
    auto choice=ReadChoice(c);
    auto scene=Describe(av,env,live.identity);
    const auto finish=[&]{
       meter.phase=LemmyBench222::Phase::Done;
       meter.finished=10;
       auto& setup=meter.initial;
       setup.neural=true;setup.api=env.api;setup.passes=choice.mode;setup.passCount=choice.passes;
       setup.profile=choice.profile;setup.profileStrength=choice.amount;setup.strength=choice.power;
       setup.temporal=choice.temporal;setup.int4=choice.silver;setup.aco=choice.aco;
       setup.upscaler=env.upscaler;setup.width=env.outputW;setup.height=env.outputH;
       auto& r=meter.worker.report;
       meter.worker.success=true;
       r.epoch=scene.generation;r.stream=scene.stream;r.width=scene.width;r.height=scene.height;
       r.route=unsigned(scene.path);r.count=4500;r.realInputs=r.validModel=4501;r.elapsed=90000000;
       r.firstInput=1;r.lastInput=4501;r.lastModel=LemmyBench222::Duration;r.p99=20000;
       r.needsModel=r.usable=true;r.kind=LemmyBench222::Source::Base;
    };
    cmp.Arm(scene,choice,false);finish();cmp.Poll(scene,choice);
    assert(cmp.first.Fresh(11) && !cmp.first.Fresh(180000010));
    for(int i=0;i<6;++i){
       cmp.Arm(scene,choice,false);finish();
       if(i==0) ++meter.request;
       if(i==1) ++meter.worker.report.stream;
       if(i==2) ++meter.worker.report.epoch;
       if(i==3) meter.initial.strength=1.f;
       if(i==4) ++meter.initial.width;
       if(i==5) ++meter.worker.report.width;
       cmp.Poll(scene,choice);
       assert(cmp.rejected && !cmp.first.count);
    }
    cmp.Arm(scene,choice,false); cmp.Cancel();
    assert(meter.phase==LemmyBench222::Phase::Cancelling);
 }
 ImGui::DestroyContext();
 tick=1600;
 assert(!monitor.Read(3600).valid && !monitor.Read(3600).modelKnown);
 s.realDepth=true;s.eligible=true;s.accepted=true;s.recorded=true;
 s.Confirm(Result(true,true,false,701,701,701,0));s.fenceValue=321;
 assert(s.receipt.Valid());
 for(unsigned pass=0;pass<3;++pass) {
    auto test=s;test.path=static_cast<Path>(pass);test.history=true;
    auto reasons=[&](){auto view=View{test,0,epoch,true};return GhostReasons(view);};
    test.barriers=Blockers(false,true,true,true,false,false,false,false);
    assert(reasons()==TemporalOff);
    test.barriers=Blockers(false,false,false,false,true,true,true,true);
    assert(reasons()==(TemporalOff|ModelOff|NoSilver|DisabledDepth|Cropped|Cut|ResourceError|DirectionUnknown));
    test.barriers=0;
    test.Confirm(Result(true,false,true,1,1,0,0)); assert(reasons()==Bypassed);
    test.Confirm(Result(true,false,false,1,1,1,0)); assert(reasons()==Unverified);
    test.Confirm(Result(true,true,false,2,1,1,0)); assert(reasons()==Unverified);
    test.Confirm(Result(true,true,false,2,2,1,1)); assert(reasons()==Delayed && test.result);
    test.Confirm(Result(false,false,false,1,1,1,0)); assert(reasons()==NoResult);
    test.Confirm(Result(true,true,false,3,3,3,0)); assert(reasons()==0);
    test.recorded=false; assert(reasons()==Busy);
    test.accepted=false; assert(reasons()==Unconfirmed);
 }
 s.path=Path::Present;
 monitor.Publish(epoch,[&]{return View{s,2700};});
 assert(GhostReasons(monitor.Read(2900))==FirstFrame);
 monitor.Cover(epoch,false,321);monitor.Cover(epoch,true,UINT64_MAX);monitor.Cover(epoch,true,320);
 monitor.Cover(epoch-1,true,322);assert(!monitor.Read(2900).frame.completed);
 monitor.Cover(epoch,true,321);assert(monitor.Read(2900).frame.completed);
 s.history=true;s.combined=true;
 monitor.Publish(epoch,[&]{return View{s,3000};});
 assert(!GhostReasons(monitor.Read(3001)));
 std::thread writer([&]{
   for(unsigned i=1;i<50000;++i){
     if(i%300==0)monitor.Clear();
     monitor.Publish(monitor.Ticket(),[&]{Sample a{};a.width=i;a.height=i*3;return View{a,4200};});
   }
 });
 for(int i=0;i<50000;++i){auto v=monitor.Read(4600);if(v.valid)assert(v.frame.width*3==v.frame.height);}
 writer.join();
}
"""
with tempfile.TemporaryDirectory() as tmp:
    # Select the upstream software font rasterizer for this Linux host.
    import shutil
    for pattern in ('*.h','imgui.cpp','imgui_widgets.cpp','imgui_draw.cpp','imgui_tables.cpp'):
        for source in imgui.glob(pattern):shutil.copyfile(source, Path(tmp)/source.name)
    imgui=Path(tmp)
    im=imgui/'imconfig.h'
    im.write_text(im.read_text().replace('#define IMGUI_ENABLE_FREETYPE\n','#define IMGUI_ENABLE_STB_TRUETYPE\n'))
    out=Path(tmp)/'status'
    subprocess.run(['g++','-std=c++20','-pthread','-I',str(opti),'-I',str(imgui),'-I',str(tmp),'-x','c++','-',
                    *(str(imgui/('imgui'+name+'.cpp')) for name in ('','_widgets','_tables','_draw')),
                    '-o',str(out)],check=True,text=True,input=src.replace('#include "menu/Effective222.h"',
                    (opti/'menu/Effective222.h').read_text(encoding='utf-8-sig').replace('#include <misc/FrameLimit.h>','')
                     .replace('"Inventory222.inc"','"menu/Inventory222.inc"').replace('#pragma once','')))
    subprocess.run([str(out)],check=True,timeout=40)
print('PASS actual ImGui 308px, 100/125/150/175%, explicit A/B, stale measurement veto, keyboard, TR/EN, 50000 publications, 50000 reads, status and saved overrides')
