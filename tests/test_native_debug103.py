#!/usr/bin/env python3
"""Native debug integration: production callback copy and exact Present input; CPU API boundary."""
import argparse,hashlib,json,subprocess
from pathlib import Path
root=Path(__file__).resolve().parents[1]
p=argparse.ArgumentParser(description=__doc__);p.add_argument('--out',type=Path,required=True);a=p.parse_args()
out=a.out.resolve();out.mkdir(parents=True,exist_ok=False)
source=(root/'OptiScaler/inputs/FG/Streamline_Inputs.cpp').read_text();body=source[source.index('struct Sl_Inputs::ModernState'):]
fixture=(root/'tests/sl_native103.cpp.in').read_text().split('int main(')[0]
fixture=fixture.replace('c.mvecScale={1,1};','c.motionVectors3D=sl::eFalse;c.mvecScale={1,1};')
cpp=out/'native-debug.cpp';cpp.write_text('#include "tests/xefg_streamline_input_140_runtime.h"\n'+body+'\n'+fixture+'\n'+(root/'tests/native_debug103.cpp.in').read_text())
exe=out/'native-debug';command=['g++','-std=c++20','-O1','-Wall','-Wextra','-Werror','-Wno-dangling-pointer','-fsanitize=undefined','-fno-sanitize-recover=all','-pthread','-I'+str(root/'tests/sl_native103_shims'),'-I'+str(root),'-I'+str(root/'OptiScaler'),str(cpp),'-o',str(exe)]
build=subprocess.run(command,text=True,capture_output=True);(out/'build.log').write_text(build.stdout+build.stderr)
print(build.stdout+build.stderr,end='');results=[]
if build.returncode==0:
 for name in ['only-now-copy-before-game-reuse','only-now-destination-retained-to-fence','reset-before-submit-hides-capture','reset-after-submit-keeps-exact-capture','wrong-queue-hides-capture','debug-only-with-fg-disabled','unknown-3d-is-not-2d-motion','native-crop-scale-and-reset','packed-depth-no-unproved-plane-copy','new-boundary-never-reuses-old-frame','sdk-transaction-owner-draws','no-present-owner-no-draw','capture-exact-recording-required','slot-not-reused-before-consumer-fence','only-now-nondirect-list-not-mutated','failed-signal-quarantines-slot']:
  result=subprocess.run([str(exe),name],capture_output=True,text=True,timeout=20)
  (out/(name+'.log')).write_text(result.stdout+result.stderr);print(result.stdout+result.stderr,end='')
  results.append(dict(case=name,exit=result.returncode,passed=result.returncode==0))
passed=build.returncode==0 and len(results)==16 and all(r['passed'] for r in results)
(out/'results.json').write_text(json.dumps(dict(passed=passed,build_exit=build.returncode,command=command,cases=results,
 physical_gpu=False,native_windows_execution=False,production_capture=True,
 source_sha256=hashlib.sha256(source.encode()).hexdigest()),indent=2)+'\n')
raise SystemExit(0 if passed else 1)
