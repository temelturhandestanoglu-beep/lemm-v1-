#!/usr/bin/env python3
"""Exercise real ColorEncoding methods at controlled DX12 allocation/recording boundaries.

The baseline compiles without the new preparation/accounting APIs. Its preparation
adapter does nothing, so prewarmed-run fails when the real Run tries to allocate
after the render-path allocation gate closes. This is a behavioral RED, not a
missing-symbol compiler failure. No shader execution or private host is simulated.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys

sys.dont_write_bytecode = True
from test_lmxxf_own_submit import function

ROOT = Path(__file__).resolve().parents[1]
CASES = ('empty', 'prewarmed-run', 'reuse-resize', 'allocation-failure', 'exact-bytes', 'run-contract')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--repo', type=Path, default=ROOT)
    parser.add_argument('--out', type=Path, required=True)
    args = parser.parse_args()
    repo, out = args.repo.resolve(), args.out.resolve()
    if out.is_relative_to(repo):
        parser.error('--out must be outside the source checkout')
    out.mkdir(parents=True, exist_ok=True)
    header = repo / 'OptiScaler/dlssnr/amd/ColorEncoding.h'
    fixture = Path(__file__).with_suffix('.cpp.in')
    production = header.read_text()
    unit = fixture.read_text()
    signatures = {
        '@CHECK@': 'static void Check(',
        '@BARRIER@': 'static void Barrier(',
        '@RUN@': 'ID3D12Resource* Run(',
    }
    for marker, signature in signatures.items():
        unit = unit.replace(marker, function(production, signature))
    for marker, signature in (
        ('@PREPARE@', 'void Prepare('),
        ('@BYTES@', 'std::uint64_t AllocationBytes('),
    ):
        unit = unit.replace(marker, function(production, signature) if signature in production else '')
    generated, executable = out / 'conversion.cpp', out / 'conversion'
    generated.write_text(unit)
    command = ['c++', '-std=c++20', '-O1', '-g', '-Wall', '-Wextra', '-Werror',
               '-fsanitize=address,undefined', '-fno-sanitize-recover=all', '-fno-pie', '-no-pie',
               str(generated), '-o', str(executable)]
    subprocess.run(command, check=True)
    results = []
    for case in CASES:
        run = subprocess.run([str(executable), case], capture_output=True, text=True, timeout=15,
                             env={**os.environ, 'ASAN_OPTIONS': 'detect_leaks=0'})
        output = run.stdout + run.stderr
        (out / (case + '.log')).write_text(output)
        print(output.rstrip(), flush=True)
        results.append({'case': case, 'exit_code': run.returncode})
    passed = all(case['exit_code'] == 0 for case in results)
    report = {
        'passed': passed, 'command': command, 'cases': results,
        'inputs': {str(path): hashlib.sha256(path.read_bytes()).hexdigest()
                   for path in (header, fixture, Path(__file__))},
        'scope': 'Actual production Check, Barrier, Run and available Prepare/AllocationBytes methods; '
                 'controlled DX12 device, COM references and command recording. Constructor/pipeline '
                 'compilation, GPU pixels and private Daniel host are outside this fixture.',
    }
    (out / 'results.json').write_text(json.dumps(report, indent=2) + '\n')
    return int(not passed)


if __name__ == '__main__':
    raise SystemExit(main())
