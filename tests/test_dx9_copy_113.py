#!/usr/bin/env python3
"""Compile production host Frame/Reply/Run with counted Win32/D3D boundaries.

The entire Host class is extracted. Shader compilation, device/stage creation,
and shader drawing are outside this fixture. HostProgress is included unchanged
using its existing non-Windows boundary; there is no diagnostic wrapper model.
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
    repo = args.repo.resolve()
    args.out.mkdir(parents=True, exist_ok=True)
    host_text = (repo / 'tools/dx9-x86/host.cpp').read_text()
    host = definition(host_text, 'struct Host\n') + ';'
    substitutions = {
        '    bool DepthShaders(': '    bool DepthShaders() { return true; }',
        '    void DecodeDepth(': '    void DecodeDepth() { context->PackedDepthRead(); }',
        '    void ReleaseDepth(': '    void ReleaseDepth() {}',
        '    void Release(': '    void Release() { built = false; }',
        '    bool Hello(': '    bool Hello(const dx9wire::Hello&) { return true; }',
        '    Result Build(': '    Result Build(const dx9wire::Build&) { return Result::Ready; }',
        '    Result TakeDepth(': '    Result TakeDepth(const dx9wire::Depth&) { return Result::Ready; }',
    }
    for marker, stub in substitutions.items():
        host = host.replace(definition(host, marker), stub)
    wire = (repo / 'tools/dx9-x86/dx9_wire.h').read_text()
    wire_types = wire[wire.index('namespace dx9wire'):wire.index('struct Handle\n')] + '}\n'
    template = Path(__file__).with_name('dx9_copy_113.cpp.in').read_text()
    unit = template.replace('// @WIRE_TYPES@', wire_types).replace('// @HOST@', host)
    cpp = args.out / 'host_red113.cpp'
    cpp.write_text(unit)
    binary = args.out / 'host_red113'
    compiled = subprocess.run([
        'c++', '-std=c++20', '-fshort-wchar', '-pthread', '-g', '-O1',
        '-fsanitize=address,undefined', '-fno-pie', '-no-pie',
        '-I' + str(repo / 'OptiScaler'), str(cpp), '-o', str(binary)
    ], text=True, capture_output=True)
    (args.out / 'compile.log').write_text(compiled.stdout + compiled.stderr)
    if compiled.returncode:
        print(compiled.stderr)
        return compiled.returncode
    cases = (
        'memory-two-frames-no-gpu-drain',
        'ready-shared-two-frames-no-wait',
        'frame-end-defers-copy-check',
        'shared-copy-ack-after-proof',
        'shared-copy-150ms-late-not-fault',
        'shared-depth-150ms-late-not-fault',
        'packed-depth-150ms-late-not-fault',
        'fence-150ms-late-not-fault',
        'late-resume-original-ack-identity',
        'late-resume-deferred-status',
        'late-resume-old-proxy-failed-status',
        'late-resume-native-fallback-status',
        'run-drains-before-next-request',
        'run-two-frames-no-unsafe-reuse',
        'run-retains-identified-ack',
        'pending-stage-cannot-be-reentered',
        'copy-error-stays-fault',
        'fence-signal-error-stays-fault',
        'fence-registration-error-stays-fault',
        'fence-wait-error-stays-fault',
        'dead-peer-stops-copy-service',
        'present-device-loss-stays-fault',
        'fence-wait-cpu-budget',
    )
    rows = []
    metrics = []
    for case in cases:
        result = subprocess.run([str(binary), case], text=True, capture_output=True, timeout=10,
                                env={**os.environ, 'ASAN_OPTIONS': 'detect_leaks=0'})
        log = result.stdout + result.stderr
        (args.out / (case + '.log')).write_text(log)
        print(case, result.returncode, log.strip())
        rows.append({'case': case, 'exit_code': result.returncode, 'output': log.strip()})
        for line in result.stdout.splitlines():
            if line.startswith('METRIC '):
                metrics.append(json.loads(line[len('METRIC '):]))
    revision = subprocess.run(['git', '-C', str(repo), 'rev-parse', 'HEAD'], text=True,
                              capture_output=True, check=True).stdout.strip()
    report = {'revision': revision, 'cases': rows, 'metrics': metrics,
              'windows_executed': False, 'gpu_executed': False,
              'cpu_wait_measured': 'Linux thread CPU clock around actual extracted Host::Run, including Frame and deferred copy service',
              'production_host_class_extracted': True,
              'production_methods_replaced': list(substitutions),
              'production_sha256': {path: hashlib.sha256((repo / path).read_bytes()).hexdigest()
                                    for path in ('tools/dx9-x86/host.cpp', 'tools/dx9-x86/dx9_wire.h')},
              'sanitizers': ['address', 'undefined']}
    (args.out / 'results.json').write_text(json.dumps(report, indent=2) + '\n')
    return int(any(row['exit_code'] for row in rows))


if __name__ == '__main__':
    raise SystemExit(main())
