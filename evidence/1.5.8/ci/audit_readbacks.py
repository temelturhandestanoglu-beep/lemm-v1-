"""Audit ANR test-kit readbacks against a synthetic scene with an exact midpoint."""
import argparse
import contextlib
import io
import json
import os
from pathlib import Path
import runpy
import struct
import subprocess
import sys
import tempfile

import numpy as np

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--outputs', type=Path, required=True)
parser.add_argument('--scene-script', type=Path, required=True)
parser.add_argument('--trial-script', type=Path, required=True)
args = parser.parse_args()
source = args.scene_script.resolve()
candidate = args.trial_script.resolve()
outputs = args.outputs.resolve()

def generate(action, case, dx, mode, output):
    sys.argv = [str(source), action, '--case', case, '--dx', str(dx), '--motion-mode', mode, '--t', '.5', '--out', str(output)]
    with contextlib.redirect_stdout(io.StringIO()):
        return runpy.run_path(str(source), run_name='__main__')

with tempfile.TemporaryDirectory() as temp:
    os.chdir(temp)
    # Only the real-kit metadata shape is needed to reconstruct the exact four
    # endpoint guides used by this CPU-only postfilter. The model is not rerun.
    fixture = Path('inputs/timing-1080p')
    fixture.mkdir(parents=True)
    buf = bytearray(204)
    struct.pack_into('<4I', buf, 36, 1920, 1080, 1920, 1080)
    for name in ('frame.bin', 'frame0.bin'):
        (fixture / name).write_bytes(buf)
    for row in (outputs/'res-ghost.log').read_text().splitlines():
        metrics=json.loads(row)
        case,dx,mode = metrics['case'],metrics['step_px'],metrics['motion_mode']
        original = outputs/f'out-{case}-{dx}-{mode}-2-0.5.bin'
        corrected = Path('corrected.bin')
        state = generate('make', case, dx, mode, original)
        data = Path('inputs/synth-'+case)
        subprocess.run([sys.executable, str(candidate), '--input', str(data), '--rgb', str(original), '--out', str(corrected), '--t', '.5'], check=True, stdout=subprocess.DEVNULL)
        gt = state['frame'](.5)[1][:,:,:3].astype(np.int16)
        def error(path):
            rgb=np.fromfile(path,np.uint8).reshape(1080,1920,4)[:,:,:3].astype(np.int16)
            return np.abs(gt-rgb).sum(axis=2,dtype=np.int32)
        e0,e1=error(original),error(corrected)
        record=dict(case=case,dx=dx,degraded_pixels=int((e1>e0).sum()),improved_pixels=int((e1<e0).sum()),
                    unchanged_pixels=int((e0==e1).sum()),mean_before=float(e0.mean()/3),mean_after=float(e1.mean()/3))
        print(json.dumps(record),flush=True)
