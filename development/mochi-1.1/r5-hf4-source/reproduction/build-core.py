#!/usr/bin/env python3
"""Clean-build the frozen HF4 Windows core with the pinned CPU cross toolchain."""
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import subprocess
import sys
import time

if not __debug__:
    raise RuntimeError('Optimized Python cannot be used for validation')

repo = Path('/workspace/library-files/lemmylevni-r4-resume-20261128/source-r4-hotfix')
root = Path('/workspace/library-files/lemmylevni-r5-hf4-20261129')
toolchain = Path('/workspace/library-files/lemmylevni-r4-resume-20261128/toolchain')
expected = (root / 'notes/expected-commit.txt').read_text().strip()
assert subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=repo, text=True).strip() == expected
assert not subprocess.check_output(['git', 'status', '--porcelain'], cwd=repo).strip()
command = [sys.executable, '-B', str(repo / 'packaging/h025/rebuild/build-optiscaler-cross.py'),
           '--repo', str(repo), '--out', str(root / 'build/core'),
           '--tools-root', str(toolchain / 'tools'), '--jobs', '4', '--clean',
           '--shader-compiler', str(toolchain / 'sm5/compiler/compile.exe'),
           '--windows-runner', str(toolchain / 'sm5/assets/wibo-x86_64')]
temp = root / 'build/core-temp'
temp.mkdir(exist_ok=True)
environment = {**os.environ, 'PYTHONDONTWRITEBYTECODE': '1', 'TMPDIR': str(temp)}
started = datetime.now(timezone.utc).isoformat()
begin = time.monotonic()
print('Starting clean Windows core build for ' + expected, flush=True)
with (root / 'build/core-console.log').open('x') as output:
    result = subprocess.run(command, cwd=repo, env=environment, stdout=output, stderr=subprocess.STDOUT)
receipt = {'command': command, 'cwd': str(repo), 'source_commit': expected,
           'started_utc': started, 'finished_utc': datetime.now(timezone.utc).isoformat(),
           'seconds': round(time.monotonic() - begin, 3), 'exit_code': result.returncode,
           'console_log': str(root / 'build/core-console.log'),
           'physical_gpu_executed': False, 'game_executed': False}
(root / 'build/core-execution.json').write_text(json.dumps(receipt, indent=2) + '\n')
print(json.dumps(receipt), flush=True)
raise SystemExit(result.returncode)
