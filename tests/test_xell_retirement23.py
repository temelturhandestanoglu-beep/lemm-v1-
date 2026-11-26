#!/usr/bin/env python3
"""Execute real XeLL class/wrapper/manager code with a controlled SDK boundary.

Catches dropped owners/device refs after failed destroy, pending-state SDK use,
same-mode retry bypass, and private-XeLL replacement before accepted retirement.
This is CPU ownership evidence, not a Windows/GPU/input-latency result.
"""
from pathlib import Path
import argparse
import hashlib
import json
import os
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]


def function(text, signature):
    start = text.index(signature)
    opening = text.index('{', start)
    end, depth = opening + 1, 1
    while depth:
        depth += (text[end] == '{') - (text[end] == '}')
        end += 1
    return text[start:end]


def without_includes(text):
    return '\n'.join(line for line in text.splitlines()
                     if not line.startswith('#include') and line != '#pragma once')


def run(source, out):
    out.mkdir(parents=True, exist_ok=True)
    manifest = []
    fixture = (ROOT / 'tests/xell_retirement23.cpp.in').read_text()
    groups = {
        'REGISTRY': ('OptiScaler/low_latency/input/input_xell.cpp', [
            'static void AddContext(', 'static void RemoveContext(', 'static bool IsForeign(',
            'template <typename Fn, typename... Args> static xell_result_t CallReal(']),
        'WRAPPER': ('OptiScaler/low_latency/input/input_xell.cpp', [
            'bool InputXeLL::CreateReal(', 'xell_result_t InputXeLL::D3D12CreateContext(', 'xell_result_t InputXeLL::D3D12CreateLocalContext(',
            'xell_result_t InputXeLL::DestroyContext(']),
        'EXPORT': ('OptiScaler/low_latency/input/input_xell.cpp', [
            'XELL_EXPORT xell_result_t xellDestroyContext(']),
        'MANAGER': ('OptiScaler/low_latency/input/input_common.cpp', [
            'bool InputCommon::deinit_current_tech(', 'bool InputCommon::init_tech(',
            'bool InputCommon::update_low_latency_tech(',
            'InputResult InputCommon::set_async_marker(',
            'xell_context_handle_t InputCommon::xell_output_context(',
            'xell_context_handle_t InputCommon::acquire_xefg_xell(',
            'void InputCommon::release_xefg_xell(']),
    }
    common = (source / 'OptiScaler/low_latency/input/input_common.cpp').read_text(encoding='utf-8-sig')
    if 'static bool XeLLRetirementPending(' in common:
        groups['MANAGER'][1].insert(0, 'static bool XeLLRetirementPending(')
    if 'static bool OutputMatchesDevice(' in common:
        groups['MANAGER'][1].insert(0, 'static bool OutputMatchesDevice(')
    for signature in ['bool InputCommon::retire_xefg_xell(', 'bool InputCommon::retry_xell_retirement(']:
        if signature in common:
            groups['MANAGER'][1].append(signature)
    for marker, (path, signatures) in groups.items():
        text = (source / path).read_text(encoding='utf-8-sig')
        bodies = []
        for signature in signatures:
            body = function(text, signature)
            bodies.append(body)
            manifest.append({'path': path, 'signature': signature,
                             'sha256': hashlib.sha256(body.encode()).hexdigest()})
        fixture = fixture.replace('@' + marker + '@', '\n\n'.join(bodies))
    for marker, path in [
        ('BASE', 'OptiScaler/low_latency/low_latency_tech/low_latency_tech.h'),
        ('TECH_HEADER', 'OptiScaler/low_latency/low_latency_tech/ll_xell.h'),
        ('TECH_BODY', 'OptiScaler/low_latency/low_latency_tech/ll_xell.cpp'),
    ]:
        text = (source / path).read_text(encoding='utf-8-sig')
        fixture = fixture.replace('@' + marker + '@', without_includes(text))
        manifest.append({'path': path, 'scope': 'entire file, includes omitted',
                         'sha256': hashlib.sha256(text.encode()).hexdigest()})
    generated = out / 'actual_xell_retirement.cpp'
    generated.write_text(fixture)
    (out / 'source_manifest.json').write_text(json.dumps(manifest, indent=2) + '\n')
    binary = out / 'actual_xell_retirement'
    command = ['g++', '-std=c++20', '-O1', '-g', '-Wall', '-Wextra', '-Werror',
               '-Wno-unused-parameter', '-Wno-unused-variable', '-Wno-misleading-indentation',
               '-Wno-changes-meaning',
               '-fsanitize=address,undefined', '-fno-sanitize-recover=all',
               '-fno-omit-frame-pointer', '-fno-pie', '-no-pie', '-pthread',
               '-I', str(source), str(generated), '-o', str(binary)]
    compile_run = subprocess.run(command, text=True, capture_output=True)
    (out / 'compile.log').write_text(compile_run.stdout + compile_run.stderr)
    if compile_run.returncode:
        print(compile_run.stderr)
        return compile_run.returncode
    env = os.environ.copy()
    env['ASAN_OPTIONS'] = 'detect_leaks=0:abort_on_error=1'
    env['UBSAN_OPTIONS'] = 'halt_on_error=1:print_stacktrace=1'
    scenarios = [
        'manager-device-switch', 'manager-same-native-alias', 'manager-same-com-identity', 'manager-output-borrowed',
        'manager-output-destroy-failure', 'manager-private-borrowed',
        'identity-direct-different', 'identity-direct-same',
        'device-reshade', 'device-native', 'device-owned-reshade', 'device-wrapper-no-d3d12',
        'device-original-no-d3d12', 'device-create-failure', 'device-two-instances',
        'game-failure', 'game-missing', 'game-null-handle', 'game-success', 'game-local',
        'output-success', 'output-failure', 'output-missing', 'output-same-mode-retry',
        'output-null-device', 'output-private-switch', 'output-native-transition',
        'output-last-ref', 'output-async-marker', 'xefg-success', 'xefg-failure', 'xefg-missing',
        'xefg-output-switch', 'direct-no-context', 'direct-failure-inactive',
        'direct-retry', 'direct-busy', 'direct-destroy-reentry', 'failed-create', 'healthy-api',
    ]
    results = []
    for scenario in scenarios:
        try:
            result = subprocess.run([str(binary), scenario], env=env, text=True,
                                    capture_output=True, timeout=20)
        except subprocess.TimeoutExpired:
            result = subprocess.CompletedProcess([str(binary), scenario], 124, '',
                                                 'Timeout: ownership/retry did not complete within 20 seconds\n')
        (out / (scenario + '.log')).write_text(result.stdout + result.stderr)
        results.append({'scenario': scenario, 'exit_code': result.returncode,
                        'stdout': result.stdout, 'stderr': result.stderr})
        print(('PASS ' if result.returncode == 0 else 'FAIL ') + scenario)
        if result.returncode:
            print(result.stderr.strip())
    summary = {'scope': 'actual XeLL class, wrapper and manager; controlled SDK/COM',
               'sanitizers': 'ASan + UBSan; leak detector disabled for deliberate failed-retirement retention',
               'passed': sum(r['exit_code'] == 0 for r in results),
               'failed': sum(r['exit_code'] != 0 for r in results), 'scenarios': results}
    (out / 'result.json').write_text(json.dumps(summary, indent=2) + '\n')
    return int(summary['failed'] != 0)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--source', type=Path, default=ROOT)
    parser.add_argument('--out', type=Path)
    args = parser.parse_args()
    if args.out:
        return run(args.source.resolve(), args.out.resolve())
    with tempfile.TemporaryDirectory(prefix='xell-retirement23-') as temporary:
        return run(args.source.resolve(), Path(temporary))


if __name__ == '__main__':
    raise SystemExit(main())
