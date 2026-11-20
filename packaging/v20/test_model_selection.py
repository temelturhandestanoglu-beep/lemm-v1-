#!/usr/bin/env python3
"""Exercise shipped Prepare and component refresh with owned filesystem fixtures."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile

from test_model_aliases import PINS, SIZES, sha, stage_model_scripts

HERE = Path(__file__).resolve().parent
FIXTURES = HERE / 'tests/fixtures'
CLASSIC, ALIAS, SMALL, INT4 = 'dlssnr.bin', 'CC_SILVER_AARDWOLD.bin', 'dlssnr-small.bin', 'dlssnr-int4.bin'
SMALL_ALIAS = 'CC_SMALL_FP8.bin'
IDS = {CLASSIC: 'classic', ALIAS: 'classic', SMALL: 'small', SMALL_ALIAS: 'small', INT4: 'int4'}
SHIPPED = 'shipped'
INI_PINS = {'OptiScaler.ini': 'f2e377347291d86a2ce64d5902743cbc6196562eb03b1d1873fcd14d03528d54',
            'dlssnr-amd.ini': '7c74b726699201cc88dedeb1ef29930d44c9e8cfc1f028191e647a15e09c5a82'}


def prepare(name, network, files, missing=None, **options):
    return dict(name=name, mode='prepare', network=network, files=files, missing=missing, ready=missing is None, **options)


def refresh(name, network, files, ready, **options):
    return dict(name=name, mode='refresh', network=network, files=files, ready=ready, **options)


def opti_flag_cases():
    # Hand-written requirements from Config::readBool + CustomOptional defaults.
    # Only Small exists. When both Classic and INT4 are required, assert both gaps.
    inputs = [
        ('aco-auto', 'MochizukiInt4=true\nMochizukiAco=auto', [CLASSIC, INT4]),
        ('original-numeric', 'MochizukiOriginalModel=1', []),
        ('int4-on-is-unset', 'MochizukiInt4=on', []),
        ('original-yes-is-unset', 'MochizukiOriginalModel=yes', []),
        ('aco-unrecognized', 'MochizukiInt4=true\nMochizukiAco=disabled', [CLASSIC, INT4]),
        ('aco-empty', 'MochizukiInt4=true\nMochizukiAco=', [CLASSIC, INT4]),
        ('aco-missing', 'MochizukiInt4=true', [CLASSIC, INT4]),
        ('aco-literal-false', 'MochizukiInt4=true\nMochizukiAco=FaLsE', []),
        ('opti-semicolon-value', 'MochizukiInt4=true ; comment', []),
        ('opti-hash-value', 'MochizukiInt4=true\nMochizukiAco=false # comment', [CLASSIC, INT4]),
        ('opti-quoted-value', 'MochizukiOriginalModel="true"', []),
        ('opti-duplicate', 'MochizukiOriginalModel=true\nMochizukiOriginalModel=auto', []),
        ('opti-literal', '# full comment\nmochizukioriginalmodel \t= \tTrUe\t ', [CLASSIC]),
        ('opti-unicode-space', 'MochizukiOriginalModel=\u00a0true', []),
        ('opti-nul-end', 'MochizukiOriginalModel=false\x00\nMochizukiOriginalModel=true', []),
    ]
    network = '[Network]\nModel=CC_SMALL_FP8'
    specs = []
    for name, flags, missing in inputs:
        opti_text = '\ufeff[ dLsSnR ]\nEnabled=true\n' + flags + '\n'
        specs.append(prepare('prepare-' + name, network, [SMALL], missing[0] if missing else None,
                             opti_text=opti_text, missing_models=missing))
        specs.append(refresh('refresh-' + name, network, [SMALL], not missing, opti_text=opti_text))
    return specs


def cases():
    old = '[Network]\nModel=old'
    small = '[Network]\nModel=CC_SMALL_FP8'
    long_optimized = '[Network]\nOptimized=0\nModel=CC_SILVER_AARDWOLD_OPTIMIZED'
    short_optimized = '\ufeff[NeTwOrK] # selected\nModel=OpTiMiZeD ; classic base\nOptimized=0'
    return [
        prepare('optimized-long-classic-only', long_optimized, [CLASSIC], converter_fails=True),
        prepare('optimized-short-cc-classic-only', short_optimized, [ALIAS], converter_fails=True),
        prepare('optimized-missing-classic-falls-back', long_optimized, [SMALL]),
        prepare('optimized-staged-corrupt-classic', short_optimized, [SMALL], CLASSIC, staged_invalid=CLASSIC),
        prepare('optimized-int4-still-required', long_optimized, [CLASSIC], INT4, int4=True, converter_fails=True),
        refresh('optimized-long-live-network', long_optimized, [CLASSIC], True, staged=['OptiScaler.ini'], opposite=small),
        refresh('optimized-short-x86-staged-cc', short_optimized, [ALIAS], True, x86=True,
                staged=['OptiScaler64'], opposite=small),
        refresh('optimized-corrupt-live-classic', long_optimized, [CLASSIC, SMALL], False, invalid=[CLASSIC]),
        refresh('optimized-followed-by-small', short_optimized+'\nModel=CC_SMALL_FP8\nOptimized=true', [CLASSIC], False),
        prepare('shipped-classic-legacy', SHIPPED, [CLASSIC, INT4]),
        prepare('shipped-classic-cc', SHIPPED, [ALIAS, INT4]),
        prepare('missing-network-file', None, [CLASSIC, INT4]),
        prepare('missing-model-key', '[Network]\nOptimized=0\n[Other]\nModel=small', [CLASSIC, INT4]),
        prepare('missing-network-fallback', None, [SMALL]),
        prepare('old-without-classic', old, [SMALL]),
        prepare('explicit-small', small, [CLASSIC, INT4], SMALL),
        prepare('explicit-experimental', '[Network]\nModel=experimental', [CLASSIC, INT4], SMALL),
        prepare('unknown-explicit', '[Network]\nModel=310.8 custom', [CLASSIC, INT4], SMALL),
        prepare('empty-explicit', '[Network]\nModel=  # not set', [CLASSIC, INT4], SMALL),
        prepare('unicode-space-is-part-of-unknown-value', '[Network]\nModel=\u00a0old', [CLASSIC, INT4], SMALL),
        prepare('embedded-soft-hyphen-is-unknown', '[Network]\nModel=o\u00adld', [CLASSIC, INT4], SMALL),
        prepare('old-original-spelling', '[Network]\nModel=original', [CLASSIC, INT4]),
        prepare('bom-duplicate-and-comments', '\ufeff[  NeTwOrK ] # official\n Model = experimental\n'
                ' MoDeL = 310.8  ; final\n[other]\nModel=small', [CLASSIC, INT4]),
        prepare('original-forces-classic', small, [SMALL], CLASSIC, original=True),
        prepare('int4-forces-classic', small, [SMALL, INT4], CLASSIC, int4=True),
        prepare('int4-requires-weights', small, [CLASSIC, SMALL], INT4, int4=True, converter_fails=True),
        prepare('optional-int4-failure-keeps-classic', old, [CLASSIC], converter_fails=True),
        prepare('aco-off-int4-uses-network', old, [CLASSIC, INT4], int4=True, aco=False),
        prepare('invalid-external-legacy-shadows-alias', old, [CLASSIC, ALIAS, SMALL, INT4], invalid=[CLASSIC]),
        prepare('invalid-staged-classic-shadows-small', old, [SMALL], CLASSIC, staged_invalid=CLASSIC),
        prepare('wrong-size-staged-classic-alias', old, [SMALL], CLASSIC, staged_invalid=ALIAS),
        prepare('explicit-recovery-changes-base', old, [INT4], extract='explicit'),
        prepare('bound-recovery-avoids-unneeded-automatic-source', old, [INT4], extract='bound'),
        prepare('automatic-recovery-changes-base', old, [INT4], extract='automatic'),
        refresh('live-network-classic', old, [CLASSIC], True),
        refresh('staged-network-small', small, [CLASSIC], False, staged=['dlssnr-amd.ini'], opposite=old),
        refresh('staged-network-classic', old, [CLASSIC], True, staged=['dlssnr-amd.ini'], opposite=small),
        refresh('live-network-with-staged-opti', small, [SMALL], False, original=True, staged=['OptiScaler.ini']),
        refresh('live-network-fallback', old, [SMALL], True),
        refresh('live-classic-cc-receipt', old, [ALIAS], True),
        refresh('live-small-cc-receipt', small, [SMALL_ALIAS], True),
        refresh('unverified-classic-shadows-verified-small', old, [CLASSIC, SMALL], False, unregistered=[CLASSIC]),
        refresh('bad-legacy-shadows-receipted-alias', old, [CLASSIC, ALIAS, SMALL], False, invalid=[CLASSIC]),
        refresh('wrong-size-live-alias', old, [ALIAS, SMALL], False, short_alias=True),
        refresh('bad-classic-pin-even-when-receipted', old, [CLASSIC], False, original=True, own_hash=[CLASSIC]),
        refresh('x86-runtime-installed', old, [CLASSIC], True, x86=True, staged=[]),
        refresh('x86-runtime-staged', old, [CLASSIC], True, x86=True, staged=['OptiScaler64'], opposite=small),
        refresh('staged-models-determine-fallback', old, [SMALL], True, staged=['dlssnr-amd'], opposite_classic=True),
        refresh('int4-without-weights', small, [CLASSIC, SMALL], False, int4=True),
    ] + opti_flag_cases()


def put(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)


def fixture(root, spec):
    stage, game = root/'stage', root/'game'
    layout = 'OptiScaler64' if spec.get('x86') else ''
    staged = spec.get('staged', []) + ([] if layout else ['OptiScaler'])
    for path in (stage/layout, game/layout, root/'package', root/'models'):
        path.mkdir(parents=True, exist_ok=True)
    ini = ('[DlssNr]\nEnabled=true\nMochizukiOriginalModel=%s\nMochizukiInt4=%s\nMochizukiAco=%s\n'
           % tuple(str(spec.get(k, default)).lower() for k, default in
                   [('original', False), ('int4', False), ('aco', True)])).encode()
    def base(name):
        return stage if spec['mode'] == 'prepare' or (layout or name) in staged else game
    cfg = base('OptiScaler.ini')/layout/'OptiScaler.ini'
    net = base('dlssnr-amd.ini')/layout/'dlssnr-amd.ini'
    if spec['network'] == SHIPPED:
        shutil.copyfile(FIXTURES/'opennr/OptiScaler.ini', cfg)
        shutil.copyfile(FIXTURES/'opennr/dlssnr-amd.ini', net)
    else:
        put(cfg, spec['opti_text'].encode() if 'opti_text' in spec else ini)
        if spec['network'] is not None:
            put(net, spec['network'].encode())
    if spec['mode'] == 'refresh':
        other = game if net.is_relative_to(stage) else stage
        put(other/layout/net.name, spec.get('opposite', '[Network]\nModel=experimental').encode())
        other = game if cfg.is_relative_to(stage) else stage
        put(other/layout/cfg.name, b'[DlssNr]\nMochizukiOriginalModel=false\n')
        if layout:
            for top in (stage, game):
                put(top/net.name, b'[Network]\nModel=small')
    model_dir = root/'models' if spec['mode'] == 'prepare' else base('dlssnr-amd')/layout/'dlssnr-amd'
    pins, rows = {}, []
    for name in spec['files']:
        path = model_dir/name
        put(path, ('owned sentinel: '+name).encode())
        if name in (ALIAS, SMALL_ALIAS) and not spec.get('short_alias'):
            with path.open('r+b') as stream:
                stream.truncate(SIZES[IDS[name]])
        actual = sha(path)
        if name not in spec.get('invalid', []) + spec.get('own_hash', []):
            pins[actual] = PINS[IDS[name]]
        if name not in spec.get('unregistered', []):
            rows.append(dict(path='/'.join(filter(None, [layout, 'dlssnr-amd', name])),
                             sha256=actual if name in spec.get('own_hash', []) else PINS[IDS[name]],
                             bytes=path.stat().st_size, architecture='data', exports_sha256=''))
    if spec.get('opposite_classic'):
        put(game/layout/'dlssnr-amd'/CLASSIC, b'live model will be replaced')
    if spec.get('staged_invalid'):
        put(stage/layout/'dlssnr-amd'/spec['staged_invalid'], b'invalid staged classic')
    if spec.get('extract') or spec.get('converter_fails'):
        # CI uses POSIX fixtures as native-process stand-ins. Execute the real
        # extractor/converter callers, identity checks, and output verification.
        if spec.get('extract'):
            source = root/('package/nvngx_dlssnr.dll' if spec['extract']=='automatic' else 'source.dll')
            put(source, b'owned extractor input')
            if spec['extract'] == 'bound':
                binding = dict(schema=1, model_bytes=source.stat().st_size, has_classic=True, has_small=False,
                               model_sha256=sha(source), model_file=str(source))
                put(game/layout/'OptiScaler/model-source.json', json.dumps(binding).encode())
                # A stale pre-recovery requirement would incorrectly probe this invalid automatic source.
                (root/'package/nvngx_dlssnr.dll').mkdir()
            payload = b'recovered classic fixture'
            pins[hashlib.sha256(payload).hexdigest()] = PINS['classic']
            tool = root/'package/compat-model-tools/dlssnr_extract_model.exe'
            put(tool, b'#!/bin/sh\n[ "$#" -eq 2 ] || exit 3\nprintf "recovered classic fixture" > "$2/dlssnr.bin"\n')
            tool_pin = 'a710f1e405ccb9de8331cb4ec0e8f037dff316d707b5102fc1667dd02c4cba79'
        else:
            tool = root/'package/compat-model-tools/dlssnr-int4-weights.exe'
            put(tool, b'#!/bin/sh\nexit 7\n')
            tool_pin = '4bb465b5c4faee4063ddaae69b9006eb6c6609c6f3c2cc865668f85e9ee71580'
        tool.chmod(0o755)
        pins[sha(tool)] = tool_pin
    return dict(spec=spec, pins=pins, model_rows=rows, roots=staged, runtime=layout)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out', type=Path, required=True)
    parser.add_argument('--pwsh', default=shutil.which('pwsh'))
    parser.add_argument('--scripts', type=Path, help='Read already packaged installer/h024 scripts for comparison')
    args = parser.parse_args()
    if not args.pwsh or os.name != 'posix':
        parser.error('This CPU harness requires pwsh on a POSIX host for the native fixture processes')
    out = args.out.resolve()
    out.mkdir(parents=True, exist_ok=False)
    scripts = args.scripts.resolve() if args.scripts else stage_model_scripts(out/'scripts', FIXTURES/'base164-assets.ps1')
    for name, digest in INI_PINS.items():
        assert sha(FIXTURES/'opennr'/name) == digest
    env = dict(os.environ, POWERSHELL_TELEMETRY_OPTOUT='1', POWERSHELL_UPDATECHECK='Off')
    env.pop('LOCALAPPDATA', None)
    results = []
    for spec in cases():
        with tempfile.TemporaryDirectory(dir=out) as temp:
            root = Path(temp)
            (root/'case.json').write_text(json.dumps(fixture(root, spec)))
            command = [args.pwsh, '-NoProfile', '-NonInteractive', '-File', str(HERE/'tests/model-selection.Tests.ps1'),
                       '-Scripts', str(scripts), '-CaseRoot', str(root)]
            run = subprocess.run(command, capture_output=True, text=True, timeout=90, env=env)
            (out/(spec['name']+'.log')).write_text(run.stdout+run.stderr)
            observed = json.loads((root/'actual.json').read_text()) if (root/'actual.json').exists() else {}
            expected_error = 'H024.MochiUnavailable' if spec.get('missing') else None
            passed = (run.returncode == 0 and observed.get('error_code') == expected_error
                      and observed.get('ready') is spec['ready'] and observed.get('ini_unchanged') is True
                      and (not spec.get('missing') or spec['missing'] in observed.get('error', ''))
                      and all(name in observed.get('error', '') for name in spec.get('missing_models', []))
                      and observed.get('game_unchanged') is True)
            if spec['network'] == SHIPPED:
                passed = passed and observed.get('shipped_profile') is True
            if spec.get('extract'):
                passed = passed and CLASSIC in observed.get('staged_models', [])
            results.append(dict(name=spec['name'], passed=passed, expected=spec, observed=observed, exit=run.returncode))
            print(spec['name'], 'PASS' if passed else 'FAIL', flush=True)
    report = dict(passed=all(r['passed'] for r in results), cases=results,
                  tested_scripts={name:sha(scripts/name) for name in ('assets.ps1', 'components.ps1', 'model-aliases.ps1',
                                                                     'model-selection.ps1') if (scripts/name).is_file()},
                  shipped_ini_sha256=INI_PINS, controlled_model_and_executable_hashes=True,
                  native_tools='owned POSIX process stand-ins', vendor_weights=False,
                  windows=False, gpu=False, full_installer=False)
    (out/'results.json').write_text(json.dumps(report, indent=2)+'\n')
    print(f"{sum(r['passed'] for r in results)}/{len(results)} passed")
    return 0 if report['passed'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
