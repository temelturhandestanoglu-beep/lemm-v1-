#!/usr/bin/env python3
"""Exercise the production Match weight window, count its depth work and compare C4 bits."""
import argparse
import hashlib
from pathlib import Path
import subprocess

from test_smooth_region163 import cpp, method

ROOT = Path(__file__).resolve().parents[1]
HEADER = Path('OptiScaler/legacy_motion/motion/OpticalFlow_Hlsl.h')
BASE = ROOT / 'tests/fixtures/match_weights_c4.hlsl'


def weights(source):
    match = method(source, 'void Match(')
    body = match[match.index('float w[16];'):match.index('float2 inheritedPrediction')]
    helpers = source[source.index('float Match', source.index('float Distance(')):
                     source.index('// Sum of absolute differences')]
    return helpers + method(source, 'float LookWeight(') + '\n// Match window\n' + body


def counted(source):
    # Instrument only the actual depth conversion and depth similarity, excluding LookWeight.
    helpers, appearance = source.split('float LookWeight(', 1)
    helpers = helpers.replace('1.0 / max(', 'CountReciprocal() / max(')
    helpers = helpers.replace('exp(', 'DepthExp(')
    appearance, window = appearance.split('// Match window\n', 1)
    return (cpp(helpers + 'float LookWeight(' + appearance) +
            '\nvoid Window(int2 p, WindowResult& result) {\n' + cpp(window) +
            '\n    std::copy_n(w, 16, result.weights);\n    result.sum = weightTotal;\n}\n')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', type=Path, default=ROOT)
    parser.add_argument('--out', type=Path, required=True)
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    baseline = BASE.read_bytes()
    if hashlib.sha256(baseline).hexdigest() != 'f664f77258cf6769623c56454d9ea35d2507e99ae9b2df39aecf5efce0af5fc1':
        raise RuntimeError('C4 baseline weight fixture changed')
    prelude = (ROOT / 'tests/smooth_region163_fixture.cpp.in').read_text().split('// @@PRODUCTION_FUNCTIONS@@')[0]
    harness = (ROOT / 'tests/f5_cost25.cpp.in').read_text()
    functions = '\n'.join('namespace ' + name + ' {\n' + counted(source) + '\n}'
                          for name, source in [('c4', baseline.decode()), ('current', weights((args.root / HEADER).read_text()))])
    unit = args.out / 'weights.cpp'
    unit.write_text(prelude + harness.replace('// @@WEIGHTS@@', functions))
    binary = args.out / 'weights'
    subprocess.run(['c++', '-std=c++20', '-O1', '-ffp-contract=off', '-fsanitize=undefined',
                    '-fno-sanitize-recover=all', unit, '-o', binary], check=True)
    result = subprocess.run([binary], capture_output=True, text=True)
    print(result.stdout + result.stderr, end='')
    (args.out / 'weights.log').write_text(result.stdout + result.stderr)
    return result.returncode


if __name__ == '__main__':
    raise SystemExit(main())
