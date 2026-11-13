#!/usr/bin/env python3
"""Compile real portable helpers and the exact STALL body with host-only OS stubs."""
import argparse,hashlib,json,subprocess
from pathlib import Path
p=argparse.ArgumentParser();p.add_argument('--out',type=Path,required=True);a=p.parse_args()
a.out.mkdir(parents=True,exist_ok=True)
root=Path(__file__).resolve().parents[1]
stall=(root/'OptiScaler/menu/LemmylevniStall.h').read_text()
body=stall[stall.index('namespace Lemmylevni::Stall'):]
fixture=(root/'tests/stall_snapshot.cpp.in').read_text().replace('@STALL_BODY@',body)
(a.out/'stall_snapshot.cpp').write_text(fixture)
results=[]
for name,source in [('nr_frame_diagnostics',root/'tests/nr_frame_diagnostics.cpp'),('stall_snapshot',a.out/'stall_snapshot.cpp')]:
    binary=a.out/name
    commands=[['c++','-std=c++20','-O1','-g','-Wall','-Wextra','-Werror','-fsanitize=undefined','-pthread','-I'+str(root/'OptiScaler'),str(source),'-o',str(binary)],[str(binary),*([str(a.out/"frame-logs")] if name=="nr_frame_diagnostics" else [])]]
    for stage,cmd in zip(('compile','run'),commands):
        r=subprocess.run(cmd,capture_output=True,text=True)
        (a.out/f'{name}_{stage}.log').write_text(r.stdout+r.stderr)
        results.append({'name':name+'_'+stage,'command':cmd,'exit_code':r.returncode})
        print(name,stage,r.returncode,r.stdout+r.stderr)
        if r.returncode:break
    if r.returncode:break
sources=['OptiScaler/diagnostics/NrFrameDiagnostics.h','OptiScaler/diagnostics/TrySnapshot.h',
         'OptiScaler/dlssnr/amd/RetainedQueue.h','OptiScaler/menu/LemmylevniStall.h',
         'OptiScaler/dlssnr/amd/AmdBridge.cpp','tests/nr_frame_diagnostics.cpp',
         'tests/stall_snapshot.cpp.in','tests/test_nr_frame_diagnostics.py']
report={'commands':results,'sources':{name:hashlib.sha256((root/name).read_bytes()).hexdigest() for name in sources},
        'portable_cpu_tested':True,'amd_bridge_compiled':False,'windows_executed':False,'gpu_executed':False}
(a.out/'results.json').write_text(json.dumps(report,indent=2)+'\n')
raise SystemExit(any(r['exit_code'] for r in results))
