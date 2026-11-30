#!/usr/bin/env python3
"""Compile real Exchange and Bridge bodies around explicit OS/GPU boundaries.

This is a CPU fixture, not a Windows driver or GPU performance measurement.
No production body is copied into the template or reimplemented by the test.
The full Bridge class is extracted; only host launch, UI, stage construction,
and diagnostic output are replaced because they are outside these cases.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess


def definition(text, marker):
    start = text.index(marker)
    end = text.index('{', start) + 1
    depth = 1
    while depth:
        depth += (text[end] == '{') - (text[end] == '}')
        end += 1
    return text[start:end]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--repo', type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument('--out', type=Path, required=True)
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    repo = args.repo.resolve()
    bridge_text = (repo / 'tools/dx9-x86/bridge.h').read_text()
    bridge = definition(bridge_text, 'template <class Api> struct Bridge') + ';'
    substitutions = {
        '    bool Connect(': '    bool Connect(Device*) { return true; }',
        '    static DWORD WINAPI StartHost(': '    static DWORD WINAPI StartHost(void*) { return 1; }',
        '    bool Surface(': '    bool Surface() { return true; }',
        '    bool Ensure(': '    bool Ensure(Device*, UINT, UINT, uint32_t) { return true; }',
        '    void ReportExchange(': '    void ReportExchange(const char*) {}',
    }
    for marker, stub in substitutions.items():
        bridge = bridge.replace(definition(bridge, marker), stub)
    proxy_text = (repo / 'tools/dx9-x86/proxy.cpp').read_text()
    hook = definition(proxy_text, 'HRESULT STDMETHODCALLTYPE HookPresent(')
    template = Path(__file__).with_name('dx9_late_113.cpp.in').read_text()
    unit = template.replace('// @BRIDGE@', bridge).replace('// @HOOK_PRESENT@', hook)
    cpp = args.out / 'bridge_red113.cpp'
    cpp.write_text(unit)
    binary = args.out / 'bridge_red113'
    compile_result = subprocess.run([
        'c++', '-std=c++20', '-fshort-wchar', '-pthread', '-g', '-O1',
        '-fsanitize=address,undefined', '-fno-pie', '-no-pie',
        '-I' + str(Path(__file__).resolve().parent / 'host_deadline103'),
        '-I' + str(repo / 'tools/dx9-x86'), str(cpp), '-o', str(binary)
    ], text=True, capture_output=True)
    (args.out / 'compile.log').write_text(compile_result.stdout + compile_result.stderr)
    if compile_result.returncode:
        print(compile_result.stderr)
        return compile_result.returncode
    cases = (
        'T1-250ms-ack-retires-without-quarantine',
        'T1-250ms-pending-is-late',
        'T2-6000ms-stall-quarantines',
        'T2-dead-peer-is-fault',
        'T2-broken-pipe-is-fault',
        'T2-peer-wait-failure-is-fault',
        'T3-pending-stage-never-recaptured',
        'T4-eleventh-late-in-600-frames-faults',
        'T4-repeated-poll-is-one-late',
        'T4-expired-lates-do-not-accumulate',
        'T5-second-startup-frame-1500ms-ack',
        'T5-game-present120-still-warmup',
        'T5-game-present121-marks-late',
        'T5-restarted-host-warmup',
        'T5-startup-control-keeps30s',
        'late-session-mismatch-faults',
        'late-generation-mismatch-faults',
        'late-frame-mismatch-faults',
    )
    rows = []
    for case in cases:
        result = subprocess.run([str(binary), case], text=True, capture_output=True, timeout=10,
                                env={**os.environ, 'ASAN_OPTIONS': 'detect_leaks=0'})
        log = result.stdout + result.stderr
        (args.out / (case + '.log')).write_text(log)
        print(case, result.returncode, log.strip())
        rows.append({'case': case, 'exit_code': result.returncode, 'output': log.strip()})
    revision = subprocess.run(['git', '-C', str(repo), 'rev-parse', 'HEAD'], text=True,
                              capture_output=True, check=True).stdout.strip()
    report = {'revision': revision, 'cases': rows, 'windows_executed': False,
              'gpu_executed': False, 'production_exchange_included': True,
              'production_bridge_class_extracted': True,
              'production_methods_replaced': list(substitutions),
              'production_sha256': {path: hashlib.sha256((repo / path).read_bytes()).hexdigest()
                                    for path in ('tools/dx9-x86/bridge.h',
                                                 'tools/dx9-x86/dx9_exchange.h',
                                                 'tools/dx9-x86/dx9_wire.h')},
              'sanitizers': ['address', 'undefined']}
    (args.out / 'results.json').write_text(json.dumps(report, indent=2) + '\n')
    return int(any(row['exit_code'] for row in rows))


if __name__ == '__main__':
    raise SystemExit(main())
