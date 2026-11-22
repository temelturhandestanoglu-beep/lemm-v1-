#!/usr/bin/env python3
"""Execute production PrepareTrust and NrExposureGain with CPU Load/linear-clamp sampling."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess

from scene_continuity25_inputs import exposure, registration, reprojected
from test_smooth_region163 import cpp, method

TESTS = Path(__file__).resolve().parent
SHADERS = Path('OptiScaler/legacy_motion/motion')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', type=Path, default=TESTS.parent)
    parser.add_argument('--out', type=Path, required=True)
    args = parser.parse_args()
    out = args.out.resolve()
    out.mkdir(parents=True, exist_ok=True)
    shaders = args.root.resolve() / SHADERS
    hlsl = shaders / 'NrExposureTrust.hlsl'
    body = method(hlsl.read_text(), 'void PrepareTrust(')
    (out / 'PrepareTrust.hlsl').write_text(body)
    # Use the same bounds-checked Load and HLSL vector conversions as the F5 guide tests.
    prelude = (TESTS / 'f5_guide_shader_fixture.cpp.in').read_text().split(
        'template<class T> using RWTexture2D')[0]
    fixture = (TESTS / 'scene_continuity25.cpp.in').read_text()
    unit = out / 'probe.cpp'
    unit.write_text(prelude + fixture.replace('// @PREPARE_TRUST@', cpp(body)))
    runner = out / 'probe'
    subprocess.run(['c++', '-std=c++20', '-O1', '-ffp-contract=off', '-fsanitize=undefined',
                    '-fno-sanitize-recover=all', '-I', shaders, unit, '-o', runner], check=True)
    cases = [('alias24', registration(24, 24, (7, 7)), 1.),
             ('alias31', registration(31, 19, (10, 6)), 1.)]
    for gain in [1.2, .85]:
        cases.append((f'clean-{gain}', exposure(gain, False), gain))
        for label, vector, expected in [('correct', (-4, 2), gain), ('flip', (4, -2), 1.),
                                        ('double', (-8, 4), 1.)]:
            cases.append((f'{label}-{gain}', reprojected(gain, vector), expected))
    records = []
    for name, scene, expected in cases:
        for guard in [0, 1]:
            path = out / f'{name}-{guard}.in'
            path.write_bytes(scene.encode(guard, bytes(len(scene.now))))
            value, *ratios = map(float, subprocess.check_output([runner, path], text=True).split())
            goal = expected if guard else 1.
            passed = len(ratios) == 9 and abs(value - goal) < 2e-5
            if not guard:
                passed = passed and ratios == [0.] * 9
            records.append(dict(case=name, guard=guard, gain=value, expected=goal, ratios=ratios, passed=passed))
            print(name, guard, 'gain', value, 'expected', goal, 'PASS' if passed else 'FAIL')
    report = {'source_sha256': {p.name: hashlib.sha256(p.read_bytes()).hexdigest()
                                for p in [hlsl, shaders/'NrLocalConfidence.hlsli']}, 'cases': records}
    (out / 'results.json').write_text(json.dumps(report, indent=2) + '\n')
    return 0 if all(r['passed'] for r in records) else 1


if __name__ == '__main__':
    raise SystemExit(main())
