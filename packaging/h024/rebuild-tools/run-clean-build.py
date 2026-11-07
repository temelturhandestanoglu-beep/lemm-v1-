#!/usr/bin/env python3
"""Run and record the full H024 host build and PE/source verification."""
from pathlib import Path
import argparse
import datetime
import json
import os
import subprocess
import sys

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--repo', required=True, type=Path)
    p.add_argument('--builder', required=True, type=Path)
    p.add_argument('--tools-root', required=True, type=Path)
    p.add_argument('--baseline-dll', required=True, type=Path)
    p.add_argument('--baseline-sha256', help='Explicit reviewed baseline pin; omitted preserves the verifier H023 default')
    p.add_argument('--out', required=True, type=Path)
    p.add_argument('--evidence', required=True, type=Path)
    p.add_argument('--jobs', type=int, default=4)
    p.add_argument('--expected-units', type=int, default=272,
                   help='Reviewed Release x64 translation-unit count; verifier requires exact agreement')
    a=p.parse_args()
    repo,builder,tools,out,evidence=[x.resolve() for x in (a.repo,a.builder,a.tools_root,a.out,a.evidence)]
    evidence.mkdir(parents=True,exist_ok=True)
    verifier=Path(__file__).resolve().with_name('verify-h024-build.py')
    env=os.environ.copy()
    env.update(POWERSHELL_TELEMETRY_OPTOUT='1',DOTNET_CLI_TELEMETRY_OPTOUT='1')
    snapshot=evidence/'pre-build-source.json'
    record=evidence/'build-execution.json'
    log=evidence/'clean-build.log'
    def run(args, output):
        with output.open('w') as stream:
            result=subprocess.run([str(x) for x in args],cwd=repo,env=env,stdout=stream,stderr=subprocess.STDOUT)
        print(f'{output.name}: exit {result.returncode}',flush=True)
        return result.returncode
    snapcmd=[sys.executable,verifier,'--repo',repo,'--snapshot-only','--build-script',builder,'--output',snapshot,
             '--expected-units',str(a.expected_units)]
    code=run(snapcmd,evidence/'snapshot.log')
    if code:return code
    cmd=[sys.executable,str(builder),'--repo',str(repo),'--out',str(out),'--tools-root',str(tools),'--jobs',str(a.jobs),'--clean']
    execution={'argv':cmd,'cwd':str(repo),'started_utc':datetime.datetime.now(datetime.timezone.utc).isoformat()}
    code=run(cmd,log)
    execution.update(returncode=code,finished_utc=datetime.datetime.now(datetime.timezone.utc).isoformat())
    record.write_text(json.dumps(execution,indent=2)+'\n')
    if code:return code
    verifycmd=[sys.executable,verifier,'--repo',repo,'--build',out,'--baseline-dll',a.baseline_dll.resolve(),
        '--llvm-root',tools/'windows-cross','--snapshot',snapshot,'--execution-record',record,'--build-log',log,
        '--build-script',builder,'--output',evidence/'verification.json','--expected-units',str(a.expected_units)]
    if a.baseline_sha256:
        verifycmd += ['--baseline-sha256', a.baseline_sha256]
    return run(verifycmd,evidence/'verification.log')

if __name__=='__main__':
    raise SystemExit(main())
