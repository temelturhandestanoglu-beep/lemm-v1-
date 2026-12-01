#!/usr/bin/env python3
"""Execute production F5 confidence admission/export and XeFG reset decisions.

Regression: finite, exact-frame confidence warnings reset every XeFG input.
Persistent warnings must instead reach a bounded real-frame fallback; three
clean samples are required to leave it. No GPU/vendor or image-quality claim.
"""
import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess

from test_custom_fg_runtime import block
from test_present_guide_safety import guide_export_types


CASES = (
    "single_warning", "threshold_oscillation", "degraded_entry", "degraded_recovery",
    "recovery_deadband", "duplicate_not_progress", "scene_cut", "invalid_motion",
    "near_total_rejection", "stale", "unknown", "missing_current_flow",
    "source_epoch_reset", "source_identity_reset", "dimension_reset", "frame_gap_reset",
    "fence_reset", "independent_contexts", "recovery_interrupted", "native_requires_current", "pipelined_one_frame",
    "layout_reset", "ffx_unchanged", "provider_resume_after_drop", "all_presenter_resets",
)


SOURCE = r'''
// @AUTO_INCLUDE@
#define LOG_WARN(...) ((void)0)
#include <cstdint>
#include <iostream>
#include <stdexcept>
#include <string>
#include "dlssnr/amd/LegacyGuideSafety.h"
#include "dlssnr/amd/MotionEvidence.h"
#include "framegen/xefg/XeFGCutContinuity.h"
#include "telemetry/FrameProvenance.h"
struct Config {
    struct Option{int value;int value_or_default()const{return value;}};
    Option LegacyFlowEngine{1},F5AutoFfxPercent{0};
    static Config* Instance(){static Config config;return &config;}
};
using UINT=unsigned;
std::uint64_t GetTickCount64(){return 10;}
struct ID3D12Resource{};
template<class T>struct ComPtr {
    T* value=nullptr;
    ComPtr()=default;
    ComPtr(T* p):value(p){}
    T* Get()const{return value;}
    explicit operator bool()const{return value!=nullptr;}
    void Reset(){value=nullptr;}
};
namespace AmdPresentExperimental {
enum class GuideStage {NotRequested};
namespace LG=LegacyGuideSafety;
LG::Snapshot guideSafetyReport;
// @GUIDES@
struct Flow {LG::Gate gate;LG::Decision Safety(const LG::FrameStamp& current,const LG::Completion* =nullptr){return gate.Evaluate(current);}};
struct Context {
    // @AUTO_MEMBERS@
    Flow flow;Flow* f5Flow=&flow;
    bool lastFlowValid=true,lastDepthReal=true,stopped=false,lastUsesF5=true,lastMfgEligible=false,pipelined=false;
    bool lastReset=false,lastBridgeReset=false,lastGuideDepthReversed=false,layoutChanged=false;
    LG::FrameStamp lastGuideFrame{},submittedGuideFrame{};
    LG::Decision lastGuideSafety{};
    bool ObserveGuideLayout(bool,UINT,UINT,UINT,UINT)const{return layoutChanged;}
    // @UPDATE@
    Guides Export(){
        static ID3D12Resource resource;
        auto* context=this;Guides result;auto* guides=&result;
        guides->submittedFrame=submittedGuideFrame;
        guides->motion=&resource;guides->depth=&resource;
        guides->preparedMotion=guides->preparedDepth=true;
        guides->width=guides->outputWidth=100;guides->height=guides->outputHeight=100;
        // @EXPORT@
        return result;
    }
};
}
using namespace AmdPresentExperimental;
unsigned checks=0;
void Need(bool value,const char* message){++checks;if(!value)throw std::runtime_error(message);}
template<class D> bool Degraded(const D& d){
    if constexpr(requires{d.confidenceDegraded;})return d.confidenceDegraded;
    else return false;
}
LG::Sample Sample(std::uint64_t serial,unsigned unreliable=0){
    LG::Sample sample;sample.frame={{71,3},9,serial,100,100};sample.flowValid=true;
    sample.counters.pixels=10000;
    sample.counters.unreliable=sample.counters.weakEvidence=sample.counters.rejected=unreliable;
    return sample;
}
Guides Push(Context& c,LG::Sample sample,std::uintptr_t fence=17,bool publish=true){
    if(publish)Need(c.flow.gate.Publish(sample,{fence,sample.frame.serial},{fence,sample.frame.serial}),"completed sample lost");
    c.lastGuideFrame=c.submittedGuideFrame=sample.frame;
    c.lastReset=c.lastBridgeReset=false;
    c.UpdateGuideSafety(c.lastUsesF5,sample.sceneCut,true);
    return c.Export();
}
void Prime(Context& c){for(unsigned i=1;i<=4;++i)Push(c,Sample(i));}
bool Usable(const Guides& guides){return bool(guides.motion)&&bool(guides.depth);}
xefg::GuideQuality Quality(const Guides& guides){
    // @QUALITY@
    return quality;
}
namespace Dx11DepthCrossing {bool BridgeHost(){return false;}}
bool PresenterReset(const Guides& guides,int route){
    const bool resetOnResume=false,historyReset=false;
    const float elapsed=16.7f;
    (void)resetOnResume;(void)historyReset;(void)elapsed;
    switch(route){
    case 0:return // @DX11_RESET@
    case 1:return // @DX9_RESET@
    case 2:return // @CHILD_RESET@
    default:return // @VULKAN_RESET@
    }
}
int main(int argc,char** argv){
 try{
    Need(argc==2,"one case required");std::string name=argv[1];Context c;Prime(c);
    if(name=="single_warning"||name=="threshold_oscillation"){
        const unsigned count=name=="single_warning"?1:80;
        for(unsigned i=0;i<count;++i){auto g=Push(c,Sample(5+i,i%2?1499:1512));
            Need(Usable(g),"bounded confidence warning dropped an otherwise current input");
            Need(!g.ResetForNativeFg(),"local confidence directly requested a whole-provider reset");
            Need(Quality(g)==xefg::GuideQuality::Ready,"local confidence became XeFG Unreliable reset authority");
        }
        Need(!Degraded(c.lastGuideSafety),"threshold oscillation entered fallback without consecutive evidence");
    }else if(name=="degraded_entry"){
        auto a=Push(c,Sample(5,1500));auto b=Push(c,Sample(6,2000));auto d=Push(c,Sample(7,1512));
        Need(Usable(a)&&Usable(b),"fallback entered before three completed poor samples");
        Need(!Usable(d)&&Degraded(c.lastGuideSafety),"persistent low confidence was silently accepted");
        Need(c.lastGuideSafety.counters.unreliable==1512,"fallback erased confidence evidence");
    }else if(name=="degraded_recovery"||name=="recovery_deadband"){
        for(unsigned i=5;i<=7;++i)Push(c,Sample(i,1500));
        if(name=="recovery_deadband"){
            for(unsigned i=8;i<=15;++i)Need(!Usable(Push(c,Sample(i,1100))),"deadband prematurely restored FG");
        }else{
            Need(!Usable(Push(c,Sample(8,1000))),"one good sample restored degraded FG");
            Need(!Usable(Push(c,Sample(9,1000))),"two good samples restored degraded FG");
            auto g=Push(c,Sample(10,1000));
            Need(Usable(g)&&!Degraded(c.lastGuideSafety),"third <=10% sample did not restore admission");
            Need(!g.ResetForNativeFg(),"confidence recovery itself reset the provider");
        }
    }else if(name=="duplicate_not_progress"){
        Push(c,Sample(5,1500));
        for(unsigned i=0;i<5;++i)Need(!c.flow.gate.Publish(Sample(5,1500),{17,5},{17,5}),"duplicate was accepted");
        Need(Usable(Push(c,Sample(6,1500))),"polling one sample advanced degradation");
        Need(!Usable(Push(c,Sample(7,1500))),"third distinct bad input failed to degrade");
    }else if(name=="scene_cut"||name=="invalid_motion"||name=="near_total_rejection"){
        auto sample=Sample(5);
        if(name=="scene_cut")sample.sceneCut=true;
        if(name=="invalid_motion")sample.counters.invalid=sample.counters.invalidTargetMotion=1;
        if(name=="near_total_rejection")sample.counters.rejected=9800;
        auto g=Push(c,sample);
        Need(!Usable(g),"unsafe input exported motion/depth to frame generation");
        if(name=="near_total_rejection")Need(!g.ResetForNativeFg(),"confidence fallback directly reset provider");
        else Need(g.bridgeReset&&g.ResetForNativeFg(),"hard discontinuity lost reset evidence");
    }else if(name=="stale"||name=="unknown"||name=="missing_current_flow"){
        if(name=="unknown")c.flow.gate.Reset();
        if(name=="missing_current_flow")c.lastFlowValid=false;
        auto g=Push(c,Sample(name=="stale"?7:5),17,false);
        Need(!Usable(g),"stale, missing or unmeasured guides escaped admission");
    }else if(name=="source_epoch_reset"||name=="source_identity_reset"||name=="dimension_reset"||
             name=="frame_gap_reset"||name=="fence_reset"){
        for(unsigned i=5;i<=7;++i)Push(c,Sample(i,1500));
        auto next=Sample(8,1500);if(name=="source_epoch_reset")++next.frame.epoch;
        if(name=="source_identity_reset")++next.frame.source.identity;
        if(name=="dimension_reset"){--next.frame.height;next.counters.pixels=9900;}
        if(name=="frame_gap_reset")++next.frame.serial;
        auto g=Push(c,next,name=="fence_reset"?18:17);
        Need(!Degraded(c.lastGuideSafety),"confidence state leaked across source/fence identity");
        Need(g.bridgeReset,"identity discontinuity lost reset");
    }else if(name=="independent_contexts"){
        Context other;Prime(other);
        for(unsigned i=5;i<=7;++i)Push(c,Sample(i,1500));
        Need(Degraded(c.lastGuideSafety),"first context failed to degrade");
        auto g=Push(other,Sample(5,1500));
        Need(Usable(g)&&!Degraded(other.lastGuideSafety),"another context inherited confidence state");
        c.flow.gate.Reset();
        g=Push(c,Sample(8,1500));
        Need(Usable(g)&&!Degraded(c.lastGuideSafety)&&g.bridgeReset,"explicit reset retained stale confidence state");
    }else if(name=="recovery_interrupted"){
        for(unsigned i=5;i<=7;++i)Push(c,Sample(i,1500));
        for(unsigned i=8;i<=9;++i)Need(!Usable(Push(c,Sample(i,1000))),"recovery completed too early");
        Need(!Usable(Push(c,Sample(10,1100))),"deadband recovered degraded motion");
        for(unsigned i=11;i<=12;++i)Need(!Usable(Push(c,Sample(i,1000))),"nonconsecutive good samples restored FG");
        Need(Usable(Push(c,Sample(13,1000))),"three consecutive good samples failed to restore FG");
    }else if(name=="native_requires_current"||name=="pipelined_one_frame"){
        c.pipelined=name=="pipelined_one_frame";
        auto g=Push(c,Sample(5),17,false);
        Need(!Usable(g),"previous completed confidence certified current texture");
    }else if(name=="layout_reset"){
        c.layoutChanged=true;auto g=Push(c,Sample(5,1512));
        Need(g.bridgeReset&&g.ResetForNativeFg(),"confidence policy suppressed layout reset");
    }else if(name=="ffx_unchanged"){
        c.lastUsesF5=false;auto g=Push(c,Sample(5));
        Need(Usable(g)&&!g.ResetForNativeFg(),"F5 policy changed existing FFX path");
        c.layoutChanged=true;g=Push(c,Sample(6));Need(g.ResetForNativeFg(),"FFX resize lost reset");
    }else if(name=="all_presenter_resets"){
        auto g=Push(c,Sample(5,1512));
        for(int route=0;route<4;++route)Need(!PresenterReset(g,route),"presenter bypassed the common local-confidence reset policy");
        c.layoutChanged=true;g=Push(c,Sample(6,1512));
        for(int route=0;route<4;++route)Need(PresenterReset(g,route),"presenter lost a structural reset");
    }else if(name=="provider_resume_after_drop"){
        xefg::CutContinuity continuity;
        for(unsigned i=1;i<=10;++i){
            const auto sequence=continuity.Begin(88,2,{71,3});
            const auto serial=4+i;
            auto g=Push(c,Sample(serial,i<=3?1500:0));
            if(!Usable(g))continue;
            xefg::FrameKey key{2,i,i,i%4};
            const xefg::SourceFrame frame{88,{71,3},9,sequence,serial,0,Quality(g)};
            const bool reset=continuity.Prepare(key,frame,{});
            if(i<=2)Need(!reset,"bounded warning reset XeFG before fallback");
            if(i==6)Need(reset,"real-frame fallback gap did not reset on resume");
            if(i>=7)Need(!reset,"confidence recovery repeatedly reset accepted XeFG history");
            Need(continuity.Acknowledge(key,88,2,true,0),"accepted source lost its present receipt");
        }
    }else throw std::runtime_error("unknown case");
    std::cout<<"PASS "<<name<<" checks="<<checks<<'\n';return 0;
 }catch(const std::exception& e){std::cerr<<"FAIL "<<e.what()<<'\n';return 1;}
}
'''


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--repo', type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument('--out', type=Path, required=True)
    args = parser.parse_args()
    root, out = args.repo.resolve(), args.out.resolve()
    out.mkdir(parents=True, exist_ok=False)
    base = root / 'OptiScaler'
    paths = ['dlssnr/amd/PresentExperimental.h', 'dlssnr/amd/LegacyGuideSafety.h',
             'menu/menu_overlay_dx.cpp', 'framegen/xefg/XeFGCutContinuity.h',
             'with_dx12/dx11_with_dx12_sc.cpp','with_dx12/dx9_with_dx12.cpp',
             'dlssnr/amd/FgChildPresenter.h','dlssnr/amd/VulkanPresentExperimental.cpp']
    before = {path: (base/path).read_bytes() for path in paths}
    present = before[paths[0]].decode()
    native = before[paths[2]].decode()
    swap = present[present.index('inline bool Render('):present.index('inline bool RenderResource(')]
    start = native.index('        auto quality=xefg::GuideQuality::Ready;')
    sections = {
        'GUIDES': guide_export_types(present) + block(present, 'struct Guides\n') + ';',
        'UPDATE': block(present, '    void UpdateGuideSafety('),
        'EXPORT': swap[swap.index('            guides->reset = context->lastReset;'):
                       swap.index('            if (context->lastMfgEligible)')],
        'QUALITY': native[start:native.index('        const xefg::SourceFrame current', start)],
        'DX11_RESET': re.search(r'const bool interpolationReset = ([^;]+;)',before[paths[4]].decode()).group(1),
        'DX9_RESET': re.search(r'fg->SetReset\(([^;]+)\);',before[paths[5]].decode()).group(1)+';',
        'CHILD_RESET': re.search(r'constants.resetHistory = ([^;]+;)',before[paths[6]].decode()).group(1),
        'VULKAN_RESET': re.search(r'constants.resetHistory = ([^;]+;)',before[paths[7]].decode()).group(1),
    }
    from f5_auto_ffx_fixture import render
    unit = render(SOURCE, present, requested=False)
    for name, section in sections.items():
        unit = unit.replace('// @'+name+'@', section)
    cpp, exe = out/'confidence.cpp', out/'confidence'
    cpp.write_text(unit)
    command = ['c++', '-include', str(root/'tests/host_progress_boundary_stub.h'), '-std=c++20', '-O1', '-g', '-Wall', '-Wextra', '-Werror',
               '-fsanitize=undefined', '-fno-sanitize-recover=all', '-pthread',
               '-I'+str(base), str(cpp), '-o', str(exe)]
    compile_result = subprocess.run(command, capture_output=True, text=True)
    (out/'compile.log').write_text(compile_result.stdout+compile_result.stderr)
    records = []
    if compile_result.returncode:
        print(compile_result.stderr)
    else:
        for case in CASES:
            run = subprocess.run([exe, case], capture_output=True, text=True, timeout=15)
            output = run.stdout+run.stderr
            (out/(case+'.log')).write_text(output)
            records.append(dict(case=case, exit_code=run.returncode, output=output))
            print(case, 'exit='+str(run.returncode), output.strip())
    report = dict(passed=compile_result.returncode == 0 and len(records) == len(CASES)
                         and all(row['exit_code'] == 0 for row in records),
                  compile_exit_code=compile_result.returncode, compile_command=command,
                  cases=records, source_sha256={path: hashlib.sha256(data).hexdigest() for path,data in before.items()},
                  source_unchanged=all((base/path).read_bytes()==data for path,data in before.items()),
                  gpu_executed=False, sdk_executed=False, windows_executed=False, scope=__doc__)
    (out/'results.json').write_text(json.dumps(report, indent=2)+'\n')
    return 0 if report['passed'] and report['source_unchanged'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
