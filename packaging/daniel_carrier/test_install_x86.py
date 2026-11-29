#!/usr/bin/env python3
"""Six real installer transactions for the repaired x86 D3D11 carrier package.

Regression: rewriting the inherited HF7 helper descriptor selected an obsolete
installer branch and rejected t6sp.exe before installation. Exercise that exact
x86 route and Mode=both, including a genuine first installation and a Daniel
upgrade/rollback with later user edits. Inputs and production checks stay intact.
Linux PowerShell runs filesystem transactions; no game, Windows PE, model tool,
vendor host, inference, or physical GPU is executed.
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
import shutil
import subprocess
import sys
import tempfile
import time

sys.dont_write_bytecode = True
REPO = Path(__file__).resolve().parents[2]
HF7 = 'd38da913800c079f1072d9fb8761a101818a56cc'
CARRIER = 'd5368aa0348ffbf58882fddabf343a7df85720dd'
RELEASE = 'base-r5-daniel-carrier-fix'
DEFAULT_BASE = Path('/workspace/library-files/lemmylevni-r5-hf7-full-20261129/validation/package')
DEFAULT_DELIVERED = Path('/workspace/library-files/lemmylevni-daniel-carrier-fix-20261129/package')
DEFAULT_INPUTS = Path('/workspace/library-files/lemmylevni-r4-resume-20261128')
DEFAULT_PWSH = DEFAULT_INPUTS / 'toolchain/tools/pwsh-7.4.6/pwsh'
NATIVE_SOURCE = 'opennr/MochizukiNative.dll'
RUNTIME = 'OptiScaler64/'
NATIVE_TARGET = RUNTIME + 'dlssnr-amd/lemmylevni/MochizukiNative.dll'
PROFILE = RUNTIME + 'OptiScaler.ini'
NETWORK = RUNTIME + 'dlssnr-amd.ini'
IMPORTS = ['d3d11.dll', 'dxgi.dll']
EXES = ('t6sp.exe', 't6mp - Multiplayer Offline.exe', 't6mp.exe',
        't6zm - Zombies Offline.exe', 't6zm.exe')
REPAIRED_JSON = {'BUILD-INFO.json', 'installer/h024/payload.json', 'installer/components.json'}
SEALS = {'installer/release-manifest.json', 'installer/critical-files.txt'}
DELIVERED_PINS = {
    'installer/release-manifest.json': 'bca51dcacda4e9a212455696c6afc094b318ac6d3376ac6c888199883221a78d',
    'installer/critical-files.txt': '8422326ec9594c2063b5efafcfc00f75078d566900dcb1f694e180017ba2820f',
    NATIVE_SOURCE: 'b87427c75c4aa2b35f40b56d6c3b5f3b92c8f552da1f61dc7e5b5326e04bbc9a',
}
# Independent release pins: the two default selected files plus the supported
# INT4 companion prevent optional preparation from invoking a Windows extractor.
STOCK_MODELS = {
    'dlssnr-amd/CC_SILVER_AARDWOLD.bin': '2b41c888cf4155b8958c665ba64018ab0bd25c85fc71a2b6db86d0d04d1f7fbd',
    'dlssnr-amd/CC_SILVER_AARDWOLD_OPTIMIZED.bin': '6503c904f37f3081186078df68ccca766b5dc73fbab47771414af7f4ce6fba6e',
    'dlssnr-amd/CC_SILVER_AARDWOLD_OPTIMIZED_INT4.bin': 'af75dec162690b4b173317e56a28e35771c1c7247a06722dfbc0f39df424273f',
}


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def utc():
    return datetime.now(timezone.utc).isoformat()


def package_inputs(args, shared, old):
    require, read, sha = old.require, old.read, old.sha
    for root, pins in ((args.base, shared.BASE_PINS), (args.delivered, DELIVERED_PINS)):
        for name, digest in pins.items():
            require(sha(root / name) == digest, 'Published package pin differs: ' + str(root / name))
    packages = []
    for root in (args.base, args.delivered, args.package):
        manifest = old.seal.verify_seal(root)
        packages.append((root, manifest, old.inventory(root, manifest)))
    baseline, delivered, candidate = packages
    require(baseline[1]['source_revision'] == HF7 and baseline[1]['release_build'] == 'base-r5-hf7-full',
            'Expected the published HF7 baseline')
    for package in (delivered, candidate):
        require(package[1]['source_revision'] == args.revision == CARRIER
                and package[1]['release_build'] == RELEASE, 'Metadata repair changed the existing release identity')
    require(set(delivered[2]) == set(candidate[2]), 'Metadata repair changed the package member set')
    changed = {name for name in delivered[2] if delivered[2][name] != candidate[2][name]}
    require(changed == REPAIRED_JSON | SEALS, 'Repair changed files outside its five metadata records: ' + str(sorted(changed)))
    require(delivered[1]['runtime'] == candidate[1]['runtime'], 'Runtime mappings or payload hashes changed')
    for row in candidate[1]['runtime']:
        require(candidate[2][row['source']] == delivered[2][row['source']], 'Runtime payload changed: ' + row['source'])
    for relative in ('BUILD-INFO.json', 'installer/h024/payload.json'):
        base_info, delivered_info, candidate_info = (read(root / relative) for root in
                                                     (args.base, args.delivered, args.package))
        for key in ('helper_host', 'x86_transport'):
            require(candidate_info[key] == base_info[key], 'Historical HF7 descriptor differs: ' + relative + ':' + key)
        require({k: v for k, v in candidate_info.items() if k not in ('helper_host', 'x86_transport')} ==
                {k: v for k, v in delivered_info.items() if k not in ('helper_host', 'x86_transport')},
                'Repair rewrote unrelated build provenance: ' + relative)
        roles = candidate_info['payload_roles']
        require(roles['native']['source_revision'] == CARRIER and roles['native']['rebuilt'] is True
                and all(roles[r]['source_revision'] == HF7 and roles[r]['rebuilt'] is False
                        for r in ('core', 'host', 'dxgi')), 'Preserved binary build provenance differs')
    base_catalog, delivered_catalog, candidate_catalog = (read(root / 'installer/components.json') for root in
                                                         (args.base, args.delivered, args.package))
    old_bridges = next(c for c in base_catalog['components'] if c['id'] == 'bridges')
    new_bridges = next(c for c in candidate_catalog['components'] if c['id'] == 'bridges')
    for key in ('helper_host', 'dxgi_proxy'):
        require(new_bridges[key] == old_bridges[key], 'Component legacy descriptor differs: ' + key)
        # Normalize only this independent, explicitly permitted comparison.
        new_bridges[key] = next(c for c in delivered_catalog['components'] if c['id'] == 'bridges')[key]
    require(candidate_catalog == delivered_catalog, 'Unrelated component ownership changed')
    require(candidate[2][NATIVE_SOURCE]['sha256'] != baseline[2][NATIVE_SOURCE]['sha256'],
            'Carrier Native was rolled back to HF7')
    return baseline, delivered, candidate


def seed_game(game, baseline, env, fixture, pe, ini, fresh):
    for filename in EXES:
        (game / filename).write_bytes(pe.pe_bytes(IMPORTS, 0x14c))
    (game / 'save.dat').write_bytes(b'user save\x00\xff')
    if fresh:
        return None
    desired = {section: dict(values) for section, values in fixture.DANIEL_SETTINGS.items()}
    desired.update({'DanielMFG': {'DataPath': env['HF7FULL_DANIEL_FIXTURE']},
                    'X86RepairFixtureUser': {'Keep': 'profile bytes'},
                    'Libraries': {'XeFGPath': 'relative/xefg', 'XeLLPath': 'relative/xell'}})
    data = (baseline / 'opennr/OptiScaler.ini').read_bytes()
    for section, keys in desired.items():
        for key, value in keys.items():
            data = ini.put_ini(data, section, key, value)
    network = (b'\xef\xbb\xbf; User network preferences\r\n[Lemmylevni]\r\nSettingsSchema=110\r\n'
               b'Adapter=compatibility\r\n[Network]\r\nModel=CC_SILVER_AARDWOLD_OPTIMIZED\r\n'
               b'Optimized=1\r\nReset Warm-up=0\r\n[CC_SILVER_AARDWOLD_OPTIMIZED]\r\nLayers=3\r\n'
               b'[NRFast]\r\nMode=1\r\nPasses=2\r\n[User]\r\nKeep=all bytes\r\n')
    for relative, content in {
        'OptiScaler.ini': data + b'\r\n; User profile comment retained\r\n',
        'dlssnr-amd.ini': network, 'Profiller/User.lmp': b'private profile\r\n',
        'dlssnr-amd/user-assets/known.bin': b'private user model\x00',
        'DanielMFG/store/settings.ini': b'[Overlay]\r\nToggleKey=255\r\n',
    }.items():
        path = game / RUNTIME / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(content)
    return desired


def run_case(args, out, game, stage, name, baseline, candidate, env, modules, model_sizes, result):
    old, fixture, pe, lifecycle, ini = modules
    require, read, sha, write = old.require, old.read, old.sha, old.write
    fresh = name == 'fresh-x86-d3d11-both'
    desired = seed_game(game, baseline[0], env, fixture, pe, ini, fresh)
    initial = fixture.inventory(game)
    if fresh:
        require(set(initial) == {*EXES, 'save.dat'}, 'Fresh fixture contains an existing runtime or profile')
    protected = dict(initial)
    write(out / '00-user-inventory.json', initial)
    native_history = []
    selected = STOCK_MODELS if fresh else {}

    def intact():
        for relative, identity in protected.items():
            path = game / relative
            require(path.is_file() and path.stat().st_size == identity['bytes'] and sha(path) == identity['sha256'],
                    'User or EXE parser fixture bytes changed: ' + relative)
        if desired:
            fixture.assert_preferences((game / PROFILE).read_bytes(), ini, desired, name)

    def run(label, package, action='install'):
        live = fixture.inventory(game)
        live_bytes = sum(row['bytes'] for row in live.values())
        planned = sum(fixture.projected(live, package[1], package[2], 'dxgi', model_sizes if fresh else {}).values()) \
            if action == 'install' else live_bytes
        if action == 'install':
            planned += 16 * 1024 * 1024  # The actual pinned host copy and receipt allowance.
            if fresh:
                planned += sum(package[2][path]['bytes'] for path, _ in fixture.VENDOR.values())
        new = action == 'install' and not (game / fixture.HISTORY / 'state.json').exists()
        budget = fixture.require_space(game, stage, live_bytes, planned, new, lifecycle.transaction_budget, label)
        result['disk_budgets'].append(dict(case=name, **budget))
        require(budget['enough'], 'Insufficient transaction capacity: ' + json.dumps(budget))
        command = [str(args.pwsh), '-NoProfile', '-NonInteractive', '-File', str(package[0] / fixture.INSTALLER),
                   '-Target', str(game / EXES[0]), '-Action', action, '-Mode', 'both']
        if fresh and action == 'install':
            command += ['-Models', env['HF7FULL_STOCK_MODELS']]
        log = out / (label + '.log')
        row = dict(case=name, name=label, action=action, argv=command, complete=False, started_utc=utc(),
                   package_revision=package[1]['source_revision'],
                   package_critical_sha256=package[2][old.CRITICAL]['sha256'],
                   installer_sha256=package[2][fixture.INSTALLER]['sha256'],
                   log=log.relative_to(args.out).as_posix())
        result['commands'].append(row)
        started = time.monotonic()
        try:
            with log.open('xb') as stream:
                result['powershell_execution_attempted'] = True
                done = subprocess.run(command, env=env, stdout=stream, stderr=subprocess.STDOUT,
                                      timeout=args.timeout_seconds)
            row.update(complete=True, exit_code=done.returncode)
            result['powershell_executed'] = True
        finally:
            row.update(seconds=round(time.monotonic() - started, 3))
            if log.exists():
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
        state, receipt, registry = fixture.assert_installed(game, 'dxgi', package, current, selected, stock=fresh)
        native = package[2][NATIVE_SOURCE]
        require(current[NATIVE_TARGET] == {key: native[key] for key in ('sha256', 'bytes')},
                'Installed Native bytes differ')
        # Installed component paths are relative to the game, including runtimeRoot.
        rows = [row for component in registry['components'] for row in component.get('files', [])
                if row['path'] == NATIVE_TARGET]
        require(len(rows) == 1 and all(rows[0][key] == native[key]
                                     for key in ('sha256', 'bytes', 'architecture', 'exports_sha256')),
                'Installed Native component ownership differs')
        require(state['layout'] == dict(schema=1, architecture='x86', runtimeRoot='OptiScaler64',
                                       proxy='dxgi.dll', x86Api='dxgi'),
                'x86 D3D11 did not select root dxgi.dll with the OptiScaler64 runtime')
        require(sha(game / RUNTIME / 'OptiScaler/components.json') == state['componentsHash'] == receipt['components_sha256']
                and sha(game / RUNTIME / 'OptiScaler/h024-assets.json') == state['assetsHash'],
                'Installed ownership records do not bind their actual bytes')
        require('OptiScaler.dll' not in current and 'OptiScalerDx9Host.exe' not in current,
                'x64 runtime binaries were installed in the x86 game root')
        if fresh:
            fixture.assert_preferences((game / PROFILE).read_bytes(), ini, {
                'DlssNr': {'NrBackend': 'mochizuki', 'Enabled': 'true', 'ApplyAfterRR': 'false',
                           'PresentWithoutUpscaler': 'true', 'MochiEnabled': 'true',
                           'MochiPresentWithoutUpscaler': 'true', 'H024ProfileVersion': '1',
                           'Passes': '1', 'RunBeforeSR': 'true'},
                'FrameGen': {'Enabled': 'true', 'FGInput': 'Upscaler', 'FGOutput': 'XeFG',
                             'External': 'false', 'FGNvngxReplacement': 'None'},
                'Plugins': {'Path': 'OptiScaler/plugins', 'LoadAsiPlugins': 'true'},
                'Menu': {'Language': 'tr'},
            }, 'Fresh x86 mode=both activation')
            require(sha(game / NETWORK) == package[2]['opennr/dlssnr-amd.ini']['sha256'],
                    'Fresh network template changed')
            for tag, (_, digest) in fixture.VENDOR.items():
                filename = 'nvngx_dlssnr.dll' if tag == 'nr' else 'nvngx_dlssg.dll'
                relative = RUNTIME + 'OptiScaler/DanielMFG/lemmylevni-data/' + filename
                require(current.get(relative, {}).get('sha256') == digest, 'Managed Daniel companion differs: ' + relative)
        for filename, value in (('state', state), ('assets', receipt), ('components', registry)):
            write(out / f'{label}-{filename}.json', value)
        return state

    def removed(current, previous):
        expected = dict(initial)
        for relative in (*fixture.USER_CONFIGS, *selected):
            target = RUNTIME + relative
            if target in previous:
                expected[target] = previous[target]
        fixture.compare_inventory(current, expected, 'Uninstall inventory with current user configuration')
        require(all(target not in current for target in
                    (NATIVE_TARGET, 'dxgi.dll', RUNTIME + 'OptiScaler.dll', RUNTIME + 'OptiScalerDx9Host.exe')),
                'Managed bridge or runtime binaries survived uninstall')
        require(read(game / fixture.HISTORY / 'state.json')['status'] == 'uninstalled', 'Uninstall state differs')

    if fresh:
        current = run('01-candidate-install', candidate)
        installed('01-candidate-install', candidate, current)
        removed(run('02-candidate-uninstall', candidate, 'uninstall'), current)
        return dict(name=name, passed=True, native_hash_history=native_history,
                    initially_runtime_empty=True, nr_and_fg_enabled=True, prepared_model_inputs=len(selected),
                    user_bytes_preserved=True, uninstall_verified=True)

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
    edits = {}
    for relative, section, key, value in ((PROFILE, 'DlssNr', 'DanielNrTone', '0.625'),
                                          (NETWORK, 'NRFast', 'Passes', '3')):
        path = game / relative
        path.write_bytes(ini.put_ini(path.read_bytes(), section, key, value))
        edits[relative] = dict(bytes=path.stat().st_size, sha256=sha(path))
        require(edits[relative] != before[relative], 'Post-upgrade user edit did not change bytes')
        protected[relative] = edits[relative]
    desired['DlssNr']['DanielNrTone'] = '0.625'
    write(out / '03-user-preference-edits.json', edits)
    restored = run('03-rollback-to-hf7', candidate, 'rollback')
    fixture.compare_inventory(restored, fixture.rollback_expected(before, edits, 'dxgi'),
                              'Rollback did not restore all HF7 bytes with current preferences')
    installed('03-rollback-to-hf7', baseline, restored)
    removed(run('04-hf7-uninstall', baseline, 'uninstall'), restored)
    return dict(name=name, passed=True, native_hash_history=native_history, native_backup_verified=True,
                exact_hf7_rollback_verified=True, daniel_backend_preserved=True,
                post_upgrade_preferences_preserved=True, uninstall_verified=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--base', type=Path, default=DEFAULT_BASE)
    parser.add_argument('--delivered', type=Path, default=DEFAULT_DELIVERED)
    parser.add_argument('--pwsh', type=Path, default=DEFAULT_PWSH)
    parser.add_argument('--models', type=Path, default=DEFAULT_INPUTS / 'inputs/verified-models')
    parser.add_argument('--verified-host-fixture', type=Path, default=DEFAULT_INPUTS / 'inputs/host/neuralhub_host.dll')
    for option in ('package', 'out', 'game-root', 'temp-root'):
        parser.add_argument('--' + option, type=Path, required=True)
    parser.add_argument('--revision', default=CARRIER, help='Existing package/binary revision, unchanged by the repair.')
    parser.add_argument('--test-revision', help='Frozen clean test-source commit; defaults to the current HEAD.')
    parser.add_argument('--timeout-seconds', type=int, default=900)
    args = parser.parse_args()
    shared = load('x86_repair_shared', REPO / 'packaging/daniel_carrier/test_install.py')
    old, fixture = shared.helpers()
    require, sha, write = old.require, old.sha, old.write
    require(os.name == 'posix', 'Use the POSIX copy-only fixture; Windows PE execution is prohibited')
    require(60 <= args.timeout_seconds <= 900, 'Timeout must be between 60 and 900 seconds')
    for key, value in vars(args).items():
        if isinstance(value, Path):
            require(not value.is_symlink(), 'Symlink argument: ' + key)
            setattr(args, key, value.resolve())
    require(args.game_root.is_dir() and args.temp_root.is_dir(), 'Game and temporary roots must already exist')
    require(not args.out.exists(), 'Evidence output must be fresh')
    immutable = (REPO, args.base, args.delivered, args.package, args.models, args.verified_host_fixture, args.pwsh)
    for path in immutable:
        require(not args.out.is_relative_to(path) and not path.is_relative_to(args.out), 'Evidence overlaps an input')
    for root in (args.game_root, args.temp_root):
        require(all(not root.is_relative_to(path) for path in immutable), 'Temporary root is inside an input')
    args.test_revision = args.test_revision or old.git('rev-parse', 'HEAD')
    snapshot, tree = old.frozen_source(args.test_revision)
    baseline, delivered, candidate = package_inputs(args, shared, old)
    host = load('x86_repair_host', REPO / 'packaging/v238/integrated_fixtures.py')
    pe = load('x86_repair_pe', REPO / 'packaging/v11/tests/fixtures.py')
    lifecycle = load('x86_repair_lifecycle', REPO / 'packaging/v110/test_mochi_lifecycle.py')
    ini = load('x86_repair_ini', REPO / 'packaging/v236/test_nr_daniel_install.py')
    host_bytes = host.verified_host(args.verified_host_fixture)
    model_inputs = fixture.verify_models(args.models)
    require(all(model_inputs[0].get(name) == digest for name, digest in STOCK_MODELS.items()),
            'Prepared model inputs do not match the independently pinned stock models')
    model_sizes = {name: model_inputs[1][name] for name in STOCK_MODELS}
    pwsh_sha = sha(args.pwsh)
    args.out.mkdir(parents=True)
    result = dict(schema=1, passed=False, baseline_revision=HF7, candidate_revision=args.revision,
                  test_source_revision=args.test_revision, fixture_source_sha256=sha(Path(__file__)), source_tree=tree,
                  baseline_native_sha256=baseline[2][NATIVE_SOURCE]['sha256'],
                  candidate_native_sha256=candidate[2][NATIVE_SOURCE]['sha256'],
                  baseline_critical_sha256=baseline[2][old.CRITICAL]['sha256'],
                  delivered_critical_sha256=delivered[2][old.CRITICAL]['sha256'],
                  candidate_critical_sha256=candidate[2][old.CRITICAL]['sha256'],
                  pwsh_sha256=pwsh_sha, expected_cases=['fresh-x86-d3d11-both', 'daniel-x86-upgrade-both'],
                  expected_transactions=6, pe_fixture=dict(machine='x86', machine_value='0x014c', imports=IMPORTS,
                  target=EXES[0], sibling_exes=list(EXES[1:]), expected_entry='dxgi.dll', runtime_root='OptiScaler64'),
                  mode='both', selected_prepared_models=STOCK_MODELS, host_fixture_sha256=host.HOST_SHA256,
                  cases=[], commands=[], disk_budgets=[], powershell_execution_attempted=False,
                  powershell_executed=False, windows_executed=False, real_host_executed=False,
                  physical_gpu_executed=False, game_executed=False, model_tools_executed=False)
    try:
        with ExitStack() as stack:
            lock = stack.enter_context(Path('/tmp/lemmylevni-heavy-validation.lock').open('a+'))
            fcntl.flock(lock.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
            stage = Path(stack.enter_context(tempfile.TemporaryDirectory(prefix='x86-repair-stage-', dir=args.temp_root)))
            support = Path(stack.enter_context(tempfile.TemporaryDirectory(prefix='x86-repair-support-', dir=args.package.parent)))
            env = fixture.setup_environment(support, args.package, host, host_bytes, stage)
            stock = support / 'stock-models'
            stock.mkdir()
            for name in STOCK_MODELS:
                source, target = args.models / Path(name).name, stock / Path(name).name
                if source.stat().st_dev == stock.stat().st_dev:
                    os.link(source, target)
                else:
                    shutil.copyfile(source, target)
            env['HF7FULL_STOCK_MODELS'] = str(stock)
            version = subprocess.run([str(args.pwsh), '-NoProfile', '-NonInteractive', '-Command',
                                      '$PSVersionTable.PSVersion.ToString()'], env=env, capture_output=True,
                                     text=True, timeout=60)
            require(version.returncode == 0 and version.stdout.strip() == '7.4.6', 'Expected actual PowerShell 7.4.6')
            result['powershell_version'] = version.stdout.strip()
            for name in result['expected_cases']:
                out = args.out / name
                out.mkdir()
                with tempfile.TemporaryDirectory(prefix='x86-repair-game-', dir=args.game_root) as temporary:
                    row = run_case(args, out, Path(temporary), stage, name, baseline, candidate, env,
                                   (old, fixture, pe, lifecycle, ini), model_sizes, result)
                    result['cases'].append(row)
        require(len(result['commands']) == 6 and all(row['complete'] and row['exit_code'] == 0
                                                   for row in result['commands']), 'Six transactions did not complete')
        require(old.frozen_source(args.test_revision) == (snapshot, tree), 'Frozen test source changed during validation')
        require(package_inputs(args, shared, old) == (baseline, delivered, candidate), 'Immutable package inputs changed')
        require(fixture.verify_models(args.models) == model_inputs, 'Prepared model inputs changed')
        require(host.verified_host(args.verified_host_fixture) == host_bytes, 'Host fixture input changed')
        require(sha(args.pwsh) == pwsh_sha, 'PowerShell input changed')
        result.update(passed=True, input_immutable=True, all_runtime_payloads_match_delivered_carrier=True)
    except Exception as error:
        result['error'] = str(error)
        raise
    finally:
        write(args.out / 'results.json', result)


if __name__ == '__main__':
    main()
