#!/usr/bin/env python3
"""Complete B3 CPU acceptance, including deferred copy service and B2 ownership regressions."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
GROUPS = (
    'test_dx9_copy_113.py',
    'test_bridge_host_proxy_162.py',
    'test_host_fg_switch.py',
    'test_dx9_late_113.py',
    'test_exchange_hf2.py',
    'test_host_deadline102.py',
    'test_host_deadline103.py',
    'test_bridge_not_issued_r5hf2.py',
    'test_bridge_deferred_162.py',
    'test_dx9_adapter_237.py',
)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out', type=Path, required=True)
    parser.add_argument('--attempt', type=int, choices=(1, 2), required=True)
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=False)

    def run(name):
        output = args.out / name.removesuffix('.py')
        command = [sys.executable, str(ROOT / 'tests' / name), '--out', str(output)]
        result = subprocess.run(command, cwd=ROOT, text=True, capture_output=True, timeout=120,
                                env={**os.environ, 'ASAN_OPTIONS': 'detect_leaks=0'})
        (args.out / (name + '.log')).write_text(result.stdout + result.stderr)
        cases = None
        details = output / 'results.json'
        if details.exists():
            details = json.loads(details.read_text())
            cases = len(details['cases']) if 'cases' in details else len(details.get('exit_codes', {}))
        if name in ('test_bridge_deferred_162.py', 'test_bridge_host_proxy_162.py') and result.returncode == 0:
            cases = 1 # One executable asserts all negotiated/deferred/identity branches.
        row = {'group': name, 'exit_code': result.returncode, 'cases': cases, 'command': command}
        print(json.dumps(row), flush=True)
        return row

    with ThreadPoolExecutor(max_workers=2) as executor:
        rows = list(executor.map(run, GROUPS))
    paths = ('tools/dx9-x86/host.cpp', 'tools/dx9-x86/bridge.h', 'tools/dx9-x86/dx9_exchange.h', 'tools/dx9-x86/dx9_wire.h')
    report = {
        'item': 'B3', 'attempt': args.attempt, 'maximum_attempts': 2,
        'passed': all(row['exit_code'] == 0 for row in rows),
        'groups': rows, 'case_count': sum(row['cases'] or 0 for row in rows),
        'source_sha256': {path: hashlib.sha256((ROOT / path).read_bytes()).hexdigest() for path in paths},
        'windows_executed': False, 'gpu_executed': False,
        'scope': 'Production Host Frame/ResumeFrame/Run, actual Exchange/Bridge ownership regressions, existing protocol/proxy/transition safety',
    }
    (args.out / 'results.json').write_text(json.dumps(report, indent=2) + '\n')
    print(json.dumps({key: report[key] for key in ('item', 'attempt', 'passed', 'case_count')}))
    return 0 if report['passed'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
