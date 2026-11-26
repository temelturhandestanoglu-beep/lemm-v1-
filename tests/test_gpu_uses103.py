#!/usr/bin/env python3
"""Exercise actual bounded use registry, with COM/fence boundary doubles only."""
import argparse,json,subprocess,hashlib
from pathlib import Path
p=argparse.ArgumentParser();p.add_argument('--out',required=True,type=Path);a=p.parse_args()
a.out.mkdir(parents=True,exist_ok=True);root=Path(__file__).resolve().parents[1]
production=(root/'OptiScaler/framegen/lifecycle/FrameLifecycleDx12.h').read_text()
body=production[production.index('namespace FrameLifecycle::Dx12'):]
cpp=a.out.resolve()/'uses.cpp';exe=cpp.with_suffix('')
cpp.write_text('#include "tests/frame_lifecycle_dx12_fake.h"\n'+body+'\n'+(root/'tests/gpu_uses103_test.inc').read_text())
cases=['unobserved','exclusive','gpu-write','all-or-none','canonical','replay','reset-during-submit','large-batch',
       'failed-signal','removed','vendor','vendor-cancel','capacity','reentrant-release','generation','many-replays',
       'executed-timestamp','unsubmitted-timestamp','vendor-recording','vendor-exposed','signal-recovery',
       'signal-recovery-race','escape-not-recovered','wrong-queue','signal-recovery-reentry',
       'old-recovery-marker','foreign-recovery-marker','caller-lock-order','owned-transfer','producer-execution',
       'owner-reservation','owner-capacity','owner-release-lock','empty-recording-pressure']
commands=[('compile',['g++','-std=c++20','-O1','-g','-Wall','-Wextra','-Werror','-fsanitize=address,undefined',
                     '-fno-sanitize-recover=all','-pthread','-I'+str(root),'-I'+str(root/'OptiScaler'),str(cpp),'-o',str(exe)])]
commands += [(case,[str(exe),case]) for case in cases]
results=[]
for name,cmd in commands:
    r=subprocess.run(cmd,cwd=root,capture_output=True,text=True,timeout=15)
    (a.out/(name+'.log')).write_text(r.stdout+r.stderr);print(name,r.returncode,r.stdout+r.stderr,end='\n')
    results.append({'name':name,'command':cmd,'exit_code':r.returncode})
    if name=='compile' and r.returncode:break
report={'passed':len(results)==len(commands) and all(r['exit_code']==0 for r in results),'cases':len(cases),
        'scope':'Actual production registry bodies; CPU COM/fence boundary doubles, no native Windows/GPU execution',
        'source_sha256':{str(p.relative_to(root)):hashlib.sha256(p.read_bytes()).hexdigest() for p in
            [root/'OptiScaler/framegen/lifecycle/FrameLifecycleDx12.h',root/'OptiScaler/framegen/lifecycle/GpuUseTracker103.inc']},
        'results':results}
(a.out/'results.json').write_text(json.dumps(report,indent=2)+'\n')
raise SystemExit(not report['passed'])
