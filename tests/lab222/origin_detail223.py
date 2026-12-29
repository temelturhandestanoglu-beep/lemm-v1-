"""Additional dose and horizontal clean profiles. Use the same real Sade and look shaders.

Run after origin223.py. The original clean capture must be reproduced bit for bit.
No candidate is scored for acceptance here.
"""
import csv
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile

import numpy as np

import origin223 as probe


def details(tmp, folder):
    # This function can also reuse origin223's compiled probe in a single lab run.
    src = probe.once((tmp/'probe.comp').read_text(), 'rgb += .25;', 'rgb += .0625;')
    (tmp/'moderate.comp').write_text(src)
    subprocess.run(['glslangValidator', '-V', '--target-env', 'vulkan1.3', '-DINJECT',
                    'moderate.comp', '-o', 'moderate.spv'], cwd=tmp, check=True)
    hashes = {p.name: probe.sha(p.read_bytes()) for p in
              [tmp/'tap', tmp/'probe.cpp', tmp/'clean.spv', tmp/'moderate.spv', *sorted((tmp/'spv').glob('*.spv'))]}
    meta = dict(tool=probe.sha(Path(__file__).read_bytes()), origin=probe.sha(Path(probe.__file__).read_bytes()),
                binary=hashes, repeats=2, mode='reset tap only, +0.0625 per call')
    captures = {}
    for name in ['clean','moderate']:
        prior = None
        for i in range(2):
            dest = tmp/('read-'+name)
            p = subprocess.run([tmp/'tap', tmp/(name+'.spv'), tmp/'spv', dest, 'tap'], cwd=tmp, text=True,
                               stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
            if p.returncode or re.search(r'Validation Error|VUID-|SYNC-HAZARD', p.stdout):
                raise RuntimeError(p.stdout[:4000])
            data = dest.read_bytes()
            if prior is not None and data != prior:
                raise ValueError('different repeated readbacks')
            prior = data
        meta[name] = probe.sha(data)
        captures[name], _ = probe.read(data)
    clean, moderate = captures.values()
    probe.post(clean, moderate, meta)

    profiles = []
    for (profile, dual, strength, frame), a in clean.items():
        if dual:
            continue
        b = clean[profile, 1, strength, frame]
        for k in ['Sade', 'look', 'U']:
            for image in [a[k], b[k]]:
                if not np.all(image == image[9]):
                    raise ValueError('clean readback varies between rows')
        def y(image):
            return image[9,:,:3] @ probe.WEIGHTS
        for x, row in enumerate(zip(y(a['Sade']), y(a['look']), y(b['look']), y(a['U']), y(b['U']))):
            if row[1]!=row[2] or row[3]!=row[4]:
                profiles.append(dict(profile=profile, strength=strength, frame=frame, x=x,
                                     Sade=row[0], lookOff=row[1], lookOn=row[2], Uoff=row[3], Uon=row[4]))
    for name, records in [('moderate', list(probe.rows(clean, moderate))), ('clean-edge', profiles)]:
        path = folder/(name+'.csv')
        with path.open('w',newline='') as f:
            writer = csv.DictWriter(f, fieldnames=list(records[0]))
            writer.writeheader()
            writer.writerows(records)
        meta[path.name] = probe.sha(path.read_bytes())
    (folder/'detail.json').write_text(json.dumps(meta,indent=2)+'\n')


def crosscheck(folder):
    first = json.loads((folder/'origin.json').read_text())
    second = json.loads((folder/'detail.json').read_text())
    if first['tool'] != second['origin'] or first['clean']['tap'] != second['clean']:
        raise ValueError('different clean capture or test tool')
    for name, digest in second['binary'].items():
        if name != 'moderate.spv' and first['binary'][name] != digest:
            raise ValueError('different build of '+name)


if __name__ == '__main__':
    folder = Path(sys.argv[1])
    for key in list(os.environ):
        if key.startswith('NR_'):
            del os.environ[key]
    os.environ['NR_RDX_DIRECT_READBACK'] = '1'
    with tempfile.TemporaryDirectory() as scratch:
        tmp = Path(scratch)
        probe.compile_probe(tmp)
        probe.compile_renodx(tmp)
        details(tmp, folder)
    crosscheck(folder)
