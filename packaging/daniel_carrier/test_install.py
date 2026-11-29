#!/usr/bin/env python3
"""Six real PowerShell filesystem transactions for the native carrier fix.

Two disposable x64 PE parser fixtures import d3d12.dll and version.dll. The
unchanged installer must choose the root dxgi.dll route. This executes Linux
PowerShell only: no Windows PE, vendor host, model tool, GPU or game is run.
"""
from __future__ import annotations

import argparse
from contextlib import ExitStack
from datetime import datetime, timezone
import fcntl
import importlib.util
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import time

sys.dont_write_bytecode = True
REPO = Path(__file__).resolve().parents[2]
HF7 = 'd38da913800c079f1072d9fb8761a101818a56cc'
RELEASE = 'base-r5-daniel-carrier-fix'
DEFAULT_BASE = Path('/workspace/library-files/lemmylevni-r5-hf7-full-20261129/validation/package')
DEFAULT_PWSH = Path('/workspace/library-files/lemmylevni-r4-resume-20261128/toolchain/tools/pwsh-7.4.6/pwsh')
BASE_PINS = {
    'installer/release-manifest.json': 'fe9bf652579ea1c78c92c3a3e22edb7b75a0b2e33a57b1862c66bc5ec1df8a32',
    'installer/critical-files.txt': '1cf9f2f467d26c4850654e49dd3cabdbca090d80abf421bc0cab6fd7aa66ad18',
    'opennr/MochizukiNative.dll': '4ce355eac7b31118de018b7d8fe9f4ed410ef03a8e0a2ae8362b24e993931aed',
}
NATIVE_SOURCE = 'opennr/MochizukiNative.dll'
NATIVE_TARGET = 'dlssnr-amd/lemmylevni/MochizukiNative.dll'
IMPORTS = ['d3d12.dll', 'version.dll']


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def helpers():
    # The historical runner imports a sibling named "release". Bind that name
    # only during its import, without selecting this release's different API.
    old = load('carrier_install_hf7_release', REPO / 'packaging/hf7full/release.py')
    previous = sys.modules.get('release')
    sys.modules['release'] = old
    try:
        fixture = load('carrier_install_hf7_helpers', REPO / 'packaging/hf7full/run_installer.py')
    finally:
        if previous is None:
            del sys.modules['release']
        else:
            sys.modules['release'] = previous
    # The old generic x64 helper represents Vulkan. This test's real PE imports
    # D3D12, so its expected automatic x64 entry is dxgi.dll.
    fixture.ROUTES['x64'] = ('dxgi.dll', IMPORTS)
    return old, fixture


def utc():
    return datetime.now(timezone.utc).isoformat()


def package_inputs(args, old):
    require, read, sha = old.require, old.read, old.sha
    for name, digest in BASE_PINS.items():
        require(sha(args.base / name) == digest, 'HF7 baseline pin differs: ' + name)
    baseline = old.seal.verify_seal(args.base)
    candidate = old.seal.verify_seal(args.package)
    require(baseline['source_revision'] == HF7 and baseline['release_build'] == 'base-r5-hf7-full',
            'Expected the delivered HF7-Full baseline')
    require(candidate['source_revision'] == args.revision and candidate['release_build'] == RELEASE,
            'Candidate source or release identity differs')
    before, after = old.inventory(args.base, baseline), old.inventory(args.package, candidate)
    require([(r['destination'], r['source']) for r in baseline['runtime']] ==
            [(r['destination'], r['source']) for r in candidate['runtime']], 'Runtime destinations changed')
    for row in baseline['runtime']:
        name = row['source']
        if name != NATIVE_SOURCE:
            require(before[name] == after[name], 'Other runtime payload changed: ' + name)
    logic = [name for name in before if name.startswith('installer/') and name.endswith('.ps1')]
    for name in (*logic, 'KUR.bat', 'GERI-AL.bat', 'KALDIR.bat'):
        require(before[name]['sha256'] == after[name]['sha256'], 'Installer logic changed: ' + name)
    native = args.native_build / 'MochizukiNative.dll'
    report = read(args.native_build / 'build-result.json')
    expected = after[NATIVE_SOURCE]
    require(report['source_revision'] == args.revision and report['sha256'] == expected['sha256'] == sha(native)
            and report['bytes'] == expected['bytes'] == native.stat().st_size,
            'Candidate Native does not match the separate current build input')
    require(expected['sha256'] != before[NATIVE_SOURCE]['sha256'], 'Native DLL did not change from HF7')
    routes = [r for r in candidate['runtime'] if r['destination'] == NATIVE_TARGET]
    require(routes == [dict(destination=NATIVE_TARGET, source=NATIVE_SOURCE, sha256=expected['sha256'])],
            'Native runtime source or destination differs')
    info = read(args.package / 'BUILD-INFO.json')
    roles = info['payload_roles']
    require(roles['native']['source_revision'] == args.revision and roles['native']['rebuilt'] is True,
            'Current Native source provenance differs')
    require(all(roles[role]['source_revision'] == HF7 and roles[role]['rebuilt'] is False
                for role in ('core', 'host', 'dxgi')), 'Preserved HF7 role provenance differs')
    return (args.base, baseline, before), (args.package, candidate, after)


