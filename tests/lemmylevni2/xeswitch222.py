"""Exercise the real slider, option types and FG enable rules, including active XeFG count changes."""
import argparse
from pathlib import Path
import subprocess
import tempfile
from run import CXX, cut

args = argparse.ArgumentParser()
args.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[2])
root = args.parse_args().root / "OptiScaler"
menu = (root / "menu/menu_common.cpp").read_text(encoding="utf-8")
cfg = (root / "Config.cpp").read_text(encoding="utf-8")
options = (root / "Config.h").read_text(encoding="utf-8")

# The fixed slider receives the live count only when the provider is active.
caller = cut(menu, "// Dynamic MFG: the Frame Gen setting is the most,", "if (maxCount >= 1)")
assert "fgOutput->IsActive() ? (int) fgOutput->GetInterpolatedFrameCount() : -1" in caller
assert caller.count("&config->FGXeFGInterpolationCount") == 2

source = r'''
#include <algorithm>
#include <cassert>
#include <cstdint>
#include <cstdio>
#include <format>
#include <functional>
#include <optional>
#include <string>
#include <vector>
@OPTIONS@
enum class FGOutput { XeFG, DLSSG, FSRFG };
enum class FGInput { Upscaler, DLSSG };
struct State {
    FGOutput activeFgOutput=FGOutput::XeFG;
    FGInput activeFgInput=FGInput::Upscaler;
    struct {int major=2;} streamlineVersion;
    bool fgChanged=false, openFgActive=false, dlssgInputGameEnabled=true;
    int dlssgInputGameInterpolationCount=1;
    bool GameDlssgBlocksOwnFG() const {return false;}
    static State& Instance(){static State state;return state;}
};
struct Config {
    CustomOptional<bool,SoftDefault> FGEnabled{false};
    CustomOptional<int> FGXeFGInterpolationCount{1}, FGDLSSGInterpolationCount{1};
    CustomOptional<bool> FGDLSSGForceDMFG{false}, OpenFGEnabled{true};
    static bool FGCanFollowGame();
    bool FGFollowsGame() const;
    bool IsFGEnabled() const;
};
@ENABLE@
namespace XeFGProxy {
bool setter;
auto SetNumInterpolatedFrames(){return setter?+[](){assert(false);}:nullptr;}
}
namespace ImGui {
int requested;
void PushItemWidth(float){}
void PopItemWidth(){}
}
bool fgHotkeyLeftDefault;
#define LOG_DEBUG(...) ((void)0)
namespace MenuLocale {const char* Text(const char* label){return label;}}
void ShowTooltip(const char*) {}
struct RenderMenuContext {State& state; Config* config; float menuResScale=1;};
bool RenderStepSlider(const char*,int& step,int size,const std::function<std::string(int)>& name){
    assert(!name(step).empty());
    assert(ImGui::requested>=0 && ImGui::requested<size);
    step=ImGui::requested;
    return true;
}
@SLIDER@
int main() {
    auto& state=State::Instance();
    int tested=0, duplicate=0, missed=0, live=0;
    for (bool follow : {false,true}) for (bool pending : {false,true})
    for (bool setter : {false,true}) for (bool active : {false,true})
    for (bool automatic : {false,true}) for (bool dynamic : {false,true})
    for (bool intel : {false,true}) for (int limit=1;limit<=7;++limit)
    for (int from=follow?-1:0;from<=limit;++from)
    for (int to=follow?-1:0;to<=limit;++to) {
        if (automatic && (!intel || !active || dynamic || from<1)) continue;
        state.activeFgInput=follow?FGInput::DLSSG:FGInput::Upscaler;
        state.activeFgOutput=intel?FGOutput::XeFG:FGOutput::DLSSG;
        state.fgChanged=pending;
        XeFGProxy::setter=setter;
        Config config;
        if (from>=0) config.FGEnabled=from>0;
        auto& count=intel?config.FGXeFGInterpolationCount:config.FGDLSSGInterpolationCount;
        if (!automatic && from>0) count=from;
        const auto previous=count.value_as_chosen();
        RenderMenuContext ctx{state,&config};
        const int hint=active && intel && !dynamic && from>0 ? from : -1;
        ImGui::requested=to<0?1:to+int(follow && to>0);
        RenderFGModeSlider(ctx,"FG",limit,&count,nullptr,hint);
        assert(config.IsFGEnabled()==(to!=0));
        assert(config.FGFollowsGame()==(to<0));
        assert(count.value_as_chosen()==((to!=from && to>0)?std::optional<int>{to}:previous));
        const bool countOnly=intel && active && !dynamic && setter && from>0 && to>0 && from!=to;
        const bool expected=pending || (from!=to && to!=0 && !countOnly);
        duplicate+=!expected && state.fgChanged;
        missed+=expected && !state.fgChanged;
        live+=countOnly && !pending;
        ++tested;
    }
    // AMD and FSR have an on/off control with no count field.
    for (int limit : {0,1}) {
        state.activeFgInput=FGInput::Upscaler;
        state.activeFgOutput=FGOutput::FSRFG;
        state.fgChanged=false;
        Config config;
        RenderMenuContext ctx{state,&config};
        ImGui::requested=1;
        RenderFGModeSlider(ctx,"FG",limit,nullptr,nullptr,-1);
        assert(state.fgChanged && config.IsFGEnabled());
    }
    std::printf("slider cases=%d live changes=%d duplicate requests=%d missing requests=%d\n",
                tested,live,duplicate,missed);
    return (duplicate || missed || !live)?1:0;
}
'''
for marker, code in {
    "@OPTIONS@": cut(options, "enum HasDefaultValue", "enum FpsOverlayPos"),
    "@ENABLE@": cut(cfg, "bool Config::FGCanFollowGame()", "int Config::FGInterpolationCount("),
    "@SLIDER@": cut(menu, "void MenuCommon::RenderFGModeSlider(", "// Drivers may expose fewer versions"),
}.items():
    assert code, marker
    source = source.replace(marker, code.replace("MenuCommon::", ""))

with tempfile.TemporaryDirectory() as temp:
    exe = Path(temp) / "switch"
    subprocess.run([*CXX, "-O0", "-g0", "-Werror", "-no-pie", "-x", "c++", "-", "-o", str(exe)],
                   input=source.encode(), check=True)
    subprocess.run([str(exe)], check=True)
