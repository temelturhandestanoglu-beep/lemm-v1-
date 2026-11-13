#!/usr/bin/env python3
"""Run the real CrashSnap implementation against controlled Win32 boundaries.

This is a CPU concurrency/failure test, not execution on Windows or a real minidump.
"""
import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out', type=Path, required=True)
    parser.add_argument('--case', action='append', help='Run only a named scenario (repeatable)')
    parser.add_argument('--host-only', action='store_true', help='Run only helper-host startup wait scenarios')
    parser.add_argument('--ubsan', action='store_true', help='Check portable fixture execution for undefined behavior')
    args = parser.parse_args()
    out = args.out.resolve()
    out.mkdir(parents=True, exist_ok=True)
    compiler = os.environ.get('CXX') or shutil.which('clang++') or shutil.which('g++')
    if not compiler:
        raise SystemExit('A host C++ compiler is required')
    cases = ['handler_io', 'copied_context', 'second_crash', 'concurrent_crash', 'worker_fault', 'stop_idle',
             'stop_capture', 'stop_publish', 'stop_write', 'before_ready', 'dbghelp_failure', 'thread_failure',
             'event_failure', 'handler_failure', 'pin_failure', 'disk_failure', 'dump_failure',
             'filter', 'filter_reentry', 'null_context']
    if args.case:
        if any(case not in cases for case in args.case):
            parser.error('Unknown scenario')
        cases = args.case
    sanitizer = ['-fsanitize=undefined', '-fno-sanitize-recover=all'] if args.ubsan else []
    report = {'windows_executed': False, 'real_dump_written': False, 'undefined_sanitizer': args.ubsan, 'suites': []}
    for arch in (() if args.host_only else ('x64', 'x86')):
        exe = out / ('crashsnap-' + arch)
        cmd = [compiler, *sanitizer, '-std=c++20', '-pthread', '-O1', '-g', '-Wall', '-Wextra', '-Werror',
               '-Wno-format', '-Wno-unused-parameter', '-I', str(ROOT/'tests/crashsnap-win-stubs'),
               '-D_M_X64' if arch == 'x64' else '-D_M_IX86',
               str(ROOT/'tests/crashsnap_fixture.cpp'), '-o', str(exe)]
        # Baseline lacks the stop hook; keeping the fixture buildable makes the original
        # unsafe handler fail on behavior (synchronous I/O), rather than on a missing symbol.
        if 'void DisableCrashSnap(' not in (ROOT/'OptiScaler/dlssnr/amd/CrashSnap.cpp').read_text():
            cmd.insert(-2, '-DCRASHSNAP_LEGACY')
        compiled = subprocess.run(cmd, text=True, capture_output=True)
        (out/(arch+'-compile.log')).write_text(compiled.stdout+compiled.stderr)
        suite = {'arch_branch': arch, 'compile_command': cmd, 'compile_exit': compiled.returncode, 'cases': []}
        report['suites'].append(suite)
        if compiled.returncode:
            print(compiled.stderr)
            continue
        for case in cases:
            try:
                result = subprocess.run([str(exe), case], text=True, capture_output=True, timeout=10)
                entry = {'name': case, 'exit_code': result.returncode, 'output': result.stdout+result.stderr}
            except subprocess.TimeoutExpired:
                entry = {'name': case, 'exit_code': -1, 'output': 'Fixture timeout: possible worker deadlock'}
            suite['cases'].append(entry)
            print(arch, case, 'PASS' if entry['exit_code'] == 0 else 'FAIL', entry['output'].strip())
    source = (ROOT/'tools/dx9-x86/host.cpp').read_text()
    begin = source.index('void WaitForOptiScalerThreads(HMODULE opti)')
    brace = source.index('{', begin)
    depth, end = 1, brace+1
    while depth:
        depth += (source[end] == '{') - (source[end] == '}')
        end += 1
    body = source[begin:end]
    fixture = out/'host_fixture.cpp'
    fixture.write_text((ROOT/'tests/crashsnap_host_fixture.cpp.in').read_text().replace('// PRODUCTION_WAIT_FUNCTION', body))
    host_exe = out/'crashsnap-host'
    cmd = [compiler, *sanitizer, '-std=c++20', '-O1', '-Wall', '-Wextra', '-Werror', '-Wno-missing-field-initializers',
           str(fixture), '-o', str(host_exe)]
    compiled = subprocess.run(cmd, text=True, capture_output=True)
    (out/'host-compile.log').write_text(compiled.stdout+compiled.stderr)
    host = {'compile_command': cmd, 'compile_exit': compiled.returncode, 'cases': []}
    report['host_suite'] = host
    if compiled.returncode:
        print(compiled.stderr)
    else:
        for case in ('worker_exclusion', 'legacy'):
            result = subprocess.run([str(host_exe), case], text=True, capture_output=True, timeout=10)
            entry = {'name': case, 'exit_code': result.returncode, 'output': result.stdout+result.stderr}
            host['cases'].append(entry)
            print('host', case, 'PASS' if result.returncode == 0 else 'FAIL', entry['output'].strip())
    report['passed'] = (all(s['compile_exit'] == 0 and len(s['cases']) == len(cases)
                            and all(c['exit_code'] == 0 for c in s['cases']) for s in report['suites'])
                        and host['compile_exit'] == 0 and len(host['cases']) == 2
                        and all(c['exit_code'] == 0 for c in host['cases']))
    (out/'results.json').write_text(json.dumps(report, indent=2)+'\n')
    return 0 if report['passed'] else 1


if __name__ == '__main__':
    sys.exit(main())
