"""Exercise the AMD menu against the provider's real 2.2.1 settings ABI with fake ImGui controls."""
from pathlib import Path
import subprocess
import tempfile
import sys

root = Path(__file__).resolve().parents[2]
source = (root / "OptiScaler/menu/menu_common.cpp").read_text(encoding="utf-8")
sys.path.insert(0, str(root / "tools/i18n"))
import i18n


def section(start, end):
    i = source.index(start)
    return source[i:source.index(end, i)]


controls = section("static bool AmdMenuRoute221(", "void MenuCommon::RenderFrameGenerationSelection(")
selection = section("auto& amdMfg = outputOptions", "// OpenFG output requirements")
status = section("const bool wantAmd = configFgOutput", "if (state.fgSettingsChanged)")
selection_page = section("void MenuCommon::RenderFrameGenerationSelection(", "// Replaces the Active checkbox")
assert "Home" not in selection_page
assert "output == FGOutput::AmdMfg" in selection_page
stock = section('// FSR FG controls', 'ScopedCard card { "FSR FG Settings"')
assert "!state.amdMfgBound22.load()" in stock and "!state.amdFinal221" in stock
assert source.count("RenderAmdControls221(state,") == 1
assert "FGFramePacingTuning" not in controls + status and "FGAllowedFrameAhead" not in controls + status
tr = i18n.read_table("tr")
for key in ("Selected mode", "VRR limit (Hz)", "DFG target", "Dynamic (DFG)", "Manual",
            "Last batch sent %uX", "Waiting for motion and depth from the final image.",
            "Saving enables AMD MFG with OptiFG (Upscaler). Enable upscaling in the game and turn off its own frame generation.",
            "AMD MFG compatibility will be checked on restart.", "AMD MFG unavailable. Using XeFG."):
    assert key in tr and key != tr[key] and not i18n.problems(key, tr[key]), key
assert all("Home" not in text for key, text in tr.items() if "AMD MFG" in key)

