#!/usr/bin/env python3
"""Production recovery report and session policy; no game or graphics runtime."""
import argparse, hashlib, json, subprocess
from pathlib import Path

p=argparse.ArgumentParser();p.add_argument('--out',type=Path,required=True);a=p.parse_args()
a.out.mkdir(parents=True,exist_ok=True);root=Path(__file__).resolve().parents[1];results=[]
for name,flags in [('ubsan',['-O1','-fsanitize=undefined','-fno-sanitize-recover=all']),('fast_math',['-Ofast'])]:
    binary=a.out/('report-'+name)
    for step,command in [('compile',['c++','-std=c++20','-pthread',*flags,'-I'+str(root/'OptiScaler'),str(root/'tests/f5_recovery_report.cpp'),'-o',str(binary)]),('run',[str(binary)])]:
        result=subprocess.run(command,capture_output=True,text=True)
        log=result.stdout+result.stderr;(a.out/(name+'-'+step+'.log')).write_text(log)
        results.append(dict(name=name+'-'+step,command=command,exit_code=result.returncode));print(name,step,result.returncode,log[-3000:])
        if result.returncode:break
    if results[-1]['exit_code']:break
sources=['OptiScaler/diagnostics/F5GuideCaptureReport.h','OptiScaler/diagnostics/DiagnosticReport.h','OptiScaler/diagnostics/GameTestReport.h','OptiScaler/diagnostics/FrameDropReport.h','OptiScaler/telemetry/FrameDropTrace.h','OptiScaler/dlssnr/amd/F5GuideCapture.h','tests/f5_recovery_report.cpp','tests/test_f5_recovery_report.py']
(a.out/'results.json').write_text(json.dumps(dict(commands=results,source_sha256={s:hashlib.sha256((root/s).read_bytes()).hexdigest() for s in sources},portable_cpu=True,game_executed=False),indent=2)+'\n')
raise SystemExit(any(r['exit_code'] for r in results))
