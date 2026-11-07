#!/usr/bin/env python3
"""Run real H024 asset preparation against a private closed-model/tool boundary.

Regression: a default FP8 install with valid classic weights must prepare the
optional INT4 choice before the menu can select it. The old selected-only gate
fails the positive cases and silently skips invalid converter/output cases.

No production test switches, vendor weights, PE execution or GPU claims.
The only substitutes are exact fixture material identities and the unavailable
Windows converter process. All preparation decisions and filesystem work are
performed by the actual production PowerShell functions.
"""

import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys


PINS = {
    "small": "7e966e2639dbec6596aa0bac3b8761137d2c40ca8cb4aca30df7ca10043c6e33",
    "classic": "2b41c888cf4155b8958c665ba64018ab0bd25c85fc71a2b6db86d0d04d1f7fbd",
    "int4": "22a0e2d3db1c2101a67e0d9aad066e0916afbc32cba47820f5ad24d46602319c",
    "converter": "4bb465b5c4faee4063ddaae69b9006eb6c6609c6f3c2cc865668f85e9ee71580",
}
MATERIAL = {
    "small": b"INT4 AVAILABILITY PRIVATE SMALL MODEL\n",
    "classic": b"INT4 AVAILABILITY PRIVATE CLASSIC MODEL\n",
    "int4": b"INT4 AVAILABILITY PRIVATE GENERATED WEIGHTS\n",
}
CONVERTER = r'''#!/usr/bin/env python3
import json, os, sys
from pathlib import Path
root = Path(os.environ['INT4_AVAILABILITY_CASE'])
spec = json.loads((root/'case.json').read_text())
with (root/'converter-calls.jsonl').open('a') as f:
    f.write(json.dumps({'args': sys.argv[1:]})+'\n')
if len(sys.argv) != 4:
    sys.exit(31)
source, data, output = [Path(p).resolve() for p in sys.argv[1:]]
runtime = root/'stage'/'OptiScaler64' if spec['x86'] else root/'stage'
if (source.read_bytes() != b'INT4 AVAILABILITY PRIVATE CLASSIC MODEL\n'
        or data != root/'package'/'compat-model-tools'/'int4'
        or output != runtime/'dlssnr-amd'/'dlssnr-int4.bin'):
    sys.exit(32)
if spec.get('converter_exit'):
    sys.exit(33)
output.write_bytes(b'invalid generated weights\n' if spec.get('bad_output')
                   else b'INT4 AVAILABILITY PRIVATE GENERATED WEIGHTS\n')
'''

# Expectations are literal scenarios, independent of production model policy.
CASES = [
    {"name": "x64-fp8-prepares-int4", "classic": True, "want_int4": True},
    {"name": "x86-fp8-prepares-host-int4", "classic": True, "x86": True,
     "classic_in_game": True, "want_int4": True},
    {"name": "fp8-only-remains-usable", "bad_tool": True, "want_int4": False},
    {"name": "invalid-classic-does-not-trigger-conversion", "classic": True,
     "bad_classic": True, "bad_tool": True, "want_int4": False},
    {"name": "cached-int4-needs-no-converter", "classic": True, "cached": True,
     "bad_tool": True, "want_int4": True, "want_calls": 0},
    {"name": "fp8-rejects-invalid-converter", "classic": True, "bad_tool": True,
     "want_error": "H024.Int4ToolIdentity", "want_calls": 0},
    {"name": "fp8-rejects-invalid-derived-hash", "classic": True,
     "bad_output": True, "want_error": "H024.Int4GenerationFailed"},
    {"name": "fp8-rejects-converter-failure", "classic": True,
     "converter_exit": True, "want_error": "H024.Int4GenerationFailed"},
    {"name": "selected-int4-still-works", "classic": True, "selected": True,
     "want_int4": True},
    {"name": "aco-off-preserves-choice-and-prepares-assets", "classic": True,
     "aco": False, "want_int4": True},
]


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def fingerprint(root):
    return {p.relative_to(root).as_posix(): sha(p)
            for p in sorted(root.rglob('*')) if p.is_file()}


