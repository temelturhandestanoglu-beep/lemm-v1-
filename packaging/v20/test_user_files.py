#!/usr/bin/env python3
"""Real H024 snapshot/copy/replace boundaries for default and explicit private Daniel paths."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[1]


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--pwsh',default=shutil.which('pwsh'))
    parser.add_argument('--helper',type=Path,default=HERE/'installer-user-files.ps1')
    parser.add_argument('--out',type=Path,required=True)
    args=parser.parse_args()
    if not args.pwsh:raise RuntimeError('pwsh must be on PATH or supplied with --pwsh')
    out=args.out.resolve();out.mkdir(parents=True,exist_ok=False)
    helper=out/'tested-helper.ps1';helper.write_bytes(args.helper.read_bytes())
    env=dict(os.environ,POWERSHELL_TELEMETRY_OPTOUT='1',POWERSHELL_UPDATECHECK='Off',DOTNET_GCHeapHardLimit='0x20000000')
    command=[str(args.pwsh),'-NoProfile','-NonInteractive','-File',str(HERE/'tests/user-files.Tests.ps1'),
             '-Source',str(ROOT),'-Helper',str(helper),'-Output',str(out)]
    proc=subprocess.run(command,env=env,capture_output=True,text=True,encoding='utf-8',errors='replace',timeout=120)
    (out/'powershell.log').write_text(proc.stdout+proc.stderr)
    actual=out/'results.json'
    if actual.exists():
        report=json.loads(actual.read_text(encoding='utf-8-sig'))
        report.update(command=command,exit_code=proc.returncode,helper_sha256=hashlib.sha256(helper.read_bytes()).hexdigest(),
                      powershell_executed=True,windows_executed=os.name=='nt',gpu_executed=False,game_executed=False,
                      hash_substitution=False,scope='Real H024 helper, inventory, safe paths, copy and replace on synthetic installation snapshots; no full package or binary execution.')
        (out/'results.json').write_text(json.dumps(report,indent=2)+'\n')
    else:raise RuntimeError('PowerShell harness did not produce evidence: '+proc.stderr)
    print(proc.stdout,end='')
    if proc.stderr:print(proc.stderr,end='')
    return 0 if proc.returncode==0 and report.get('passed') is True else 1


if __name__=='__main__':raise SystemExit(main())
