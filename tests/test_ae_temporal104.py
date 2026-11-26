#!/usr/bin/env python3
"""Real AE/lifetime production methods; D3D12 calls and shader execution modeled on CPU."""
import argparse
from pathlib import Path
import subprocess
import sys

root = Path(__file__).resolve().parents[1]
p = argparse.ArgumentParser()
p.add_argument('--out', type=Path, required=True)
p.add_argument('--source-ref')
p.add_argument('--cases', nargs='+')
a = p.parse_args()
command = [sys.executable, str(root/'tests/test_shader_helper_lifetime103.py'),
           '--out', str(a.out), '--fixture', str(root/'tests/ae_temporal104.cpp.in'),
           '--cases', *(a.cases or ['progress2','progress3','progress4','replay','reordered','signal-failure','signal-recovery','pending-reset','device-removed','close-failure','cross-queue','delayed','same-batch','same-recording','allocation','helper-allocation','tag-failure','unsubmitted-reset','pool-pressure','wait-failure','malformed-tag','fallback-crop','fallback-format','nested-before-same','nested-after-same','nested-before-cross','nested-after-cross','nested-slot-before-cross','nested-slot-after-cross','wait-cpu-recovery','wait-pending-unproven','nested-marker-entry-failure','nested-marker-exit-failure','context-capacity','seed-queue-failure','seed-signal-failure','metadata-oom','metadata-large','nested-multicontext'])]
if a.source_ref:
    command += ['--source-ref', a.source_ref]
raise SystemExit(subprocess.call(command, cwd=root))
