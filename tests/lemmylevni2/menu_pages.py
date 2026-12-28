"""Run the menu page dispatcher and driver-version bounds with fake UI handlers, on CPU."""
from pathlib import Path
import tempfile
import re
import subprocess
from run import CXX, cut

source = (Path(__file__).resolve().parents[2] / 'OptiScaler/menu/menu_common.cpp').read_text(encoding='utf-8')
calc = cut(source, 'static uint32_t MipRenderWidth(', 'void MenuCommon::RenderMipmapBiasWindow(')
assert calc and 'SliderFloat("Mipmap Bias",' not in source and '_mipBias == 0.0f' not in source
assert source.count('dlssNrToggle.Render(config->DlssNrToggleKey)') == 1
picker = cut(source, 'static int FgVersionCount(', 'void MenuCommon::RenderFrameGenerationRuntimeSettings')
tabs = cut(source, 'void MenuCommon::RenderMainMenuTabs(', 'void MenuCommon::PlotLinesWithRange(')
assert picker and tabs and source.count('= FgVersionCount(') == 2
handlers = sorted(set(re.findall(r'\b(Render\w+)\(ctx\);', tabs)) - {'RenderMainMenuModeSwitch'})
shim = r"""
#include <algorithm>
#include <cassert>
#include <cstdint>
#include <cmath>
#include <cstddef>
#include <string>
#include <set>
#include <vector>
using std::size_t;
struct Flag { bool set=false; bool value_or_default() const { return set; } };
struct Options { Flag MenuBasic, DlssNrEnabled, DlssNrPresent; };
enum class FGInput { Normal, ForceXeLL };
struct State { FGInput activeFgInput; };
struct RenderMenuContext { Options* config; State state; bool currentFeature; float menuResScale=1; };
struct { bool missing=true; } upscaleWatch;
int ImGuiCol_Text=0, toneMapColor=0, selectedTab=0;
const char* kTabName[6]{};
std::set<std::string> calls;
namespace Effective222 {
    void Draw(Options& c, State&, bool basic) { assert(c.MenuBasic.set==basic); calls.insert("status"); }
}
bool click=false;
int StatusWarn() { return 1; }
bool PluginUpscaler(bool) { return false; }
bool IsUpscalerActive(bool v) { return v; }
void RenderMainMenuModeSwitch(RenderMenuContext& ctx) {
    calls.insert("switch");
    if (click) ctx.config->MenuBasic.set = !ctx.config->MenuBasic.set;
}
namespace DlssNr {
    void RenderBasicMenu(Options*) { calls.insert("nr"); }
    void RenderMenu(Options*, float) { calls.insert("full"); }
}
namespace PluginApi {
    struct Tab { std::string name, description; };
    void DrawCustomCards(float,int) { calls.insert("plugins"); }
    std::vector<Tab> GetTabs() { return {{}}; }
    void DrawTab(size_t,float,int) { calls.insert("pluginTab"); }
}
namespace ImGui {
    void SeparatorText(const char*) {} void PushStyleColor(int,int) {} void PopStyleColor() {}
    void TextWrapped(const char*) { calls.insert("warning"); } bool IsItemHovered() { return false; }
    void BeginTooltip() {} void TextUnformatted(const char*) {} void EndTooltip() {} void TextDisabled(const char*) {}
}
"""
checks = r"""
int main() {
    float bias = 7.0f;
    assert(!CalculatedMipBias(0, 1440, bias) && !CalculatedMipBias(2560, 0, bias));
    assert(!CalculatedMipBias(1, UINT32_MAX, bias) && bias == 7.0f);
    assert(CalculatedMipBias(1920, 3840, bias) && bias == -1.0f);
    assert(CalculatedMipBias(3840, 3840, bias) && bias == 0.0f);
    assert(MipRenderWidth(UINT32_MAX, 0.1f) == 0);
    assert(MipRenderWidth(3840, 0) == 0 && MipRenderWidth(3840, 1.5f) == 2560);
    for(uint32_t w=1; w<=16384; ++w) {
        auto half=MipRenderWidth(w, 2.0f);
        assert(half==w/2 && CalculatedMipBias(half,w,bias)==(w>1));
    }
    for(int n=0;n<9;n++) for(int ids=0;ids<9;ids++) for(int saved=-3;saved<=10;saved++)
        for(int old=-3;old<=10;old++) {
            int selected=old;
            int count=FgVersionCount(n,ids,saved,selected);
            assert(count==std::min(n,ids));
            if (count) assert(selected>=0 && selected<count);
            if(old>=0 && old<count) assert(selected==old);
            else if(saved>=0 && saved<count) assert(selected==saved);
            else assert(selected==0);
        }
    for(selectedTab=0;selectedTab<6;++selectedTab) for(int bits=0;bits<16;bits++) {
        const bool initial=bits&1, active=bits&2, force=bits&4;
        click=bits&8;
        Options options{};
        options.MenuBasic.set=initial;
        RenderMenuContext ctx{&options,{force ? FGInput::ForceXeLL : FGInput::Normal},active};
        calls.clear();
        RenderMainMenuTabs(ctx);
        assert(calls.contains("status"));
        const bool basic=initial!=(click && selectedTab<4);
        assert(options.MenuBasic.set==basic);
        assert(calls.contains("switch")==(selectedTab<4));
        assert(calls.contains("warning")==(selectedTab<2));
        if (selectedTab==0) assert(calls.contains("nr")==basic && calls.contains("full")!=basic);
        if (selectedTab==1) {
            assert(calls.contains("plugins") && calls.contains("pluginTab")!=basic);
            assert(calls.contains("RenderBasicUpscaling")==basic);
            assert(calls.contains("RenderActiveUpscalerSettings")==(!basic && active));
        }
        if (selectedTab==2) {
            assert(calls.contains("RenderFrameGenerationSelection") && calls.contains("RenderFrameGenerationRuntimeSettings"));
            assert(calls.contains("RenderFramerateSettings"));
            assert(calls.contains("RenderLowLatencySettings")==(!basic || force));
            assert(calls.contains("RenderVsyncSettings")==(!basic || force));
        }
        if (selectedTab==3) {
            assert(calls.contains("RenderActiveImageSettings")==active);
            assert(calls.contains("RenderMagnifierSettings")==(!basic && active));
            assert(calls.contains("RenderApiAndTextureSettings")==(!basic || !active));
            assert(calls.contains("RenderInitFlagsSettings")!=basic);
        }
        if (selectedTab==4) assert(calls.contains("RenderKeybindSettings"));
        if (selectedTab==5) assert(calls.contains("RenderStatusInfo"));
    }
}
"""
stubs = ''.join('void '+h+'(RenderMenuContext&) { calls.insert("'+h+'"); }\n' for h in handlers)
with tempfile.TemporaryDirectory() as tmp:
    exe = Path(tmp) / 'pages'
    code = shim + stubs + calc + picker + tabs.replace('MenuCommon::', '') + checks
    subprocess.run(CXX + ['-no-pie', '-x', 'c++', '-', '-o', str(exe)], check=True, text=True, input=code)
    subprocess.run([str(exe)], check=True, timeout=10)
print('PASS: 16384 mip widths and boundary cases, 96 menu dispatch combinations and 15876 driver-list/index combinations')
