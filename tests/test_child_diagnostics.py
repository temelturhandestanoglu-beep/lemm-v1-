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
       'GL':'OptiScaler/dlssnr/amd/FgChildPresenter.h',
       'VK':'OptiScaler/dlssnr/amd/VulkanPresentExperimental.cpp'}
sources={key:(root/path).read_text() for key,path in paths.items()}

def method(text,name):
    start=text.index('    '+name+'(')
    opening=text.index('{',start);depth=0
    for index in range(opening,len(text)):
        if text[index]=='{':depth+=1
        elif text[index]=='}':
            depth-=1
            if not depth:return text[start:index+1]
    raise RuntimeError('unterminated method '+name)

unit=(root/'tests/child_diagnostics_fixture.cpp.in').read_text()
unit=unit.replace('@SETTINGS@',re.sub(r'^#(?:include|pragma)[^\n]*\n','',sources['SETTINGS'],flags=re.M))
unit=unit.replace('@DIAGNOSTICS_FIELD@','AmdPresentExperimental::ChildFgDiagnostics diagnostics;' if 'struct ChildFgDiagnostics' in sources['SETTINGS'] else '')
for route in ['GL','VK']:
    presenter=sources[route][sources[route].index('struct FgPresenter'):]
    for token,name in [('CREATE','bool Create'),('PRESENT','bool Present'),('PAUSE','void Pause'),('RELEASE','void Release')]:
        unit=unit.replace('@'+route+'_'+token+'@',method(presenter,name))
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
