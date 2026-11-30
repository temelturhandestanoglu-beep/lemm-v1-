#!/usr/bin/env python3
"""Execute F5 guide safety behavior on CPU; no Windows shader compiler or GPU runs."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess


SHADER_CASES = ('target-repair', 'repaired-quality', 'motion-direction', 'weak-rejected', 'flat-stable', 'strong-rejected',
                'weak-trusted', 'invalid-motion', 'invalid-evidence', 'invalid-mask', 'invalid-raw-motion', 'invalid-overlap-edge',
                'edge-group', 'out-of-range', 'measurement-disabled', 'mixed-reference', 'clean-workgroup-cost')
POLICY_CASES = ('capture-store', 'repaired-all-rejected', 'repaired-incomplete', 'repaired-continuity', 'unknown', 'source-required', 'fence-incomplete', 'fence-wrong', 'device-removed',
                'recovery', 'invalid-motion', 'scene-cut', 'warmup', 'statistics-invalid', 'flat-stable',
                'weak-rejected', 'all-rejected', 'delayed', 'stale', 'future', 'source-change', 'gap',
                'out-of-order', 'fence-change', 'current-invalid', 'reset')
READBACK_CASES = ('frozen-decision','early-cut-only','wrong-list-or-queue','delayed-producer','capture-before-reset', 'capture-old-session', 'fence-before-map', 'peek-consume', 'unsubmitted', 'wrong-submission', 'removed-device',
                  'map-failure-keeps-nr', 'statistics-disabled-keeps-nr', 'completed-and-delayed',
                  'wrong-current-frame', 'current-cut-stamp', 'transient-suppressed', 'reset')


def method(text, marker):
    start = text.index(marker)
    opening = text.index('{', start)
    end, depth = opening + 1, 1
    while depth:
        depth += (text[end] == '{') - (text[end] == '}')
        end += 1
    return text[start:end]


def readback_unit(root):
    source = root / 'OptiScaler/dlssnr/amd/F5LegacyFlow.cpp'
    text = source.read_text()
    implemented = 'bool F5LegacyFlow::PollSafety(' in text
    sections = [method(text, 'bool F5LegacyFlow::ReadSceneCut(')]
    if implemented:
        if 'bool F5LegacyFlow::ReadCurrentCut(' in text:
            sections += [method(text, 'bool F5LegacyFlow::ReadCurrentCut(')]
        sections += [method(text, marker) for marker in (
            'bool F5LegacyFlow::PollSafety(', 'bool F5LegacyFlow::Submitted(',
            'LegacyGuideSafety::Decision F5LegacyFlow::Safety(', 'bool F5LegacyFlow::CurrentSceneCut(', 'void F5LegacyFlow::Reset()')]
    fixture = Path(__file__).with_name('f5_readback_fixture.cpp.in').read_text()
    unit = fixture.replace('// @@PRODUCTION_METHODS@@', '\n'.join(sections))
    if implemented:
        unit = '#define F5_SAFETY_IMPLEMENTED\n' + unit
    return source, unit, READBACK_CASES if implemented else READBACK_CASES[:2]


def shader_unit(root):
    source = root / 'OptiScaler/dlssnr/amd/F5GuideCopy.h'
    text = source.read_text()
    shader = text.split('R"(', 1)[1].split(')";', 1)[0]
    shader = re.sub(r'^\s*(?:RW)?Texture2D<[^>]+>\s+\w+\s*:\s*register\([^)]*\);', '', shader, flags=re.M)
    shader = re.sub(r'^\s*RWByteAddressBuffer\s+\w+\s*:\s*register\([^)]*\);', '', shader, flags=re.M)
    shader = re.sub(r'cbuffer\s+\w+\s*:\s*register\([^)]*\)\s*\{[^}]*\}', '', shader)
    shader = re.sub(r'\[numthreads\([^]]*\)\]', '', shader)
    shader = re.sub(r'\s*:\s*SV_\w+', '', shader)
    shader = re.sub(r'\[unroll\]', '', shader)
    shader = re.sub(r'out float2 (\w+)', r'float2& \1', shader)
    shader = shader.replace('groupshared ', '').replace('void main(', 'void shaderMain(')
    entry = 'shaderMain(p,gi);' if 'uint gi' in shader else 'shaderMain(p);'
    fixture = Path(__file__).with_name('f5_guide_shader_fixture.cpp.in').read_text()
    return source, fixture.replace('// @@PRODUCTION_SHADER@@', shader).replace('// @@PRODUCTION_ENTRY@@', entry)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out', type=Path, required=True)
    parser.add_argument('--part', choices=('all', 'shader', 'policy', 'readback'), default='all')
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[1]
    out = args.out.resolve()
    out.mkdir(parents=True, exist_ok=False)
    parts = ('shader', 'policy', 'readback') if args.part == 'all' else (args.part,)
    results = []
    for part in parts:
        if part == 'shader':
            source, unit_text = shader_unit(root)
            cases = SHADER_CASES
        elif part == 'readback':
            source, unit_text, cases = readback_unit(root)
        else:
            source = root / 'OptiScaler/dlssnr/amd/LegacyGuideSafety.h'
            unit_text = (root / 'tests/legacy_guide_safety.cpp').read_text().replace(
                '"../OptiScaler/dlssnr/amd/LegacyGuideSafety.h"', '"dlssnr/amd/LegacyGuideSafety.h"')
            cases = POLICY_CASES
        before = source.read_bytes()
        unit, binary = out / ('f5-' + part + '.cpp'), out / ('f5-' + part)
        unit.write_text(unit_text)
        command = ['c++', '-std=c++20', '-O1', '-g', '-pthread', '-fsanitize=undefined',
                   '-fno-sanitize-recover=all', '-I' + str(root / 'OptiScaler'), str(unit), '-o', str(binary)]
        build = subprocess.run(command, capture_output=True, text=True)
        (out / (part + '-compile.log')).write_text(build.stdout + build.stderr)
        records = []
        if build.returncode == 0:
            for case in cases:
                run = subprocess.run([str(binary), case], capture_output=True, text=True, timeout=20)
                record = {'case': case, 'exit_code': run.returncode, 'output': run.stdout + run.stderr}
                records.append(record)
                (out / (part + '-' + case + '.log')).write_text(record['output'])
                print(part, case, 'exit=' + str(run.returncode), record['output'].strip(), flush=True)
        else:
            print(build.stderr)
        results.append({
            'part': part, 'passed': build.returncode == 0 and len(records) == len(cases) and
                     all(record['exit_code'] == 0 for record in records),
            'compile_command': command, 'compile_exit_code': build.returncode,
            'source_sha256': hashlib.sha256(before).hexdigest(), 'source_unchanged': source.read_bytes() == before,
            'cases': records,
        })
    report = {
        'passed': all(result['passed'] and result['source_unchanged'] for result in results),
        'results': results, 'shader_compiled': False, 'gpu_executed': False, 'windows_executed': False,
        'scope': 'Portable policy; production HLSL body with CPU group primitives; production C++ readback bodies with modeled D3D12 boundaries.',
    }
    (out / 'results.json').write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n')
    return 0 if report['passed'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
