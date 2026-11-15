#!/usr/bin/env python3
"""Replay bridge sleep and XeLL markers using functions extracted from this checkout.

Catches a missing frame record after the host skips explicit sleep: the normal
SIMULATION_START recovery path must not repeat the skipped sleep. SDK boundaries
are spies; InputCommon::sleep and XeLL sleep/marker dispatch are production code.
"""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess


def function(source, signature):
    begin = source.index(signature)
    opening = source.index('{', begin)
    end, depth = opening + 1, 1
    while depth:
        depth += (source[end] == '{') - (source[end] == '}')
        end += 1
    return source[begin:end]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out', type=Path, required=True)
    parser.add_argument('--repo', type=Path, default=Path(__file__).resolve().parents[1])
    args = parser.parse_args()
    root, out = args.repo.resolve(), args.out.resolve()
    out.mkdir(parents=True, exist_ok=True)
    paths = {
        'input': root / 'OptiScaler/low_latency/input/input_common.cpp',
        'xell': root / 'OptiScaler/low_latency/low_latency_tech/ll_xell.cpp',
        'header': root / 'OptiScaler/low_latency/low_latency_tech/ll_xell.h',
    }
    sources = {key: path.read_text(encoding='utf-8-sig') for key, path in paths.items()}
    pieces = {
        'INPUT_SLEEP': function(sources['input'], 'InputResult InputCommon::sleep('),
        'INPUT_SLEEP_MODE': '\n'.join(function(sources['input'], signature) for signature in (
            'InputResult InputCommon::set_sleep_mode(', 'void InputCommon::apply_sleep_mode(')),
        'XELL_FUNCTIONS': '\n'.join(function(sources['xell'], signature) for signature in (
            'void XeLL::xell_sleep(', 'void XeLL::add_marker(',
            'void XeLL::sleep(', 'void XeLL::set_marker(')),
        'SKIP_BRIDGE_SLEEP': function(sources['header'], 'void SkipBridgeSleep(')
            if 'void SkipBridgeSleep(' in sources['header'] else '',
    }
    fixture = Path(__file__).with_name('bridge_xell_sleep.cpp.in').read_text()
    for key, piece in pieces.items():
        fixture = fixture.replace('// @' + key + '@', piece)
    cpp, exe = out / 'bridge-xell-sleep.cpp', out / 'bridge-xell-sleep'
    cpp.write_text(fixture)
    subprocess.run(['c++', '-std=c++20', '-Wall', '-Wextra', '-Werror',
                    '-Wno-unused-parameter', '-fsanitize=undefined',
                    '-fno-sanitize-recover=all', str(cpp), '-o', str(exe)], check=True)
    cases = ['target', 'native', 'other-pipe', 'pipeline-false', 'pipeline-zero',
             'tv-owner', 'interval-limit', 'config-limit', 'dynamic-mfg',
             'reflex-limit', 'rtss', 'sleep-mode-limit', 'legacy-off',
             'remote-context', 'other-caller', 'no-frame-id', 'other-tech', 'fg-off',
             'markers-only', 'uint32-wrap', 'game-copy-limit',
             'module-unavailable', 'proc-unavailable']
    results = {}
    for case in cases:
        result = subprocess.run([str(exe), case], capture_output=True, text=True, timeout=10)
        results[case] = dict(exit_code=result.returncode, output=(result.stdout + result.stderr).strip())
        print(case, results[case], flush=True)
    report = {
        'production_files': {str(paths[key].relative_to(root)): hashlib.sha256(paths[key].read_bytes()).hexdigest()
                             for key in paths},
        'results': results,
    }
    (out / 'results.json').write_text(json.dumps(report, indent=2) + '\n')
    return int(any(result['exit_code'] for result in results.values()))


if __name__ == '__main__':
    raise SystemExit(main())
