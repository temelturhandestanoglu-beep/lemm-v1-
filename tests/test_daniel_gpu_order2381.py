#!/usr/bin/env python3
"""Exercise whole production GPU admission/order code at controlled D3D12 boundaries.

Breaks caught: FG-to-FG GPU wait cycles, admitting NR behind incomplete FG,
and forwarding shared SDK work after a failed ordering operation. This does not
execute a vendor DLL, Windows, a real driver, or a physical GPU.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess

CASES = ["cold-output-receipt","fg-independent", "nr-admission", "nr-submit-race", "fg-after-nr",
         "independent-fence-values", "unrelated-batch", "foreign-device",
         "wait-failure", "signal-failure", "logical-list", "nested-forward",
         "same-queue", "malformed-tag", "recording-reset", "fg-pending", "nr-discard",
         "wrong-queue-device", "wrong-queue-type", "malformed-length", "device-removed",
         "reset-inflight", "fg-destruction", "schedule-replay", "nested-cross-queue", "nested-same-queue",
         "native-chain", "native-chain-depth-suffix", "native-chain-depth-suffix-alias", "nested-alias-queue", "nr-during-forward",
         "malformed-pointer-sized", "unknown-interface", "nested-before-native", "nr-reentry-wait-target", "nested-prefix-extra-list"]

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--repo', type=Path, default=Path(__file__).resolve().parents[1])
    p.add_argument('--out', type=Path, required=True)
    p.add_argument('--case', action='append', choices=CASES)
    args = p.parse_args()
    root, out = args.repo.resolve(), args.out.resolve()
    out.mkdir(parents=True, exist_ok=True)
    production = root/'OptiScaler/framegen/nvngx/DanielRuntimeGpu.cpp'
    body = re.sub(r'^\s*#include[^\n]*\n', '', production.read_text(), flags=re.M)
    fixture = root/'tests/daniel_gpu_order2381.cpp.in'
    unit = out/'daniel_gpu_order2381.cpp'
    unit.write_text(fixture.read_text().replace('// @PRODUCTION@', body))
    binary = out/'daniel_gpu_order2381'
    command = ['c++', '-std=c++20', '-g', '-O1', '-Wall', '-Wextra', '-Werror',
               '-fsanitize=address,undefined', '-fno-sanitize-recover=all',
               '-fno-pie', '-no-pie', '-pthread', '-I'+str(root/'tests'), '-I'+str(root/'tests/sl_native103_shims'), str(unit), '-o', str(binary)]
    built = subprocess.run(command, capture_output=True, text=True)
    (out/'compile.log').write_text(built.stdout+built.stderr)
    rows=[]
    if built.returncode:
        print(built.stderr)
    else:
        for case in args.case or CASES:
            run = subprocess.run([str(binary), case],capture_output=True,text=True,timeout=15,
                env={**os.environ,'ASAN_OPTIONS':'detect_leaks=0','UBSAN_OPTIONS':'halt_on_error=1'})
            rows.append({'case':case,'exit_code':run.returncode,'output':run.stdout+run.stderr})
            print(case,run.returncode,(run.stdout+run.stderr).strip())
    report={'compile_exit_code':built.returncode,'cases':rows,
            'production_sha256':hashlib.sha256(production.read_bytes()).hexdigest(),
            'windows_executed':False,'vendor_executed':False,'gpu_executed':False,
            'boundary':'Whole DanielRuntimeGpu.cpp; counted COM/device/queue/fence and native submission substitutes'}
    (out/'results.json').write_text(json.dumps(report,indent=2)+'\n')
    return int(bool(built.returncode) or any(r['exit_code'] for r in rows))

if __name__=='__main__':
    raise SystemExit(main())
