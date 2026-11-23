#!/usr/bin/env python3
"""Execute the production source-detail lease policy; no recording-age retirement."""
import argparse,hashlib,json,subprocess
from pathlib import Path
CASES=['unsubmitted-recording-pinned','failed-reset-pinned','successful-unsubmitted-reset',
       'known-unforwarded-submission','discard-wrong-owner-or-list','discard-protects-published-fence',
       'submitted-needs-fence-and-reset','partial-submit-before-signal','signal-failure-sticky',
       'replay-extends-fence','replay-cross-queue-poisons','replay-cross-fence-poisons',
       'replay-before-first-signal-poisons','out-of-order-signal-poisons','removed-device-not-completed',
       'foreign-context-reset-does-not-discard','foreign-context-submit-poisons','resize-and-model-pending',
       'stale-reset-after-new-generation','model-context-missing-bypasses','failed-provider-admission-still-signaled']
def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--out',type=Path,required=True);a=p.parse_args()
    root=Path(__file__).resolve().parents[1];out=a.out.resolve();out.mkdir(parents=True,exist_ok=False)
    header=root/'OptiScaler/dlssnr/amd/NrSourceDetailLifetime.h';before=header.read_bytes() if header.exists() else b''
    binary=out/'lifetime';command=['c++','-std=c++20','-Wall','-Wextra','-Werror','-fsanitize=undefined','-fno-sanitize-recover=all','-I'+str(root/'OptiScaler'),str(root/'tests/nr_source_detail_lifetime.cpp'),'-o',str(binary)]
    r=subprocess.run(command,capture_output=True,text=True);(out/'compile.log').write_text(r.stdout+r.stderr);records=[]
    if r.returncode==0:
        for case in CASES:
            q=subprocess.run([str(binary),case],capture_output=True,text=True);(out/(case+'.log')).write_text(q.stdout+q.stderr)
            records.append({'case':case,'exit_code':q.returncode,'output':q.stdout+q.stderr});print(case,q.returncode,(q.stdout+q.stderr).strip())
    else:print(r.stderr)
    report={'passed':r.returncode==0 and len(records)==len(CASES) and all(c['exit_code']==0 for c in records),
            'compile_command':command,'compile_exit_code':r.returncode,'cases':records,'production_sha256':hashlib.sha256(before).hexdigest(),
            'production_source_unchanged':header.exists() and header.read_bytes()==before,'windows_executed':False,'gpu_executed':False}
    (out/'results.json').write_text(json.dumps(report,indent=2)+'\n');return int(not report['passed'])
if __name__=='__main__':raise SystemExit(main())
