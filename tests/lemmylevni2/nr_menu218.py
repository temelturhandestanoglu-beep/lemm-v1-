"""Compile the real Basic NR controls with deterministic simulated ImGui events, no graphics device needed."""
import pathlib
import subprocess
import tempfile

root = pathlib.Path(__file__).resolve().parents[2]
nr = root / 'OptiScaler/dlssnr'
menu = (nr / 'DlssNr_Menu.cpp').read_text(encoding='utf-8')
notices = menu[menu.index('static void ContinuitySettingNotice('):menu.index('// Foveated NR (')]
assert 'RenderKeybind("Toggle key##DlssNrMenu"' not in menu
assert menu.count('ImGui::Checkbox("Frame Reuse (experimental)"') == 1
widgets = menu[menu.index('static void PassStatus217('):menu.index('static void MochizukiRenoTree(')]
basic = menu[menu.index('static void MotionEngineControls('):menu.index('void RenderMenu(')]

assert 'MochizukiBoilFilter' not in basic and 'MochizukiGhost503' not in basic
advanced = menu[menu.index('void RenderMenu('):]
card = advanced.index('if (DlssNr::AmdBridge::HasFiles() &&')
temporal = advanced.index('ScopedCollapsingHeader("Temporal##mzsection")', card)
assert 'ActiveKindFromConfig() == DlssNr::Backend::Kind::Mochizuki' in advanced[card:temporal]
assert temporal < advanced.index('float boil = config->MochizukiBoilFilter') < advanced.index('liveSlider("Stabilizer"')
boil = advanced[advanced.index('float boil = config->MochizukiBoilFilter'):advanced.index('liveSlider("Stabilizer"')]