program = r"""
#include <algorithm>
#include <atomic>
#include <cassert>
#include <cstdio>
#include <string>
#include <string_view>
#include "OptiScaler/dlssnr/AmdMfgPolicy22.h"
#include "tools/amd-mfg/mfg_controls221.h"

enum class API { DX12, DX11, DX9, Vulkan, OpenGL, NotSelected };
enum class SwapchainInteropApi { None, Dx11wDx12, Dx9wDx12 };
enum class FGInput { NoFG, Upscaler, DLSSG, NvngxFG, FSRFG, FSRFG30, XeFG, ForceXeLL };
enum class FGOutput { NoFG, FSRFG, XeFG, AmdMfg };
namespace VendorId { enum Value { Invalid = 0, AMD = 0x1002, Other = 0x10de }; }
namespace LemmyAmd22 { bool NativeWindows11(bool wine) { return !wine; } }
struct Generator {
    bool active=true, paused=false;
    bool IsActive() const { return active; }
    bool IsPaused() const { return paused; }
};
static unsigned getCalls=0, setCalls=0, batchCalls=0, sent=2;
static unsigned get(){ ++getCalls; return mfg::requested221.load(); }
static unsigned set(unsigned x){
    ++setCalls;
    mfg::Settings221 cfg;
    assert(mfg::unpack221(x,cfg));
    mfg::requested221.store(mfg::pack221(cfg));
    return 1;
}
static unsigned reject(unsigned){ ++setCalls;return 0; }
static unsigned batch(){ ++batchCalls; return sent; }
struct State {
    API swapchainApi=API::DX12;
    SwapchainInteropApi swapchainInteropApi=SwapchainInteropApi::None;
    FGInput activeFgInput=FGInput::Upscaler;
    FGOutput activeFgOutput=FGOutput::FSRFG;
    bool amdMfgRequested22=true, amdFinal221=true, isRunningOnLinux=false, realExclusiveFullscreen=false;
    bool currentFeature=false, openFgActive=false, fgSettingsChanged=false, swapchain=true;
    std::atomic<bool> amdMfgBound22{true}, amdMfgReady22{true}, amdGuides221{true}, amdFallback221{false};
    std::atomic<bool> amdProfilePending222{false};
    std::atomic<unsigned(*)()> amdGet221{get}, amdBatch221{batch};
    std::atomic<unsigned(*)(unsigned)> amdSet221{set};
    Generator fg;
    Generator* CurrentFG(){return &fg;}
    bool FGSwapchainExists() const {return swapchain;}
};
struct GPU {
    bool d3d12IsVkd3dProton=false, softwareAdapter=false;
    VendorId::Value vendorId=VendorId::AMD;
    unsigned deviceId=0x7550;
};
template<class T> struct Value { T value; T value_or_default() const{return value;} };
struct Config {
    Value<bool> DlssNrPresent{true};
    Value<::FGInput> FGInput{::FGInput::Upscaler};
    bool enabled=true;
    bool IsFGEnabled() const{return enabled;}
};
struct Option {
    bool disabled=false;
    std::string tooltip;
    void set_disabled(bool disable, const char*){disabled|=disable;}
};
struct ScopedCard { explicit ScopedCard(const char*){} };
namespace MenuLocale { const char* Text(const char* text){return text;} }
constexpr int ImGuiInputTextFlags_EnterReturnsTrue=1;
static unsigned enableControls=0;
static void RenderFGModeSlider(int, const char*, int count, void*){assert(count==0);++enableControls;}
namespace ImGui {
static std::string_view action;
static std::string messages;
static int value=0, width=0, widgets=0;
static State* unbind=nullptr;
void PushItemWidth(float w){assert(w>0);++width;}
void PopItemWidth(){assert(--width==0);}
bool update(const char* label, int* index){
    ++widgets;
    if (label!=action) return false;
    *index=value;
    if(unbind) unbind->amdMfgBound22=false;
    return true;
}
bool Combo(const char* label,int* index,const char* const names[],int count){
    assert(*index>=0 && *index<count && names[*index]);
    bool changed=update(label,index);
    assert(*index>=0 && *index<count);
    return changed;
}
bool InputInt(const char* label,int* result,int step,int fast,int flags){
    assert(step==1 && fast==10 && flags==ImGuiInputTextFlags_EnterReturnsTrue);
    return update(label,result);
}
void Text(const char* fmt,unsigned n){char buf[128];std::snprintf(buf,sizeof(buf),fmt,n);messages+=buf;}
void TextDisabled(const char* text){messages+=text;}
void TextDisabled(const char*,const char* text){messages+=text;}
void TextWrapped(const char* text){messages+=text;}
bool shows(const char* sub){return messages.find(sub)!=std::string::npos;}
void reset(std::string_view name="",int next=0){
    assert(!width); action=name; value=next; messages.clear(); widgets=0;
    batchCalls=setCalls=getCalls=enableControls=0;
}
}
""" + controls + r"""
bool option(State& state, GPU primaryGpu, Config* config) {
    Option outputOptions[4], inputOptions[2];
    constexpr unsigned optiFgIndex=1;
    const bool d3d9Route=state.swapchainApi==API::DX9 || state.swapchainInteropApi==SwapchainInteropApi::Dx9wDx12;
""" + selection + r"""
    return !amdMfg.disabled;
}
void page(State& state,Config* config,FGOutput configFgOutput=FGOutput::AmdMfg) {
    int ctx=0;
    float menuResScale=1.0f;
    bool finalImage=config->DlssNrPresent.value_or_default(), d3d9Route=state.swapchainApi==API::DX9;
    auto configFgInput=config->FGInput.value_or_default();
    bool finalImageOptiFg=finalImage && configFgInput==FGInput::Upscaler,configOpenFg=false,configNvngxChanged=false;
""" + status + r"""
}
int main(){
    using namespace ImGui;
    State state; Config c; GPU gpu;
    unsigned tested=0;
    for (int a=0;a<6;++a) for(int bridge=0;bridge<3;++bridge) for(int input=0;input<8;++input)
    for (int bits=0;bits<32;++bits) {
        state.swapchainApi=API(a);
        state.swapchainInteropApi=SwapchainInteropApi(bridge);
        state.realExclusiveFullscreen=bits&1;
        bool final=c.DlssNrPresent.value=bool(bits&2);
        c.FGInput.value=FGInput(input);
        state.isRunningOnLinux=bits&4;
        gpu.d3d12IsVkd3dProton=bits&8;
        gpu.vendorId=bits&16 ? VendorId::Other : VendorId::AMD;
        bool dx11=(a==1 && bridge<=1) || (a==0 && bridge==1);
        bool dx9=(a==2 && bridge!=1) || (a==0 && bridge==2);
        bool path=(!a && !bridge) || (final && (dx11 || (dx9 && !(bits&1))));
        const bool original=path && !(bits&28) && (input==1 || (final && !input));
        // 2.2.2 also offers a new native upscaler profile, but never on
        // an emulated/bridged presenter or while another input owns the picker.
        const bool editableNative=!a && !bridge && !final && !(bits&28) && input!=3 && input!=7;
        bool allow=original || editableNative;
        assert(option(state,gpu,&c)==allow);
        ++tested;
    }
    state.swapchainApi=API::DX9; state.swapchainInteropApi=SwapchainInteropApi::None;
    state.realExclusiveFullscreen=false; state.isRunningOnLinux=false;
    c.FGInput.value=FGInput::NoFG; gpu=GPU{}; gpu.vendorId=VendorId::Invalid;
    assert(option(state,gpu,&c)); gpu.softwareAdapter=true; assert(!option(state,gpu,&c));
    gpu.softwareAdapter=false; state.swapchainApi=API::DX11; assert(!option(state,gpu,&c));
    state.swapchainApi=API::DX12;
    unsigned requests=0;
    for(int m : {0,2,3,4,5,6}) for(int v : {0,1,2}) for(bool manual : {true,false})
    for(int rate=40;rate<=600;++rate){
        mfg::Settings221 cfg{m,v,rate,!manual,640-rate};
        const unsigned word=mfg::pack221(cfg);
        mfg::requested221.store(word);
        reset();page(state,&c);
        assert(!state.fgSettingsChanged && getCalls==1 && !setCalls && batchCalls==1 && enableControls==1);
        assert(widgets==2+(v==mfg::VRR_MANUAL)+(m==0)*(1+manual));
        reset("Selected mode##amd221",m==0?5:0);
        page(state,&c);
        cfg.selectedMode=m==0?6:0;
        assert(setCalls==1 && mfg::requested221.load()==mfg::pack221(cfg)); ++requests;
        reset("VRR##amd221",v==mfg::VRR_MANUAL?0:2);page(state,&c);
        cfg.vrrMode=v==mfg::VRR_MANUAL?mfg::VRR_OFF:mfg::VRR_MANUAL;
        assert(setCalls==1 && mfg::requested221.load()==mfg::pack221(cfg)); ++requests;
    }
    mfg::Settings221 cfg{0,mfg::VRR_MANUAL,144,true,180};
    mfg::requested221.store(mfg::pack221(cfg));
    reset("VRR limit (Hz)##amd221",-999);page(state,&c);cfg.vrrManualHz=40;
    assert(mfg::requested221.load()==mfg::pack221(cfg));
    reset("DFG target##amd221",1);page(state,&c);cfg.dfgAuto=false;
    assert(mfg::requested221.load()==mfg::pack221(cfg));
    reset("Target FPS##amd221",701);page(state,&c);cfg.dfgTargetFps=600;
    assert(mfg::requested221.load()==mfg::pack221(cfg));
    for (unsigned n=0;n<=7;++n){
        reset(); sent=n;page(state,&c);
        assert(shows("Last batch sent")== (n>=2 && n<=6));
        assert(shows("original frame")== (n==1));
        assert(shows("No confirmed")== (n==0 || n==7));
    }
    for(unsigned bad : {0u,1u,7u,26u,2u|(39u<<5),2u|(601u<<15),2u|(1u<<26)}){
        mfg::requested221.store(bad);reset();page(state,&c);
        assert(shows("not ready") && !widgets && !setCalls && !batchCalls);
    }
    mfg::requested221.store(mfg::pack221(cfg));
    state.amdGet221=nullptr;
    reset();page(state,&c);assert(shows("not ready") && !getCalls && !batchCalls && !widgets);
    state.amdGet221=get;state.amdSet221=nullptr;
    reset();page(state,&c);assert(shows("not ready") && !getCalls && !batchCalls && !widgets);
    state.amdSet221=reject;state.amdBatch221=nullptr;
    reset("Selected mode##amd221",1);page(state,&c);
    assert(shows("not applied") && shows("No confirmed") && setCalls==1 && !batchCalls);
    assert(mfg::requested221.load()==mfg::pack221(cfg));
    state.amdSet221=set;state.amdBatch221=batch;
    for (unsigned bits=0;bits<256;++bits) {
        state.amdFinal221=c.DlssNrPresent.value=bits&1;
        state.amdGuides221=bits&2;state.currentFeature=bits&4;state.swapchain=bits&8;
        state.amdMfgReady22=bits&16;state.fg.active=bits&32;state.fg.paused=bits&64;c.enabled=bits&128;
        reset("Selected mode##amd221",2);page(state,&c);
        const bool hasInput=state.currentFeature || (state.amdFinal221 && state.amdGuides221.load());
        bool actual=hasInput && (bits&248)==184;
        assert(batchCalls==unsigned(actual) && enableControls==1 && getCalls==1);
        assert(shows("motion and depth")== (c.enabled && !hasInput && state.amdFinal221));
        assert(shows("in-game upscaler")== (c.enabled && !hasInput && !state.amdFinal221));
    }
    state.fg.paused=false;
    reset("Selected mode##amd221",4);unbind=&state;page(state,&c);unbind=nullptr;
    assert(!setCalls && !batchCalls);
    reset();page(state,&c);assert(!getCalls && !batchCalls && !enableControls);
    state.amdFallback221=true; state.activeFgOutput=FGOutput::XeFG;
    reset();page(state,&c);assert(shows("Using XeFG") && !state.fgSettingsChanged && !getCalls);
    state.activeFgOutput=FGOutput::NoFG;
    reset();page(state,&c);assert(shows("inactive") && !state.fgSettingsChanged && !getCalls && !shows("Waiting for"));
    state.amdFallback221=false;state.amdFinal221=state.amdMfgRequested22=false;
    state.activeFgOutput=FGOutput::XeFG; c.FGInput.value=FGInput::Upscaler;
    reset();page(state,&c);assert(shows("restart") && state.fgSettingsChanged && !getCalls);
    reset();page(state,&c,FGOutput::XeFG);assert(!state.fgSettingsChanged && !getCalls && !enableControls);
    state.amdProfilePending222=true; state.activeFgInput=c.FGInput.value=FGInput::FSRFG; c.enabled=false;
    reset();page(state,&c);
    assert(shows("restart") && shows("Saving enables AMD MFG") && !shows("switched off") && state.fgSettingsChanged);
    assert(!getCalls && !enableControls && !setCalls && !batchCalls);
    std::printf("PASS %u menu routes, %u AMD ABI edits, 256 readiness states, unavailable callbacks and XeFG fallback\n",tested,requests);
}
"""
with tempfile.TemporaryDirectory() as tmp:
    exe = Path(tmp) / "menu221"
    subprocess.run(["g++", "-std=c++20", "-I", str(root), "-Wall", "-Wextra", "-Werror", "-O1",
                    "-no-pie", "-fsanitize=address,undefined", "-fno-sanitize-recover=all", "-x", "c++",
                    "-", "-o", str(exe)], input=program, text=True, check=True)
    subprocess.run([str(exe)], check=True)
