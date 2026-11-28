#!/usr/bin/env python3
"""Execute production bridge trace/native argument/metadata sections at API boundaries."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess
from test_custom_fg_runtime import block
ROOT=Path(__file__).resolve().parents[1]
p=argparse.ArgumentParser(description=__doc__);p.add_argument('--out',type=Path,required=True);a=p.parse_args()
a.out.mkdir(parents=True,exist_ok=False)
source=(ROOT/'OptiScaler/with_dx12/dx11_with_dx12_sc.cpp').read_text()
begin=source.index('    namespace Drop = ')
end=source.index('    // Lemmylevni: each of these',begin)
render=source.index('            const bool preferNativeGuides')
render_end=source.index('            AmdPresentExperimental::LegacyFsr::PendingSource = {};',render)
constants=source.index('            FG_Constants constants {};')
constants_end=source.index('            if (usable ||',constants)
sections=dict(TRACE_BEGIN=source[begin:end],RENDER_CALL=source[render:render_end],
              GUIDE_TRACE=block(source[render_end:],'            if (traceEnabled)'),
              CONSTANTS=source[constants:constants_end],
              TAGS='\n'.join(re.search(pattern,source[constants:]).group() for pattern in [
                  r'_fg->SetCameraValues\([^;]+;',r'_fg->SetMVScale\([^;]+;',r'_fg->SetInterpolationRect\([^;]+;',
                  r'resource.width = [^;]+;',r'resource.height = [^;]+;']))
template=Path(__file__).with_name('bridge_trace_162.cpp.in').read_text()
mutations={
 'production':None,
 'native-anr-optout':('!dlssg && State::Instance().activeFgOutput == FGOutput::XeFG &&','true &&'),
 'neural-forced':('settings, &guides, neural, true,','settings, &guides, true, true,'),
 'stale-nr':('latest.cpuStartNs >= traceStartNs','true'),
 'positive-receipt':('result == S_OK && failure == Drop::Failure::None','result >= S_OK && failure == Drop::Failure::None'),
 'scaled-vectors':('_fg->SetMVScale(1.0f, 1.0f);','_fg->SetMVScale(2.0f, 2.0f);'),
 'guide-as-display':('guides.outputWidth ? guides.outputWidth : guides.width','guides.width'),
 'daniel-as-anr':('? Drop::Provider::Daniel : Drop::Provider::ANR','? Drop::Provider::ANR : Drop::Provider::ANR'),
}
cases=[]
for name,mutation in mutations.items():
 directory=a.out/name;directory.mkdir();unit=template
 for key,text in sections.items():unit=unit.replace('// @'+key+'@',text)
 if mutation:
  old,new=mutation
  if unit.count(old)!=1:raise RuntimeError('Mutation not unique: '+name)
  unit=unit.replace(old,new)
 cpp=directory/'bridge.cpp';cpp.write_text(unit);binary=directory/'bridge'
 command=['c++','-include',str(ROOT/'tests/host_progress_boundary_stub.h'),'-std=c++20','-O1','-g','-pthread','-fsanitize=undefined','-fno-sanitize-recover=all','-I'+str(ROOT/'OptiScaler'),str(cpp),'-o',str(binary)]
 build=subprocess.run(command,capture_output=True,text=True);(directory/'compile.log').write_text(build.stdout+build.stderr)
 run=subprocess.run([str(binary)],capture_output=True,text=True) if build.returncode==0 else None
 output='' if run is None else run.stdout+run.stderr;(directory/'run.log').write_text(output)
 passed=build.returncode==0 and run is not None and (run.returncode==0 if mutation is None else run.returncode!=0 and 'Assertion' in output)
 cases.append(dict(name=name,passed=passed,command=command,compile_exit=build.returncode,run_exit=None if run is None else run.returncode))
 print(name,'PASS' if passed else 'FAIL')
 if not passed:print(build.stdout+build.stderr+output)
report=dict(passed=all(x['passed'] for x in cases),cases=cases,source_sha256=hashlib.sha256(source.encode()).hexdigest(),
 source_unchanged=source==(ROOT/'OptiScaler/with_dx12/dx11_with_dx12_sc.cpp').read_text(),
 gpu_executed=False,provider_executed=False,scope='Production trace, native request and guide metadata statements; D3D/provider boundaries controlled; not full Present/game execution.')
(a.out/'results.json').write_text(json.dumps(report,indent=2)+'\n')
raise SystemExit(0 if report['passed'] and report['source_unchanged'] else 1)
