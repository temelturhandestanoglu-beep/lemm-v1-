#!/usr/bin/env python3
"""Exercise full-package installation, same-version migration and reversal on an inert x64 game."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import time

import build
from nr_companion import BASE_IDENTITY, BASE_SOURCE_MANIFEST, PREVIOUS_COMPANION_TREE_SHA

ROOT = Path(__file__).resolve().parents[2]
matrix = build.load('companion_installer_helpers', ROOT / 'packaging/v20/test_install.py')
fixtures = build.load('companion_game_fixture', ROOT / 'packaging/v11/tests/fixtures.py')
MODEL = Path('Ekler/NeuralHub-NR/nvngx_dlssnr.dll')
MODEL_SIZE = 266424944
MODEL_SHA = '2bc19bc09a7b89dd44f73e2ac0108fcc586e2154bdd0830f242f4f040e28789f'
SETTINGS = ('OptiScaler.ini', 'dlssnr-amd.ini', 'OptiScaler/custom/Apex Neural Rendering FG/dlssg/nr_fg.ini')
MANAGED_TEST_FILE = 'OptiScaler/streamline/nvngx_dlss.dll'


def digest(data):
    return hashlib.sha256(data).hexdigest()


def write_user(root, protected, relative, data):
    target = root / relative
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(data)
    protected[relative] = digest(data)


def add_models(game, protected, folder, phase):
    rows = []
    for kind in ('fg', 'nr'):
        name = f'{kind}-{phase}.bin'
        data = f'non-executable private {kind} sentinel {phase}'.encode() + b'\x00\xff'
        write_user(game, protected, f'{folder}/{name}', data)
        rows.append(f'[{kind}]\r\nFile={name}\r\nSha256={digest(data)}\r\n')
    write_user(game, protected, f'{folder}/index.ini', ''.join(rows).encode())


def configure(game, protected):
    private = 'OptiScaler/PrivateNeuralHub'
    add_models(game, protected, private + '/data', 'before-update')
    write_user(game, protected, private + '/runtime/neuralhub_host.dll', b'private user runtime sentinel')
    for name in SETTINGS:
        data = (game / name).read_bytes()
        if name == 'OptiScaler.ini':
            new = ('RuntimePath=' + str(game / private / 'runtime') +
                   '\r\nDataPath=' + str(game / private / 'data') + '\r\n').encode()
            section = re.search(rb'(?im)^\[DanielMFG\][^\r\n]*\r?\n', data)
            if section:
                following = re.search(rb'(?m)^\s*\[', data[section.end():])
                end = section.end() + following.start() if following else len(data)
                body = re.sub(rb'(?im)^\s*(RuntimePath|DataPath)\s*=[^\r\n]*(\r?\n|$)', b'', data[section.end():end])
                data = data[:section.end()] + new + body + data[end:]
            else:
                data += b'\r\n[DanielMFG]\r\n' + new
        write_user(game, protected, name, data + b'\r\n; NR companion retention test\r\n')
    preset = b'{"followGame":false,"mode":"manual","multiplier":3,"optiScalerUi":"optiscaler"}'
    for name in ('RTXMFG-Universal.json', 'OptiScaler/plugins/RTXMFG-Universal.json'):
        write_user(game, protected, name, preset)


def assert_protected(game, protected):
    for rel, expected in protected.items():
        path = game / rel
        build.require(path.is_file() and build.sha(path) == expected, 'Protected file changed: ' + rel)
    # Includes history/backups as well as live targets. Also catch the same bytes under a different name.
    for path in game.rglob('*'):
        if path.is_file():
            build.require(path.name.casefold() != MODEL.name.casefold()
                          and not (path.stat().st_size == MODEL_SIZE and build.sha(path) == MODEL_SHA),
                          'Package model copied into game: ' + str(path.relative_to(game)))


def run_tests(args):
    snapshot = build.frozen_source_snapshot(args.binary_source)
    previous = args.previous_package or args.base
    build.require(all(not args.out.is_relative_to(p)
                      for p in (args.package, args.base, previous, args.binary_source, ROOT)),
                  'Evidence must be outside the inputs')
    identity = build.package_identity(args.package, snapshot)
    original = build.package_identity(args.base, snapshot)
    if args.previous_package is None:
        build.require(build.same_json(original, BASE_IDENTITY), 'Wrong verified original package or binary source')
        previous_snapshot = snapshot
    else:
        build.verify_package(args.base, snapshot)
        previous_snapshot = build.read(previous / BASE_SOURCE_MANIFEST)
    previous_identity = build.package_identity(previous, previous_snapshot)
    if args.previous_package is not None:
        build.require(previous_identity['file_inventory_sha256'] == PREVIOUS_COMPANION_TREE_SHA
                      and previous_snapshot['revision'] == BASE_IDENTITY['source_revision'],
                      'Wrong previously delivered NR companion')
    model = args.package / MODEL
    build.require(model.is_file() and model.stat().st_size == MODEL_SIZE and build.sha(model) == MODEL_SHA,
                  'The companion must contain the exact NR DLL')
    build.require(identity['critical_sha256'] not in (previous_identity['critical_sha256'], original['critical_sha256']),
                  'New companion seal matches an input package')
    manifest = build.legacy.verify_seal(args.package)
    previous_manifest = build.legacy.verify_seal(previous)
    build.require(manifest['runtime'] == build.read(args.base / build.baseline.MANIFEST)['runtime'],
                  'Companion changed runtime routes')
    def routes(value):
        return [(row['source'], row['destination']) for row in value['runtime']]

    build.require(routes(manifest) == routes(previous_manifest), 'Companion upgrade changed runtime layout')
    core = 'opennr/OptiScaler.dll'
    current_core, previous_core = build.sha(args.package / core), build.sha(previous / core)
    if args.previous_package is not None:
        build.require(current_core != previous_core, 'Hotfix reused the previously delivered core')
    expected_current = (identity['critical_sha256'], current_core, manifest['runtime'])
    expected_previous = (previous_identity['critical_sha256'], previous_core, previous_manifest['runtime'])
    args.out.mkdir(parents=True, exist_ok=False)
    commands = []
    outcomes = {}
    with tempfile.TemporaryDirectory(prefix='nr-companion-installer-', dir=args.out.parent) as temp:
        work = Path(temp)
        def run(label, argv, sandbox, extra_env=None):
            staging = sandbox / 'temp'
            staging.mkdir(exist_ok=True)
            env = dict(os.environ, TEMP=str(staging), TMP=str(staging), TMPDIR=str(staging),
                       POWERSHELL_TELEMETRY_OPTOUT='1', POWERSHELL_UPDATECHECK='Off', DOTNET_GCHeapHardLimit='0x20000000')
            env.update(extra_env or {})
            start = time.monotonic()
            proc = subprocess.run([str(args.pwsh), '-NoProfile', '-NonInteractive', *map(str, argv)],
                                  env=env, capture_output=True, timeout=600)
            log = args.out / (label + '.log')
            log.write_bytes(proc.stdout + proc.stderr)
            commands.append(dict(name=label, exit_code=proc.returncode, seconds=round(time.monotonic()-start, 3),
                                 log=log.name))
            build.require(proc.returncode == 0, f'{label} exited {proc.returncode}; see {log}')
            print(label + ' passed', flush=True)
            return proc.stdout.decode('utf-8-sig').strip()

        verify = ("$ErrorActionPreference='Stop'; . (Join-Path $env:COMPANION_TEST_PACKAGE "
                  "'installer/h024/transaction.ps1'); H024-VerifyPackage $env:COMPANION_TEST_PACKAGE")
        seal = run('package-verify', ['-Command', verify], work, {'COMPANION_TEST_PACKAGE': str(args.package)})
        build.require(seal == identity['critical_sha256'], 'H024 package verifier returned an unexpected seal')

        def scenario(name):
            directory = work / name
            directory.mkdir()
            game = directory / 'game'
            game.mkdir()
            exe = game / 'Game.exe'
            protected = {}
            write_user(game, protected, 'Game.exe', fixtures.pe_bytes(['vulkan-1.dll', 'version.dll'], 0x8664))
            write_user(game, protected, 'save.dat', b'unmodified game save\x00')
            write_user(game, protected, 'DanielMFG/store/settings.ini', b'[Overlay]\r\nToggleKey=255\r\n')
            write_user(game, protected, 'dlssnr-amd/user-assets/my-nr.bin', b'user NR bytes\x00\xff')
            add_models(game, protected, 'DanielMFG/data', 'original')
            rows = []

            def action(label, package, which, expected, mode='auto'):
                run(name + '-' + label, ['-File', package / 'installer/h024/install.ps1', '-Target', exe,
                                         '-Action', which, '-Mode', mode], directory)
                assert_protected(game, protected)
                state = build.read(game / 'lemmylevni-h024-history/state.json')
                if expected is None:
                    build.require(state['status'] == 'uninstalled', 'Durable uninstall receipt absent')
                    build.require(matrix.inventory(game) == protected, 'Uninstall left or removed unexpected game files')
                else:
                    expected_seal, expected_core, expected_runtime = expected
                    receipt = build.read(game / 'OptiScaler/h024-assets.json')
                    build.require(state['status'] == 'installed' and state['packageHash'] == expected_seal
                                  and receipt['package_sha256'] == expected_seal and receipt['product_version'] == '2.3.6',
                                  'Installed state and runtime receipt did not select the expected package seal')
                    build.require(build.sha(game / 'version.dll') == expected_core,
                                  'Installed x64 entry differs from the sealed core')
                    for row in expected_runtime:
                        rel = row['destination']
                        if rel not in protected and not rel.lower().endswith('.ini'):
                            build.require((game / rel).is_file() and build.sha(game / rel) == row['sha256'],
                                          'Installed runtime differs: ' + rel)
                rows.append(dict(phase=label, mode=mode, status=state['status'], seal=expected[0] if expected else None,
                                 protected_files=len(protected)))

            if name == 'fresh':
                action('install', args.package, 'install', expected_current, mode='mfg')
                configure(game, protected)
                (game / MANAGED_TEST_FILE).unlink()
                action('repair', args.package, 'install', expected_current)
            else:
                action('base-install', previous, 'install', expected_previous, mode='mfg')
                configure(game, protected)
                # "install" is the public full-package update path. "update" consumes component-update directories.
                action('full-package-update', args.package, 'install', expected_current)
                add_models(game, protected, 'OptiScaler/PrivateNeuralHub/data', 'after-update')
                action('rollback', args.package, 'rollback', expected_previous)
                action('reapply', args.package, 'install', expected_current)
            action('uninstall', args.package, 'uninstall', None)
            return name, rows

        with ThreadPoolExecutor(max_workers=2) as workers:
            outcomes.update(workers.map(scenario, ('fresh', 'same-version')))
    build.require(build.package_identity(args.package, snapshot) == identity
                  and build.package_identity(args.base, snapshot) == original
                  and build.package_identity(previous, previous_snapshot) == previous_identity,
                  'Input package changed during testing')
    logs = [dict(path=p.name, bytes=p.stat().st_size, sha256=build.sha(p)) for p in sorted(args.out.glob('*.log'))]
    build.write(args.out / 'results.json', dict(schema=1, passed=True, package_identity=identity,
        original_package_identity=original, upgrade_package_identity=previous_identity,
        source_revision=snapshot['revision'], model_sha256=MODEL_SHA,
        checks=dict(package_verify=True, fresh=True, same_version_update=True, rollback=True, repair=True,
                    uninstall=True, companion_absent_from_game=True, protected_user_files_unchanged=True),
        commands=sorted(commands, key=lambda row:row['name']), logs=logs, scenarios=outcomes,
        powershell_executed=True, windows_executed=os.name == 'nt', game_executed=False, gpu_executed=False,
        scope='Actual package PowerShell transactions; synthetic x64 game and user model sentinels; fresh installation in MFG mode, update/repair in Auto.'))


if __name__ == '__main__':
    sys.dont_write_bytecode = True
    parser = argparse.ArgumentParser(description=__doc__)
    for option in ('package', 'base', 'binary-source', 'pwsh', 'out'):
        parser.add_argument('--' + option, type=lambda value:Path(value).resolve(), required=True)
    parser.add_argument('--previous-package', type=lambda value:Path(value).resolve(),
                        help='The previously delivered NR companion to install and restore during migration')
    run_tests(parser.parse_args())