# Count assignments rather than comparing resolved values: assigning the default is observable on the next save.
header = (nr.parent / 'Config.h').read_text(encoding='utf-8')
states = (nr.parent / 'State.h').read_text(encoding='utf-8')
routes = 'template<class T> struct EnumConfig;\n' + states[states.index('enum class FGInput :'):states.index('enum class WorkingMode')]
routes += states[states.index('enum class SwapchainInteropApi :'):states.index('enum class ColorTransfer')]
memory = header[header.index('    static float PassStrength('):header.index('    // End pass memory')]
driver = r'''
#include <bit>
#include <optional>
#include <string_view>
#include <cstddef>
#include <cstdlib>
#include <utility>
#include "backend/ContinuityReuse.h"
#include <string>
#include <iostream>
#include <unordered_map>
#include <algorithm>
#include <atomic>
#include <cstdint>
#include <cstring>
#include <cmath>
#define LOG_INFO(...) ((void)0)
#define IM_ARRAYSIZE(a) (int(sizeof(a)/sizeof(a[0])))
using ImGuiID=unsigned;
struct ImVec4{ImVec4(float,float,float,float){}};
@routes@
enum class API {NotSelected, DX9, DX11, DX12, Vulkan, OpenGL};
#include "../framegen/openfg/OpenFG_Route.h"
template<class T> struct CustomOptional{
    T v; int writes=0;
    T value_or_default(){return v;}
    std::optional<T> value_as_chosen(){return v;}
    void set_volatile_value(T n){v=n;writes++;}
    void operator=(T n){v=n;writes++;}
};
struct Config{
CustomOptional<::FGInput> FGInput{::FGInput::Upscaler};
CustomOptional<::FGOutput> FGOutput{::FGOutput::XeFG};
CustomOptional<::FGNvngxReplacement> FGNvngxReplacement{::FGNvngxReplacement::None};
CustomOptional<bool> OpenFGFinalImage{false},OpenFGVulkan{false},OpenFGVulkanNative{false},OpenFGVulkanFinalImage{false};
#define MZR_F(name, def, lo, hi, group, label, member, help) CustomOptional<float> name { def };
#define MZR_U(name, def, lo, hi, group, label, member, help) CustomOptional<uint32_t> name { def };
#define MZR_B(name, def, lo, hi, group, label, member, help) CustomOptional<bool> name { def };
#include "backend/MochizukiRenoKeys.inc"
#undef MZR_F
#undef MZR_U
#undef MZR_B
std::optional<float> MochizukiRenoSadeStrength,MochizukiRenoExtrapolationStrength;
@memory@
CustomOptional<float> LemmyHudGuard{0.f},MochizukiPreprocessBias{0.f},MochizukiPreprocessContrast{1.f},
                      MochizukiPreprocessSaturation{1.f};
CustomOptional<uint32_t> MochizukiPreprocessCurve{3};
CustomOptional<bool> MochizukiPreprocessInverse{true};
struct HudPreference {
    std::optional<bool> saved; int writes=0;
    std::optional<bool> value_as_chosen(){return saved;}
    void operator=(std::optional<bool> next){saved=next;++writes;}
} OpenFGUiRecompose;
CustomOptional<bool> DlssNrEnabled{true},DlssNrPresent{true},MochizukiPreprocess{false},LegacyFlowCamera{true},LegacyFlowEdges{true},LegacyFlowStillHud{true},LegacyFlowBackground{true},LegacyFlowRepair{false};
CustomOptional<bool> MochizukiTemporal{true},NrPersonPartition{false},MochizukiJitterHistory{false};
CustomOptional<int> NrFoveation{0};
CustomOptional<std::string> MochizukiDynamicResolution{"auto"};
CustomOptional<uint32_t> LegacyFlowEngine{1},MochizukiPreprocessExposure{1};
};
int GetModuleHandleW(const wchar_t*) { return 1; } // Simulate the DX9 host.
namespace LemmyHud213{std::atomic<uint64_t> session{};}
namespace AmdPresentExperimental { std::string note; std::string Status(){return note;} }
struct MenuCommon { static void OpenFrameGenerationPage() { std::abort(); } };
struct State {
    API swapchainApi=API::DX12;
    SwapchainInteropApi swapchainInteropApi=SwapchainInteropApi::None;
    FGInput activeFgInput=FGInput::Upscaler;
    bool fgSettingsChanged=false;
    FGOutput activeFgOutput=FGOutput::XeFG; bool openFgActive=false; static State& Instance(){static State st;return st;} };
int opaqueHudCount=0;
namespace MenuLocale { const char* ActiveCode(){return "en";} std::string StatusText(std::string_view note) { return std::string(note); } }
namespace DlssNr {
struct MochizukiNrInfo {unsigned struct_size = 0, failed = 0, building = 0, pass_path = 0, depth_path = 0;};
MochizukiNrInfo live{};
namespace Backend { bool PresentRuntimeSupported(){return true;} struct MochizukiBackend {
 static bool MochizukiInfo(MochizukiNrInfo& out) { out=live; return live.struct_size != 0; }
}; enum class Kind { Off, Mochizuki }; Kind ActiveKindFromConfig() { return Kind::Mochizuki; } }
namespace AmdBridge{bool PersonRunning(){return true;} std::string StandDownNote(){return "";}}
bool edit=false,lock=false,edited=false; int motion=0,details=0,model=0,iv=3;float fv=3.75f;
int requestedPass=0,editedPass=-1;
int requestedExposure=-1,shownExposure=-1,hudEdit=-1,shownHud=-1,choiceCount=0;
std::string lastNote;
int requestedMode=-1, shownMode=-1, modeDraws=0, legacyBoxes=0;
bool modeLabels=true;
int controls = 0;
int strengthDraws = 0;
float strengthShown = 0.f;
bool expand = false;
int hints = 0; const char* notice = nullptr;
const char* observed = nullptr;
namespace ImGui{
void TextDisabled(const char* text){ observed = text; }
void TextWrapped(const char*,const char* message){lastNote=message;}
void BeginDisabled(bool){} void EndDisabled(){}
bool SmallButton(const char*){return false;}
void TextWrapped(const char* msg){ ++hints; notice = msg; }
bool TreeNode(const char*){return expand;}
void TreePop(){} void PushID(const char*){} void PushID(int value){editedPass=value;} void PopID(){} void Spacing(){} void Indent(){} void Unindent(){}
template<class... A>void TextColored(A...){}
template<class... A>void TextWrapped(A...){}
template<class... A>void TextDisabled(A...){}
template<class T> bool Combo(const char* n,int*,T,int) {
    ++controls;
    if (!strcmp(n,"Motion engine")) ++motion;
    return false;
}
template<class T> bool Combo(const char* n,int* v,const T& items) {
    ++controls;
    if(!strcmp(n,"Edit pass")){*v=requestedPass;return true;}
    if(!strcmp(n,"Exposure")) { shownExposure=*v; if(requestedExposure>=0) { *v=requestedExposure; return true; } }
    if(!strcmp(n,"OpenFG HUD recompose")) { shownHud=*v; if(hudEdit>=0) { *v=hudEdit; return true; } }
    if (strcmp(n,"Passes mode")) return false;
    ++modeDraws;
    shownMode=*v;
    constexpr const char* names[]={"Real passes","Sade","Fast extrapolation","Feedback","Hybrid","Edit strength","Interleaved"};
    choiceCount=0;
    int fourth=-1;
    for(const char* text=items;*text;text+=strlen(text)+1,++choiceCount) {
        if(choiceCount==3) for(int i=3;i<7;++i) if(!strcmp(text,names[i])) fourth=i;
        if(choiceCount>=7 || (choiceCount!=3 && strcmp(text,names[choiceCount]))) modeLabels=false;
    }
    if(choiceCount==4 && *v==3) shownMode=fourth;
    else if(choiceCount==7 && fourth==3) {}
    else if(choiceCount!=3 || *v>2) modeLabels=false;
    if (requestedMode<0 || requestedMode==shownMode || requestedMode>=choiceCount) return false;
    *v=requestedMode;
    return true;
}
bool Checkbox(const char*n,bool*v){++controls;if(!strncmp(n,"Restore opaque HUD",18))++opaqueHudCount;if(!strcmp(n,"Fast extrapolation")) ++legacyBoxes;
if(!strncmp(n,"F5 ",3)||!strncmp(n,"Restore",7))details++;if(lock&&!strcmp(n,"Unlock passes")){*v=false;return true;}return false;}
ImGuiID GetID(const char*){return 4;}
bool SliderInt(const char*,int*v,int lo,int hi,const char* = "%d"){++controls;if(edit){*v=std::clamp(iv,lo,hi);return edited=true;}return edited=false;}
bool IsItemActive(){return false;} bool IsItemDeactivatedAfterEdit(){return edited;}
bool SliderFloat(const char*n,float*v,float lo,float hi,const char* fmt ="%.2f"){
    ++controls;
    if (!strcmp(n, "Sade strength") || !strcmp(n, "Extrapolation strength")) {
        if (lo != 1.f || hi != 3.f || strcmp(fmt, "%.2f")) std::abort();
        ++strengthDraws;
        strengthShown = *v;
        if (edit) *v = fv;  // Ctrl+click can supply a value outside the slider bounds.
        return edit;
    }
    if(edit&&strcmp(n,"Network intensity")){*v=std::clamp(fv,lo,hi);return true;}return false;
}
}
template<class... A> void DeferredSlider(A...){}
void MochizukiNetworkControls(Config*){model++;}
void NeuralPassLine(Config*,const char*){}
void HelpMarker(const char*){}
uint32_t MochizukiNetwork(std::string&,const char*&){return 0;}
void MochizukiBuildProgress(Config*,uint32_t){}
}
namespace ImGui = DlssNr::ImGui;
#include "amd/DividerMenu222.h"
namespace DlssNr {
''' + widgets + notices + basic + r'''
int run()
{
    int bad = 0, attempts = 0;
    auto check = [&](bool pass, const char* name)
    {
        ++attempts;
        if (!pass)
        {
            ++bad;
            std::cerr << "FAIL " << name << "\n";
        }
    };
    Config ev;
    ev.MochizukiPreprocess.v=true;
    ev.MochizukiPreprocessExposure.v=1;
    requestedExposure=0;
    expand=true;
    RenderBasicMenu(&ev);
    check(ev.MochizukiPreprocess.v && !ev.MochizukiPreprocess.writes &&
          ev.MochizukiPreprocessExposure.v==0 && ev.MochizukiPreprocessExposure.writes==1,
          "game exposure must leave the preprocessing master switch alone");
    expand=false;
    requestedExposure=-1;
    for (bool open : {false,true,false,true,false}) {
        State::Instance().openFgActive=open;
        Config cfg;
        opaqueHudCount=0;
        AmdPresentExperimental::note="NR without upscaling (FidelityFX Optical Flow, real depth)";
        MotionEngineControls(&cfg,true);
        check(lastNote==AmdPresentExperimental::note, "F5 requested, FidelityFX supplied motion");
        HudControls(&cfg);
        check(opaqueHudCount == (open ? 0 : 1), "only XeFG has the legacy opaque HUD layer");
    }
    State::Instance().activeFgOutput=FGOutput::NoFG;
    for (int from=0;from<3;++from) for(int to=-1;to<3;++to) {
        Config c;
        if (from) c.OpenFGUiRecompose.saved=from==2;
        hudEdit=to;
        opaqueHudCount=0;
        HudControls(&c);
        check(!opaqueHudCount && shownHud==from && c.OpenFGUiRecompose.writes==int(to>=0) &&
              !c.LegacyFlowStillHud.writes && !c.LemmyHudGuard.writes && !LemmyHud213::session,
              "HUD choices independent, opaque layer needs live XeFG");
        hudEdit=-1;
        HudControls(&c);
        check(shownHud==(to>=0?to:from), "HUD tri-state editing");
    }
    for(int flags=0;flags<64;++flags) for(unsigned from=0;from<3;++from) for(int to=-1;to<3;++to) {
        Config c;
        c.MochizukiPreprocess.v=flags&1;
        c.MochizukiPreprocessExposure.v=from;
        c.MochizukiPreprocessBias.v=(flags&2)?-.25f:0;
        c.MochizukiPreprocessCurve.v=(flags&4)?5u:3u;
        c.MochizukiPreprocessContrast.v=(flags&8)?1.1f:1;
        c.MochizukiPreprocessSaturation.v=(flags&16)?.9f:1;
        c.MochizukiPreprocessInverse.v=!(flags&32);
        expand=true;
        requestedExposure=to;
        RenderBasicMenu(&c);
        requestedExposure=-1;
        const int expected=(flags&1) && to>=0 ? to : int(from);
        check(shownExposure==int(from) && ExposureControls(&c)==bool(flags&1) && shownExposure==expected,
              "basic exposure and advanced master agree");
        RenderBasicMenu(&c);
        check(shownExposure==expected && !c.MochizukiPreprocess.writes && !c.MochizukiPreprocessBias.writes &&
              !c.MochizukiPreprocessCurve.writes && !c.MochizukiPreprocessContrast.writes &&
              !c.MochizukiPreprocessSaturation.writes && !c.MochizukiPreprocessInverse.writes &&
              c.MochizukiPreprocessExposure.writes==int((flags&1) && to>=0),
              "return to Basic without touching any other preprocessing choice");
        expand=false;
    }
    motion = details = controls = 0;
    for (int bits=0; bits < 1024; ++bits)
    {
        Config cfg;
        cfg.MochizukiFrameReuse.v = bits & 2;
        cfg.MochizukiFrameReuseMode.v = 2;
        cfg.MochizukiDynamicResolution.v = bits & 4 ? "exact" : "auto";
        cfg.MochizukiTemporal.v = !(bits & 8);
        cfg.NrFoveation.v = bits & 16 ? 4 : 3;
        cfg.NrPersonPartition.v = bits & 32;
        cfg.MochizukiPreprocess.v = bits & 64;
        cfg.MochizukiJitterHistory.v = bits & 128;
        cfg.MochizukiRenoSourceEncoding.v = bits & 256 ? 1 : 0;
        cfg.MochizukiRenoFollowInputRes.v = bits & 512;
        hints = 0;
        notice = nullptr;
        ContinuitySettingNotice(&cfg, !(bits & 1));
        const bool blocked = (bits & ~2) != 0;
        if (hints != blocked || (blocked && (!notice || !*notice))) return 2;
    }
    for (unsigned mode = 0; mode < 4; ++mode)
    for (unsigned passes : {1u, 2u, 4u})
    for (unsigned fast : {0u, 1u})
    for (unsigned method = 0; method < 5; ++method)
    {
        Config cfg;
        cfg.MochizukiFrameReuse.v = true;
        cfg.MochizukiFrameReuseMode.v = mode;
        cfg.MochizukiRenoPasses.v = passes;
        cfg.MochizukiRenoPassesMode.v = fast;
        cfg.MochizukiRenoFastMethod.v = method;
        hints = 0;
        notice = nullptr;
        ContinuitySettingNotice(&cfg, true);
        const bool blocked = mode == 0 || mode == 3 || (mode == 1 && !fast && passes != 1);
        if (hints != blocked || (blocked && (!notice || !strstr(notice,"Frame Reuse")))) return 3;
    }
    std::cout << "PASS 1024 continuity settings and 120 Frame Reuse combinations, at most one blocking reason\n";
    expand = true;
    for (int method = 0; method <= 5; ++method) {
        Config cfg;
        cfg.MochizukiRenoPassesMode.v = 1;
        cfg.MochizukiRenoFastMethod.v = method;
        controls = strengthDraws = modeDraws = legacyBoxes = 0;
        MochizukiRenoGroup(&cfg, 2);
        if (controls != 2 || modeDraws != 1 || legacyBoxes || !modeLabels || shownMode != 1 ||
            cfg.MochizukiRenoPassesMode.writes || cfg.MochizukiRenoFastUseExtrapolation.writes ||
            strengthDraws != 1 || strengthShown != 2.f || cfg.MochizukiRenoFastStrength.writes) {
            std::cerr << "FAIL expected one seven-item selector and one slider, method=" << method
                      << " controls=" << controls << " modeDraws=" << modeDraws << " labels=" << modeLabels
                      << " legacyBoxes=" << legacyBoxes << "\n"; return 4;
        }
    }
    for (int p = 3; p <= 5; ++p) {
        Config c;
        controls=0;
        MochizukiRenoGroup(&c,p);
        if (controls!=4) return 5;
        c.MochizukiRenoPass2FollowPass1.v=c.MochizukiRenoPass3FollowPass1.v=c.MochizukiRenoPass4FollowPass1.v=false;
        controls=0;
        MochizukiRenoGroup(&c,p);
        if (controls!=9) return 6;
    }
    for (unsigned count:{1u,2u,3u,4u,30u}) for(int pass:{2,3,4,3,2}) {
        Config c;
        c.MochizukiRenoPasses.v=count;
        requestedPass=pass-2;
        controls=0;
        PassEditor(&c);
        check(controls==5 && editedPass==pass-2 && !c.MochizukiRenoPasses.writes &&
              c.MochizukiRenoPasses.v==count,"view a dormant pass without changing pass count");
        edit=true;
        fv=.4f;
        PassEditor(&c);
        edit=false;
        check(c.MochizukiRenoPass2Transfer.writes==(pass==2) && c.MochizukiRenoPass3Transfer.writes==(pass==3) &&
              c.MochizukiRenoPass4Transfer.writes==(pass==4) && !c.MochizukiRenoPasses.writes &&
              !c.MochizukiRenoPass2Structure.writes && !c.MochizukiRenoPass3Structure.writes &&
              !c.MochizukiRenoPass4Structure.writes, "only the selected pass, no writes to inherited structure");
    }
    Config ui;
    const char* paths[] = {"Waiting", "real passes", "with motion", "current frame only", "Frame Reuse",
                           "Sade", "Sade", "Sade", "Waiting"};
    for (unsigned code=0; code<9; ++code) {
        live={sizeof(live),0,0,code};
        PassStatus217(&ui);
        check(observed && strstr(observed,paths[code]), "last observed path");
        live.struct_size=offsetof(MochizukiNrInfo,pass_path);
        PassStatus217(&ui);
        check(observed && strstr(observed,"Waiting"), "old runtime has no status");
    }
    live={sizeof(live),0,0,1};
    ui.MochizukiRenoFastUseExtrapolation.v=true;
    ui.MochizukiRenoPassesMode.v=1;
    PassStatus217(&ui);
    check(observed && !strcmp(observed,"Fast extrapolation"),"single run route when opted in");
    ui.MochizukiRenoPassesMode.v=0;
    PassStatus217(&ui);
    check(observed && strstr(observed,"real passes"),"real route ignores saved Fast opt-in");
    ui.MochizukiRenoFastUseExtrapolation.v=false;
    live={sizeof(live),0,0,2,1};
    PassStatus217(&ui);
    check(observed && strstr(observed,"priming depth"),"first guide");
    live.depth_path=2;
    PassStatus217(&ui);
    check(observed && strstr(observed,"depth protection"),"confirmed comparison");
    live.struct_size=offsetof(MochizukiNrInfo,depth_path);
    PassStatus217(&ui);
    check(observed && !strstr(observed,"depth"),"older ABI is motion only");
    Config enc;
    edit=true;
    MochizukiRenoGroup(&enc,9);
    edit=false;
    if(enc.MochizukiFrameReuseMode.writes || enc.MochizukiFrameReuseFrames.writes) return 7;
    expand = false;
    std::cout << "PASS separate Real, Sade and Extrapolation choices, 3 inherited and independent pass panels, no duplicate Frame Reuse\n";
    Config x;
    x.MochizukiRenoPasses.v = 9;
    RenderBasicMenu(&x);
    check(!x.MochizukiRenoPasses.writes, "viewing should not change a saved value");
    check(motion == 1 && !details, "legacy motion choice without advanced settings");

    Config y;
    y.DlssNrEnabled.v = false;
    model = 0;
    RenderBasicMenu(&y);
    check(!model, "skip model file probes when NR disabled");
    Config z;
    z.DlssNrPresent.v = false;
    motion = 0;
    RenderBasicMenu(&z);
    check(!motion, "upscaled path skips motion picker");

    Config q;
    check(!q.MochizukiRenoPassesMode.v && !q.MochizukiRenoFastUseExtrapolation.v,"fresh install: real passes");
    q.MochizukiRenoFastMethod.v = 4;
    requestedMode = 1;
    RenderBasicMenu(&q);
    requestedMode = -1;
    check(q.MochizukiRenoPassesMode.v == 1 && q.MochizukiRenoFastMethod.v == 4, "switch to Fast preserves Interleaved");

    // Each menu must preserve a loaded profile and the other menu must immediately reflect a selection.
    for (bool advanced : {false,true})
    for (int from : {0,1,2})
    for (int to : {0,1,2}) {
        Config c;
        auto& fast=c.MochizukiRenoPassesMode;
        auto& extrap=c.MochizukiRenoFastUseExtrapolation;
        fast.v=from!=0;
        extrap.v=from==2;
        c.MochizukiRenoFastMethod.v=from==2 ? 4u : 0u;
        c.MochizukiRenoFastStrength.v=2.45f;
        c.MochizukiRenoPasses.v=3;
        c.MochizukiRenoFastExtrapolationPasses.v=6.f;
        c.MochizukiFrameReuse.v=true;
        auto show=[&](bool detailed,int before,int request) {
            modeDraws=legacyBoxes=strengthDraws=controls=0;
            shownMode=-1;
            requestedMode=request;
            if (detailed) MochizukiRenoGroup(&c,2); else BasicPasses(&c);
            requestedMode=-1;
            check(choiceCount==(detailed?7:3) && modeLabels && modeDraws==1 && !legacyBoxes && shownMode==before,"one selector, current mode and exact choices");
            const int visible=request<0 ? before : request;
            check(strengthDraws==(visible!=0) && (!visible || (controls==2 && strengthShown==2.45f)),
                  "both Fast methods share one strength slider");
        };
        show(advanced,from,-1);
        check(!fast.writes && !extrap.writes,"unchanged profile on first view");
        show(advanced,from,to);
        check(fast.v==unsigned(to!=0) && extrap.v==(to==2),"store method without exporting mode 2");
        check(fast.writes==int((from==0)!=(to==0)) && extrap.writes==int((from==2)!=(to==2)),
              "only persist modified settings");
        const int fw=fast.writes, ew=extrap.writes;
        show(!advanced,to,-1);
        check(fast.writes==fw && extrap.writes==ew,"switching menus is read-only");
        show(!advanced,to,from);
        check(fast.v==unsigned(from!=0) && extrap.v==(from==2),"opposite menu restores original mode");
        check(c.MochizukiRenoFastMethod.v==(from==2 ? 4u : 0u) &&
              c.MochizukiRenoFastStrength.v==2.45f && c.MochizukiRenoPasses.v==3 &&
              c.MochizukiRenoFastExtrapolationPasses.v==6.f && c.MochizukiFrameReuse.v,"preserve saved values");
        int unrelated=0;
#define MZR_F(name, def, lo, hi, group, label, member, help) unrelated+=c.name.writes;
#define MZR_U MZR_F
#define MZR_B MZR_F
#include "backend/MochizukiRenoKeys.inc"
#undef MZR_B
#undef MZR_U
#undef MZR_F
        check(unrelated==fast.writes+extrap.writes,"no assignments to unrelated NR settings");
    }
    // Exercise all 98 menu transitions, including the four optional legacy methods.
    for (bool advanced : {false,true})
    for (int from=0; from<=6; ++from)
    for (int to=0; to<=6; ++to) {
        Config c;
        c.MochizukiRenoFastMethod.v=3;
        c.MochizukiRenoFastStrength.v=2.45f;
        auto draw=[&](bool detailed,int current,int target) {
            if(!detailed && target>=3 && current!=target) {
                // Switching to a different advanced method requires the Advanced picker.
                requestedMode=-1;
                BasicPasses(&c);
                check(choiceCount==(current>=3?4:3) && shownMode==current,"basic only lists the active advanced method");
                detailed=true;
            }
            requestedMode=target;
            modeDraws=controls=strengthDraws=0;
            if (detailed) MochizukiRenoGroup(&c,2); else BasicPasses(&c);
            requestedMode=-1;
            int after=target<0 ? current : target;
            check(choiceCount==(detailed?7:current>=3?4:3) && modeDraws==1 && modeLabels && shownMode==current, "current Fast mode");
            if (after) check(controls==((detailed && (after==3||after==4))?4:2), "active controls only");
            check(strengthDraws==(after==1||after==2), "strength belongs to Sade and extrapolation");
            check(c.MochizukiRenoFastMethod.v==3 && c.MochizukiRenoFastStrength.v==2.45f,
                  "keep dormant legacy values");
        };
        draw(advanced,0,from);
        draw(!advanced,from,to);
        draw(advanced,to,-1);
        draw(!advanced,to,from);
        draw(advanced,from,-1);
    }
    // A saved Extrapolation flag must be dormant in Real. Opening either panel must preserve it and the strength.
    for (bool advanced : {false,true}) for (int fast : {0,1}) for (bool extrap : {false,true})
    for (unsigned legacy : {0u,1u,2u,3u,4u,5u,99u}) for (float strength : {1.f,1.37f,2.f,2.45f,3.f}) {
        Config c;
        c.MochizukiRenoPassesMode.v=fast;
        c.MochizukiRenoFastMethod.v=legacy;
        c.MochizukiRenoFastStrength.v=strength;
        c.MochizukiRenoFastUseExtrapolation.v=extrap;
        shownMode=-1;
        if (advanced) MochizukiRenoGroup(&c,2); else BasicPasses(&c);
        check(shownMode==(fast ? extrap ? 2 : 1 : 0) && (!fast || strengthShown==strength),
              "legacy selector and strength");
#define MZR_F(name, def, lo, hi, group, label, member, help) check(!c.name.writes,"no profile writes on view: " #name);
#define MZR_U MZR_F
#define MZR_B MZR_F
#include "backend/MochizukiRenoKeys.inc"
#undef MZR_B
#undef MZR_U
#undef MZR_F
    }
    // Both menus share the Fast strength without editing any legacy values.
    for (int mode = -1; mode < 5; ++mode)
    {
        Config c;
        c.MochizukiRenoPassesMode.v = mode < 0 ? 0 : 1;
        c.MochizukiRenoFastMethod.v = std::max(mode, 0);
        strengthDraws = 0;
        fv = 2.37f;
        edit = true;
        RenderBasicMenu(&c);
        edit = false;
        check(strengthDraws == (mode >= 0) && c.MochizukiRenoFastStrength.writes == (mode >= 0),
              "show exactly one strength slider in Fast only");
        strengthDraws = 0;
        MochizukiRenoGroup(&c, 2);
        check(strengthDraws == (mode >= 0) && (mode < 0 || strengthShown == fv),
              "advanced sees Basic fractional strength in Fast only");
        const int w[] = { c.MochizukiRenoPasses.writes, c.MochizukiRenoFastExtrapolationPasses.writes,
                          c.MochizukiRenoFastFeedbackPasses.writes, c.MochizukiRenoFastHybridPasses.writes,
                          c.MochizukiRenoFastEditStrength.writes, c.MochizukiRenoFastInterleavedPasses.writes };
        for (int i = 0; i < 6; i++)
            check(w[i] == (mode < 0 && i == 0), "write only selected mode parameter");
    }
    for (bool advanced : {false, true})
    for (bool useExtrapolation : {false, true}) {
        Config c;
        c.MochizukiRenoPassesMode.v = 1;
        c.MochizukiRenoFastUseExtrapolation.v = useExtrapolation;
        auto& strength = c.MochizukiRenoFastStrength;
        auto show = [&]() { if (advanced) MochizukiRenoGroup(&c, 2); else BasicPasses(&c); };
        for (auto [raw, expected] : {std::pair{NAN, 2.f}, {INFINITY, 2.f}, {-INFINITY, 2.f},
                                     {-1.f, 1.f}, {8.f, 3.f}, {1.65f, 1.65f}, {2.f, 2.f}, {2.35f, 2.35f}}) {
            strength.v = raw;
            const int before = strength.writes;
            show();
            check(strengthShown == expected && strength.writes == before, "safe display without rewriting INI");
            fv = raw;
            edit = true;
            show();
            edit = false;
            check(strength.v == expected && strength.writes == before + 1, "bounded, finite strength after typing");
        }
        requestedMode = 0;
        show();
        requestedMode = useExtrapolation ? 2 : 1;
        show();
        requestedMode = -1;
        check(c.MochizukiRenoPassesMode.v == 1 && c.MochizukiRenoFastUseExtrapolation.v == useExtrapolation &&
              strength.v == 2.35f, "preserve strength across mode switch");
    }
    Config r;
    r.MochizukiRenoUnlockPasses.v = true;
    r.MochizukiRenoPasses.v = 8;
    lock = true;
    MochizukiRenoGroup(&r, 2);
    check(r.MochizukiRenoPasses.v == 4, "relocking still caps passes");
    std::cout << "NR menu " << attempts - bad << "/" << attempts << "\n";
    return !!bad;
}
}
int main() { return DlssNr::run(); }
'''

