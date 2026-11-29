#!/usr/bin/env python3
"""Catch rewritten historical build identities through the real x86 consumer.

The break under test is release.metadata() changing a source-built HF7 helper
into the unrelated legacy inherited-helper branch. No installer validator,
PE parser, hash function or package input is mocked or modified. This runs
PowerShell preflight against real binaries; it does not run a Windows game.
"""
from __future__ import annotations

import argparse
import copy
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
DEFAULT_BASE = Path('/workspace/library-files/lemmylevni-r5-hf7-full-20261129/validation/package')
DEFAULT_PACKAGE = Path('/workspace/library-files/lemmylevni-daniel-carrier-fix-20261129/package')
DEFAULT_PWSH = Path('/workspace/library-files/lemmylevni-r4-resume-20261128/toolchain/tools/pwsh-7.4.6/pwsh')
MANIFEST = 'installer/release-manifest.json'
CRITICAL = 'installer/critical-files.txt'
RUNTIME = 'installer/runtime-files.txt'
CATALOG = 'installer/components.json'
INFO = 'BUILD-INFO.json'
PAYLOAD = 'installer/h024/payload.json'
MUTABLE = {CATALOG, INFO, PAYLOAD, MANIFEST, CRITICAL, RUNTIME}
ROUTES = [
    ('x86-dx9', 0x014c, ['d3d9.dll'], 'x86', 'd3d9.dll', 'dx9', 'OptiScaler64'),
    ('x86-d3d10', 0x014c, ['d3d10.dll'], 'x86', 'dxgi.dll', 'dxgi', 'OptiScaler64'),
    ('x86-d3d11', 0x014c, ['d3d11.dll'], 'x86', 'dxgi.dll', 'dxgi', 'OptiScaler64'),
    ('x86-opengl', 0x014c, ['opengl32.dll'], 'x86', 'opengl32.dll', 'opengl', 'OptiScaler64'),
    ('x64-d3d12', 0x8664, ['d3d12.dll'], 'x64', 'dxgi.dll', 'none', ''),
]
CONSUMER = r'''param([string]$PackagePath,[string]$CasesPath,[string]$ResultPath)
$ErrorActionPreference='Stop'
$result=[ordered]@{package_seal_verified=$false;powershell_version=$PSVersionTable.PSVersion.ToString();cases=@()}
try {
 . (Join-Path $PackagePath 'installer/h024/transaction.ps1')
 H024-VerifyPackage $PackagePath
 $result.package_seal_verified=$true
 foreach($case in @(Get-Content -LiteralPath $CasesPath -Raw -Encoding UTF8|ConvertFrom-Json)){
  $row=[ordered]@{route=$case.route;passed=$false;stage='target';layout=$null;error_code=$null;message=$null}
  try {
   $pe=Get-H024TargetPe $case.target
   $row.stage='layout'
   $layout=Resolve-H024Layout $case.target $pe.bit auto auto
   $row.layout=$layout
   Assert-H024InstallApi $case.target $layout
   $row.stage='transport'
   Assert-H024Transport $PackagePath $layout
   $row.stage='complete';$row.passed=$true
  } catch {
   $row.error_code=$_.Exception.Data['H024Code'];$row.message=$_.Exception.Message
  }
  $result.cases+=([pscustomobject]$row)
 }
} catch {$result['fatal_error']=$_.Exception.Message;$result['fatal_code']=$_.Exception.Data['H024Code']}
[IO.File]::WriteAllText($ResultPath,($result|ConvertTo-Json -Depth 20),[Text.Encoding]::UTF8)
if(-not $result.package_seal_verified -or @($result.cases|Where-Object {-not $_.passed}).Count -or $result.cases.Count -ne 5){exit 1}
exit 0
'''


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def read(path):
    return json.loads(path.read_text(encoding='utf-8-sig'))


def sha(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def write(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, indent=2, ensure_ascii=False) + '\n', encoding='utf-8')


def require(value, message):
    if not value:
        raise ValueError(message)


