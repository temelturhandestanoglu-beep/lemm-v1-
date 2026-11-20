#!/usr/bin/env python3
"""Run real Daniel runtime contract/path policy under ASan/UBSan; never execute vendor code.

Windows loader, registry, Detours, and HostStart remain unexecuted OS boundaries.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess

CASES = ['identity', 'new-identity', 'abi-layout', 'missing-exports', 'wrong-abi', 'wrong-version', 'null-version',
         'invalid-paths', 'host-refused', 'host-started', 'startup-preload-retry', 'startup-one-shot',
         'host-started-new', 'host-refused-new', 'host-new-old-loader', 'host-old-new-loader',
         'startup-concurrent', 'overlay-filter', 'private-config', 'paths-explicit', 'paths-local',
         'paths-registry', 'paths-no-index', 'paths-windows-traversal', 'paths-absolute-model', 'paths-link-escape', 'paths-custom-model', 'paths-unsafe-model', 'paths-bad-model-hash', 'paths-no-model', 'paths-invalid-explicit', 'paths-independent-fallback', 'game-id']

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--repo', type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument('--out', type=Path, required=True)
    parser.add_argument('--compiler', default=os.environ.get('CXX', 'c++'))
    args = parser.parse_args()
    root, out = args.repo.resolve(), args.out.resolve()
    out.mkdir(parents=True, exist_ok=True)
    headers = [root / 'OptiScaler/framegen/nvngx' / name for name in ['DanielHostContract.h', 'DanielRuntimePaths.h']]
    missing = [str(path) for path in headers if not path.exists()]
    if missing:
        message = 'FAIL: Daniel production runtime contract is missing: ' + ', '.join(missing)
        (out / 'red.log').write_text(message + '\n')
        print(message)
        return 1
    source = root / 'tests/daniel_runtime.cpp.in'
    binary = out / 'daniel_runtime'
    command = [args.compiler, '-x', 'c++', '-std=c++20', '-O1', '-g', '-Wall', '-Wextra', '-Werror',
               '-fsanitize=address,undefined', '-fno-sanitize-recover=all', '-fno-omit-frame-pointer',
               '-fno-pie', '-no-pie', '-pthread', '-I' + str(root / 'OptiScaler'), str(source), '-o', str(binary)]
    compile_run = subprocess.run(command, capture_output=True, text=True)
    (out / 'compile.log').write_text(compile_run.stdout + compile_run.stderr)
    records = []
    if compile_run.returncode:
        print(compile_run.stderr)
    else:
        for case in CASES:
            run = subprocess.run([str(binary), case, str(out / ('paths-' + case))], capture_output=True,
                                 text=True, env={**os.environ, 'ASAN_OPTIONS': 'detect_leaks=0'})
            records.append(dict(case=case, exit_code=run.returncode, stdout=run.stdout, stderr=run.stderr))
            (out / (case + '.log')).write_text(run.stdout + run.stderr)
            print(case, 'exit=' + str(run.returncode), run.stdout.strip(), run.stderr.strip(), flush=True)
    report = dict(compile_command=command, compile_exit_code=compile_run.returncode, cases=records,
                  production_sha256={p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in headers},
                  windows_executed=False, gpu_executed=False, real_host_executed=False,
                  boundary='Production portable HostArgs/Bootstrap/StartupGate/path discovery/config text; fake host exports; real temporary filesystem. Windows loader/Detours/registry unexecuted.')
    (out / 'results.json').write_text(json.dumps(report, indent=2) + '\n')
    return int(bool(compile_run.returncode) or any(r['exit_code'] for r in records))

if __name__ == '__main__':
    raise SystemExit(main())
