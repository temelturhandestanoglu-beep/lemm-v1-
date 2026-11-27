#!/usr/bin/env python3
"""Exercise actual Context::buffer/destroy with Vulkan failure injection.

Compiles the entire production header, unchanged, against repository Vulkan
headers. Checks resource ownership, poison error outputs, diagnostic allocation failure,
original exception type/message and unchanged successful allocation semantics.
The fake Vulkan boundary does not execute a GPU or the Windows driver.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess

SOURCE = 'third_party/mochizuki/windows/src/core/nrvk.hpp'
CASES = ['create-host', 'create-device', 'no-device-type', 'no-host-type',
         'allocate-host', 'allocate-device', 'bind', 'diagnostic-allocation', 'map', 'map-host',
         'success-device', 'success-host', 'success-address', 'success-host-address',
         'success-disabled-address', 'failure-retry']


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--repo', type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument('--out', type=Path, required=True)
    parser.add_argument('--source-ref', help='Read the exact production header from this git revision')
    parser.add_argument('--header', type=Path, help='Use a complete header copy for mutation checks')
    args = parser.parse_args()
    repo, out = args.repo.resolve(), args.out.resolve()
    out.mkdir(parents=True, exist_ok=True)
    if args.source_ref and args.header:
        parser.error('--source-ref and --header are mutually exclusive')
    source = (args.header.read_bytes() if args.header else
              subprocess.check_output(['git', 'show', f'{args.source_ref}:{SOURCE}'], cwd=repo)
              if args.source_ref else (repo / SOURCE).read_bytes())
    (out / 'nrvk_under_test.hpp').write_bytes(source)
    fixture = repo / 'tests/nrvk_buffer_cleanup231.cpp'
    binary = out / 'nrvk-buffer-cleanup-test'
    command = ['g++', '-std=c++20', '-O1', '-g', '-Wall', '-Werror',
               '-Wno-missing-field-initializers', '-Wno-unused-parameter',
               '-Wno-misleading-indentation',
               '-fsanitize=address,undefined', '-fno-sanitize-recover=all',
               '-fno-omit-frame-pointer', '-fno-pie', '-no-pie', '-pthread',
               '-I' + str(out), '-I' + str(repo / Path(SOURCE).parent),
               '-I' + str(repo / 'external/vulkan/include'), str(fixture), '-o', str(binary)]
    built = subprocess.run(command, capture_output=True, text=True)
    (out / 'compile.log').write_text(built.stdout + built.stderr)
    results = []
    if built.returncode:
        print('COMPILE_FAIL', built.stderr[-12000:])
    else:
        for case in CASES:
            result = subprocess.run([str(binary), case], capture_output=True, text=True, timeout=15,
                                    env={**os.environ, 'ASAN_OPTIONS': 'detect_leaks=0',
                                         'LSAN_OPTIONS': 'detect_leaks=0'})
            output = result.stdout + result.stderr
            (out / (case + '.log')).write_text(output)
            results.append({'case': case, 'exit_code': result.returncode, 'output': output})
            print(('PASS' if result.returncode == 0 else 'FAIL'), case,
                  output.splitlines()[0] if output else '')
    report = {'schema': 1, 'scope': __doc__, 'source_ref': args.source_ref,
              'header_override': str(args.header) if args.header else None,
              'source_sha256': hashlib.sha256(source).hexdigest(),
              'fixture_sha256': hashlib.sha256(fixture.read_bytes()).hexdigest(),
              'runner_sha256': hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
              'compile_command': command, 'compile_exit': built.returncode,
              'cases': results, 'passed': sum(r['exit_code'] == 0 for r in results),
              'total': len(CASES), 'asan_ubsan': True, 'leak_sanitizer': False,
              'leak_sanitizer_limitation': 'LSan cannot run under this environment; Vulkan ownership is explicitly checked',
              'full_production_header_unchanged': True, 'gpu_executed': False,
              'windows_executed': False, 'vendor_runtime_executed': False}
    (out / 'results.json').write_text(json.dumps(report, indent=2) + '\n')
    print(f"{report['passed']}/{len(CASES)} cases passed; compile exit {built.returncode}")
    return int(built.returncode != 0 or report['passed'] != len(CASES))


if __name__ == '__main__':
    raise SystemExit(main())
