#!/usr/bin/env python3
"""CPU tests of the merged source only; never a game/FSR GPU success report."""
from pathlib import Path
import subprocess, json, os, argparse, hashlib
p=argparse.ArgumentParser();p.add_argument('--sanitize',action='store_true');a=p.parse_args()
root=Path(__file__).resolve().parents[1];out=root/'evidence/fsr141';out.mkdir(parents=True,exist_ok=True)
results=[];env=os.environ.copy()
if a.sanitize:env['ASAN_OPTIONS']='detect_leaks=0'
for name,sources in [('policy',['policy']),('native_guard',['policy','native_guard']),('adapter141',['policy','adapter141'])]:
 binary=out/(name+('-asan' if a.sanitize else '')+'-tests');binary.unlink(missing_ok=True)
 cmd=['g++','-std=c++20','-Wall','-Wextra','-Wpedantic','-Werror','-I'+str(root/'OptiScaler')]
 if a.sanitize:cmd+=['-fsanitize=address,undefined','-fno-omit-frame-pointer','-g']
 cmd+=[str(root/'OptiScaler/upscalers/legacy_fsr'/f'{s}.cpp') for s in sources]
 cmd+=[str(root/'tests/legacy_fsr'/f'{name}_tests.cpp'),'-o',str(binary)]
 for phase,argv in [('build',cmd),('run',[str(binary)])]:
  r=subprocess.run(argv,cwd=root,env=env,capture_output=True,text=True)
  log=out/f'{name}-{phase}{"-asan" if a.sanitize else ""}.log';log.write_text(r.stdout+r.stderr)
  results.append(dict(name=name,phase=phase,argv=argv,returncode=r.returncode,log=log.name))
  print(name,phase,r.returncode,r.stdout.strip()[-200:])
  if r.returncode:break
 if results[-1]['returncode']:break
ok=len(results)==6 and all(x['returncode']==0 for x in results)
files=sorted((root/'OptiScaler/upscalers/legacy_fsr').glob('*'))
(out/('merged-asan.json' if a.sanitize else 'merged-tests.json')).write_text(json.dumps(dict(passed=ok,checks=results,source_sha256={str(f.relative_to(root)):hashlib.sha256(f.read_bytes()).hexdigest() for f in files},gpu_executed=False,game_executed=False,leak_detection=False if a.sanitize else None),indent=2)+'\n')
raise SystemExit(0 if ok else 1)
