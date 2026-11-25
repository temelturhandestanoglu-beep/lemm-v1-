"""Replay bridge multiplier edits and SDK status windows without a GPU."""
import argparse
from pathlib import Path
import re
import subprocess
import tempfile
from test_daniel_options_cache_s7 import body

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--repo', type=Path, default=Path(__file__).resolve().parents[1])
repo = parser.parse_args().repo
menu = (repo / 'OptiScaler/menu/menu_common.cpp').read_text()
backend = (repo / 'OptiScaler/framegen/xefg/XeFG_Dx12.cpp').read_text()
start = menu.index('        const int mode = modes[index];', menu.index('void MenuCommon::RenderFGModeSlider('))
slider = menu[start:menu.index('\n    }', start)]
helper_signature = 'static bool CanApplyAnrOptionsLive('
helper = body(menu, helper_signature) if helper_signature in menu else ''
start = backend.index('        if (_framesToInterpolate != targetCount)')
update = backend[start:backend.index('\n    if (!_haveHudless', start)].replace(
    '\n    }\n\n    if (_admissionFailed)', '\n\n    if (_admissionFailed)', 1)
harness = r"""
#include <algorithm>
#include <atomic>
#include <cassert>
#include <cstdio>
#include <optional>
#include <string>
#include "framegen/xefg/XeFG_Capacity.h"
#if __has_include("framegen/dlssg/OptionsProvider.h")
#include "framegen/dlssg/OptionsProvider.h"
#endif
#define LOG_DEBUG(...)
#define LOG_INFO(...)
#define LOG_WARN(...)
#define LOG_ERROR(...)
#define DONT_USE_XMX
#include "xefg_swapchain.h"
struct Config {std::optional<bool> FGEnabled{true};int FGXeFGInterpolationCount=1;
    bool IsFGEnabled()const{return FGEnabled.value_or(false);}} settings;
enum class FGOutput {XeFG, Other, DLSSG};
enum class FGInput {Upscaler};
enum class FGNvngxReplacement {None, Custom};
struct State {bool WAR_xefgRequestFGToggle=false,fgChanged=false;FGOutput activeFgOutput=FGOutput::XeFG;
    FGInput activeFgInput=FGInput::Upscaler;FGNvngxReplacement activeFgNvngx=FGNvngxReplacement::None;
    std::string activeFgNvngxCustom;} state;
namespace Util {bool host=true;bool IsDx9BridgeHost(){return host;}}
namespace XeFGProxy {bool available=true;unsigned calls=0;int result=0;
    int Apply(void*,int){++calls;return result;}
    auto SetNumInterpolatedFrames(){return available?&Apply:nullptr;}}
namespace StreamlineProxy {auto DLSSGSetOptions(){return +[]{};}}
@LIVE_HELPER@
void Select(int current,int selected){
    int modes[]={selected};const int index=0;auto* config=&settings;
    auto* countConfig=&config->FGXeFGInterpolationCount;bool fgHotkeyLeftDefault=true;
    @SLIDER@
}
struct Dispatch {
    void* _swapChainContext=this;bool _admissionFailed=false,_interpolationFailed=false;
    int _framesToInterpolate=1;unsigned pauses=0;std::atomic<int> _acceptedInterpolations{1};
    XeFGCapacity _capacity;
    Dispatch(){_capacity.Initialized(5,5,true);}
    void Deactivate(){++pauses;}
    void UpdateTarget(){}
    bool Update(int targetCount,bool dynamicChange=false){
        @UPDATE@
        return true;
    }
};
int main() {
    Dispatch bridge;
    for(int count : {3,2}) {
        Dispatch& d = bridge;
        Select(d._framesToInterpolate,count); assert(!state.fgChanged);
        const auto calls=XeFGProxy::calls;
        assert(d.Update(settings.FGXeFGInterpolationCount));
        assert(d.pauses==0 && !state.fgChanged && d._acceptedInterpolations==count && XeFGProxy::calls==calls+1);
        assert(d.Update(count) && XeFGProxy::calls==calls+1);
    }
    Dispatch d; state.WAR_xefgRequestFGToggle=true;
    assert(!d.Update(3) && d.pauses==1 && state.fgChanged);
    state={};Select(0,2);assert(state.fgChanged);
    state={};Select(-1,2);assert(state.fgChanged);
    state={};XeFGProxy::available=false;Select(1,2);assert(state.fgChanged);
    state={};XeFGProxy::available=true;state.activeFgOutput=FGOutput::Other;Select(1,2);assert(state.fgChanged);
    state={};Util::host=false;Select(1,2);assert(state.fgChanged);
    assert(!d.Update(2) && d.pauses==2);
    state={};Util::host=true;XeFGProxy::result=XEFG_SWAPCHAIN_RESULT_ERROR_INVALID_ARGUMENT;
    assert(!d.Update(1) && !state.fgChanged && d._acceptedInterpolations==2);
    XeFGProxy::result=-5;assert(!d.Update(1) && state.fgChanged && d._interpolationFailed && d.pauses==3);
    puts("PASS live 2x -> 4x -> 3x, explicit reset, off/default, unavailable API, other output/host, SDK errors");
}
"""
with tempfile.TemporaryDirectory() as temp:
    path = Path(temp) / 'multiplier.cpp'
    path.write_text(harness.replace('@LIVE_HELPER@', helper).replace('@SLIDER@', slider).replace('@UPDATE@', update))
    binary = Path(temp) / 'multiplier'
    subprocess.run(['c++', '-std=c++20', '-O2', '-I' + str(repo / 'OptiScaler'), '-I' + str(repo / 'external/xess/inc/xess_fg'), path, '-o', binary], check=True)
    subprocess.run([binary], check=True)

