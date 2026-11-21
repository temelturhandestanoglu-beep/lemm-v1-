#!/usr/bin/env python3
"""Exercise real presenter function bodies with controlled SDK/Windows/D3D12 returns.
This is a portable CPU regression gate, not a Windows process, GPU or game test.
"""
from pathlib import Path
import argparse, hashlib, json, re, subprocess

parser=argparse.ArgumentParser();parser.add_argument('--out',type=Path,required=True)
args=parser.parse_args();args.out.mkdir(parents=True,exist_ok=True)
root=Path(__file__).resolve().parents[1]
paths={'SETTINGS':'OptiScaler/dlssnr/amd/ChildFgSettings.h',
       'XELL':'OptiScaler/low_latency/input/input_xell.cpp',
       'GL':'OptiScaler/dlssnr/amd/FgChildPresenter.h',
       'VK':'OptiScaler/dlssnr/amd/VulkanPresentExperimental.cpp'}
sources={key:(root/path).read_text() for key,path in paths.items()}

import sys
sys.dont_write_bytecode = True
from child_presenter_fixture import render
unit=render(root,sources)
cpp=args.out/'child-diagnostics.cpp';binary=args.out/'child-diagnostics';cpp.write_text(unit)
records=[]
for label,command in [('compile',['c++','-std=c++20','-O1','-g','-fsanitize=undefined','-I'+str(root/'OptiScaler'),str(cpp),'-o',str(binary)]),('run',[str(binary)])]:
    result=subprocess.run(command,capture_output=True,text=True)
    log=result.stdout+result.stderr;(args.out/(label+'.log')).write_text(log)
    record={'name':label,'exit_code':result.returncode};records.append(record)
    match=re.search(r'PASS (\d+) production presenter scenarios; (\d+) assertions',log)
    if match:record.update(scenarios=int(match[1]),assertions=int(match[2]))
    print(label,result.returncode,log[-4000:])
    if result.returncode:break
(args.out/'results.json').write_text(json.dumps({'sources':{paths[key]:hashlib.sha256(value.encode()).hexdigest() for key,value in sources.items()},'commands':records,'windows_gpu_tested':False},indent=2)+'\n')
raise SystemExit(any(record['exit_code'] for record in records))
