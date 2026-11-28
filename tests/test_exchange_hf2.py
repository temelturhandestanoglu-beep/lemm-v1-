#!/usr/bin/env python3
"""Run the production Exchange/TransferUntil through deterministic OS boundaries.

The worker/game clocks and scheduling are controlled; no Windows/GPU execution
is claimed. Existing identity, partial-I/O and deadline cases remain included.
"""
import argparse
import json
import os
from pathlib import Path
import subprocess

ROOT = Path(__file__).resolve().parents[1]
REGRESSION = (
    'exact', 'partial-write', 'partial-read', 'hang', 'death', 'session', 'generation',
    'viewport', 'present', 'render', 'duplicate', 'early', 'future', '74', '76', '199', '201',
    'late-transport', 'startup-slow', 'no-wire-deadline',
)
HF2 = (
    'no-wire', 'no-wire-cleanup', 'queued-no-wire', 'prewrite-no-wire', 'attempted-zero-byte',
    'control-no-wire', 'partial-write-timeout', 'pending-snapshot', 'death', 'post-error',
    'read-error', 'wait-error', 'result-error', 'zero-count', 'terminate-fails',
    'magic', 'version', 'kind', 'bytes', 'session', 'render', 'present', 'key-generation',
    'viewport', 'generation', 'frame', 'zero-time', 'early-time', 'future-time', 'late-time',
)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--out', type=Path, required=True)
    output = parser.parse_args().out
    output.mkdir(parents=True, exist_ok=True)
    fixtures = ROOT / 'tests/host_deadline103'
    records = []
    for source, cases in (('exchange', REGRESSION), ('exchange_hf2', HF2)):
        binary = output / source
        subprocess.run([
            'c++', '-std=c++20', '-fshort-wchar', '-pthread', '-fsanitize=address,undefined',
            '-fno-pie', '-no-pie', '-I' + str(fixtures), '-I' + str(ROOT / 'tools/dx9-x86'),
            str(fixtures / (source + '.cpp')), '-o', str(binary),
        ], check=True)
        for name in cases:
            result = subprocess.run([str(binary), name], capture_output=True, text=True, timeout=10,
                                    env={**os.environ, 'ASAN_OPTIONS': 'detect_leaks=0'})
            (output / (source + '-' + name + '.log')).write_text(result.stdout + result.stderr)
            print(source, name, result.returncode, result.stderr.strip())
            records.append({'source': source, 'case': name, 'exit_code': result.returncode})
    (output / 'results.json').write_text(json.dumps({
        'cases': records, 'windows_executed': False, 'gpu_executed': False,
        'sanitizers': ['address', 'undefined'],
    }, indent=2) + '\n')
    return int(any(record['exit_code'] for record in records))


if __name__ == '__main__':
    raise SystemExit(main())
