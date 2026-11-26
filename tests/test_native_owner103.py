#!/usr/bin/env python3
"""Run production owner adapter against COM identity and concurrent caller doubles."""
import argparse,hashlib,json,subprocess
from pathlib import Path
p=argparse.ArgumentParser();p.add_argument('--out',required=True,type=Path);a=p.parse_args()
root=Path(__file__).resolve().parents[1];out=a.out.resolve();out.mkdir(parents=True,exist_ok=True)
path=root/'OptiScaler/framegen/lifecycle/FrameLifecycleDx12.h';source=path.read_text()
cpp=out/'native-owner.cpp';exe=out/'native-owner'
flags=(root/'OptiScaler/hooks/FG_Hooks.h').read_text()
declarations='\n'.join(line for line in flags.splitlines() if 'inline static' in line and '_skipResize' in line)
cpp.write_text('#include "tests/frame_lifecycle_dx12_fake.h"\n#include <thread>\nstruct NativeResizeFlags {\n'+declarations+'\n};\n'+
               source[source.index('namespace FrameLifecycle::Dx12'):]+ '\n'+
               (root/'tests/native_owner103.cpp.inc').read_text())
results=[]
for index,cmd in enumerate((['g++','-std=c++20','-Wall','-Wextra','-Werror','-pthread','-I'+str(root),'-I'+str(root/'OptiScaler'),str(cpp),'-o',str(exe)],[str(exe)])):
    r=subprocess.run(cmd,cwd=root,text=True,capture_output=True,timeout=30)
    (out/f'{index}.log').write_text(r.stdout+r.stderr);print(r.stdout+r.stderr,end='')
    results.append(dict(command=cmd,exit_code=r.returncode))
    if r.returncode:break
(out/'results.json').write_text(json.dumps(dict(passed=len(results)==2 and not results[-1]['exit_code'],
    production_sha256=hashlib.sha256(path.read_bytes()).hexdigest(),results=results,
    scope='Production C++ owner scopes; COM and Win32 identity doubles. No Windows or GPU execution.'),indent=2)+'\n')
raise SystemExit(results[-1]['exit_code'])