def seed_game(game, baseline, env, fixture, pe, ini):
    (game / 'Game.exe').write_bytes(pe.pe_bytes(IMPORTS, 0x8664))
    desired = {section: dict(values) for section, values in fixture.DANIEL_SETTINGS.items()}
    desired.update({
        'DanielMFG': {'DataPath': env['HF7FULL_DANIEL_FIXTURE']},
        'CarrierFixtureUser': {'Keep': 'profile bytes'},
        'Libraries': {'XeFGPath': 'relative/xefg', 'XeLLPath': 'relative/xell'},
    })
    data = (baseline / 'opennr/OptiScaler.ini').read_bytes()
    for section, keys in desired.items():
        for key, value in keys.items():
            data = ini.put_ini(data, section, key, value)
    (game / 'OptiScaler.ini').write_bytes(data + b'\r\n; User profile comment retained\r\n')
    network = (b'\xef\xbb\xbf; User network preferences\r\n[Lemmylevni]\r\nSettingsSchema=110\r\n'
               b'Adapter=compatibility\r\n[Network]\r\nModel=CC_SILVER_AARDWOLD_OPTIMIZED\r\n'
               b'Optimized=1\r\nReset Warm-up=0\r\n[CC_SILVER_AARDWOLD_OPTIMIZED]\r\nLayers=3\r\n'
               b'[NRFast]\r\nMode=1\r\nPasses=2\r\n[User]\r\nKeep=all bytes\r\n')
    for name, value in {
        'dlssnr-amd.ini': network,
        'Profiller/User.lmp': b'private profile\r\n',
        'dlssnr-amd/user-assets/known.bin': b'private user model\x00',
        'DanielMFG/store/settings.ini': b'[Overlay]\r\nToggleKey=255\r\n',
        'save.dat': b'user save\x00\xff',
    }.items():
        path = game / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(value)
    return desired


