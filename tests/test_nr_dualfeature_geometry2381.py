#!/usr/bin/env python3
"""Execute the production IFeature declaration and implementation on the CPU.

A live NR profile edit must not change an already-created upscaler's split
geometry or remove its enlargement stage. NGX parameter storage, Config and
State are controlled boundaries; no Windows, driver or GPU execution is claimed.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess


CASES = ('live-off', 'profile-edits', 'live-on', 'split-preference',
         'enlargement-stage', 'reinitialize', 'failed-init', 'dynamic-render')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--repo', type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument('--out', type=Path, required=True)
    args = parser.parse_args()
    root, out = args.repo.resolve(), args.out.resolve()
    out.mkdir(parents=True, exist_ok=False)
    paths = ('OptiScaler/upscalers/IFeature.h', 'OptiScaler/upscalers/IFeature.cpp')
    production = [re.sub(r'^\s*#(?:include|pragma once).*$', '', (root / path).read_text(), flags=re.M)
                  for path in paths]
    fixture = Path(__file__).with_suffix('.cpp.in')
    source = fixture.read_text().replace('// @HEADER@', production[0]).replace('// @BODY@', production[1])
    generated, binary = out / 'dualfeature.cpp', out / 'dualfeature'
    generated.write_text(source)
    command = ['c++', '-std=c++20', '-O1', '-g', '-Wall', '-Wextra', '-Werror',
               '-Wno-unused-parameter', '-Wno-sign-compare', '-fsanitize=address,undefined',
               '-fno-sanitize-recover=all', '-fno-omit-frame-pointer', '-fno-pie', '-no-pie',
               str(generated), '-o', str(binary)]
    build = subprocess.run(command, capture_output=True, text=True)
    (out / 'compile.log').write_text(build.stdout + build.stderr)
    sanitizer_options = os.environ.get('ASAN_OPTIONS', 'detect_leaks=1')
    rows = []
    if build.returncode:
        print(build.stderr)
    else:
        for case in CASES:
            result = subprocess.run([str(binary), case], capture_output=True, text=True, timeout=10,
                                    env={**os.environ, 'ASAN_OPTIONS': sanitizer_options})
            row = dict(case=case, exit_code=result.returncode, output=result.stdout + result.stderr)
            rows.append(row)
            (out / (case + '.log')).write_text(row['output'])
            print(('PASS ' if result.returncode == 0 else 'FAIL ') + case + ' ' + row['output'].strip())
    report = dict(compile_exit_code=build.returncode, compile_command=command,
                  cases=rows, passed=sum(row['exit_code'] == 0 for row in rows), total=len(CASES),
                  asan_options=sanitizer_options, windows_executed=False, gpu_executed=False,
                  production_sha256={path: hashlib.sha256((root / path).read_bytes()).hexdigest()
                                     for path in paths},
                  fixture_sha256=hashlib.sha256(fixture.read_bytes()).hexdigest(), scope=__doc__)
    (out / 'results.json').write_text(json.dumps(report, indent=2) + '\n')
    return int(build.returncode != 0 or len(rows) != len(CASES) or any(row['exit_code'] for row in rows))


if __name__ == '__main__':
    raise SystemExit(main())
