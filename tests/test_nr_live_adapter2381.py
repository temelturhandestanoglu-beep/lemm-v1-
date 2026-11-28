#!/usr/bin/env python3
"""Actual Config/Selector/Present owner transitions with backend/GPU boundary doubles."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
from test_lmxxf_own_submit import function
ROOT=Path(__file__).resolve().parents[1]
CASES=('profiles','all-pairs','failed-target','fence-drain','present-routing','cancel-off-candidate','disabled-profile','source-retirement')
def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--out',type=Path,required=True);a=p.parse_args()
    out=a.out.resolve();out.mkdir(parents=True,exist_ok=True)
    selector=ROOT/'OptiScaler/dlssnr/backend/Selector.cpp';config=ROOT/'OptiScaler/Config.cpp'
    present=ROOT/'OptiScaler/dlssnr/amd/PresentExperimental.h'
    bodies={path:path.read_text() for path in (selector,config,present)}
    selected=re.sub(r'^\s*#include.*$','',bodies[selector],flags=re.M)
    settings='\n'.join(function(bodies[config],name) for name in ('bool Config::QueueNrEngine(', 'DlssNr::Backend::Profiles::Shared Config::NrProfile('))
    owner='\n'.join(function(bodies[present],name) for name in ('bool UpdateNr(', 'bool RetireNrSource(', 'void PollNrRetirement('))
    registry='\n'.join(function(bodies[present],name+'\n{') for name in
        ('inline bool ClaimDanielSource(Context* owner)', 'inline void ReleaseDanielSource(Context* owner)'))
    source=out/'live-adapter.cpp';source.write_text((ROOT/'tests/nr_live_adapter2381.cpp.in').read_text()
        .replace('// @CONFIG@',settings).replace('// @SELECTOR@',selected).replace('// @OWNER_METHODS@',owner)
        .replace('// @SOURCE_REGISTRY@',registry))
    binary=out/'live-adapter';command=['c++','-include',str(ROOT/'tests/present_progress_fixture.h'),'-std=c++20','-O1','-g','-pthread','-Wall','-Wextra','-Werror',
        '-fsanitize=address,undefined','-fno-sanitize-recover=all','-fno-pie','-no-pie','-I'+str(ROOT/'OptiScaler'),str(source),'-o',str(binary)]
    built=subprocess.run(command,capture_output=True,text=True);(out/'compile.log').write_text(built.stdout+built.stderr);records=[]
    if built.returncode:print(built.stderr)
    else:
        for case in CASES:
            run=subprocess.run([str(binary),case],capture_output=True,text=True,timeout=15,
                env={**os.environ,'ASAN_OPTIONS':'detect_leaks=0'})
            record=dict(case=case,exit_code=run.returncode,output=run.stdout+run.stderr);records.append(record)
            (out/(case+'.log')).write_text(record['output']);print(case,run.returncode,record['output'].strip())
    (out/'results.json').write_text(json.dumps(dict(compile_exit_code=built.returncode,compile_command=command,cases=records,
        production_sha256={str(path.relative_to(ROOT)):hashlib.sha256(body.encode()).hexdigest() for path,body in bodies.items()},
        windows_executed=False,gpu_executed=False,real_host_executed=False),indent=2)+'\n')
    return int(bool(built.returncode) or any(r['exit_code'] for r in records))
if __name__=='__main__':raise SystemExit(main())
