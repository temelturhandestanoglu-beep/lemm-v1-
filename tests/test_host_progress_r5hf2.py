#!/usr/bin/env python3
"""Exercise the actual fixed-size shared journal and phase scopes on CPU."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess

ROOT = Path(__file__).resolve().parents[1]

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--out', type=Path, required=True)
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    binary = args.out / 'host-progress'
    command = ['c++', '-std=c++20', '-O1', '-g', '-pthread', '-Wall', '-Wextra', '-Werror',
               '-fsanitize=address,undefined', '-fno-pie', '-no-pie', '-I'+str(ROOT/'OptiScaler'),
               str(ROOT/'tests/host_progress_r5hf2.cpp'), '-o', str(binary)]
    built = subprocess.run(command, text=True, capture_output=True)
    (args.out/'compile.log').write_text(built.stdout+built.stderr)
    result = built if built.returncode else subprocess.run(
        [str(binary)], text=True, capture_output=True, timeout=30,
        env={**os.environ, 'ASAN_OPTIONS': 'detect_leaks=0'})
    (args.out/'run.log').write_text(result.stdout+result.stderr)
    print(result.stdout+result.stderr, end='')
    if result.returncode:
        return result.returncode
    fixture = ROOT/'tests/host_progress_win_boundary'
    mapping = args.out/'host-progress-mapping'
    built = subprocess.run(['c++','-std=c++20','-O1','-g','-Wall','-Wextra','-Werror',
                            '-fsanitize=address,undefined','-fno-pie','-no-pie',
                            '-I'+str(fixture),'-I'+str(ROOT/'OptiScaler'),str(fixture/'test.cpp'),
                            '-o',str(mapping)],text=True,capture_output=True)
    (args.out/'mapping-compile.log').write_text(built.stdout+built.stderr)
    mapped = built if built.returncode else subprocess.run(
        [str(mapping)],text=True,capture_output=True,timeout=30,
        env={**os.environ,'ASAN_OPTIONS':'detect_leaks=0'})
    (args.out/'mapping-run.log').write_text(mapped.stdout+mapped.stderr)
    print(mapped.stdout+mapped.stderr,end='')
    files = ['OptiScaler/diagnostics/HostProgressState.h', 'OptiScaler/diagnostics/HostProgress.h']
    (args.out/'results.json').write_text(json.dumps({
        'passed': result.returncode == 0 and mapped.returncode == 0,
        'source_sha256': {name: hashlib.sha256((ROOT/name).read_bytes()).hexdigest() for name in files},
        'scope': 'Actual journal, Scope/Call and Mapping class; deterministic Windows memory-map/clock/thread boundary. No actual Windows kernel, GPU or game execution.'
    }, indent=2)+'\n')
    return mapped.returncode

if __name__ == '__main__':
    raise SystemExit(main())