def run_case(args, out, game, stage, name, baseline, candidate, env, modules, result):
    old, fixture, pe, lifecycle, ini = modules
    require, read, sha, write = old.require, old.read, old.sha, old.write
    desired = seed_game(game, baseline[0], env, fixture, pe, ini)
    initial = fixture.inventory(game)
    protected = dict(initial)
    write(out / '00-user-inventory.json', initial)
    native_history = []

    def intact():
        for relative, identity in protected.items():
            path = game / relative
            require(path.is_file() and path.stat().st_size == identity['bytes'] and sha(path) == identity['sha256'],
                    'User or PE fixture bytes changed: ' + relative)
        fixture.assert_preferences((game / 'OptiScaler.ini').read_bytes(), ini, desired, name)

    def run(label, package, action='install'):
        live = fixture.inventory(game)
        live_bytes = sum(row['bytes'] for row in live.values())
        planned = sum(fixture.projected(live, package[1], package[2], 'x64', {}).values()) \
            if action == 'install' else live_bytes
        # Host discovery copies this exact PE into the managed private runtime.
        if action == 'install':
            planned += 16 * 1024 * 1024
        new = action == 'install' and not (game / fixture.HISTORY / 'state.json').exists()
        budget = fixture.require_space(game, stage, live_bytes, planned, new, lifecycle.transaction_budget, label)
        result['disk_budgets'].append(dict(case=name, **budget))
        require(budget['enough'], 'Insufficient transaction capacity: ' + json.dumps(budget))
        command = [str(args.pwsh), '-NoProfile', '-NonInteractive', '-File', str(package[0] / fixture.INSTALLER),
                   '-Target', str(game / 'Game.exe'), '-Action', action, '-Mode', 'auto']
        log = out / (label + '.log')
        row = dict(case=name, name=label, action=action, argv=command, complete=False, started_utc=utc(),
                   package_revision=package[1]['source_revision'],
                   package_critical_sha256=package[2][old.CRITICAL]['sha256'],
                   installer_sha256=package[2][fixture.INSTALLER]['sha256'],
                   log=log.relative_to(args.out).as_posix())
        result['commands'].append(row)
        started = time.monotonic()
        with log.open('xb') as stream:
            result['powershell_execution_attempted'] = True
            try:
                done = subprocess.run(command, env=env, stdout=stream, stderr=subprocess.STDOUT,
                                      timeout=args.timeout_seconds)
                row.update(complete=True, exit_code=done.returncode)
                result['powershell_executed'] = True
            finally:
                row.update(seconds=round(time.monotonic() - started, 3))
        row['log_sha256'] = sha(log)
        write(out / (label + '-command.json'), row)
        require(done.returncode == 0, 'PowerShell transaction failed: ' + str(log))
        require(not Path(env['HF7FULL_MODEL_TOOL_ATTEMPT']).exists(), 'Unexpected Windows model tool attempted')
        intact()
        current = fixture.inventory(game)
        write(out / (label + '-inventory.json'), current)
        native_history.append(dict(step=label, sha256=current.get(NATIVE_TARGET, {}).get('sha256')))
        print(name + '/' + label + ': actual PowerShell transaction passed', flush=True)
        return current

    def installed(label, package, current):
        state, receipt, registry = fixture.assert_installed(game, 'x64', package, current, {})
        native = package[2][NATIVE_SOURCE]
        require(current[NATIVE_TARGET] == {key: native[key] for key in ('sha256', 'bytes')},
                'Installed Native bytes differ')
        rows = [row for component in registry['components'] for row in component.get('files', [])
                if row['path'] == NATIVE_TARGET]
        require(len(rows) == 1 and all(rows[0][key] == native[key]
                                     for key in ('sha256', 'bytes', 'architecture', 'exports_sha256')),
                'Installed Native component ownership differs')
        require(state['layout'] == dict(schema=1, architecture='x64', runtimeRoot='', proxy='dxgi.dll', x86Api='none'),
                'D3D12 import did not select the actual root x64 DXGI entry')
        require(sha(game / 'OptiScaler/components.json') == state['componentsHash'] == receipt['components_sha256']
                and sha(game / 'OptiScaler/h024-assets.json') == state['assetsHash'],
                'Installed ownership records do not bind their actual bytes')
        for filename, value in (('state', state), ('assets', receipt), ('components', registry)):
            write(out / f'{label}-{filename}.json', value)
        return state

    def removed(current, previous):
        expected = dict(initial)
        for relative in fixture.USER_CONFIGS:
            if relative in previous:
                expected[relative] = previous[relative]
        fixture.compare_inventory(current, expected, 'Uninstall inventory with current user configuration')
        require(NATIVE_TARGET not in current and 'dxgi.dll' not in current, 'Managed binaries survived uninstall')
        require(read(game / fixture.HISTORY / 'state.json')['status'] == 'uninstalled', 'Uninstall state differs')

    if name == 'fresh':
        current = run('01-candidate-install', candidate)
        installed('01-candidate-install', candidate, current)
        removed(run('02-candidate-uninstall', candidate, 'uninstall'), current)
        return dict(name=name, passed=True, native_hash_history=native_history,
                    profile_bytes_preserved=True, uninstall_verified=True)

    before = run('01-hf7-install', baseline)
    installed('01-hf7-install', baseline, before)
    current = run('02-candidate-upgrade', candidate)
    state = installed('02-candidate-upgrade', candidate, current)
    transaction = state['lastTransaction']
    require(re.fullmatch(r'transaction-[0-9a-f]{32}', transaction), 'Unexpected transaction directory')
    backup = game / fixture.HISTORY / transaction
    operation = read(backup / 'operation.json')
    require(sha(backup / 'operation.json') == state['lastOperationHash'] and operation['kind'] == 'install',
            'Upgrade operation record does not match state')
    native_rows = [row for row in operation['files'] if row['path'] == NATIVE_TARGET]
    expected_row = dict(path=NATIVE_TARGET, before=baseline[2][NATIVE_SOURCE]['sha256'],
                        after=candidate[2][NATIVE_SOURCE]['sha256'])
    require(native_rows == [expected_row], 'Upgrade does not declare the exact old/new Native hashes')
    require(sha(backup / 'rollback' / NATIVE_TARGET) == expected_row['before'], 'Exact HF7 Native backup is missing')
    require(sha(backup / 'rollback-inventory.json') == operation['rollbackHash']
            and sha(backup / 'state-before.json') == operation['stateBeforeHash'], 'Upgrade backup receipt differs')
    write(out / '02-native-upgrade-backup.json', dict(transaction=transaction, native=expected_row,
          backup_sha256=sha(backup / 'rollback' / NATIVE_TARGET), operation=operation))

    # A later preference must survive rollback: simply preserving the initial
    # profile would not exercise the current-user-choice contract.
    edits = {}
    for relative, section, key, value in (('OptiScaler.ini', 'DlssNr', 'DanielNrTone', '0.625'),
                                          ('dlssnr-amd.ini', 'NRFast', 'Passes', '3')):
        path = game / relative
        path.write_bytes(ini.put_ini(path.read_bytes(), section, key, value))
        edits[relative] = dict(bytes=path.stat().st_size, sha256=sha(path))
        require(edits[relative] != before[relative], 'Post-upgrade user edit did not change bytes')
        protected[relative] = edits[relative]
    desired['DlssNr']['DanielNrTone'] = '0.625'
    write(out / '03-user-preference-edits.json', edits)
    restored = run('03-rollback-to-hf7', candidate, 'rollback')
    fixture.compare_inventory(restored, fixture.rollback_expected(before, edits, 'x64'),
                              'Rollback did not restore the full HF7 inventory with current preferences')
    installed('03-rollback-to-hf7', baseline, restored)
    removed(run('04-hf7-uninstall', baseline, 'uninstall'), restored)
    return dict(name=name, passed=True, native_hash_history=native_history, native_backup_verified=True,
                exact_hf7_rollback_verified=True, post_upgrade_preferences_preserved=True, uninstall_verified=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--base', type=Path, default=DEFAULT_BASE)
    parser.add_argument('--pwsh', type=Path, default=DEFAULT_PWSH)
    for option in ('package', 'native-build', 'verified-host-fixture', 'out', 'game-root', 'temp-root'):
        parser.add_argument('--' + option, type=Path, required=True)
    parser.add_argument('--revision', required=True)
    parser.add_argument('--timeout-seconds', type=int, default=900)
    args = parser.parse_args()
    old, fixture = helpers()
    require, sha, write = old.require, old.sha, old.write
    require(os.name == 'posix', 'Use the POSIX copy-only fixture; Windows PE execution is prohibited')
    require(60 <= args.timeout_seconds <= 900, 'Timeout must be between 60 and 900 seconds')
    for key, value in vars(args).items():
        if isinstance(value, Path):
            require(not value.is_symlink(), 'Symlink argument: ' + key)
            setattr(args, key, value.resolve())
    require(args.game_root.is_dir() and args.temp_root.is_dir(), 'Game and temporary roots must already exist')
    require(not args.out.exists(), 'Evidence output must be fresh')
    immutable = (REPO, args.base, args.package, args.native_build, args.verified_host_fixture, args.pwsh)
    for path in immutable:
        require(not args.out.is_relative_to(path) and not path.is_relative_to(args.out), 'Evidence overlaps an input')
    for root in (args.game_root, args.temp_root):
        require(all(not root.is_relative_to(path) for path in immutable), 'Temporary root is inside an input')
    snapshot, tree = old.frozen_source(args.revision)
    baseline, candidate = package_inputs(args, old)
    host = load('carrier_install_host', REPO / 'packaging/v238/integrated_fixtures.py')
    pe = load('carrier_install_pe', REPO / 'packaging/v11/tests/fixtures.py')
    lifecycle = load('carrier_install_lifecycle', REPO / 'packaging/v110/test_mochi_lifecycle.py')
    ini = load('carrier_install_ini', REPO / 'packaging/v236/test_nr_daniel_install.py')
    host_bytes = host.verified_host(args.verified_host_fixture)
    args.out.mkdir(parents=True)
    result = dict(schema=1, passed=False, baseline_revision=HF7, candidate_revision=args.revision,
                  fixture_source_sha256=sha(Path(__file__)), source_tree=tree,
                  baseline_native_sha256=baseline[2][NATIVE_SOURCE]['sha256'],
                  candidate_native_sha256=candidate[2][NATIVE_SOURCE]['sha256'],
                  baseline_critical_sha256=baseline[2][old.CRITICAL]['sha256'],
                  candidate_critical_sha256=candidate[2][old.CRITICAL]['sha256'],
                  native_build_report_sha256=sha(args.native_build / 'build-result.json'),
                  pwsh_sha256=sha(args.pwsh), expected_cases=['fresh', 'upgrade'], expected_transactions=6,
                  pe_fixture=dict(machine='x64', imports=IMPORTS, expected_entry='dxgi.dll'),
                  host_fixture_sha256=host.HOST_SHA256, cases=[], commands=[], disk_budgets=[],
                  powershell_execution_attempted=False, powershell_executed=False,
                  windows_executed=False, real_host_executed=False, physical_gpu_executed=False,
                  game_executed=False, model_tools_executed=False)
    try:
        with ExitStack() as stack:
            lock = stack.enter_context(Path('/tmp/lemmylevni-heavy-validation.lock').open('a+'))
            fcntl.flock(lock.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
            stage = Path(stack.enter_context(tempfile.TemporaryDirectory(prefix='carrier-install-stage-', dir=args.temp_root)))
            support = Path(stack.enter_context(tempfile.TemporaryDirectory(prefix='carrier-install-support-', dir=args.package.parent)))
            env = fixture.setup_environment(support, args.package, host, host_bytes, stage)
            version = subprocess.run([str(args.pwsh), '-NoProfile', '-NonInteractive', '-Command',
                                      '$PSVersionTable.PSVersion.ToString()'], env=env, capture_output=True,
                                     text=True, timeout=60)
            require(version.returncode == 0 and version.stdout.strip() == '7.4.6', 'Expected actual PowerShell 7.4.6')
            result['powershell_version'] = version.stdout.strip()
            for name in result['expected_cases']:
                out = args.out / name
                out.mkdir()
                with tempfile.TemporaryDirectory(prefix='carrier-install-game-', dir=args.game_root) as temporary:
                    row = run_case(args, out, Path(temporary), stage, name, baseline, candidate, env,
                                   (old, fixture, pe, lifecycle, ini), result)
                    result['cases'].append(row)
        require(len(result['commands']) == 6 and all(row['complete'] and row['exit_code'] == 0
                                                   for row in result['commands']), 'Six transactions did not complete')
        require(old.frozen_source(args.revision) == (snapshot, tree), 'Frozen source changed during validation')
        require(package_inputs(args, old) == (baseline, candidate), 'Package or build inputs changed during validation')
        require(host.verified_host(args.verified_host_fixture) == host_bytes, 'Host fixture input changed')
        result.update(passed=True, input_immutable=True)
    except Exception as error:
        result['error'] = str(error)
        raise
    finally:
        write(args.out / 'results.json', result)


if __name__ == '__main__':
    main()
