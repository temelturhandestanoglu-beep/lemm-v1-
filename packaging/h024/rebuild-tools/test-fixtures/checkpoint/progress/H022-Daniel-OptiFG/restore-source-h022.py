#!/usr/bin/env python3
"""Restore the cumulative H019 -> H020 -> H021 -> H022 source chain.

The workspace must contain checkpoint/, environment/ and the pinned
opennr-base.tar.gz, as in the previous checkpoint's restoration instructions.
"""
from pathlib import Path
import runpy
import shutil
import subprocess
import sys

workspace = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else Path.cwd()
checkpoint = workspace / 'checkpoint'
previous = checkpoint / 'progress/H019-Stability-Work/restore-source-h019.py'
args = sys.argv
try:
    sys.argv = [str(previous), str(workspace)]
    runpy.run_path(str(previous), run_name='__main__')
finally:
    sys.argv = args
trees = [p for p in (workspace / 'source').iterdir() if p.is_dir()]
if len(trees) != 1:
    raise RuntimeError('Expected exactly one restored source directory')
repo = trees[0]
shutil.copy2(checkpoint / 'progress/H020-FG-Preference/source/OptiScaler.ini', repo / 'OptiScaler.ini')
for relative in ('progress/H021-Daniel-Present/apply-source.py',
                 'progress/H022-Daniel-OptiFG/apply-source.py'):
    subprocess.run([sys.executable, str(checkpoint / relative), str(repo)], check=True)
print('Cumulative H022 source restored. XeFGFlipQueue=off retained. Rebuild before delivery.')
