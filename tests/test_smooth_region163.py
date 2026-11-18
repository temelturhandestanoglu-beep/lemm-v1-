#!/usr/bin/env python3
"""Run production Smooth/CameraFuse HLSL bodies on CPU; no GPU or shader compiler."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess


CASES = (
    'tiny-weight-escape', 'tiny-weight-radius1', 'tiny-weight-radius2', 'tiny-weight-with-depth',
    'mixed-subthreshold', 'threshold-below', 'threshold-above',
    'hole-fill-four', 'opposite-cancel', 'normal-coherent',
    'all-subthreshold', 'zero-flow', 'zero-weight', 'uniform-low-weight',
    'three-moving', 'photometric-reject', 'depth-edge', 'convex-invariant',
)


def method(text, marker):
    start = text.index(marker)
    end = text.index('{', start) + 1
    depth = 1
    while depth:
        depth += (text[end] == '{') - (text[end] == '}')
        end += 1
    return text[start:end]


def cpp(text):
    text = re.sub(r'\[(?:unroll|loop|branch)\]', '', text)
    text = re.sub(r'\s*:\s*SV_\w+', '', text)
    text = text.replace('precise ', '').replace('inout float support', 'float& support')
    # All HLSL numeric arithmetic is float32; avoid C++ double literals.
    text = re.sub(r'(?<![\w.])(?:\d+\.\d*|\.\d+|\d+)(?:[eE][+-]?\d+)?(?![\w.])',
                  lambda m: m.group() + 'f' if '.' in m.group() or 'e' in m.group().lower() else m.group(), text)
    return text


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument('--out', type=Path, required=True)
    args = parser.parse_args()
    root, out = args.root.resolve(), args.out.resolve()
    out.mkdir(parents=True, exist_ok=False)
    paths = [root / 'OptiScaler/legacy_motion/motion/OpticalFlow_Hlsl.h',
             root / 'OptiScaler/legacy_motion/motion/CameraFusion_Hlsl.h']
    originals = [p.read_bytes() for p in paths]
    flow, camera = [b.decode() for b in originals]
    parts = [method(flow, marker) for marker in (
        'float SameSurface(', 'float LookWeight(')]
    if 'bool CameraSameMotion(' in camera:
        parts.append(method(camera, 'bool CameraSameMotion('))
    parts += [method(camera, marker) for marker in (
        'bool CameraExactStatic(', 'float CameraPhotoCost(', 'float2 CameraFuse(')]
    parts += [method(flow, marker) for marker in ('float4 SmoothRegion(', 'void Smooth(')]
    production = '\n\n'.join(parts)
    fixture = Path(__file__).with_name('smooth_region163_fixture.cpp.in').read_text()
    unit = out / 'smooth-region.cpp'
    unit.write_text(fixture.replace('// @@PRODUCTION_FUNCTIONS@@', cpp(production)))
    (out / 'extracted-production.hlsl').write_text(production)
    binary = out / 'smooth-region'
    command = ['c++', '-std=c++20', '-O1', '-g', '-ffp-contract=off',
               '-fsanitize=undefined', '-fno-sanitize-recover=all', str(unit), '-o', str(binary)]
    build = subprocess.run(command, capture_output=True, text=True)
    (out / 'compile.log').write_text(build.stdout + build.stderr)
    records = []
    if build.returncode:
        print(build.stderr)
    else:
        for case in CASES:
            run = subprocess.run([str(binary), case], capture_output=True, text=True, timeout=20)
            output = run.stdout + run.stderr
            records.append(dict(case=case, exit=run.returncode, output=output))
            (out / (case + '.log')).write_text(output)
            print(case, run.returncode, output.strip(), flush=True)
    unchanged = all(p.read_bytes() == b for p, b in zip(paths, originals))
    report = dict(
        passed=build.returncode == 0 and len(records) == len(CASES) and
               all(r['exit'] == 0 for r in records) and unchanged,
        source_unchanged=unchanged,
        source_sha256={str(p): hashlib.sha256(b).hexdigest() for p, b in zip(paths, originals)},
        compile_command=command, compile_exit=build.returncode, cases=records,
        scope='Extracted production SmoothRegion, CameraFuse and full Smooth output body; CPU float32 vectors, modeled textures and completed shared-memory barrier; FP16 output roundtrip. No upstream Match execution.',
        shader_compiled=False, gpu_executed=False, provider_executed=False,
    )
    (out / 'results.json').write_text(json.dumps(report, indent=2) + '\n')
    return 0 if report['passed'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
