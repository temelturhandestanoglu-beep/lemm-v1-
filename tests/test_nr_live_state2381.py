#!/usr/bin/env python3
"""Compile real live-owner/profile headers, optionally from a committed RED baseline."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
ROOT=Path(__file__).resolve().parents[1]
def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--out',type=Path,required=True)
    p.add_argument('--baseline');p.add_argument('--only',choices=('owner','profiles'));a=p.parse_args()
    out=a.out.resolve();out.mkdir(parents=True,exist_ok=True)
    flags=[];headers={}
    if a.baseline:
        include=out/'include/dlssnr/backend';include.mkdir(parents=True,exist_ok=True)
        for name in (('Kind.h','NrEngineProfiles.h') if a.only=='profiles' else ('Kind.h','NrLiveSwitch.h','NrEngineProfiles.h')):
            path='OptiScaler/dlssnr/backend/'+name
            data=subprocess.check_output(['git','show',a.baseline+':'+path],cwd=ROOT)
            if name=='NrLiveSwitch.h' and b'enum class Preparation' not in data:
                # Compatibility only: old callbacks returned bool, where a
                # deferred retry was false. Leave the old Owner body unchanged.
                data+=b'\nnamespace DlssNr::Backend::Live {enum class Preparation {Deferred,Failed,Ready}; inline bool operator!(Preparation value){return value!=Preparation::Ready;}}\n'
            (include/name).write_bytes(data);headers[name]=hashlib.sha256(data).hexdigest()
        flags=['-I'+str(out/'include')]
    rows=[]
    for case in ((a.only,) if a.only else ('owner','profiles')):
        source=ROOT/('tests/nr_live_'+case+'2381.cpp');binary=out/case
        command=['c++','-std=c++20','-O1','-g','-Wall','-Wextra','-Werror','-fsanitize=undefined',
            '-fno-sanitize-recover=all',*flags,'-I'+str(ROOT/'OptiScaler'),str(source),'-o',str(binary)]
        built=subprocess.run(command,capture_output=True,text=True);(out/(case+'-compile.log')).write_text(built.stdout+built.stderr)
        run=subprocess.run([str(binary)],capture_output=True,text=True,timeout=10) if not built.returncode else None
        output=run.stdout+run.stderr if run else built.stdout+built.stderr
        row=dict(case=case,compile_exit_code=built.returncode,exit_code=run.returncode if run else None,output=output);rows.append(row)
        (out/(case+'.log')).write_text(output);print(case,row['exit_code'],output.strip())
    (out/'results.json').write_text(json.dumps(dict(cases=rows,baseline=a.baseline,headers=headers,
        windows_executed=False,gpu_executed=False),indent=2)+'\n')
    return int(any(r['compile_exit_code'] or r['exit_code'] for r in rows))
if __name__=='__main__':raise SystemExit(main())
