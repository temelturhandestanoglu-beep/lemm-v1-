"""Exercise actual NR caller, settings construction, and F5 tuning statements.
Platform calls are omitted; NR/FG enable transitions are the behavior under test.
"""
from pathlib import Path
import re
import subprocess
import tempfile
root=Path(__file__).resolve().parents[1]
present=(root/'OptiScaler/dlssnr/amd/PresentExperimental.h').read_text()
flow=(root/'OptiScaler/dlssnr/amd/F5LegacyFlow.cpp').read_text()
header=(root/'OptiScaler/dlssnr/amd/F5LegacyFlow.h').read_text()
settings=re.search(r'struct Settings \{.*?\};',header,re.S)[0]
signature=re.search(r'GuideFrame PrepareGuides\([^)]*\)',present,re.S)[0]
construct=re.search(r'const F5LegacyFlow::Settings flowSettings\s*\{.*?\};',present,re.S)[0]
call=re.search(r'const auto preparedGuides = PrepareGuides\([^;]+;',present)[0]
a=flow.index('    auto& tuning=flow_.Tuning();');b=flow.index('    auto& mask=',a)
tuning=flow[a:b]
source=r'''
#include <cassert>
#include <cstdio>
using ID3D12Resource=int;
using UINT=unsigned;
namespace DlssNr::LegacyFrame {using SourceStamp=int;}
struct F5LegacyFlow {SETTINGS};
struct Opt {bool value_or_default()const{return true;}};
struct Config {Opt LegacyFlowCamera,LegacyFlowEdges,LegacyFlowStillHud,LegacyFlowBackground,NrExposureGuard;};
struct Tuning {bool cameraPrior=false,lookWeights=false,depthMatching=false,transientCutGuard=false;int stillFrames=0;};
struct Flow {::Tuning value;auto& Tuning(){return value;}};
struct Probe {
 using GuideFrame=bool;Config storage;Config* config=&storage;Flow flow_;
 bool Apply(const F5LegacyFlow::Settings& settings){TUNING return flow_.value.transientCutGuard;}
 SIGNATURE { CONSTRUCT return Apply(flowSettings); }
 bool Frame(bool neural){ID3D12Resource* realDepth=nullptr;DlssNr::LegacyFrame::SourceStamp source=0;
 const bool upscaleLayout=false;struct{UINT renderWidth=0,renderHeight=0;}upscaleSource;
 CALL return preparedGuides;}
};
int main(){Probe p;
 if(p.Frame(false)){puts("FAIL: NR-disabled FG-only route enables transient guard");return 1;}
 assert(p.Frame(true));assert(!p.Frame(false));assert(p.Frame(true));
 puts("PASS: actual Frame -> PrepareGuides settings -> F5 tuning, NR off/on/off/on");
}
'''
for key,value in [('SETTINGS',settings),('TUNING',tuning),('SIGNATURE',signature),('CONSTRUCT',construct),('CALL',call)]:
    source=source.replace(key,value)
with tempfile.TemporaryDirectory() as directory:
    p=Path(directory);(p/'route.cpp').write_text(source)
    subprocess.run(['g++','-std=c++20','-O2',str(p/'route.cpp'),'-o',str(p/'route')],check=True)
    subprocess.run([str(p/'route')],check=True)
