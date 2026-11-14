"""Actual PowerShell transaction and pinned helper-provenance regressions.

The tiny transaction package contains parser-only PE fixtures, never executed.
The helper checks require the actual released 1.5.6 helper, not a synthesized PE.
"""
import argparse
import copy
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import shutil
import struct
import subprocess

ROOT = Path(__file__).resolve().parents[1]
BASE_REVISION = 'd534b7083ad0b2836b5a7cc6d2436064376d9678'
BASE_ZIP_SHA = '19813a200a94887c0525bf1bde38d889e4516d68c4f9195a21e38da52eb02499'
HOST_SHA = '22d23d293c46bafea0579e883b2d9ff10e448e245033b125f2a8343a158cdb7f'
HOST_PATH = 'opennr/x86/OptiScalerDx9Host.exe'


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def write_json(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, indent=2) + '\n', encoding='utf-8')


def critical(package):
    paths = sorted(p for p in package.rglob('*') if p.is_file()
                   and p != package/'installer/critical-files.txt')
    (package/'installer/critical-files.txt').write_text(''.join(
        sha(p) + '\t' + p.relative_to(package).as_posix() + '\n' for p in paths))


def transaction_package(out, nr=False):
    spec = importlib.util.spec_from_file_location('pe_fixtures', ROOT/'packaging/v11/tests/fixtures.py')
    fixtures = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(fixtures)
    package = out/'transaction-package'
    shutil.copytree(ROOT/'packaging/h024/overlay/installer', package/'installer')
    (package/'opennr').mkdir()
    core = bytearray(fixtures.pe_bytes([], 0x8664))
    struct.pack_into('<H', core, 0x80+22, 0x2022)  # Parser-only x64 DLL, no exports.
    (package/'opennr/OptiScaler.dll').write_bytes(core)
    (package/'opennr/OptiScaler.ini').write_text('[DlssNr]\nEnabled=false\nNrBackend=mochizuki\n')
    (package/'opennr/dlssnr-amd.ini').write_text(
        '[Network]\n; Optimized varsayilani: 1 (Lemmylevni 1.3)\nOptimized = 1\n')
    (package/'payload').mkdir()
    data = package/'payload/runtime.dat'
    data.write_bytes(b'PRIVATE TRANSACTION FIXTURE - NEVER A RELEASE\n')
    (package/'installer/runtime-files.txt').write_text(
        'OptiScaler/runtime.dat\t' + sha(data) + '\tpayload/runtime.dat\n')
    def record(source, path, architecture):
        p = package/source
        return dict(source=source, path=path, scope='runtime', selector='',
                    sha256=sha(p), bytes=p.stat().st_size, architecture=architecture,
                    exports_sha256=hashlib.sha256(b'').hexdigest() if architecture=='x64' else '')
    components = [dict(id='core', name='Fixture core', version='1.5.6', abi='L11Core1',
                       requires={}, supported=True,
                       files=[record('opennr/OptiScaler.dll', '@host', 'x64')]),
                  dict(id='support', name='Fixture support', version='1', abi='fixture',
                       requires={}, supported=True,
                       files=[record('payload/runtime.dat', 'OptiScaler/runtime.dat', 'data')])]
    if nr:
        components.append(dict(id='models', name='Private model fixtures', version='1',
                               abi='fixture', requires={}, supported=True, files=[]))
        builder_spec = importlib.util.spec_from_file_location('installer157', ROOT/'packaging/v157/build.py')
        builder = importlib.util.module_from_spec(builder_spec)
        builder_spec.loader.exec_module(builder)
        (package/'EK-DOSYALAR').mkdir()
        (package/'EK-DOSYALAR/OKU.txt').write_text('PRIVATE 1.5.6 FIXTURE\n')
        # Actual release copy + previous.install_metadata_adapter sequence.
        builder.refresh_installer(package)
        # Existing filesystem-test material boundary, only in this private copy.
        # Neither model weights nor the parser-only PE images are executed.
        tx = package/'installer/h024/transaction.ps1'
        tx.write_text(tx.read_text(encoding='utf-8-sig') + fixtures.BOUNDARY, encoding='utf-8-sig')
        write_json(out/'material-pins.json', [dict(
            actual=hashlib.sha256(fixtures.MATERIAL[name]).hexdigest(), pinned=fixtures.PINS[name])
            for name in ('small', 'int4')])
        (out/'temp').mkdir()
    write_json(package/'installer/components.json', dict(schema=1, product='Lemmylevni',
               series='1.1', source_revision=BASE_REVISION, components=components))
    write_json(package/'PRIVATE-TEST-FIXTURE.json', dict(fixture=True, never_execute_pe=True))
    critical(package)
    game = out/'transaction-game'
    game.mkdir()
    (game/'Game.exe').write_bytes(fixtures.pe_bytes(['d3d12.dll'], 0x8664))
    (game/'OptiScaler').mkdir()
    (game/'OptiScaler/user-before.bin').write_bytes(b'USER BEFORE INSTALL\x00\xff')
    if nr:
        (game/'dlssnr-amd').mkdir()
        for name in ('small', 'int4'):
            (game/f'dlssnr-amd/dlssnr-{name}.bin').write_bytes(fixtures.MATERIAL[name])
        provider = out/'model-source.fixture'
        provider.write_bytes(b'PRIVATE SOURCE BINDING - NEVER EXECUTED\n')
        write_json(game/'OptiScaler/model-source.json', dict(schema=1,
            model_file=str(provider), model_sha256=sha(provider), model_bytes=provider.stat().st_size,
            has_classic=False, has_small=True))
    return package, game


