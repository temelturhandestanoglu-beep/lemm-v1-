"""Run both selectors on identical traces and reject unreviewed timing edits on shallow clones."""
from pathlib import Path
import runpy
import subprocess
import tempfile

root = Path(__file__).resolve().parents[2]
review = runpy.run_path(str(Path(__file__).with_name('timing_review217.py')))
path = 'OptiScaler/framegen/xefg/XeFG_DynamicCount.h'
candidate = (root / path).read_bytes().replace(b'\r\n', b'\n')
original = review['undo'](path, candidate, review['REVIEW_222'][path])
assert review['oid'](original) == '00fca4352b3f86f4b8f3613320fab56cae4c87ca'
for changed in (candidate + b' ', candidate.replace(b'15000.0;', b'15001.0;')):
    try:
        review['undo'](path, changed, review['REVIEW_222'][path])
    except ValueError:
        continue
    raise AssertionError('timing mutation undetected')
with tempfile.TemporaryDirectory() as tmp:
    ref = Path(tmp) / 'original.h'
    ref.write_bytes(original.replace(b'XeFG_DynamicCount', b'Picker221'))
    probe = Path(tmp) / 'probe'
    subprocess.run(['g++', '-std=c++20', '-Wall', '-Wextra', '-Werror', '-no-pie', '-O2',
                    '-fsanitize=address,undefined', '-fno-sanitize-recover=all',
                    '-DREFERENCE_221', '-include', str(ref), 'tests/dynamic222.cpp', '-o', str(probe)],
                   check=True, cwd=root)
    subprocess.run([probe], check=True, timeout=180)
