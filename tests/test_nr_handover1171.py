#!/usr/bin/env python3
"""Build and run tests/nr_handover1171.cpp. --mode red uses the 1.1.7 gates and
must reproduce the parked-backend stall; --mode green must pass every case."""
import argparse, json, subprocess, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
REQUIRED_RED = {'parked Daniel no longer blocks Daniel -> Mochizuki', 'parked Daniel no longer blocks NR Off'}
def main():
    p = argparse.ArgumentParser(); p.add_argument('--out', type=Path, required=True)
    p.add_argument('--mode', choices=('red', 'green'), required=True); a = p.parse_args()
    a.out.mkdir(parents=True, exist_ok=True); binary = a.out / ('nr_handover_' + a.mode)
    cmd = ['c++', '-std=c++20', '-O1', '-g', '-Wall', '-Wextra', '-Werror', '-fsanitize=address,undefined',
           '-fno-sanitize-recover=all', '-I' + str(ROOT / 'OptiScaler'), str(ROOT / 'tests/nr_handover1171.cpp'), '-o', str(binary)]
    if a.mode == 'red': cmd.insert(1, '-DLEMMY_BASELINE_117')
    subprocess.run(cmd, check=True)
    run = subprocess.run([str(binary)], capture_output=True, text=True, timeout=60)
    print(run.stdout + run.stderr)
    failed = {line[5:] for line in run.stdout.splitlines() if line.startswith('FAIL ')}
    (a.out / (a.mode + '.json')).write_text(json.dumps({'mode': a.mode, 'exit': run.returncode, 'failed': sorted(failed),
                                                        'gpu_executed': False}, indent=2) + '\n')
    if a.mode == 'green':
        return run.returncode
    if failed != REQUIRED_RED:
        print('RED mismatch: expected exactly', sorted(REQUIRED_RED), 'got', sorted(failed)); return 1
    print('RED reproduced'); return 0
if __name__ == '__main__': sys.exit(main())