def helper_packages(out, baseline, revision):
    original = json.loads((baseline/'BUILD-INFO.json').read_text(encoding='utf-8-sig'))
    original_catalog = json.loads((baseline/'installer/components.json').read_text(encoding='utf-8-sig'))
    host = baseline/HOST_PATH
    if original['source_revision'] != BASE_REVISION or sha(host) != HOST_SHA or host.stat().st_size != 178688:
        raise RuntimeError('Actual pinned 1.5.6 helper required; refusing substitute helper evidence')
    definitions = [('rebuilt-baseline', True), ('inherited-baseline', True),
                   ('wrong-source-revision', False), ('wrong-package-pin', False),
                   ('wrong-build-hash', False), ('failed-build-report', False),
                   ('self-asserted-new-binary', False)]
    cases = []
    for name, expected in definitions:
        package = out/'helpers'/name
        info, catalog = copy.deepcopy(original), copy.deepcopy(original_catalog)
        helper = info['helper_host']
        if name != 'rebuilt-baseline':
            info.update(source_revision=revision, base_package_sha256=BASE_ZIP_SHA,
                        inherited_binary_base_revision=BASE_REVISION)
            helper.update(rebuilt=False, inherited_pinned_binary=True,
                          inherited_from_package_sha256=BASE_ZIP_SHA)
            for row in info['x86_transport']:
                row.update(rebuilt=False, inherited_pinned_binary=True,
                           inherited_from_package_sha256=BASE_ZIP_SHA)
        if name == 'wrong-source-revision':
            helper['source_revision'] = 'b'*40
            helper['build']['source_revision'] = 'b'*40
        elif name == 'wrong-package-pin':
            info['base_package_sha256'] = helper['inherited_from_package_sha256'] = 'c'*64
        elif name == 'wrong-build-hash':
            helper['build']['sha256'] = '0'*64
        elif name == 'failed-build-report':
            helper['build']['passed'] = False
        path = package/HOST_PATH
        path.parent.mkdir(parents=True)
        shutil.copyfile(host, path)
        if name == 'self-asserted-new-binary':
            path.write_bytes(path.read_bytes() + b'SELF ASSERTED NEW BUILD')
            helper.update(sha256=sha(path), bytes=path.stat().st_size)
            helper['build'].update(sha256=sha(path), bytes=path.stat().st_size)
        for row in info['x86_transport']:
            if row['path'] == HOST_PATH:
                row.update(sha256=helper['sha256'], bytes=helper['bytes'],
                           source_revision=helper['source_revision'])
        catalog['source_revision'] = info['source_revision']
        bridge = next(c for c in catalog['components'] if c['id']=='bridges')
        bridge['helper_host'] = copy.deepcopy(helper)
        for row in bridge['files']:
            if row['source'] == HOST_PATH:
                row.update(sha256=helper['sha256'], bytes=helper['bytes'])
        write_json(package/'BUILD-INFO.json', info)
        write_json(package/'installer/h024/payload.json', info)
        write_json(package/'installer/components.json', catalog)
        critical(package)
        cases.append(dict(name=name, package=str(package), expected=expected))
    write_json(out/'helper-cases.json', cases)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--out', type=Path, required=True)
    p.add_argument('--pwsh', default=os.environ.get('PWSH') or shutil.which('pwsh'))
    p.add_argument('--baseline', type=Path, default=os.environ.get('LEMMYLEVNI_BASE156'))
    a = p.parse_args()
    a.out = a.out.resolve()
    a.out.mkdir(parents=True, exist_ok=False)
    report = dict(passed=False, windows_executed=os.name=='nt', powershell_executed=False,
                  game_executed=False, gpu_executed=False, fixture_payload=True)
    try:
        if not a.pwsh or not a.baseline:
            raise RuntimeError('--pwsh/PWSH/PATH and --baseline/LEMMYLEVNI_BASE156 are required')
        package, game = transaction_package(a.out)
        transaction_package(a.out/'separate-process')
        transaction_package(a.out/'nr-separate-process', nr=True)
        revision = subprocess.check_output(['git','rev-parse','HEAD'], cwd=ROOT, text=True).strip()
        helper_packages(a.out, Path(a.baseline).resolve(), revision)
        command = [str(a.pwsh), '-NoLogo', '-NoProfile', '-NonInteractive', '-File',
                   str(ROOT/'tests/installer_stability_157.ps1'), '-Source', str(ROOT),
                   '-Output', str(a.out), '-Package', str(package), '-Game', str(game)]
        env = dict(os.environ, POWERSHELL_TELEMETRY_OPTOUT='1', POWERSHELL_UPDATECHECK='Off',
                   DOTNET_GCHeapHardLimit='0x20000000')
        run = subprocess.run(command, env=env, capture_output=True, text=True)
        (a.out/'run.log').write_text(run.stdout+run.stderr)
        print(run.stdout+run.stderr)
        cases = json.loads((a.out/'cases.json').read_text()) if (a.out/'cases.json').exists() else []
        report.update(passed=run.returncode==0 and len(cases)==11 and all(c['passed'] for c in cases),
                      source_revision=revision, powershell_executed=True, command=command,
                      exit_code=run.returncode, cases=cases,
                      production_sha256={str(p.relative_to(ROOT)):sha(p) for p in
                         [ROOT/'packaging/h024/overlay/installer/h024'/n for n in
                          ('transaction.ps1','components.ps1','layout.ps1')]})
    except Exception as exc:
        report['error'] = str(exc)
        print(str(exc))
    finally:
        write_json(a.out/'results.json', report)
    return 0 if report['passed'] else 1


if __name__=='__main__':
    raise SystemExit(main())
