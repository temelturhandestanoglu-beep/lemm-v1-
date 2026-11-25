#!/usr/bin/env python3
"""Run the complete DLSSG producer adapter against bounded native/Win32 doubles."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess


ROOT = Path(__file__).resolve().parents[1]
CASES = ('roles', 'invalid', 'non-dxgi', 'retry', 'generation', 'nested', 'lookup-reentry', 'thread', 'install')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--repo', type=Path, default=ROOT)
    parser.add_argument('--out', type=Path, required=True)
    args = parser.parse_args()
    out = args.out.resolve()
    out.mkdir(parents=True, exist_ok=True)
    adapter = args.repo / 'OptiScaler/proxies/DlssgFrameRoleHook.h'
    scope = args.repo / 'OptiScaler/low_latency/ProducerFrameRole.h'
    fixture = Path(__file__).with_name('dlssg_frame_role_hook.cpp.in')
    if not adapter.is_file():
        message = 'DLSSG native-attempt producer role adapter is missing'
        (out / 'results.json').write_text(json.dumps(dict(passed=False, error=message)) + '\n')
        print(message)
        return 1
    adapter_bytes, scope_bytes, fixture_bytes = adapter.read_bytes(), scope.read_bytes(), fixture.read_bytes()
    production = re.sub(r'^\s*#(?:include|pragma)[^\n]*\n', '', adapter_bytes.decode(), flags=re.M)
    scope_source = re.sub(r'^\s*#pragma[^\n]*\n', '', scope_bytes.decode(), flags=re.M)
    unit = fixture_bytes.decode().replace('// @SCOPE@', scope_source).replace('// @ADAPTER@', production)
    source = out / 'dlssg_frame_role_hook.cpp'
    source.write_text(unit)
    binary = out / 'dlssg_frame_role_hook'
    command = ['c++', '-std=c++20', '-O1', '-g', '-Wall', '-Wextra', '-Werror',
               '-fsanitize=address,undefined', '-fno-sanitize-recover=all', '-fno-pie', '-no-pie',
               '-pthread', str(source), '-o', str(binary)]
    build = subprocess.run(command, capture_output=True, text=True)
    (out / 'compile.log').write_text(build.stdout + build.stderr)
    rows = []
    if build.returncode:
        print(build.stdout + build.stderr)
    else:
        for case in CASES:
            run = subprocess.run([str(binary), case], capture_output=True, text=True, timeout=15,
                                 env={**os.environ, 'ASAN_OPTIONS': 'detect_leaks=0'})
            output = run.stdout + run.stderr
            (out / (case + '.log')).write_text(output)
            rows.append(dict(case=case, exit_code=run.returncode, output=output))
            print(case, run.returncode, output.strip())
    unchanged = adapter.read_bytes() == adapter_bytes and scope.read_bytes() == scope_bytes
    passed = not build.returncode and len(rows) == len(CASES) and all(not row['exit_code'] for row in rows) and unchanged
    report = dict(passed=passed, compile_command=command, compile_exit_code=build.returncode, cases=rows,
                  production_sha256={str(adapter.relative_to(args.repo)): hashlib.sha256(adapter_bytes).hexdigest(),
                                     str(scope.relative_to(args.repo)): hashlib.sha256(scope_bytes).hexdigest()},
                  source_unchanged=unchanged, fixture_sha256=hashlib.sha256(fixture_bytes).hexdigest(),
                  windows_executed=False, vendor_binary_executed=False, gpu_executed=False,
                  boundary='Complete production Observe/Install and TLS Scope; external source-metadata, '
                           'file/code verification, Detours, module lifetime and native submission doubles.')
    (out / 'results.json').write_text(json.dumps(report, indent=2) + '\n')
    return int(not passed)


if __name__ == '__main__':
    raise SystemExit(main())
