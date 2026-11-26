#!/usr/bin/env python3
"""Actual SL adapter + native D3D12 receipt lifetime; CPU interfaces, not physical GPU."""
import argparse,hashlib,json,subprocess
from pathlib import Path
root=Path(__file__).resolve().parents[1]
p=argparse.ArgumentParser(description=__doc__);p.add_argument('--out',required=True,type=Path);a=p.parse_args()
out=a.out.resolve();out.mkdir(parents=True,exist_ok=True)
source=(root/'OptiScaler/inputs/FG/Streamline_Inputs.cpp').read_text();body=source[source.index('struct Sl_Inputs::ModernState'):]
cpp=out/'sl-native.cpp';cpp.write_text('#include "tests/xefg_streamline_input_140_runtime.h"\n'+body+'\n'+(root/'tests/sl_native103.cpp.in').read_text());exe=out/'sl-native'
command=['g++','-std=c++20','-O2','-Wall','-Wextra','-Werror','-pthread','-I'+str(root/'tests/sl_native103_shims'),'-I'+str(root),'-I'+str(root/'OptiScaler'),str(cpp),'-o',str(exe)]
build=subprocess.run(command,capture_output=True,text=True);(out/'build.log').write_text(build.stdout+build.stderr)
print(build.stdout+build.stderr,end='');records=[]
if build.returncode==0:
 for case in ['only-now-submission-retains-source','only-now-reset-after-submit','only-now-reset-before-submit','only-now-wrong-queue','device-removed-cannot-complete','borrowed-consumer-fence','failed-native-present-retains','generation-change-rejects-input','upstream-correlation-and-qpc','missing-boundary-clears-diagnostics','only-now-320-recordings','borrowed-old-swapgen-retires','acknowledged-context-retire','present-release-outside-lock','context-release-outside-lock','bounded-pending-admission','failed-sdk-tag-retains-source']:
  r=subprocess.run([str(exe),case],capture_output=True,text=True,timeout=20)
  (out/(case+'.log')).write_text(r.stdout+r.stderr);print(r.stdout+r.stderr,end='');records.append({'case':case,'exit':r.returncode,'passed':r.returncode==0})
passed=build.returncode==0 and len(records)==17 and all(r['passed'] for r in records)
(out/'results.json').write_text(json.dumps({'passed':passed,'cases':records,'build_exit':build.returncode,'compile_command':command,'physical_gpu':False,'windows_execution':False,'scope':'Production modern collector, shared FrameBundle, native queue/fence and retention bodies. Fake OS/GPU/SDK boundary; actual completion advanced explicitly.','production_sha256':{p:hashlib.sha256((root/p).read_bytes()).hexdigest() for p in ['OptiScaler/inputs/FG/Streamline_Inputs.cpp','OptiScaler/framegen/lifecycle/FrameLifecycleDx12.h','OptiScaler/framegen/lifecycle/FrameBundle.h']}},indent=2)+'\n')
raise SystemExit(0 if passed else 1)
