"""Exercise the real status panel, option semantics and monitor with Dear ImGui, without a GPU."""
import re, tempfile, subprocess
from pathlib import Path
opti=Path(__file__).resolve().parents[2]/'OptiScaler'
imgui=opti/'include/imgui'
config=(opti/'Config.h').read_text(encoding='utf-8-sig')
state=(opti/'State.h').read_text(encoding='utf-8-sig')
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
    state,'enum class FGInput','enum class FGNvngxReplacement') + extract(state,'enum class FGNvngxReplacement','};')+r"""
};
enum class API { DX9, DX11, DX12, Vulkan, OpenGL };
struct Config {
 bool LemmyMatchMigrated=true;
 bool IsFGEnabled(){return true;}
 bool FGFollowsGame(){return false;}
""" + '\n'.join(decls)+r"""
};
struct State {
 bool fgSettingsChanged=false,openFgActive=false;
 FGInput activeFgInput=FGInput::Upscaler;
 FGOutput activeFgOutput=FGOutput::XeFG;
 FGNvngxReplacement activeFgNvngx=FGNvngxReplacement::None;
 API swapchainApi=API::DX12;
 bool GameDlssgBlocksOwnFG(){return false;}
};
namespace MenuLocale {const char* code="en"; const char* ActiveCode(){return code;}}
namespace OpenFG {std::string Status(){return "C 2160p";}}
namespace Nvngx_OpenFG {bool Generating(){return true;} float RealFps(){return 74.5f;}}
namespace InputCommon {auto active_output(){return LowLatencyMode::XeLL;}}
namespace DlssNr::AmdBridge {bool PersonRunning(){return false;}}
namespace LemmyBench222 {
 enum class Phase {Idle, Done};
 struct {Phase phase=Phase::Idle; struct { std::atomic<bool> busy{false}; bool copy=false,success=false;
   std::string summary; } worker; } panel;
}
struct FrameLimit {static float targetFps(){return 120;}};
uint64_t tick=1600;
uint64_t GetTickCount64(){return tick;}
// Windows SDK rpcndr.h defines this legacy macro.
#define small char
#include "menu/Effective222.h"
#undef small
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
 st.openFgActive=true;contains(draw(false),"A  ->  C 2160p");
 st.activeFgInput=FGInput::NvngxFG; st.activeFgNvngx=FGNvngxReplacement::OpenFG;
 contains(draw(false),"Real FPS 74.5"); st.activeFgInput=FGInput::Upscaler;
 c.MochizukiAco=true; monitor.Observe({epoch,tick,120,1,0,4,2,3,true});
 contains(draw(true),"Preparing (ACO requested)");
 c.DlssNrEnabled=false; contains(draw(false),"NR off");
 MenuLocale::code="tr";contains(draw(false),"Etkin ayarlar");
 ImGui::DestroyContext();
 assert(!monitor.Read(2600).valid && !monitor.Read(2600).modelKnown);
 s.realDepth=true;s.eligible=true;s.accepted=true;s.recorded=true;
 monitor.Publish(epoch,[&]{return View{s,2700};});
 assert(GhostReasons(monitor.Read(2900))==FirstFrame);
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
print('PASS actual ImGui 308px, 100/175%, keyboard, TR/EN, 50000 publications, 50000 reads, status and saved overrides')