hooks = (repo / 'OptiScaler/hooks/FG_Hooks.cpp').read_text()
start = hooks.index('            static std::atomic<unsigned> seen')
window = hooks[start:hooks.index('\n        }', start)]
capture = r"""
#include <atomic>
#include <iostream>
#include <string_view>
#include "xefg_swapchain.h"
static_assert(XEFG_SWAPCHAIN_RESULT_WARNING_TOO_FEW_FRAMES == 3);
using ULONGLONG=unsigned long long;
ULONGLONG nowMs=0; ULONGLONG GetTickCount64(){return nowMs;}
namespace Util{double MillisecondsNow(){return double(nowMs);}}
struct State {std::atomic<float> xefgPresentedAvg{0};std::atomic<double> xefgPresentedStampMs{0};
 static State& Instance(){static State state;return state;}};
struct Provider{int RequestedInterpolationCount(){return 2;}int AcceptedInterpolationCount(){return 2;}} provider;
template<class... T> void Log(std::string_view format,T... values){
    if(format.starts_with("XeFG sayım")){
        std::cout<<format<<"\n";((std::cout<<values<<" "),...);std::cout<<"\n";
    }
}
#define LOG_INFO(...) Log(__VA_ARGS__)
struct Status{unsigned framesPresented;int frameGenResult;unsigned isFrameGenEnabled;};
void Report(bool prepared, bool currentObservation, int statusResult, Status status){
    struct Ticket{bool prepared;struct Frame{unsigned sourceSerial;}frame;}xefgTicket{prepared,{4303}};
    const bool attributable=true;int result=0;auto xefg=&provider;
    @WINDOW@
}
int main(){
    for(int i=0;i<83;++i)Report(true,false,0,{1,3,1});
    for(int i=0;i<9;++i)Report(true,true,0,{3,0,1});
    nowMs=2000;Report(true,true,0,{3,0,1});
    // Unavailable, successful zero, a non-3 SDK warning, a negative generation error.
    Report(true,false,-1,{0,0,0});Report(true,true,0,{0,0,1});
    Report(true,false,0,{1,4,1});nowMs=4000;Report(true,false,0,{1,-4,1});
}
"""
with tempfile.TemporaryDirectory() as temp:
    path = Path(temp) / 'window.cpp'
    path.write_text(capture.replace('@WINDOW@', window))
    binary = Path(temp) / 'window'
    subprocess.run(['c++', '-std=c++20', '-O2', '-I' + str(repo / 'external/xess/inc/xess_fg'), path, '-o', binary], check=True)
    lines = subprocess.check_output([binary], text=True).splitlines()
    def counts(index):
        keys = re.findall(r'([\w ]+)=\{\}', lines[index])
        return dict(zip((key.strip() for key in keys), map(int, lines[index+1].split()), strict=True))
    late, gaps = counts(0), counts(2)
    assert late.get('SDK hata') == 0 and late.get('SDK az kare uyarısı') == 83, late
    assert late.get('tek kare') == 83 and late.get('ara kareli') == 10 and late.get('SDK kuyruk toplamı') == 113, late
    assert gaps.get('SDK hata') == 1 and gaps.get('diğer SDK uyarısı') == 1, gaps
    assert gaps.get('sorgulanamayan') == 1 and gaps.get('sıfır kare') == 1 and gaps.get('tek kare') == 2, gaps
    print("PASS 83 TOO_FEW_FRAMES, 10 three-frame batches, no fabricated output for failed queries or zero")