def input_identity(directory):
    files = [MANIFEST, CRITICAL, RUNTIME, CATALOG, INFO, PAYLOAD,
             'installer/h024/transaction.ps1', 'installer/h024/layout.ps1',
             'installer/h024/components.ps1', 'installer/tr.ps1', 'installer/tr-TR.json',
             'opennr/OptiScaler.dll', 'opennr/MochizukiNative.dll',
             'opennr/x86/OptiScalerDx9Host.exe', 'opennr/x86/d3d9.dll',
             'opennr/x86/dxgi.dll', 'opennr/x86/opengl32.dll']
    return {name: {'bytes': (directory / name).stat().st_size, 'sha256': sha(directory / name)}
            for name in files}


def descriptors(catalog, info):
    bridges = [row for row in catalog['components'] if row['id'] == 'bridges']
    require(len(bridges) == 1, 'Expected the complete real bridges component')
    return {'helper_host': info['helper_host'], 'x86_transport': info['x86_transport'],
            'bridges.helper_host': bridges[0]['helper_host'], 'bridges.dxgi_proxy': bridges[0]['dxgi_proxy']}


def run_consumer(pwsh, script, package, cases, out, label):
    result_path, log = out / (label + '.json'), out / (label + '.log')
    command = [str(pwsh), '-NoProfile', '-NonInteractive', '-File', str(script),
               '-PackagePath', str(package), '-CasesPath', str(cases), '-ResultPath', str(result_path)]
    started = time.monotonic()
    with log.open('xb') as stream:
        process = subprocess.run(command, stdout=stream, stderr=subprocess.STDOUT, timeout=180)
    result = read(result_path) if result_path.is_file() else {'cases': [], 'package_seal_verified': False}
    row = {'package': label, 'argv': command, 'exit_code': process.returncode,
           'seconds': round(time.monotonic() - started, 3), 'log': log.name, 'log_sha256': sha(log),
           'result': result_path.name, 'result_sha256': sha(result_path) if result_path.is_file() else None}
    return row, result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--base', type=Path, default=DEFAULT_BASE)
    parser.add_argument('--package', type=Path, default=DEFAULT_PACKAGE)
    parser.add_argument('--pwsh', type=Path, default=DEFAULT_PWSH)
    parser.add_argument('--out', type=Path, required=True)
    args = parser.parse_args()
    for key, value in vars(args).items():
        require(not value.is_symlink(), 'Symlink argument: ' + key)
        setattr(args, key, value.resolve())
    require(not args.out.exists(), 'Evidence directory must be fresh')
    require(all(not args.out.is_relative_to(path) and not path.is_relative_to(args.out)
                for path in (REPO, args.base, args.package)), 'Evidence directory overlaps an input')
    release = load('transport_metadata_release', HERE / 'release.py')
    fixtures = load('transport_metadata_pe', REPO / 'packaging/v11/tests/fixtures.py')
    before = {'baseline': input_identity(args.base), 'delivered': input_identity(args.package)}
    require(before['baseline'][MANIFEST]['sha256'] == 'fe9bf652579ea1c78c92c3a3e22edb7b75a0b2e33a57b1862c66bc5ec1df8a32',
            'Expected the pinned complete HF7 baseline')
    require(before['delivered'][MANIFEST]['sha256'] == 'bca51dcacda4e9a212455696c6afc094b318ac6d3376ac6c888199883221a78d',
            'Expected the delivered carrier package as immutable fixture input')
    base_catalog, base_info = read(args.base / CATALOG), read(args.base / INFO)
    delivered_info, manifest = read(args.package / INFO), read(args.package / MANIFEST)
    snapshot = read(args.package / release.SOURCE)
    proof, _ = release.validate_test_results(args.package / release.TEST_EVIDENCE, snapshot,
                                           args.package / release.EVIDENCE / 'test-logs')
    native = release.file_identity(args.package / release.NATIVE)
    catalog, info, _ = release.metadata(base_catalog, base_info, delivered_info['source_revision'],
                                       delivered_info['source_tree'], read(args.package / release.BUILD),
                                       native, proof, delivered_info['package_source_manifest_sha256'])
    info['test_report_sha256'] = delivered_info['test_report_sha256']
    old_descriptors, new_descriptors = descriptors(base_catalog, base_info), descriptors(catalog, info)
    checks = [{'name': name, 'passed': old_descriptors[name] == new_descriptors[name]}
              for name in old_descriptors]
    role_checks = []
    for role, old in base_info['payload_roles'].items():
        current = info['payload_roles'][role]
        expected_revision = delivered_info['source_revision'] if role == 'native' else old['source_revision']
        role_checks.append({'role': role, 'passed': current['source_revision'] == expected_revision
                            and current['rebuilt'] is (role == 'native')
                            and current['inherited_pinned_binary'] is (role != 'native')})
    args.out.mkdir(parents=True)
    script = args.out / 'consumer.ps1'; script.write_text(CONSUMER, encoding='utf-8-sig')
    write(args.out / 'generated-components.json', catalog)
    write(args.out / 'generated-build-info.json', info)
    write(args.out / 'expected-historical-descriptors.json', old_descriptors)
    cases = []
    for route, machine, imports, architecture, proxy, api, runtime in ROUTES:
        target = args.out / (route + '.exe')
        target.write_bytes(fixtures.pe_bytes(imports, machine))
        cases.append({'route': route, 'target': str(target), 'imports': imports,
                      'expected': {'schema': 1, 'architecture': architecture, 'runtimeRoot': runtime,
                                   'proxy': proxy, 'x86Api': api}})
    case_path = args.out / 'cases.json'; write(case_path, cases)
    result = {'schema': 1, 'passed': False,
              'source_revision': subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=REPO, text=True).strip(),
              'producer_sha256': sha(HERE / 'release.py'), 'runner_sha256': sha(Path(__file__)),
              'consumer_sha256': sha(script), 'inputs': before, 'descriptor_checks': checks,
              'payload_role_checks': role_checks, 'commands': [], 'cases': [],
              'full_transaction_executed': False, 'powershell_executed': False,
              'windows_game_executed': False, 'gpu_executed': False, 'vendor_host_executed': False}
    try:
        with tempfile.TemporaryDirectory(prefix='transport-contract-', dir=args.package.parent) as temporary:
            stage = Path(temporary) / 'package'; stage.mkdir()
            names = [row['path'] for row in manifest['files']] + [MANIFEST, CRITICAL]
            require(len(names) == len(set(names)), 'Duplicate delivered inventory member')
            # No cross-device fallback: protected inputs must remain hardlinks,
            # and all six files the sealer/producer can write are private copies.
            release.hf7.stage_files(args.package, stage, names, MUTABLE)
            write(stage / CATALOG, catalog); write(stage / INFO, info); write(stage / PAYLOAD, info)
            release.seal.seal(stage, copy.deepcopy(manifest))
            release.seal.verify_seal(stage)
            result['generated_seal'] = {name: sha(stage / name) for name in (MANIFEST, CRITICAL, RUNTIME)}
            for label, package in [('baseline', args.base), ('generated', stage)]:
                command, observed = run_consumer(args.pwsh, script, package, case_path, args.out, label)
                result['powershell_executed'] = True
                result['commands'].append(command)
                require(observed.get('package_seal_verified') is True, label + ' failed real package seal verification')
                require(len(observed['cases']) == len(cases), label + ' did not execute all transport cases')
                for expected, actual in zip(cases, observed['cases']):
                    require(actual['route'] == expected['route'], 'Transport case order differs')
                    passed = actual['passed'] is True and actual['layout'] == expected['expected']
                    result['cases'].append(dict(package=label, **actual, expected_layout=expected['expected'],
                                                exit_code=0 if passed else 1))
                    print(label + '/' + actual['route'] + ': ' + ('PASS' if passed else 'FAIL ' + str(actual['message'])), flush=True)
        result['inputs_unchanged'] = before == {'baseline': input_identity(args.base), 'delivered': input_identity(args.package)}
        result['producer_unchanged'] = result['producer_sha256'] == sha(HERE / 'release.py')
        result['runner_unchanged'] = result['runner_sha256'] == sha(Path(__file__))
        result['passed'] = (all(row['passed'] for row in checks + role_checks)
                            and all(row['exit_code'] == 0 for row in result['cases'])
                            and all(row['exit_code'] == 0 for row in result['commands'])
                            and result['inputs_unchanged'] and result['producer_unchanged'] and result['runner_unchanged'])
    except Exception as error:
        result['error'] = str(error)
        raise
    finally:
        write(args.out / 'results.json', result)
    return 0 if result['passed'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
