#!/usr/bin/env python3
"""Run actual Present post-model source-detail/LUT routing with controlled GPU boundaries."""
import argparse,hashlib,json,subprocess
from pathlib import Path
CASES=['active','explicit-sdr','off','zero-strength','nan-strength','negative-strength','oversize-strength',
       'dx11','vulkan','unknown-encoding','contradictory-hdr','unrecorded-network','old-runtime',
       'unknown-model','unknown-settings','unknown-frame','failed-runtime','missing-proof','zero-passes','stale-proof']
def block(text,marker,start=0):
    begin=text.index(marker,start);opening=text.index('{',begin);end=opening+1;depth=1
    while depth:
        depth+=(text[end]=='{')-(text[end]=='}');end+=1
    return text[begin:end]
def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--out',type=Path,required=True);a=p.parse_args()
    root=Path(__file__).resolve().parents[1];out=a.out.resolve();out.mkdir(parents=True,exist_ok=False)
    source=root/'OptiScaler/dlssnr/amd/PresentExperimental.h';text=source.read_text()
    start=text.index('            if (modified)\n            {',text.index('const auto finishConsumer ='))
    body=block(text,'            if (modified)',start)
    decision=text[text.index('            modelAdmitted=applyModel',text.index('const auto finishConsumer =')):text.index('            if (foveated && result)',text.index('const auto finishConsumer ='))]
    unit=out/'present-source-detail.cpp';unit.write_text(Path(__file__).with_name('present_source_detail.cpp.in').read_text().replace('// @PRODUCTION_RESOLVE@',body).replace('// @PRODUCTION_DECISION@',decision));binary=out/'test'
    command=['c++', '-include', str(root/'tests/present_progress_fixture.h'),'-std=c++20','-Wall','-Wextra','-Werror','-Wno-unused-parameter','-fsanitize=undefined','-fno-sanitize-recover=all','-I'+str(root/'OptiScaler'),str(unit),'-o',str(binary)]
    r=subprocess.run(command,capture_output=True,text=True);(out/'compile.log').write_text(r.stdout+r.stderr)
    records=[]
    if r.returncode==0:
        for case in CASES:
            q=subprocess.run([str(binary),case],capture_output=True,text=True);(out/(case+'.log')).write_text(q.stdout+q.stderr)
            records.append({'case':case,'exit_code':q.returncode,'output':q.stdout+q.stderr});print(case,q.returncode,(q.stdout+q.stderr).strip())
    else:print(r.stderr)
    report={'passed':r.returncode==0 and len(records)==len(CASES) and all(c['exit_code']==0 for c in records),
            'compile_command':command,'compile_exit_code':r.returncode,'cases':records,
            'production_body_sha256':hashlib.sha256(body.encode()).hexdigest(),'production_source_unchanged':text==source.read_text(),
            'windows_executed':False,'gpu_executed':False,'modeled_boundaries':['D3D12 creation/recording','runtime identity query','LUT Record']}
    (out/'results.json').write_text(json.dumps(report,indent=2)+'\n');return int(not report['passed'])
if __name__=='__main__':raise SystemExit(main())
