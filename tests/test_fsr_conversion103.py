#!/usr/bin/env python3
"""Actual FSR conversion/receipt and graphics restoration; native API doubles."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess

p=argparse.ArgumentParser()
p.add_argument('--out',required=True,type=Path)
p.add_argument('--source-ref')
a=p.parse_args()
root=Path(__file__).resolve().parents[1]
a.out.mkdir(parents=True,exist_ok=True)
path='OptiScaler/framegen/ffx/FSRFG_Dx12.cpp'
source=subprocess.check_output(['git','show',a.source_ref+':'+path],cwd=root,text=True) if a.source_ref else (root/path).read_text()
def block(text,signature):
    start=text.index(signature);end=text.index('{',start)+1;depth=1
    while depth:
        depth+=(text[end]=='{')-(text[end]=='}');end+=1
    return text[start:end]
method=block(source,'bool FSRFG_Dx12::HudlessFormatTransfer(')
scope=block(source,'class ScopedFsrConversion103')+';' if 'class ScopedFsrConversion103' in source else ''
resource=block((root/'OptiScaler/framegen/IFGFeature_Dx12.h').read_text(),'struct Dx12Resource')+';'
unit=(root/'tests/fsr_conversion103.cpp.in').read_text().replace('@SCOPE@',scope).replace('@METHOD@',method).replace('@RESOURCE@',resource)
cpp=a.out/'actual-fsr-conversion.cpp';exe=a.out/'actual-fsr-conversion';cpp.write_text(unit)
commands=[('compile',['g++','-std=c++20','-O1','-g','-Wall','-Wextra','-Werror','-Wno-unused-parameter',
    '-fsanitize=address,undefined','-fno-sanitize-recover=all','-I'+str(root/'OptiScaler'),str(cpp),'-o',str(exe)])]
cases=['success','owned-ui','unknown','pin-failure','compute-list','predication','dispatch-failure',
       'admission-failure','allocation-failure','rotated-output','state-failure']
commands += [(case,[str(exe),case]) for case in cases]
results=[]
for name,command in commands:
    result=subprocess.run(command,cwd=root,text=True,capture_output=True,timeout=40,env=dict(os.environ,ASAN_OPTIONS='detect_leaks=0'))
    (a.out/(name+'.log')).write_text(result.stdout+result.stderr)
    print(name,result.returncode,result.stdout+result.stderr,flush=True)
    results.append(dict(name=name,command=command,exit_code=result.returncode))
    if name=='compile' and result.returncode:break
passed=len(results)==len(commands) and all(row['exit_code']==0 for row in results)
(a.out/'results.json').write_text(json.dumps(dict(passed=passed,cases=len(cases),source_sha256=hashlib.sha256(source.encode()).hexdigest(),
    scope='Actual FSR conversion, receipt, GraphicsTracker/Restore policy; native/FT/use admission are API doubles. No physical GPU.',
    results=results),indent=2)+'\n')
raise SystemExit(not passed)
