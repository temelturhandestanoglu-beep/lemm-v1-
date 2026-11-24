#!/usr/bin/env python3
"""Run production automatic NR/FG discovery against installer-shaped private stores."""
import argparse
import json
import os
from pathlib import Path
import subprocess

CASES = ['fresh', 'x86', 'custom-main-library', 'complete-local', 'complete-registry',
         'augment-fg', 'augment-nr', 'changed-fg', 'changed-nr', 'fg-only-keeps-store',
         'managed-missing-requested', 'explicit-partial', 'explicit-empty', 'managed-link-escape']


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--repo', type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument('--out', type=Path, required=True)
    args = parser.parse_args()
    out = args.out.resolve(); out.mkdir(parents=True, exist_ok=True)
    command = ['c++', '-std=c++20', '-O1', '-g', '-fsanitize=address,undefined',
               '-fno-sanitize-recover=all', '-fno-pie', '-no-pie',
               '-I' + str(args.repo / 'OptiScaler'),
               str(args.repo / 'tests/daniel_integrated_paths238.cpp'), '-o', str(out / 'paths')]
    compiled = subprocess.run(command, capture_output=True, text=True)
    (out / 'compile.log').write_text(compiled.stdout + compiled.stderr)
    rows = []
    if compiled.returncode:
        print(compiled.stderr)
    else:
        for case in CASES:
            result = subprocess.run([str(out / 'paths'), case, str(out / ('fixture-' + case))],
                                    capture_output=True, text=True,
                                    env={**os.environ, 'ASAN_OPTIONS': 'detect_leaks=0'})
            (out / (case + '.log')).write_text(result.stdout + result.stderr)
            rows.append(dict(case=case, exit_code=result.returncode))
            print(case, result.returncode, flush=True)
    passed = compiled.returncode == 0 and len(rows) == len(CASES) and all(row['exit_code'] == 0 for row in rows)
    (out / 'results.json').write_text(json.dumps(dict(passed=passed, compile_command=command,
        compile_exit_code=compiled.returncode, cases=rows, gpu_executed=False,
        windows_executed=False, boundary='Production path discovery; real files, injected model-index reader.'), indent=2) + '\n')
    return 0 if passed else 1


if __name__ == '__main__':
    raise SystemExit(main())
