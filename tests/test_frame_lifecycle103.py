#!/usr/bin/env python3
"""Exercise the shared production lifecycle contract, without a fake GPU claim."""
import argparse
import json
from pathlib import Path
import subprocess

p=argparse.ArgumentParser()
p.add_argument('--out',required=True,type=Path)
a=p.parse_args()
a.out.mkdir(parents=True,exist_ok=True)
repo=Path(__file__).resolve().parents[1]
binary=a.out.resolve()/'frame-lifecycle103'
commands=[['g++','-std=c++20','-Wall','-Wextra','-Werror','-pthread','-I'+str(repo),str(repo/'tests/frame_lifecycle103.cpp'),'-o',str(binary)],[str(binary)]]
results=[]
for i,cmd in enumerate(commands):
    run=subprocess.run(cmd,cwd=repo,capture_output=True,text=True)
    (a.out/f'{i}.log').write_text(run.stdout+run.stderr)
    results.append({'command':cmd,'exit_code':run.returncode})
    print(run.stdout+run.stderr,end='')
    if run.returncode:break
(a.out/'results.json').write_text(json.dumps({'passed':all(x['exit_code']==0 for x in results) and len(results)==2,'scope':'CPU production contract; no GPU execution','results':results},indent=2)+'\n')
raise SystemExit(results[-1]['exit_code'])
