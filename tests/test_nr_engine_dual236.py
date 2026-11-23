#!/usr/bin/env python3
"""Actual NR selector/profile/INI transaction regression; CPU only, no runtime start."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess

CASES=('names','pending','roundtrip','legacy','asset_gate','future_schema','one_session','failed_save')

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--out',type=Path,required=True)
    p.add_argument('--repo',type=Path,default=Path(__file__).resolve().parents[1])
    a=p.parse_args();root=a.repo.resolve();out=a.out.resolve();out.mkdir(parents=True,exist_ok=False)
    source=root/'tests/nr_engine_dual236.cpp';binary=out/'nr-engine-dual'
    command=['c++','-std=c++20','-O1','-g','-Wall','-Wextra','-Werror','-fsanitize=undefined',
             '-fno-sanitize-recover=all','-I'+str(root/'OptiScaler'),'-I'+str(root/'external/simpleini'),
             str(source),'-o',str(binary)]
    compiled=subprocess.run(command,capture_output=True,text=True)
    (out/'compile.log').write_text(compiled.stdout+compiled.stderr)
    cases=[]
    if compiled.returncode==0:
        for name in CASES:
            result=subprocess.run([str(binary),name],capture_output=True,text=True,timeout=10)
            (out/(name+'.log')).write_text(result.stdout+result.stderr)
            cases.append(dict(name=name,exit_code=result.returncode))
            print(name,result.returncode,(result.stdout+result.stderr).strip())
    else: print(compiled.stderr)
    paths=[source,Path(__file__),*(root/'OptiScaler/dlssnr/backend'/name for name in
                                  ('Kind.h','NrEngineProfiles.h','NrEngineSave.h'))]
    report=dict(passed=compiled.returncode==0 and len(cases)==len(CASES) and all(x['exit_code']==0 for x in cases),
                compile_exit_code=compiled.returncode,compile_command=command,cases=cases,
                sources={str(f.relative_to(root)):hashlib.sha256(f.read_bytes()).hexdigest() for f in paths},
                windows_executed=False,gpu_executed=False,host_started=False)
    (out/'results.json').write_text(json.dumps(report,indent=2)+'\n')
    return 0 if report['passed'] else 1

if __name__=='__main__':raise SystemExit(main())
