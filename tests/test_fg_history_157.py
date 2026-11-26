#!/usr/bin/env python3
"""Execute real FG reset expressions with the real guide safety gate; CPU only."""
import argparse
import hashlib
import json
from test_custom_fg_runtime import block
import re
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out', required=True, type=Path)
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=False)
    paths = {
        'dx9': 'OptiScaler/with_dx12/dx9_with_dx12.cpp',
        'dx11': 'OptiScaler/with_dx12/dx11_with_dx12_sc.cpp',
        'dx12': 'OptiScaler/menu/menu_overlay_dx.cpp',
        'export': 'OptiScaler/dlssnr/amd/PresentExperimental.h',
        'gl': 'OptiScaler/dlssnr/amd/FgChildPresenter.h',
        'vk': 'OptiScaler/dlssnr/amd/VulkanPresentExperimental.cpp',
    }
    source = {key: (ROOT / path).read_text() for key, path in paths.items()}
    statements = {
        'dx9': re.search(r'fg->SetReset\([^;]+;', source['dx9']).group(),
        'dx11': re.search(r'_fg->SetReset\([^;]+;', source['dx11']).group(),
        'dx12': re.search(r'(?:providerResetRequested = guides\.[^;]+;\s*fg->SetReset\([^;]+;|fg->SetReset\(guides\.(?:reset|ResetForNativeFg)[^;]+;)', source['dx12']).group(),
        'dx12_cut': re.search(r'(?:providerResetRequested = cutOwner->PrepareFinalImageReset[^;]+;\s*fg->SetReset\([^;]+;|fg->SetReset\(cutOwner->PrepareFinalImageReset[^;]+;)', source['dx12']).group(),
        'gl': re.search(r'constants.resetHistory = [^;]+;', source['gl']).group(),
        'vk': re.search(r'constants.resetHistory = [^;]+;', source['vk']).group(),
    }
    bridge_policy = re.search(r'const bool interpolationReset = [^;]+;', source['dx11'])
    if bridge_policy:
        statements['dx11'] = bridge_policy.group() + '\n' + statements['dx11']
    # Actual export assignment, not a separately reimplemented boolean policy.
    export = source['export'][source['export'].index('inline bool RenderResource('):]
    export_reset = re.search(r'guides->reset = [^;]+;', export).group()
    unit = r'''
#include <cstdio>
#include <optional>
#include "dlssnr/amd/LegacyGuideSafety.h"
#include "framegen/xefg/XeFGCutContinuity.h"
using namespace AmdPresentExperimental::LegacyGuideSafety;
struct Guides {bool reset=false,lowConfidence=false,cut=false,bridgeReset=true,f5QualityResume=false,f5LocalConfidence=false;
 // @NATIVE_RESET@
};
namespace Dx11DepthCrossing {bool host=false;bool BridgeHost(){return host;}}
struct Key {int ringIndex=2;};
using Source=xefg::SourceFrame;
struct Sink {
 bool reset=false,cut=false; int calls=0,index=-1;
 void SetReset(bool v,int i=-1){reset=v;index=i;++calls;}
 bool PrepareFinalImageReset(Key,Source source,bool){
  xefg::CutContinuity continuity;
  source.sourceSequence=continuity.Begin(11,7,source.source);
  const xefg::SceneCutEvidence evidence=cut?xefg::SceneCutEvidence{source.source,source.guideEpoch,source.submitSerial}:
                                       xefg::SceneCutEvidence{};
  return continuity.Prepare({7,1,2,1},source,evidence);
 }
};
int failures=0,checks=0;
void check(bool v,const char* route,int frame){++checks;if(!v){++failures;std::printf("FAIL %s frame=%d\n",route,frame);}}
bool run(int route,Guides guides,bool exactCut=false){
 Sink sink;sink.cut=exactCut;auto*fg=&sink;auto*_fg=&sink;auto*cutOwner=&sink;
 std::optional<Key> cutKey{Key{}};Source current{11,{22,33},44,1,1,0,
  guides.lowConfidence?xefg::GuideQuality::Unreliable:xefg::GuideQuality::Ready};
 bool lowConfidence=guides.lowConfidence,resetOnResume=false,historyReset=false,providerResetRequested=false;float elapsed=16;
 struct {bool resetHistory=false;}constants;
 switch(route){
 // @ROUTES@
 }
 if(route<4)check(sink.calls==1,"one-reset-tag",route);
 if(route==3)check(sink.index==2,"correct-ring",route);
 return route<4?sink.reset:constants.resetHistory;
}
int main(){
 Gate gate;constexpr bool eligible[6]={false,true,false,false,true,true};
 constexpr bool reset[6]={true,true,true,true,true,false};
 constexpr bool hostReset[6]={true,true,false,false,false,false};
 const char* names[]={"dx9","dx11","dx12","dx12-cut","gl","vk"};
 for(unsigned i=0;i<6;++i){
  Sample sample;sample.frame={{7,1},1,i+1,100,100};sample.flowValid=true;sample.counters.pixels=10000;
  if(i==2)sample.counters.weakEvidence=sample.counters.rejected=sample.counters.unreliable=1500;
  check(gate.Publish(sample,{11,i+1},{11,i+1}),"publish",i);
  const auto d=gate.Evaluate(sample.frame);
  check(d.eligible==eligible[i] && d.resetHistory==reset[i],"gate-fixture",i);
  // Current completed source, valid textures; interpolation safety is separate.
  Guides g{d.resetHistory,!d.eligible,false,d.continuityReset};
  // Unclassified/FFX guides retain their existing quality-reset contract.
  for(int route=0;route<6;++route)check(run(route,g,d.resetHistory)==reset[i],names[route],i);
  Dx11DepthCrossing::host=true;
  check(run(1,g,d.resetHistory)==hostReset[i],"dx11-host-continuity",i);
  Dx11DepthCrossing::host=false;
 }
 check(run(3,{false,false,false},true),"exact-cut-preserved",0);
 check(!run(3,{false,false,false},false),"stable-no-extra-reset",0);
 for(int route=0;route<6;++route)check(run(route,{false,true,false},false),"confidence-does-not-depend-on-cut",route);
 Dx11DepthCrossing::host=true;
 check(!run(1,{false,true,false,false}),"host-soft-confidence-keeps-history",0);
 check(run(1,{true,true,false,true}),"host-hard-reset-retained",0);
 Dx11DepthCrossing::host=false;
 struct Context{bool lastMfgEligible=false,lastReset=true;}c;auto*context=&c;Guides g;auto*guides=&g;
 // @EXPORT@
 check(g.reset,"resource-export-retains-cut",0);
 std::printf("%d checks, %d failures; CPU reset contract, no FG provider/GPU executed\n",checks,failures);
 return failures?1:0;
}
'''
    unit = unit.replace('// @NATIVE_RESET@', block(source['export'], '    bool ResetForNativeFg() const'))
    routes = '\n'.join(f'case {i}: {{ {statement} break; }}' for i, statement in enumerate(statements.values()))
    unit = unit.replace('// @ROUTES@', routes).replace('// @EXPORT@', export_reset)
    cpp = args.out / 'history.cpp'
    cpp.write_text(unit)
    binary = args.out / 'history'
    command = ['c++', '-std=c++20', '-O1', '-g', '-fsanitize=undefined', '-fno-sanitize-recover=all',
               '-I' + str(ROOT / 'OptiScaler'), str(cpp), '-o', str(binary)]
    build = subprocess.run(command, capture_output=True, text=True)
    (args.out / 'compile.log').write_text(build.stdout + build.stderr)
    run = subprocess.run([str(binary)], capture_output=True, text=True) if build.returncode == 0 else build
    (args.out / 'run.log').write_text(run.stdout + run.stderr)
    report = dict(passed=build.returncode == 0 and run.returncode == 0, command=command,
                  source_sha256={paths[k]: hashlib.sha256(v.encode()).hexdigest() for k, v in source.items()},
                  statements=statements, export=export_reset, gpu_executed=False, provider_executed=False,
                  scope='Actual reset statements and shared gate; GPU resources and full presenter bodies not executed.')
    (args.out / 'results.json').write_text(json.dumps(report, indent=2) + '\n')
    print(run.stdout + run.stderr)
    return 0 if report['passed'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
