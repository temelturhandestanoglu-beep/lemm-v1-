#!/usr/bin/env python3
"""Execute Present's real fence wait/resume/release bodies against partial-submit faults."""
import argparse, hashlib, json, subprocess
from pathlib import Path

CASES=['partial-submit-before-serial','unconfirmed-cannot-resume','permanent-failure-retains-buffer',
       'confirmed-pending-retains-buffer','event-wake-is-not-completion',
       'removed-device-is-not-completion','unsubmitted-can-reset']
def block(text,marker):
    start=text.index(marker);pos=text.index('{',start);depth=1;end=pos+1
    while depth:
        depth+=(text[end]=='{')-(text[end]=='}');end+=1
    return text[start:end]
def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--out',type=Path,required=True);a=p.parse_args()
    root=Path(__file__).resolve().parents[1];out=a.out.resolve();out.mkdir(parents=True,exist_ok=False)
    source=root/'OptiScaler/dlssnr/amd/PresentExperimental.h';text=source.read_text()
    sections={k:block(text,v) for k,v in [('WAIT_POST','bool WaitForPost('),('WAIT','bool WaitForFrame('),('TIMEOUT','void TimedOut('),('RESUME','bool Resume('),('RELEASE','void ReleaseBackBuffer(')]}
    unit=Path(__file__).with_name('present_submission_lifetime.cpp.in').read_text()
    for k,v in sections.items():unit=unit.replace('// @PRODUCTION_'+k+'@',v)
    cpp=out/'present-submission.cpp';cpp.write_text(unit);binary=out/'present-submission'
    command=['c++', '-include', str(root/'tests/present_progress_fixture.h'),'-I',str(root),'-std=c++20','-Wall','-Wextra','-Werror','-fsanitize=undefined','-fno-sanitize-recover=all',str(cpp),'-o',str(binary)]
    compile=subprocess.run(command,capture_output=True,text=True);(out/'compile.log').write_text(compile.stdout+compile.stderr)
    records=[]
    if compile.returncode==0:
        for case in CASES:
            r=subprocess.run([str(binary),case],capture_output=True,text=True);(out/(case+'.log')).write_text(r.stdout+r.stderr)
            records.append({'case':case,'exit_code':r.returncode,'output':r.stdout+r.stderr});print(case,r.returncode,(r.stdout+r.stderr).strip())
    else:print(compile.stderr)
    report={'passed':compile.returncode==0 and len(records)==len(CASES) and all(x['exit_code']==0 for x in records),
            'compile_command':command,'compile_exit_code':compile.returncode,'cases':records,
            'production_sections_sha256':{k:hashlib.sha256(v.encode()).hexdigest() for k,v in sections.items()},
            'source_sha256':hashlib.sha256(text.encode()).hexdigest(),
            'production_source_unchanged':source.read_text()==text,'windows_executed':False,'gpu_executed':False,
            'modeled_boundaries':['D3D12 fence completed value','Win32 event wait','COM resource ownership']}
    (out/'results.json').write_text(json.dumps(report,indent=2)+'\n');return int(not report['passed'])
if __name__=='__main__':raise SystemExit(main())
