#!/usr/bin/env python3
"""Exercise the complete production bootstrap with fake Win32/loader/hash boundaries."""
import argparse
import json
import os
from pathlib import Path
import re
import subprocess

CASES=['unselected','discovery','wrong-identity','wrong-model-hash','config-fails','hooks-fail','foreign-loaded',
       'routing-fails','load-fails','path-mismatch','pin-fails','missing-exports','wrong-abi','wrong-version','host-refused','success','reentrant','preload-retry','concurrent-ensure','thread-fails']
CASES += ['unknown-size']
CASES += ['new-'+case for case in ['unselected','discovery','wrong-identity','wrong-model-hash','config-fails',
          'hooks-fail','foreign-loaded','routing-fails','load-fails','path-mismatch','pin-fails','missing-exports',
          'wrong-abi','wrong-version','host-refused','success','reentrant','preload-retry','concurrent-ensure','thread-fails']]

CASES += ['new-nr-verify', 'new-nr-only', 'new-shared-both', 'new-shared-no-nr', 'new-shared-no-fg',
          'new-shared-no-carrier', 'new-late-nr', 'shared-old-host']

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--repo',type=Path,default=Path(__file__).resolve().parents[1])
    parser.add_argument('--out',type=Path,required=True)
    args=parser.parse_args();out=args.out.resolve();out.mkdir(parents=True,exist_ok=True)
    runtime=args.repo/'OptiScaler/framegen/nvngx/DanielRuntime.cpp'
    if not runtime.exists(): print('FAIL: production Windows runtime bootstrap is absent');return 1
    body=re.sub(r'^\s*#include.*$','',runtime.read_text(),flags=re.M)
    source=out/'daniel_bootstrap.cpp'
    source.write_text((args.repo/'tests/daniel_runtime_bootstrap.cpp.in').read_text().replace('// @BOUNDARY@',(args.repo/'tests/daniel_runtime_win32_fake.h').read_text()).replace('// @PRODUCTION@',body))
    command=['c++','-std=c++20','-g','-O1','-fsanitize=address,undefined','-fno-sanitize-recover=all','-fno-pie','-no-pie','-pthread','-I'+str(args.repo/'OptiScaler'),str(source),'-o',str(out/'daniel_bootstrap')]
    compiled=subprocess.run(command,capture_output=True,text=True)
    (out/'compile.log').write_text(compiled.stdout+compiled.stderr)
    records=[]
    if compiled.returncode: print(compiled.stderr)
    else:
        for case in CASES:
            run=subprocess.run([str(out/'daniel_bootstrap'),case,str(out/('fixture-'+case))],capture_output=True,text=True,env={**os.environ,'ASAN_OPTIONS':'detect_leaks=0'})
            records.append(dict(case=case,exit_code=run.returncode,stdout=run.stdout,stderr=run.stderr))
            (out/(case+'.log')).write_text(run.stdout+run.stderr); print(case,run.returncode,run.stdout.strip(),run.stderr.strip(),flush=True)
    (out/'results.json').write_text(json.dumps(dict(compile_command=command,compile_exit_code=compiled.returncode,cases=records,windows_executed=False,gpu_executed=False,real_host_executed=False,boundaries='Complete real DanielRuntime.cpp with fake Win32/loader/hash/host exports; real filesystem/private files and production path/ABI contract.'),indent=2)+'\n')
    return int(bool(compiled.returncode) or any(r['exit_code'] for r in records))
if __name__=='__main__': raise SystemExit(main())
