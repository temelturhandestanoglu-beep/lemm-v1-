#!/usr/bin/env python3
import argparse,json,subprocess
from pathlib import Path
p=argparse.ArgumentParser();p.add_argument('--out',required=True,type=Path);a=p.parse_args()
a.out.mkdir(parents=True,exist_ok=True)
root=Path(__file__).resolve().parents[1]
production=(root/'OptiScaler/framegen/lifecycle/FrameLifecycleDx12.h').read_text()
body=production[production.index('namespace FrameLifecycle::Dx12'):]
cpp=a.out.resolve()/'native.cpp';exe=cpp.with_suffix('')
cpp.write_text('#include "tests/frame_lifecycle_dx12_fake.h"\n'+body+'\n'+(root/'tests/frame_lifecycle_dx12_test.inc').read_text())
commands=[['g++','-std=c++20','-Wall','-Wextra','-Werror','-pthread','-I'+str(root),'-I'+str(root/'OptiScaler'),str(cpp),'-o',str(exe)],[str(exe)]]
results=[]
for n,cmd in enumerate(commands):
    r=subprocess.run(cmd,cwd=root,capture_output=True,text=True)
    (a.out/f'{n}.log').write_text(r.stdout+r.stderr);print(r.stdout+r.stderr,end='')
    results.append({'command':cmd,'exit_code':r.returncode})
    if r.returncode:break
(a.out/'results.json').write_text(json.dumps({'passed':len(results)==2 and all(r['exit_code']==0 for r in results),'scope':'CPU production native-body with D3D12 interface doubles; no physical GPU','results':results},indent=2)+'\n')
raise SystemExit(results[-1]['exit_code'])
