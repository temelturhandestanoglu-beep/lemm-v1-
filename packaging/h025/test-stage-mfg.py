#!/usr/bin/env python3
"""Exercise the actual finalizer against a private full stage; never execute vendor DLLs."""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

p = argparse.ArgumentParser(description=__doc__)
p.add_argument('--package', required=True, type=Path)
p.add_argument('--out', required=True, type=Path)
a = p.parse_args()
a.out.mkdir(parents=True, exist_ok=True)
finalizer = Path(__file__).resolve().parents[1] / 'h024/finalize.py'
expected = {
    'OptiScaler/plugins/MFGUnlocker.asi': ('mfg/MFGUnlocker.dll', 'e6b6e6b70a6ed3af839c9647a32fc22660ae6b2d655062c5c072246c91fc10c7'),
    'OptiScaler/plugins/MFGUnlocker-LICENSE.txt': ('mfg/LICENSE.txt', '433da96087fd9b91afd44c6350ca92da53167c9636a0a71e428f71036d8c372f'),
    'OptiScaler/plugins/MFGUnlocker-NOTICE.md': ('mfg/NOTICE.md', '5e62fd8b80e448996c61db08e8cfaa623b2152c39172056fede57556ecb6ec8f'),
}
records = []

def run(stage, name, success):
    command = [sys.executable, str(finalizer), str(stage)]
    result = subprocess.run(command, capture_output=True, text=True)
    (a.out / (name + '.log')).write_text(result.stdout + result.stderr)
    records.append({'name': name, 'command': command, 'exit_code': result.returncode})
    (a.out / 'results.json').write_text(json.dumps(records, indent=2))
    assert (result.returncode == 0) == success, (name, result.stdout, result.stderr)

with tempfile.TemporaryDirectory(prefix='h025-finalizer-') as temp:
    stage = Path(temp) / 'package'
    shutil.copytree(a.package, stage)
    run(stage, 'prepare', True)
    rows = {}
    for line in (stage / 'installer/runtime-files.txt').read_text(encoding='utf-8-sig').splitlines():
        if not line or line.startswith('#'):
            continue
        target, digest, source = line.split('\t')
        assert target not in rows, ('duplicate target', target)
        rows[target] = (source, digest)
    for target, row in expected.items():
        assert rows.get(target) == row, ('MFG prerequisite absent or wrong', target, rows.get(target))
        assert hashlib.sha256((stage / row[0]).read_bytes()).hexdigest() == row[1]
    original = (stage / 'installer/runtime-files.txt').read_bytes()
    run(stage, 'repeat', True)
    assert (stage / 'installer/runtime-files.txt').read_bytes() == original
    for target, (source, digest) in expected.items():
        asset = stage / source
        before = asset.read_bytes()
        asset.write_bytes(before + b'corrupt')
        run(stage, 'reject-' + asset.name, False)
        asset.write_bytes(before)
    print('PASS: real finalizer deploys pinned MFG plugin and notices, stays idempotent, rejects all three changed assets')