with tempfile.TemporaryDirectory() as tmp:
    test = pathlib.Path(tmp) / 'nr-menu'
    subprocess.run(['g++', '-std=c++20', '-Wall', '-Wextra', '-Werror', '-fsanitize=undefined',
                    '-fno-sanitize-recover=all', '-I', str(nr), '-x', 'c++', '-', '-o', str(test)],
                   input=driver.replace("@routes@",routes).replace("@memory@",memory), text=True, check=True)
    subprocess.run([str(test)], check=True)

# Use the actual options here: the edit counters above cannot distinguish an unset value from a saved default.
header = (nr.parent / 'Config.h').read_text(encoding='utf-8')
reset = r'''
#include "PassStrengthIni.h"
#include <bit>
#include <limits>
#include <cassert>
#include <algorithm>
#include <cstdint>
#include <optional>
#include <string>
''' + header[header.index('enum HasDefaultValue'):header.index('constexpr inline int UnboundKey')] + 'struct Config {\n'
reset += header[header.index('CustomOptional<bool> NrPersonPartition'):header.index('CustomOptional<int> AmdGraphicsUnsafe')]
reset += '};\n' + menu[menu.index('template <class... Option> static void Unset'):menu.index('static uint32_t MochizukiNetwork(')]
reset += menu[menu.index('static void ResetMochizuki('):menu.index('// Beside the runtime')] + r'''
enum { DXGI_FORMAT_UNKNOWN, DXGI_FORMAT_R10G10B10A2_UNORM, DXGI_FORMAT_R8G8B8A8_UNORM,
       DXGI_FORMAT_R8G8B8A8_UNORM_SRGB, DXGI_FORMAT_B8G8R8A8_UNORM_SRGB };
namespace PresentOutput { struct { struct { bool valid = true; } space; } current; }
struct State {
    struct { struct { int Format = DXGI_FORMAT_R10G10B10A2_UNORM; } BufferDesc; } currentSwapchainDesc;
    void* currentFeature = nullptr;
    static State& Instance() { static State s; return s; }
};
namespace DlssNr::Backend {
enum class Kind { Mochizuki };
enum class MochizukiPlace { Legacy, Present };
Kind ActiveKindFromConfig() { return Kind::Mochizuki; }
MochizukiPlace MochizukiPlacementNow() { return MochizukiPlace::Legacy; }
}
namespace AmdPresentExperimental {
bool delayed = false, sdr = true;
bool IsTarget() { return true; }
bool SdrBackBuffer(int) { return sdr; }
bool GuardDelayedNow() { return delayed; }
}
namespace LemmyCapture216 {
enum Status { Ready, Pending, Saving, Saved, Unsupported, Error };
Status Current() { return Ready; }
void Request() { assert(false); }
}
void HelpMarker(const char*) {}
namespace ImGui {
bool TreeNode(const char*) { return true; }
void TreePop() {}
void BeginDisabled(bool) {}
void EndDisabled() {}
void TextDisabled(const char*) {}
bool turnOff = false;
bool resetBoil = false;
bool SmallButton(const char* text) {
    if(std::string(text)=="Reset##boil") return resetBoil;
    return turnOff && std::string(text)=="Turn off previous colour corrections";
}
std::optional<bool> ghostEdit;
bool Checkbox(const char* label,bool* value) {
    if(std::string(label)!="Reduce motion trails (#503)" || !ghostEdit) return false;
    *value=*ghostEdit;
    return true;
}
std::string message;
void TextWrapped(const char* text) { message += text; }
float edit = -1.f;
int changes = 0;
bool SliderFloat(const char* name,float* value,float,float,const char*) {
    if (std::string(name)!="Tone and colour match" || edit < 0.f) return false;
    *value=edit;
    ++changes;
    return true;
}
}
''' + menu[menu.index('static void GoruntuKorumaControls('):menu.index('// Person protection (NrPersonPartition')] + r'''
constexpr int ImGuiSliderFlags_AlwaysClamp = 1;
namespace ImGui {
void SameLine() {}
void SetNextItemWidth(float width) { assert(width>0); }
std::optional<float> boilEdit;
bool SliderFloat(const char* name,float* value,float lo,float hi,const char*,int flags) {
    assert(std::string(name)=="Boiling Filter" && lo==0.f && hi==1.f && flags==ImGuiSliderFlags_AlwaysClamp);
    if(!boilEdit) return false;
    *value=*boilEdit;
    return true;
}
}
void BoilMenu() {
    Config c;
    auto* config=&c;
    constexpr float menuResScale=1.f;
    auto draw=[&](){
''' + boil + r'''
    };
    auto& option=c.MochizukiBoilFilter;
    auto& ghost=c.MochizukiGhost503;
    c.MochizukiInt4=true;
    c.MochizukiRenoFastStrength=2.f;
    c.MochizukiFrameReuse=true;
    c.MochizukiStabilizerStrength=.2f;
    draw();
    assert(!option.has_value() && option.value_or_default()==0.f);
    assert(!ghost.has_value() && !ghost.value_or_default());
    ImGui::ghostEdit=true; draw(); assert(ghost.value_for_config()==true && !option.has_value());
    ImGui::ghostEdit.reset();
    for(float v:{1.f,0.f,.75f}) {
        ImGui::boilEdit=v; draw(); assert(option.value_or_default()==v);
        ImGui::boilEdit.reset(); draw(); assert(option.value_or_default()==v);
    }
    for(float v:{1.01f,-.01f,std::numeric_limits<float>::infinity(),std::numeric_limits<float>::quiet_NaN()}) {
        ImGui::boilEdit=v; draw(); assert(option.value_or_default()==.75f);
    }
    assert(ghost.value_or_default());
    ImGui::boilEdit.reset();
    ImGui::ghostEdit=false; draw(); assert(!ghost.value_for_config() && option==.75f);
    ImGui::ghostEdit=true; draw(); assert(ghost.value_or_default() && option==.75f);
    ImGui::ghostEdit.reset(); ImGui::resetBoil=true; draw();
    assert(ghost.value_or_default() && c.MochizukiInt4.value_or_default());
    assert(!option.has_value() && option.value_or_default()==0.f);
    assert(c.MochizukiRenoFastStrength==2.f && c.MochizukiFrameReuse==true && c.MochizukiStabilizerStrength==.2f);
    ImGui::resetBoil=false;
}
void GuardMenu() {
    Config c;
    auto show = [&]() { ImGui::message.clear(); GoruntuKorumaControls(&c); return ImGui::message; };
    using namespace AmdPresentExperimental;
    auto& state = State::Instance();
    assert(show().empty() && !c.LemmyLevelMatch && !ImGui::changes);
    c.LemmyMatchMigrated = true;
    c.LemmyToneFidelity = 0.35f;
    c.LemmyColourFidelity = 0.6f;
    assert(show().starts_with("Your 2.1.15") && c.LemmyMatchMigrated && !ImGui::changes && !c.LemmyLevelMatch);
    ImGui::turnOff = true;
    show();
    assert(c.LemmyLevelMatch == 0.f && !c.LemmyMatchMigrated && show().empty());
    // An older tone control can also be active where the new slider cannot be displayed.
    c.LemmyLevelMatch.reset();
    c.LemmyMatchMigrated = true;
    state.currentFeature = &c;
    assert(show().find("unavailable here") != std::string::npos && !c.LemmyMatchMigrated);
    assert(c.LemmyLevelMatch == 0.f && !ImGui::changes && show().empty());
    state.currentFeature = nullptr;
    ImGui::turnOff = false;
    c.LemmyLevelMatch.reset();
    c.LemmyMatchMigrated = true;
    ImGui::edit = 60.f;
    assert(show().empty() && !c.LemmyMatchMigrated && ImGui::changes == 1);
    assert(c.LemmyToneFidelity == 0.35f && c.LemmyColourFidelity == 0.6f);
    ImGui::edit = -1.f;
    sdr = false;
    assert(show().starts_with("Tone and colour match needs"));
    for (auto f : {DXGI_FORMAT_R8G8B8A8_UNORM_SRGB, DXGI_FORMAT_B8G8R8A8_UNORM_SRGB}) {
        state.currentSwapchainDesc.BufferDesc.Format = f;
        assert(show().empty());
    }
    state.currentSwapchainDesc.BufferDesc.Format = DXGI_FORMAT_R10G10B10A2_UNORM;
    sdr = true;
    PresentOutput::current.space.valid = false;
    assert(show().starts_with("Tone and colour match needs"));
    state.currentSwapchainDesc.BufferDesc.Format = DXGI_FORMAT_R8G8B8A8_UNORM;
    assert(show().empty());
    c.MochizukiRenoSourceEncoding = 3u;
    assert(show().starts_with("Tone and colour match needs"));
    c.MochizukiRenoSourceEncoding = 0u;
    PresentOutput::current.space.valid = true;
    state.currentSwapchainDesc.BufferDesc.Format = DXGI_FORMAT_R10G10B10A2_UNORM;
    c.LemmyGuardTemporal = true;
    assert(show().starts_with("Stable still areas") && c.LemmyGuardTemporal.value_or_default());
    c.LemmyGuardTemporal = false;
    delayed = true;
    assert(show().starts_with("Frame Reuse can show"));
    delayed = false;
    state.currentFeature = &c;
    ImGui::edit = 0.f;
    assert(show().empty() && ImGui::changes == 1 && c.LemmyLevelMatch == .6f);
    state.currentFeature = nullptr;
    assert(show().empty() && ImGui::changes == 2 && c.LemmyLevelMatch == 0.f);
}
int main() {
    GuardMenu();
    BoilMenu();
    Config c;
    c.MochizukiBoilFilter=.8f;
    c.MochizukiGhost503=true;
    c.LemmyMatchMigrated = true;
    c.LemmyGuardHalo = c.LemmyDither = c.LemmyGuardTemporal = true;
    c.LemmyLookProfile = 2u;
    c.LemmyLookStrength = .35f;
    c.LemmyDualHalo = c.LemmySkinGuard = c.LemmyAutoPostDetail = true;
    c.LemmyLevelMatch = c.LemmyHudGuard = 0.8f;
    c.NrFoveation = 4;
    c.MochizukiContinuity = false;
    c.MochizukiFrameReuse = true;
    c.MochizukiRenoSadeStrength=1.9f;
    c.MochizukiRenoExtrapolationStrength=2.2f;
    c.MochizukiRenoFastStrength = 2.35f;
    c.MochizukiRenoFastUseExtrapolation = true;
    c.MochizukiRenoPassesMode = 1u;
    c.LegacyFlowEngine = 1u;
    c.AmdGraphicsWait = 3;
    c.MochizukiPlacement = "after";
    c.MochizukiAco = c.MochizukiRdna2Int8 = false;
    for (int i = 0; i < 2; ++i) {
        ResetMochizuki(&c);
        assert(!c.MochizukiGhost503.has_value() && !c.MochizukiGhost503.value_or_default());
        assert(!c.MochizukiBoilFilter.has_value() && c.MochizukiBoilFilter.value_or_default()==0.f);
        assert(!c.LemmyGuardHalo && !c.LemmyDither && !c.LemmyGuardTemporal);
        assert(!c.LemmyLookProfile && !c.LemmyLookStrength && !c.LemmyDualHalo && !c.LemmySkinGuard &&
               !c.LemmyAutoPostDetail && c.LemmyLookProfile.value_or_default() == 0u &&
               c.LemmyLookStrength.value_or_default() == 1.f);
        assert(!c.LemmyLevelMatch && !c.LemmyMatchMigrated && !c.NrFoveation);
        assert(!c.LemmyHudGuard);
        assert(!c.MochizukiContinuity.has_value() && c.MochizukiContinuity.value_or_default());
        assert(!c.MochizukiFrameReuse.value_or_default());
        assert(!c.MochizukiRenoFastUseExtrapolation.has_value() && !c.MochizukiRenoFastUseExtrapolation.value_or_default());
        assert(!c.MochizukiRenoPassesMode.has_value() && c.MochizukiRenoPassesMode.value_or_default() == 0u);
        assert(!c.MochizukiRenoSadeStrength && !c.MochizukiRenoExtrapolationStrength);
        assert(!c.MochizukiRenoFastStrength.has_value() && c.MochizukiRenoFastStrength.value_or_default() == 2.f);
        assert(c.LegacyFlowEngine == 1u && c.AmdGraphicsWait == 3);
        assert(!c.MochizukiPlacement && !c.MochizukiAco && !c.MochizukiRdna2Int8);
    }
}
'''
with tempfile.TemporaryDirectory() as tmp:
    exe = pathlib.Path(tmp) / 'nr-reset'
    subprocess.run(['g++', '-std=c++20', '-Wall', '-Wextra', '-Werror', '-fsanitize=undefined',
                    '-fno-sanitize-recover=all', '-I', str(nr), '-I', str(nr.parent), '-x', 'c++', '-', '-o', str(exe)],
                   input=reset, text=True, check=True)
    subprocess.run([str(exe)], check=True)
print('PASS advanced Boiling Filter and independent #503, NR page reset, repeated reset, RGB10 legacy choice, eligibility, delayed warning and unrelated settings')
