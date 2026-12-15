"""Compile the real Basic NR controls with deterministic simulated ImGui events, no graphics device needed."""
import pathlib
import subprocess
import tempfile

root = pathlib.Path(__file__).resolve().parents[2]
nr = root / 'OptiScaler/dlssnr'
menu = (nr / 'DlssNr_Menu.cpp').read_text(encoding='utf-8')
widgets = menu[menu.index('static bool RenoChoice('):menu.index('static void MochizukiRenoTree(')]
basic = menu[menu.index('static void MotionEngineControls('):menu.index('void RenderMenu(')]

# Count assignments rather than comparing resolved values: assigning the default is observable on the next save.
driver = r'''
#include <string_view>
#include <string>
#include <iostream>
#include <unordered_map>
#include <algorithm>
#include <atomic>
#include <cstdint>
#include <cstring>
#include <cmath>
#define IM_ARRAYSIZE(a) (int(sizeof(a)/sizeof(a[0])))
using ImGuiID=unsigned;
struct ImVec4{ImVec4(float,float,float,float){}};
template<class T> struct CustomOptional{T v; int writes=0; T value_or_default(){return v;} void operator=(T n){v=n;writes++;}};
struct Config{
#define MZR_F(name, def, lo, hi, group, label, member, help) CustomOptional<float> name { def };
#define MZR_U(name, def, lo, hi, group, label, member, help) CustomOptional<uint32_t> name { def };
#define MZR_B(name, def, lo, hi, group, label, member, help) CustomOptional<bool> name { def };
#include "backend/MochizukiRenoKeys.inc"
#undef MZR_F
#undef MZR_U
#undef MZR_B
CustomOptional<bool> DlssNrEnabled{true},DlssNrPresent{true},MochizukiPreprocess{false},LegacyFlowCamera{true},LegacyFlowEdges{true},LegacyFlowStillHud{true},LegacyFlowBackground{true};
CustomOptional<uint32_t> LegacyFlowEngine{1},MochizukiPreprocessExposure{1};
};
int GetModuleHandleW(const wchar_t*) { return 1; } // Simulate the DX9 host.
namespace LemmyHud213{std::atomic<uint64_t> session{};}
namespace DlssNr {
namespace Backend { enum class Kind { Off, Mochizuki }; Kind ActiveKindFromConfig() { return Kind::Mochizuki; } }
namespace AmdBridge{std::string StandDownNote(){return "";}}
bool toggle=false,edit=false,lock=false,edited=false; int motion=0,details=0,model=0,iv=3;float fv=3.75f;
namespace ImGui{
bool TreeNode(const char*){return false;}
void TreePop(){} void PushID(const char*){} void PopID(){} void Spacing(){} void Indent(){} void Unindent(){}
template<class... A>void TextColored(A...){}
template<class... A>void TextWrapped(A...){}
template<class... A>void TextDisabled(A...){}
template<class... A>bool Combo(const char* n,int* v,A...){
 if(!strcmp(n,"Motion engine")) motion++;
 if(toggle && !strcmp(n,"Passes mode")){*v=1-*v;return true;}return false;}
bool Checkbox(const char*n,bool*v){if(!strncmp(n,"F5 ",3)||!strncmp(n,"Restore",7))details++;if(lock&&!strcmp(n,"Unlock passes")){*v=false;return true;}return false;}
ImGuiID GetID(const char*){return 4;}
bool SliderInt(const char*,int*v,int lo,int hi){if(edit){*v=std::clamp(iv,lo,hi);return edited=true;}return edited=false;}
bool IsItemActive(){return false;} bool IsItemDeactivatedAfterEdit(){return edited;}
bool SliderFloat(const char*n,float*v,float lo,float hi,const char* ="%.2f"){if(edit&&strcmp(n,"Intensity")){*v=std::clamp(fv,lo,hi);return true;}return false;}
}
template<class... A> void DeferredSlider(A...){}
void MochizukiNetworkControls(Config*){model++;}
void NeuralPassLine(Config*,const char*){}
void HelpMarker(const char*){}
uint32_t MochizukiNetwork(std::string&,const char*&){return 0;}
void MochizukiBuildProgress(Config*,uint32_t){}
''' + widgets + basic + r'''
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
    q.MochizukiRenoFastMethod.v = 4;
    toggle = true;
    RenderBasicMenu(&q);
    toggle = false;
    check(q.MochizukiRenoPassesMode.v == 1 && q.MochizukiRenoFastMethod.v == 4, "switch to Fast preserves Interleaved");

    // Legacy and all five Fast methods must each update exactly one setting.
    for (int mode = -1; mode < 5; ++mode)
    {
        Config c;
        c.MochizukiRenoPassesMode.v = mode < 0 ? 0 : 1;
        c.MochizukiRenoFastMethod.v = std::max(mode, 0);
        edit = true;
        RenderBasicMenu(&c);
        edit = false;
        const int w[] = { c.MochizukiRenoPasses.writes, c.MochizukiRenoFastExtrapolationPasses.writes,
                          c.MochizukiRenoFastFeedbackPasses.writes, c.MochizukiRenoFastHybridPasses.writes,
                          c.MochizukiRenoFastEditStrength.writes, c.MochizukiRenoFastInterleavedPasses.writes };
        for (int i = 0; i < 6; i++)
            check(w[i] == (i == mode + 1), "write only selected mode parameter");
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
                   input=driver, text=True, check=True)
    subprocess.run([str(test)], check=True)
