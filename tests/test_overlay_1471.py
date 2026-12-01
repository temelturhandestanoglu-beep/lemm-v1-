#!/usr/bin/env python3
"""Execute production FPS text and NR comparison draw code with real ImGui CPU.

Config, timing and FG boundaries are controlled. No Windows/GPU is executed.
"""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess


def function(source, signature):
    start = source.index(signature)
    cursor = source.index('{', start) + 1
    depth = 1
    while depth:
        depth += (source[cursor] == '{') - (source[cursor] == '}')
        cursor += 1
    return source[start:cursor]


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--repo', type=Path, default=Path(__file__).resolve().parents[1])
    p.add_argument('--out', type=Path, required=True)
    a = p.parse_args()
    repo, out = a.repo.resolve(), a.out.resolve()
    out.mkdir(parents=True, exist_ok=True)
    source = (repo / 'OptiScaler/menu/menu_common.cpp').read_text()
    marker = '            // Observed FPS text (independent of requested interpolation count).'
    start = source.index(marker if marker in source else '            uint32_t interpolatedFrameCount = 0;')
    text = source[start:source.index('            struct OverlayLine', start)]
    line_start = source.index('            std::vector<OverlayLine> lines;', start)
    lines = source[line_start:source.index('            if (overlayType >= FpsOverlay_Simple && hasFeature', line_start)]
    tags = function(source, 'void MenuCommon::RenderNrCompareTags()')
    helper = function(source, 'static bool NrCompareTagsShown()') if 'static bool NrCompareTagsShown()' in source else ''
    fixture = r'''
#include "imgui/imgui.h"
#include "imgui/imgui_internal.h"
#include "menu/XeFgOverlayText.h"
#include "menu/LemmylevniStatusLine.h"
#include "dlssnr/amd/LegacyGuideSafety.h"
#include "framegen/dlssg/PresentedRate.h"
#include <algorithm>
#include <atomic>
#include <optional>
#include <cfloat>
#include <cmath>
#include <cstdio>
#include <iostream>
#include <string>
#include <vector>
template<class T> struct Setting { T value{}; T value_or_default() const { return value; } };
struct Config {
    Setting<bool> DlssNrEnabled, DlssNrCompareTags, DlssNrCompareSwap, LemmylevniStatusLine;
    Setting<unsigned> DlssNrCompare, LegacyFlowEngine;
    Setting<float> DlssNrCompareSplit, DlssNrTagScale;
    static Config* Instance() { static Config c; return &c; }
};
namespace DlssNr::AmdBridge {
    float neuralMs=1; float NeuralMsLast() { return neuralMs; }
    AmdPresentExperimental::LegacyGuideSafety::Snapshot LegacyGuideStatus() { return {}; }
    std::string MochizukiMemoryWarning() { std::abort(); } // These FPS cases keep the optional status line off.
}
struct MenuCommon { static double bridge; static double BridgeGameFrameTime(double){ return bridge; }
    static void RenderNrCompareTags(); };
double MenuCommon::bridge=0;
template<class...T> std::string StrFmt(const char* f,T...v) { char b[1024];std::snprintf(b,sizeof(b),f,v...);return b; }
struct Fg { bool active=true,paused=false;unsigned count=0;bool IsActive(){return active;}
    bool IsPaused(){return paused;}unsigned GetInterpolatedFrameCount(){return count;} };
enum { FpsOverlay_JustFPS, FpsOverlay_Simple, FpsOverlay_Detailed };
struct DLSSG_Dx12 : Fg {
    std::optional<double> sample;
    std::optional<double> PresentedFps(double){return sample;}
    PresentedRate::Observation PresentedSample(double now){return {sample,now};}
};
struct State {
    std::atomic<float> xefgPresentedAvg{0};
    std::atomic<double> xefgPresentedStampMs{0};
} state;
struct Context { double fgOutputFrameTimeMs=0; };
// @HELPER@
// @TAGS@
std::string Fps(Fg* fg, bool xefgOverlay, Context ctx, double frameTime, double averageFrameTime, int overlayType, DLSSG_Dx12* dlssgOutput=nullptr) {
    auto* config=Config::Instance();
    double frameRate=frameTime>0?1000/frameTime:0,now=100;
    std::string fpsPart;
    auto telemetryRoute=Lemmylevni::Telemetry::Route::Native;
    Lemmylevni::Telemetry::Snapshot xefgObservation;
    xefgObservation.enabled=true; xefgObservation.gameFps={true,60};
    xefgObservation.sdkQueuedFps={true,180};
    // @FPS@
    struct OverlayLine {std::string text;};
    std::string api="D3D11",fgText,featurePart,neuralPart;
    // @LINES@
    std::string rendered;
    for(const auto& line:lines){if(!rendered.empty())rendered+='\n';rendered+=line.text;}
    return rendered;
}
int main(int argc,char**argv) {
    const std::string c=argc>1?argv[1]:"";
    Fg fg;
    auto check=[](bool ok,const std::string& message){if(!ok){std::cerr<<message<<"\n";std::exit(1);}};
    if(c=="fps-no-inferred-base") {
        for(int style=0;style<3;++style) {
            fg.count=1;auto two=Fps(&fg,false,{},10,10,style);
            fg.count=5;auto six=Fps(&fg,false,{},10,10,style);
            check(two==six,"Requested multiplier changed measured FPS text: "+two+" vs "+six);
            check(two.find("100.0")!=two.npos,"Measured cadence lost");
            check(two.find("Katman FPS")!=two.npos,"Cadence must name its measurement source");
        }
    } else if(c=="fps-unknown") {
        for(int style=0;style<3;++style) {
            auto text=Fps(nullptr,false,{},0,0,style);
            check(text.find("Ölçülemedi")!=text.npos,"No samples must be unknown: "+text);
            check(text.find("inf")==text.npos&&text.find("nan")==text.npos,"Invalid numeric display");
        }
    } else if(c=="fps-output-source") {
        auto text=Fps(nullptr,false,{10},10,10,FpsOverlay_Simple);
        check(text.find("FG Present FPS")!=text.npos,"Present call count must not claim display proof: "+text);
    } else if(c=="fps-bridge") {
        MenuCommon::bridge=20; fg.count=5;
        auto text=Fps(&fg,false,{},10,10,FpsOverlay_Simple);
        check(text.find("Oyun FPS: 50.0")!=text.npos,"Bridge source rate lost");
        check(text.find("Çıkış FPS")==text.npos,"Callback must not claim physical output rate");
    } else if(c=="fps-apex") {
        MenuCommon::bridge=20; state.xefgPresentedAvg=6; state.xefgPresentedStampMs=95;
        DLSSG_Dx12 apex; apex.count=5;
        for(int style=0;style<3;++style) {
            apex.sample=87.5;
            auto measured=Fps(&apex,false,{},10,10,style,&apex);
            check(measured.find("Oyun FPS: 50.0")!=measured.npos && measured.find("87.5")!=measured.npos &&
                  measured.find("\nFG sunum FPS")!=measured.npos && measured.find("300.0")==measured.npos,
                  "Streamline output missing or includes stale XeFG: "+measured);
            apex.sample.reset();
            auto missing=Fps(&apex,false,{},10,10,style,&apex);
            check(missing.find("Ölçülemedi")!=missing.npos && missing.find("87.5")==missing.npos,
                  "Unavailable provider output hidden: "+missing);
        }
    } else if(c=="fps-xefg") {
        auto text=Fps(&fg,true,{},10,10,FpsOverlay_Simple);
        check(text.find("Oyun FPS: 60.0")!=text.npos&&text.find("180.0")!=text.npos,"XeFG telemetry lost: "+text);
        check(text.find("600")==text.npos,"Capacity-derived FPS");
    } else {
        ImGui::CreateContext(); auto& io=ImGui::GetIO();io.IniFilename=nullptr;
        io.DisplaySize={1280,720};io.DeltaTime=1.f/60;
        io.BackendFlags|=ImGuiBackendFlags_RendererHasTextures;
        auto* cfg=Config::Instance();cfg->DlssNrCompare.value=1;cfg->DlssNrCompareTags.value=true;
        cfg->DlssNrTagScale.value=1;cfg->DlssNrEnabled.value=c!="nr-disabled";
        if(c=="nr-no-model")DlssNr::AmdBridge::neuralMs=0;
        if(c=="nr-tags-disabled")cfg->DlssNrCompareTags.value=false;
        if(c=="nr-compare-disabled")cfg->DlssNrCompare.value=0;
        ImGui::NewFrame();auto* list=ImGui::GetForegroundDrawList();
        const int before=list->VtxBuffer.Size;MenuCommon::RenderNrCompareTags();
        const int added=list->VtxBuffer.Size-before;
        check(c=="nr-active"?added>0:added==0,"Unexpected NR comparison label vertices: "+std::to_string(added));
        ImGui::Render();ImGui::DestroyContext();
    }
    std::cout<<"PASS "<<c<<"\n";
}
'''
    if 'XeFgFallback116::' in lines:
        fixture = '#include "diagnostics/XeFgFallback116.h"\n' + fixture
    if 'FinalImageRetire::' in lines:  # 1.1.6 G3
        fixture = '#include "framegen/xefg/XeFGFinalImageRetire.h"\n' + fixture
    unit = out / 'overlay.cpp'
    unit.write_text(fixture.replace('// @HELPER@', helper).replace('// @TAGS@', tags).replace('// @FPS@', text).replace('// @LINES@',lines))
    imgui = repo / 'OptiScaler/include/imgui'
    config = out / 'imconfig.h'
    config.write_text('#include "'+str(imgui/'imconfig.h')+'"\n#undef IMGUI_ENABLE_FREETYPE\n')
    command = ['c++', '-std=c++20', '-O1', '-g', '-fsanitize=undefined', '-fno-sanitize-recover=all',
               '-DIMGUI_USER_CONFIG="'+str(config)+'"', '-I'+str(repo/'OptiScaler'),
               '-I'+str(repo/'OptiScaler/include'), str(unit)]
    command += [str(imgui/(name+'.cpp')) for name in ('imgui','imgui_draw','imgui_tables','imgui_widgets')]
    binary = out/'overlay'
    command += ['-o',str(binary)]
    run = subprocess.run(command,capture_output=True,text=True)
    (out/'compile.log').write_text(run.stdout+run.stderr)
    if run.returncode:
        print(run.stderr);return run.returncode
    records=[]
    for case in ('fps-no-inferred-base','fps-unknown','fps-output-source','fps-bridge','fps-xefg','fps-apex',
                 'nr-disabled','nr-no-model','nr-tags-disabled','nr-compare-disabled','nr-active'):
        result=subprocess.run([str(binary),case],capture_output=True,text=True)
        records.append(dict(case=case,exit_code=result.returncode,stdout=result.stdout,stderr=result.stderr))
        print(case,result.returncode,flush=True)
    (out/'results.json').write_text(json.dumps(dict(cases=records,production_sha256=hashlib.sha256((text+lines+tags+helper).encode()).hexdigest(),
        gpu_executed=False,windows_executed=False,imgui='real CPU draw lists, stb rasterizer; production FreeType',
        scope='Production FPS text block and NR comparison draw function; controlled Config/timing/FG boundaries'),indent=2)+'\n')
    return int(any(r['exit_code'] for r in records))


if __name__=='__main__':
    raise SystemExit(main())
