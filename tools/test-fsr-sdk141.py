#!/usr/bin/env python3
"""Exercise real FSR descriptor/recording code with a CPU SDK-boundary spy.

No AMD DLL, GPU, or game executes in this test. The vendor headers are real.
"""
from pathlib import Path
import argparse, hashlib, json, os, subprocess, sys

parser=argparse.ArgumentParser(description=__doc__)
parser.add_argument('--sanitize', action='store_true')
parser.add_argument('--context', action='store_true', help='Exercise SDK context creation and retirement')
parser.add_argument('--out', type=Path)
args=parser.parse_args()
root=Path(__file__).resolve().parents[1]
out=(args.out or root/'evidence/fsr-sdk').resolve()
out.mkdir(parents=True,exist_ok=True)
tag=('context-' if args.context else '')+('asan' if args.sanitize else 'normal')
binary=out/f'sdk-tests-{tag}'
binary.unlink(missing_ok=True)
sources=[root/'OptiScaler/upscalers/legacy_fsr'/f'{name}.cpp'
         for name in (['sdk_context141'] if args.context else ['policy','native_guard','sdk_dispatch141'])]
sources.append(root/'tests/legacy_fsr'/('sdk_context141_tests.cpp' if args.context else 'sdk_dispatch141_tests.cpp'))
cmd=['g++','-std=c++20','-Wall','-Wextra','-Wpedantic','-Werror',
     '-Wno-misleading-indentation','-I'+str(root/'OptiScaler'),'-D__declspec(x)=']
if args.sanitize:cmd+=['-fsanitize=address,undefined','-fno-omit-frame-pointer','-g']
cmd += [str(p) for p in sources]+['-o',str(binary)]
env=os.environ.copy()
if args.sanitize:env['ASAN_OPTIONS']='detect_leaks=0'
steps=[]
for phase,argv in [('compile',cmd),('run',[str(binary)])]:
    r=subprocess.run(argv,cwd=root,env=env,capture_output=True,text=True)
    log=out/f'{tag}-{phase}.log';log.write_text(r.stdout+r.stderr)
    steps.append({'phase':phase,'argv':argv,'exit_code':r.returncode,'log':log.name})
    print(phase,r.returncode,(r.stdout+r.stderr)[-1800:])
    if r.returncode:break
inputs=sources+list((root/'OptiScaler/upscalers/legacy_fsr').glob('*.hpp'))
inputs+=list((root/'external/fsr-sdk-2.4.0-recording').rglob('*.h'))
ok=len(steps)==2 and all(s['exit_code']==0 for s in steps)
(out/f'{tag}-result.json').write_text(json.dumps({
    'passed':ok,'steps':steps,'gpu_executed':False,'game_executed':False,
    'amd_dll_executed':False,'leak_detection':False if args.sanitize else None,
    'source_sha256':{str(p.relative_to(root)):hashlib.sha256(p.read_bytes()).hexdigest() for p in inputs}
},indent=2)+'\n')
sys.exit(0 if ok else 1)