def prepare_case(root, case):
    root.mkdir(parents=True)
    case = dict(case, x86=case.get('x86', False))
    (root/'case.json').write_text(json.dumps(case, indent=2)+'\n')
    game = root/'game'
    stage = root/'stage'
    runtime_stage = stage/'OptiScaler64' if case['x86'] else stage
    runtime_game = game/'OptiScaler64' if case['x86'] else game
    models = root/'models'
    for directory in (runtime_stage, runtime_game, models,
                      root/'package'/'compat-model-tools'/'int4'):
        directory.mkdir(parents=True, exist_ok=True)
    # Include unrelated live configuration and binaries: preparation must not
    # modify the game, whether the optional conversion succeeds or fails.
    (game/'Game.exe').write_bytes(b'PRIVATE GAME SENTINEL - NOT EXECUTED\n')
    (runtime_game/'OptiScaler.dll').write_bytes(b'PRIVATE EXISTING HOST\n')
    (runtime_game/'RTXMFG-Universal.json').write_text('{"multiplier": 6}\n')
    ini = ('[DlssNr]\nMochizukiInt4='+str(case.get('selected', False)).lower()+
           '\nMochizukiOriginalModel=false\nMochizukiAco='+
           str(case.get('aco', True)).lower()+'\nFastPasses=true\n'+
           '[FrameGen]\nEnabled=true\n')
    (runtime_stage/'OptiScaler.ini').write_text(ini)
    (runtime_game/'OptiScaler.ini').write_text(ini)
    (models/'dlssnr-small.bin').write_bytes(MATERIAL['small'])
    if case.get('classic'):
        classic = (runtime_game/'dlssnr-amd'/'dlssnr.bin'
                   if case.get('classic_in_game') else models/'dlssnr.bin')
        classic.parent.mkdir(parents=True, exist_ok=True)
        classic.write_bytes(b'INVALID CLASSIC MODEL\n' if case.get('bad_classic')
                            else MATERIAL['classic'])
    if case.get('cached'):
        (models/'dlssnr-int4.bin').write_bytes(MATERIAL['int4'])
    tool = root/'package'/'compat-model-tools'/'dlssnr-int4-weights.exe'
    tool.write_text(CONVERTER)
    tool.chmod(0o755)
    pins = [{'actual': hashlib.sha256(data).hexdigest(), 'pinned': PINS[name]}
            for name, data in MATERIAL.items()]
    pins.append({'actual': sha(tool), 'pinned': PINS['converter']})
    (root/'material-pins.json').write_text(json.dumps(pins, indent=2)+'\n')
    if case.get('bad_tool'):
        with tool.open('a') as stream:
            stream.write('\n# Changed converter must be rejected before execution.\n')
    return runtime_stage


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source', type=Path, required=True)
    parser.add_argument('--pwsh', type=Path, required=True)
    parser.add_argument('--out', type=Path, required=True)
    args = parser.parse_args()
    source, out = args.source.resolve(), args.out.resolve()
    if out.exists():
        parser.error('output must be a fresh directory to preserve RED/GREEN evidence')
    out.mkdir(parents=True)
    fixture = Path(__file__).with_name('installer-int4-availability.Tests.ps1')
    asset = source/'packaging/h024/overlay/installer/h024/assets.ps1'
    asset_sha = sha(asset)
    cases = []
    for case in CASES:
        case_root = out/case['name']
        runtime = prepare_case(case_root, case)
        before = fingerprint(case_root/'game')
        ini_before = (runtime/'OptiScaler.ini').read_bytes()
        env = dict(os.environ, INT4_AVAILABILITY_CASE=str(case_root),
                   LOCALAPPDATA=str(case_root/'empty-localappdata'),
                   PYTHONDONTWRITEBYTECODE='1')
        command = [str(args.pwsh), '-NoProfile', '-NonInteractive', '-File',
                   str(fixture), '-Source', str(source), '-CaseRoot', str(case_root)]
        process = subprocess.run(command, env=env, capture_output=True, text=True)
        (case_root/'process.log').write_text(process.stdout+process.stderr)
        observed_path = case_root/'observed.json'
        observed = json.loads(observed_path.read_text()) if observed_path.exists() else {}
        failures = []
        want_error = case.get('want_error', '')
        if not observed:
            failures.append('production preparation did not return an observation')
        elif want_error:
            if observed.get('success') or observed.get('error_code') != want_error:
                failures.append('expected '+want_error+', got '+json.dumps(observed))
        else:
            if not observed.get('success') or process.returncode != 0:
                failures.append('preparation failed: '+json.dumps(observed))
            else:
                ready = observed['ready']
                if ready['mochizuki'] is not True:
                    failures.append('usable FP8/INT4 files were not marked available')
                published = {row['path']: row for row in ready['files']}
                derived = runtime/'dlssnr-amd'/'dlssnr-int4.bin'
                want_int4 = case.get('want_int4', False)
                if want_int4:
                    if not derived.is_file() or derived.read_bytes() != MATERIAL['int4']:
                        failures.append('INT4 option assets were not prepared from valid classic weights')
                    row = published.get('dlssnr-amd/dlssnr-int4.bin', {})
                    if row.get('sha256') != PINS['int4'] or row.get('bytes') != len(MATERIAL['int4']):
                        failures.append('verified INT4 file was not published in the readiness record')
                elif derived.exists() or 'dlssnr-amd/dlssnr-int4.bin' in published:
                    failures.append('unavailable classic model produced a claimed INT4 asset')
        if fingerprint(case_root/'game') != before:
            failures.append('preparation modified live game files')
        if (runtime/'OptiScaler.ini').read_bytes() != ini_before:
            failures.append('optional asset preparation changed the selected model or other settings')
        if case.get('x86') and (case_root/'stage'/'dlssnr-amd').exists():
            failures.append('INT4 files escaped the x86 OptiScaler64 runtime root')
        calls_path = case_root/'converter-calls.jsonl'
        calls = calls_path.read_text().splitlines() if calls_path.exists() else []
        if 'want_calls' in case and len(calls) != case['want_calls']:
            failures.append('unexpected converter execution after identity validation or cache reuse')
        passed = not failures
        cases.append({'name': case['name'], 'passed': passed,
                      'process_exit': process.returncode, 'failures': failures,
                      'observed': observed, 'game_unchanged': fingerprint(case_root/'game') == before,
                      'settings_unchanged': (runtime/'OptiScaler.ini').read_bytes() == ini_before})
        print(('PASS ' if passed else 'FAIL ')+case['name'])
        for failure in failures:
            print('  '+failure)
    result = {
        'source': str(source), 'source_revision': subprocess.check_output(
            ['git', '-C', str(source), 'rev-parse', 'HEAD'], text=True).strip(),
        'production_asset_file': str(asset), 'production_asset_sha256': asset_sha,
        'production_asset_unchanged_during_tests': sha(asset) == asset_sha,
        'runner_sha256': sha(Path(__file__)), 'harness_sha256': sha(fixture),
        'substitutions': ['exact private model and converter material identities',
                          'Windows converter process represented by a private native script'],
        'real_behaviour': ['Prepare-H024Assets', 'selected-model requirement policy',
                           'model/converter/output validation branches', 'filesystem staging',
                           'readiness record', 'x86 runtime root routing'],
        'windows_executed': False, 'gpu_executed': False,
        'passed': sum(case['passed'] for case in cases), 'total': len(cases), 'cases': cases,
    }
    (out/'results.json').write_text(json.dumps(result, indent=2, ensure_ascii=False)+'\n')
    print(f"{result['passed']}/{result['total']} cases passed")
    return 0 if result['passed'] == result['total'] and sha(asset) == asset_sha else 1


if __name__ == '__main__':
    sys.exit(main())
