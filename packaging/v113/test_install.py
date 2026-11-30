#!/usr/bin/env python3
"""Run 42 real PowerShell transactions against final sealed 1.1.3 and 1.1.2.

Regressions caught: losing the separate legacy/modern choice, overwriting other
MFG or Daniel settings, reintroducing the x86 transport metadata rejection, and
losing the preceding upgrade behind an identical reinstall. The x64 D3D12 and
x86 D3D11 executables are parser fixtures, not running games. No Windows PE,
vendor host, model converter, inference or physical GPU is executed.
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
HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
BASE_REVISION = '13618158c033429e921c77a0c854d4480dc97499'
DEFAULT_BASE = Path('/workspace/library-files/lemmylevni-1.1.2-20261129/package')
DEFAULT_INPUTS = Path('/workspace/library-files/lemmylevni-r4-resume-20261128')
DEFAULT_PWSH = Path('/workspace/lemmylevni-tools/pwsh-7.4.6/pwsh')
NATIVE_SOURCE = 'opennr/MochizukiNative.dll'
NATIVE_RUNTIME = 'dlssnr-amd/lemmylevni/MochizukiNative.dll'
MFG = 'RTXMFG-Universal.json'
PLUGIN_MFG = 'OptiScaler/plugins/RTXMFG-Universal.json'
BASE_PINS = {
    'installer/release-manifest.json': '70fd6a3df95ce963061e0a845170545ee3cdd653e81775d86b92a1ad839ae215',
    'installer/critical-files.txt': '223b99991a7a0bfbd647474b05da7feb8b8df3ca407a4eb82367c874316e6412',
    NATIVE_SOURCE: 'b87427c75c4aa2b35f40b56d6c3b5f3b92c8f552da1f61dc7e5b5326e04bbc9a',
}
STOCK_MODELS = {
    'dlssnr-amd/CC_SILVER_AARDWOLD.bin': '2b41c888cf4155b8958c665ba64018ab0bd25c85fc71a2b6db86d0d04d1f7fbd',
    'dlssnr-amd/CC_SILVER_AARDWOLD_OPTIMIZED.bin': '6503c904f37f3081186078df68ccca766b5dc73fbab47771414af7f4ce6fba6e',
    'dlssnr-amd/CC_SILVER_AARDWOLD_OPTIMIZED_INT4.bin': 'af75dec162690b4b173317e56a28e35771c1c7247a06722dfbc0f39df424273f',
}
X86_EXES = ('t6sp.exe', 't6mp - Multiplayer Offline.exe', 't6mp.exe',
            't6zm - Zombies Offline.exe', 't6zm.exe')
CASES = {}
for arch in ('x86', 'x64'):
    for profile in ('auto', 'legacy', 'modern'):
        CASES['fresh-' + arch + '-' + profile] = dict(
            route='dxgi' if arch == 'x86' else 'x64', fresh=True, profile=profile,
            pacing=2 if profile == 'modern' else 0, transactions=2, custom_defaults=False)
for arch in ('x86', 'x64'):
    for profile in ('auto', 'legacy', 'modern'):
        CASES['upgrade112-' + arch + '-' + profile] = dict(
            route='dxgi' if arch == 'x86' else 'x64', fresh=False, profile=profile,
            pacing=0 if profile == 'legacy' else 2, initial_pacing=0 if profile == 'modern' else 2,
            transactions=5, custom_defaults=profile != 'legacy')
DEFAULTS = {'DlssNr': {'F5ConfidenceEnterPercent': '15', 'F5ConfidenceExitPercent': '10'},
            'FrameGen': {'LemmylevniXeFgPacing': 'auto'}}
CUSTOM_DEFAULTS = {'DlssNr': {'F5ConfidenceEnterPercent': '42', 'F5ConfidenceExitPercent': '7',
                            'NrPresentWaitCapMs': '35'}, 'FrameGen': {'LemmylevniXeFgPacing': 'off'}}


def without_new_defaults(data):
    """Independent preservation oracle: remove only the three active INI default lines."""
    keys = {(section.lower().encode(), key.lower().encode()) for section, rows in DEFAULTS.items() for key in rows}
    section, retained = b'', []
    for line in data.splitlines(keepends=True):
        match = re.match(rb'^(?:\xef\xbb\xbf)?\s*\[([^]]+)\]', line)
        if match:
            section = match.group(1).lower()
        key = re.match(rb'^\s*([^=;#]+?)\s*=', line)
        if key and (section, key.group(1).strip().lower()) in keys:
            continue
        retained.append(line)
    return b''.join(retained)


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def utc():
    return datetime.now(timezone.utc).isoformat()


def json_value(path):
    return json.loads(path.read_text(encoding='utf-8-sig'))


def package_inputs(args, old, release):
    require, sha, read = old.require, old.sha, old.read
    for name, digest in BASE_PINS.items():
        require(sha(args.base / name) == digest, 'Sealed 1.1.2 baseline pin differs: ' + name)
    # Both production seal validation and the new package's preservation gate
    # run unchanged. No package-check, identity or model-readiness mock is used.
    validation = release.verify_package(args.package, args.base, REPO, args.revision)[0]
    packages = []
    for root in (args.base, args.package):
        manifest = old.seal.verify_seal(root)
        packages.append((root, manifest, old.inventory(root, manifest)))
    baseline, candidate = packages
    require(baseline[1]['source_revision'] == BASE_REVISION
            and baseline[1]['version'] == '1.1.2' and baseline[1]['release_build'] == '1.1.2-main', 'Wrong baseline release')
    require(candidate[1]['version'] == '1.1.3' and candidate[1]['source_revision'] == args.revision,
            'Candidate version or committed source differs')
    require(set(baseline[2]) <= set(candidate[2]), 'A complete baseline member is missing')
    routes = lambda rows: [{k: v for k, v in row.items() if k != 'sha256'} for row in rows]
    require(routes(baseline[1]['runtime']) == routes(candidate[1]['runtime']), 'Runtime mappings changed')
    for name, row in baseline[2].items():
        if name.lower().endswith(('.dll', '.exe', '.asi')) and name not in release.OWNED:
            require(candidate[2][name] == row, 'A pinned executable payload changed: ' + name)
    for row in baseline[1]['runtime']:
        name = row['source']
        if name not in release.OWNED and name != release.CARRIER_SIDECAR:
            require(baseline[2][name] == candidate[2][name], 'Protected runtime payload changed: ' + name)
    base_info, info = (read(root / 'BUILD-INFO.json') for root in (args.base, args.package))
    require(info == read(args.package / 'installer/h024/payload.json')
            and info['product_version'] == '1.1.3', 'Current build/payload metadata disagrees')
    for role, record in info['payload_roles'].items():
        require(record['source_revision'] == args.revision and record['rebuilt'] is True,
                'Owned role is not rebuilt from final source: ' + role)
        for path in record['paths']:
            require(all(record[key] == candidate[2][path][key] for key in ('sha256', 'bytes')),
                    'Owned role hash differs: ' + role)
    return baseline, candidate, validation


def seed_game(game, baseline, env, fixture, pe, ini, case):
    route = case['route']
    prefix = fixture.prefix(route)
    exes = ('Game.exe',) if route == 'x64' else X86_EXES
    for name in exes:
        (game / name).write_bytes(pe.pe_bytes(fixture.ROUTES[route][1], 0x8664 if route == 'x64' else 0x14c))
    (game / 'save.dat').write_bytes(b'user save\x00\xff')
    if case['fresh']:
        return exes[0], None, None
    desired = {section: dict(values) for section, values in fixture.DANIEL_SETTINGS.items()}
    desired.update({'DanielMFG': {'DataPath': env['HF7FULL_DANIEL_FIXTURE']},
                    'V113User': {'Keep': 'profile bytes'},
                    'Libraries': {'XeFGPath': 'relative/xefg', 'XeLLPath': 'relative/xell'},
                    'XeFG': {'XeFGFlipQueue': 'off'}})
    if case['custom_defaults']:
        for section, rows in CUSTOM_DEFAULTS.items():
            desired.setdefault(section, {}).update(rows)
    data = (baseline / 'opennr/OptiScaler.ini').read_bytes()
    for section, keys in desired.items():
        for key, value in keys.items():
            data = ini.put_ini(data, section, key, value)
    network = (b'\xef\xbb\xbf; User network preferences\r\n[Lemmylevni]\r\nSettingsSchema=110\r\n'
               b'Adapter=compatibility\r\n[Network]\r\nModel=CC_SILVER_AARDWOLD_OPTIMIZED\r\n'
               b'Optimized=1\r\nReset Warm-up=0\r\n[CC_SILVER_AARDWOLD_OPTIMIZED]\r\nLayers=3\r\n'
               b'[NRFast]\r\nMode=1\r\nPasses=2\r\n[User]\r\nKeep=all bytes\r\n')
    # The previous explicit legacy/modern choice survives auto, and changes
    # only when the candidate receives an explicit opposite profile.
    settings = dict(followGame=route == 'x64', mode='follow' if route == 'x64' else 'manual',
                    multiplier=2 if route == 'x64' else 3, optiScalerUi='optiscaler', latencyPacing=case['initial_pacing'],
                    userNote='kullanıcı tercihi', nested={'keep': [1, False, 'özel']})
    contents = {
        'OptiScaler.ini': data + b'\r\n; User profile comment retained\r\n',
        'dlssnr-amd.ini': network,
        MFG: ('\ufeff' + json.dumps(settings, ensure_ascii=False, indent=2) + '\r\n').encode('utf-8'),
        PLUGIN_MFG: b'{"latencyPacing":1,"multiplier":7,"privatePlugin":{"keep":true}}\r\n',
        'Profiller/User.lmp': b'private profile\r\n',
        'dlssnr-amd/user-assets/known.bin': b'private user model\x00',
        'DanielMFG/store/settings.ini': b'[Overlay]\r\nToggleKey=255\r\n',
    }
    for name, content in contents.items():
        path = game / prefix / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(content)
    return exes[0], desired, settings


def run_case(args, out, game, stage, name, baseline, candidate, env, modules, model_sizes, result):
    old, fixture, pe, lifecycle, ini = modules
    require, read, sha, write = old.require, old.read, old.sha, old.write
    case = CASES[name]
    route, fresh = case['route'], case['fresh']
    prefix = fixture.prefix(route)
    native_target, mfg_target = prefix + NATIVE_RUNTIME, prefix + MFG
    target, desired, expected_mfg = seed_game(game, baseline[0], env, fixture, pe, ini, case)
    initial = fixture.inventory(game)
    if fresh:
        expected_names = {'Game.exe', 'save.dat'} if route == 'x64' else {*X86_EXES, 'save.dat'}
        require(set(initial) == expected_names, 'Fresh fixture contains an existing runtime or configuration')
        expected_mfg = dict(followGame=True, mode='follow', multiplier=2, optiScalerUi='optiscaler',
                            latencyPacing=case['pacing'])
    ini_target = prefix + 'OptiScaler.ini'
    protected = {key: value for key, value in initial.items() if key not in (mfg_target, ini_target)}
    protected_ini = (game / ini_target).read_bytes() if not fresh else None
    selected = STOCK_MODELS if fresh else {}
    histories = []
    write(out / '00-user-inventory.json', initial)

    def intact():
        for relative, identity in protected.items():
            path = game / relative
            require(path.is_file() and path.stat().st_size == identity['bytes'] and sha(path) == identity['sha256'],
                    'User or PE-parser fixture bytes changed: ' + relative)
        if desired:
            fixture.assert_preferences((game / prefix / 'OptiScaler.ini').read_bytes(), ini, desired, name)
            require(without_new_defaults((game / ini_target).read_bytes()) == without_new_defaults(protected_ini),
                    'Unrelated INI bytes changed during upgrade: ' + name)
        actual = json_value(game / mfg_target)
        require(actual == expected_mfg and type(actual.get('latencyPacing')) is int,
                'XeMFG profile or unrelated settings changed: ' + name)

    def run(label, package, action='install', profile='auto'):
        live = fixture.inventory(game)
        live_bytes = sum(row['bytes'] for row in live.values())
        planned = sum(fixture.projected(live, package[1], package[2], route,
                                       model_sizes if fresh else {}).values()) if action == 'install' else live_bytes
        if action == 'install':
            planned += 16 * 1024 * 1024  # Actual pinned host copy plus small receipts.
            if fresh:
                planned += sum(package[2][path]['bytes'] for path, _ in fixture.VENDOR.values())
        new = action == 'install' and not (game / fixture.HISTORY / 'state.json').exists()
        budget = fixture.require_space(game, stage, live_bytes, planned, new, lifecycle.transaction_budget, label)
        result['disk_budgets'].append(dict(case=name, **budget))
        require(budget['enough'], 'Insufficient transaction capacity: ' + json.dumps(budget))
        command = [str(args.pwsh), '-NoProfile', '-NonInteractive', '-File', str(package[0] / fixture.INSTALLER),
                   '-Target', str(game / target), '-Action', action, '-Mode', 'both' if fresh else 'auto']
        command += ['-XeMfgProfile', profile]
        if fresh and action == 'install':
            command += ['-Models', env['HF7FULL_STOCK_MODELS']]
        log = out / (label + '.log')
        row = dict(case=name, name=label, action=action, profile=profile, argv=command, complete=False,
                   started_utc=utc(), package_revision=package[1]['source_revision'],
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
        except Exception as error:
            row['error'] = str(error)
            raise
        finally:
            row['seconds'] = round(time.monotonic() - started, 3)
            if log.exists():
                row['log_sha256'] = sha(log)
            write(out / (label + '-command.json'), row)
        require(done.returncode == 0, 'PowerShell transaction failed: ' + str(log))
        require(not Path(env['HF7FULL_MODEL_TOOL_ATTEMPT']).exists(), 'A Windows model tool was attempted')
        intact()
        current = fixture.inventory(game)
        write(out / (label + '-inventory.json'), current)
        histories.append(dict(step=label, latencyPacing=json_value(game / mfg_target)['latencyPacing'],
                              native_sha256=current.get(native_target, {}).get('sha256')))
        print(name + '/' + label + ': actual PowerShell transaction passed', flush=True)
        return current

    def installed(label, package, current):
        state, receipt, registry = fixture.assert_installed(game, route, package, current, selected, stock=fresh)
        native = package[2][NATIVE_SOURCE]
        require(current[native_target] == {key: native[key] for key in ('sha256', 'bytes')},
                'Installed Native bytes differ')
        rows = [row for component in registry['components'] for row in component.get('files', [])
                if row['path'] == native_target]
        require(len(rows) == 1 and all(rows[0][key] == native[key]
                                     for key in ('sha256', 'bytes', 'architecture', 'exports_sha256')),
                'Installed Native component ownership differs')
        expected_layout = dict(schema=1, architecture='x64' if route == 'x64' else 'x86',
                               runtimeRoot='' if route == 'x64' else 'OptiScaler64',
                               proxy='dxgi.dll', x86Api='none' if route == 'x64' else 'dxgi')
        require(state['layout'] == expected_layout, 'Automatic D3D entry or runtime root differs')
        require(registry['series'] == '1.1' and receipt['release'] == 'H024'
                and receipt['product_version'] == package[1]['version'], 'Installed version/schema differs')
        require(sha(game / prefix / 'OptiScaler/components.json') == state['componentsHash'] == receipt['components_sha256']
                and sha(game / prefix / 'OptiScaler/h024-assets.json') == state['assetsHash'],
                'Installed ownership records do not bind their actual bytes')
        if route != 'x64':
            require('OptiScaler.dll' not in current and 'OptiScalerDx9Host.exe' not in current,
                    'x64 runtime binaries were installed in the x86 game root')
        fixture.assert_preferences((game / prefix / 'OptiScaler.ini').read_bytes(), ini,
                                   {'XeFG': {'XeFGFlipQueue': 'off'}}, 'Independent INI pacing policy')
        if package[0] == candidate[0]:
            fixture.assert_preferences((game / ini_target).read_bytes(), ini,
                                       CUSTOM_DEFAULTS if case['custom_defaults'] else DEFAULTS,
                                       'Absent-only 1.1.3 defaults and prior custom values')
        if fresh:
            fixture.assert_preferences((game / prefix / 'OptiScaler.ini').read_bytes(), ini, {
                'DlssNr': {'NrBackend': 'mochizuki', 'Enabled': 'true', 'MochiEnabled': 'true'},
                'FrameGen': {'Enabled': 'true', 'FGInput': 'Upscaler', 'FGOutput': 'XeFG',
                             'External': 'false', 'FGNvngxReplacement': 'None'},
                'Plugins': {'Path': 'OptiScaler/plugins', 'LoadAsiPlugins': 'true'},
                'Menu': {'Language': 'tr'},
            }, 'Fresh both-mode activation')
            require(sha(game / prefix / 'dlssnr-amd.ini') == package[2]['opennr/dlssnr-amd.ini']['sha256'],
                    'Fresh network template changed')
            for tag, (_, digest) in fixture.VENDOR.items():
                filename = 'nvngx_dlssnr.dll' if tag == 'nr' else 'nvngx_dlssg.dll'
                relative = prefix + 'OptiScaler/DanielMFG/lemmylevni-data/' + filename
                require(current.get(relative, {}).get('sha256') == digest, 'Managed model companion differs: ' + relative)
        for filename, value in (('state', state), ('assets', receipt), ('components', registry)):
            write(out / f'{label}-{filename}.json', value)
        return state

    def removed(current, previous):
        expected = dict(initial)
        for relative in (*fixture.USER_CONFIGS, *selected):
            target = prefix + relative
            if target in previous:
                expected[target] = previous[target]
        fixture.compare_inventory(current, expected, 'Uninstall with current user configuration')
        require(native_target not in current and all(path not in current for path in fixture.binary_routes(route)),
                'Managed bridge or runtime binaries survived uninstall')
        require(read(game / fixture.HISTORY / 'state.json')['status'] == 'uninstalled', 'Uninstall state differs')

    if fresh:
        current = run('01-candidate-install', candidate, profile=case['profile'])
        installed('01-candidate-install', candidate, current)
        removed(run('02-candidate-uninstall', candidate, 'uninstall'), current)
        return dict(name=name, passed=True, initially_runtime_empty=True, selected_profile=case['profile'],
                    selected_pacing=case['pacing'], nr_and_fg_enabled=True, prepared_model_inputs=len(selected),
                    history=histories, user_bytes_preserved=True, uninstall_verified=True)

    before = run('01-baseline-install', baseline)
    installed('01-baseline-install', baseline, before)
    expected_mfg['latencyPacing'] = case['pacing']
    current = run('02-candidate-upgrade', candidate, profile=case['profile'])
    state = installed('02-candidate-upgrade', candidate, current)
    transaction = state['lastTransaction']
    require(re.fullmatch(r'transaction-[0-9a-f]{32}', transaction), 'Unexpected transaction directory')
    backup = game / fixture.HISTORY / transaction
    operation = read(backup / 'operation.json')
    require(sha(backup / 'operation.json') == state['lastOperationHash'] and operation['kind'] == 'install',
            'Upgrade operation does not match state')
    owned_sources = set(read(candidate[0] / 'BUILD-INFO.json')['payload_roles'][role]['path']
                        for role in read(candidate[0] / 'BUILD-INFO.json')['payload_roles'])
    binary_paths = {**fixture.binary_routes(route),
                    **{prefix + row['destination']: row['source'] for row in candidate[1]['runtime']
                       if row['source'] in owned_sources}}
    operation_paths = {row['path'] for row in operation['files']}
    for path, source in binary_paths.items():
        if baseline[2][source]['sha256'] != candidate[2][source]['sha256']:
            require(path in operation_paths, 'Changed rebuilt binary has no upgrade journal entry: ' + path)
    for path, source in binary_paths.items():
        require(sha(backup / 'rollback' / path) == baseline[2][source]['sha256'],
                'Exact baseline runtime backup is missing: ' + path)
    require(sha(backup / 'rollback-inventory.json') == operation['rollbackHash']
            and sha(backup / 'state-before.json') == operation['stateBeforeHash'], 'Upgrade backup receipt differs')
    write(out / '02-upgrade-backup.json', dict(transaction=transaction, operation=operation,
                                             exact_baseline_binary_backups_verified=sorted(binary_paths)))
    repeated = run('03-candidate-auto-reinstall', candidate)
    repeat_state = installed('03-candidate-auto-reinstall', candidate, repeated)
    fixture.compare_inventory(repeated, current, 'Auto reinstall changed selected profile or live bytes')
    require(repeat_state['lastTransaction'] == transaction, 'Identical reinstall hid the preceding upgrade')

    # Later edits must survive rollback, including the latest profile value.
    # Comparing only the original settings would miss a restore-from-backup bug.
    edits = {}
    for relative, section, key, value in (('OptiScaler.ini', 'DlssNr', 'DanielNrTone', '0.625'),
                                          ('dlssnr-amd.ini', 'NRFast', 'Passes', '3')):
        path = game / prefix / relative
        path.write_bytes(ini.put_ini(path.read_bytes(), section, key, value))
        edits[prefix + relative] = dict(bytes=path.stat().st_size, sha256=sha(path))
        protected[prefix + relative] = edits[prefix + relative]
    desired['DlssNr']['DanielNrTone'] = '0.625'
    path = game / ini_target
    path.write_bytes(ini.put_ini(path.read_bytes(), 'DlssNr', 'NrPresentWaitCapMs', '23'))
    desired['DlssNr']['NrPresentWaitCapMs'] = '23'
    edits[ini_target] = dict(bytes=path.stat().st_size, sha256=sha(path))
    protected[ini_target] = edits[ini_target]
    protected_ini = path.read_bytes()
    expected_mfg['multiplier'] = 5 if route != 'x64' else 4
    expected_mfg['afterUpgrade'] = {'keep': ['latest', 0]}
    (game / mfg_target).write_text(json.dumps(expected_mfg, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    plugin_target = prefix + PLUGIN_MFG
    (game / plugin_target).write_bytes(b'{"latencyPacing":1,"multiplier":9,"afterUpgrade":"plugin user"}\r\n')
    for relative in (mfg_target, plugin_target):
        path = game / relative
        edits[relative] = dict(bytes=path.stat().st_size, sha256=sha(path))
    protected[plugin_target] = edits[plugin_target]
    require(all(value != before[relative] for relative, value in edits.items()), 'A later user edit changed no bytes')
    write(out / '04-user-preference-edits.json', edits)
    restored = run('04-rollback-to-112', candidate, 'rollback')
    fixture.compare_inventory(restored, {**before, **edits}, 'Rollback lost baseline bytes or current user settings')
    installed('04-rollback-to-112', baseline, restored)
    removed(run('05-baseline-uninstall', baseline, 'uninstall'), restored)
    return dict(name=name, passed=True, selected_profile=case['profile'], selected_pacing=case['pacing'],
                initial_pacing=case['initial_pacing'], history=histories, exact_112_rollback_verified=True,
                explicit_legacy_patch_recovery=case['profile'] == 'legacy',
                auto_reinstall_preserved_profile=True, upgrade_rollback_record_preserved=True,
                daniel_preferences_preserved=True, post_upgrade_preferences_preserved=True,
                plugin_json_preserved=True, uninstall_verified=True)


def main():
    global REPO
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--repo', type=Path, required=True)
    parser.add_argument('--base', type=Path, default=DEFAULT_BASE)
    parser.add_argument('--package', type=Path, required=True)
    parser.add_argument('--pwsh', type=Path, default=DEFAULT_PWSH)
    parser.add_argument('--models', type=Path, default=DEFAULT_INPUTS / 'inputs/verified-models')
    parser.add_argument('--verified-host-fixture', type=Path, default=DEFAULT_INPUTS / 'inputs/host/neuralhub_host.dll')
    parser.add_argument('--support-root', type=Path,
                        help='Existing directory for temporary read-only fixture copies; defaults beside the baseline.')
    for option in ('out', 'game-root', 'temp-root'):
        parser.add_argument('--' + option, type=Path, required=True)
    parser.add_argument('--revision', help='Clean committed source revision; defaults to current HEAD.')
    parser.add_argument('--cases', choices=tuple(CASES), nargs='+', default=list(CASES))
    parser.add_argument('--timeout-seconds', type=int, default=900)
    args = parser.parse_args()
    REPO = args.repo.resolve()
    shared = load('v113_installer_shared', REPO / 'packaging/daniel_carrier/test_install.py')
    old, fixture = shared.helpers()
    release = load('v113_installer_release', HERE / 'release.py')
    require, sha, write = old.require, old.sha, old.write
    require(os.name == 'posix', 'Use the POSIX copy-only fixture; Windows PE execution is prohibited')
    require(60 <= args.timeout_seconds <= 900, 'Timeout must be between 60 and 900 seconds')
    require(len(set(args.cases)) == len(args.cases), 'Duplicate integration case')
    args.support_root = args.support_root or args.base.parent
    for key, value in vars(args).items():
        if isinstance(value, Path):
            require(not value.is_symlink(), 'Symlink argument: ' + key)
            setattr(args, key, value.resolve())
    for root in (args.game_root, args.temp_root, args.support_root):
        require(root.is_dir(), 'Working roots must already exist: ' + str(root))
    require(not args.out.exists(), 'Evidence output must be fresh')
    immutable = (REPO, args.base, args.package, args.models, args.verified_host_fixture, args.pwsh)
    require(args.base != args.package, 'Candidate and baseline must be distinct directories')
    for path in immutable:
        require(not args.out.is_relative_to(path) and not path.is_relative_to(args.out), 'Evidence overlaps an input')
    for root in (args.game_root, args.temp_root, args.support_root):
        require(all(not root.is_relative_to(path) for path in immutable), 'Temporary root is inside an input')
    args.revision = args.revision or old.git('rev-parse', 'HEAD')
    snapshot, tree = old.frozen_source(args.revision)
    baseline, candidate, validation = package_inputs(args, old, release)
    host = load('v112_installer_host', REPO / 'packaging/v238/integrated_fixtures.py')
    pe = load('v112_installer_pe', REPO / 'packaging/v11/tests/fixtures.py')
    lifecycle = load('v112_installer_lifecycle', REPO / 'packaging/v110/test_mochi_lifecycle.py')
    ini = load('v112_installer_ini', REPO / 'packaging/v236/test_nr_daniel_install.py')
    host_bytes = host.verified_host(args.verified_host_fixture)
    model_inputs = fixture.verify_models(args.models)
    require(all(model_inputs[0].get(name) == digest for name, digest in STOCK_MODELS.items()),
            'Prepared models do not match independent stock-model pins')
    model_sizes = {name: model_inputs[1][name] for name in STOCK_MODELS}
    pwsh_sha = sha(args.pwsh)
    args.out.mkdir(parents=True)
    result = dict(schema=1, version='1.1.3', passed=False, baseline_revision=BASE_REVISION,
                  candidate_revision=args.revision, test_source_revision=args.revision,
                  fixture_source_sha256=sha(Path(__file__)), source_tree=tree,
                  candidate_validation=validation,
                  baseline_critical_sha256=baseline[2][old.CRITICAL]['sha256'],
                  candidate_critical_sha256=candidate[2][old.CRITICAL]['sha256'],
                  baseline_native_sha256=baseline[2][NATIVE_SOURCE]['sha256'], pwsh_sha256=pwsh_sha,
                  expected_cases=args.cases, expected_transactions=sum(CASES[name]['transactions'] for name in args.cases),
                  selected_prepared_models=STOCK_MODELS, host_fixture_sha256=host.HOST_SHA256,
                  profile_contract={'auto': 'retain existing value; absent becomes 0', 'legacy': 0, 'modern': 2},
                  pe_fixtures={'x64': {'imports': ['d3d12.dll', 'version.dll'], 'proxy': 'dxgi.dll'},
                               'x86': {'imports': ['d3d11.dll', 'dxgi.dll'], 'proxy': 'dxgi.dll',
                                       'target': X86_EXES[0], 'siblings': list(X86_EXES[1:])}},
                  cases=[], commands=[], disk_budgets=[], powershell_execution_attempted=False,
                  powershell_executed=False, windows_executed=False, real_host_executed=False,
                  physical_gpu_executed=False, game_executed=False, model_tools_executed=False)
    try:
        with ExitStack() as stack:
            lock = stack.enter_context(Path('/tmp/lemmylevni-heavy-validation.lock').open('a+'))
            fcntl.flock(lock.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
            stage = Path(stack.enter_context(tempfile.TemporaryDirectory(prefix='v112-install-stage-', dir=args.temp_root)))
            support = Path(stack.enter_context(tempfile.TemporaryDirectory(prefix='v112-install-support-', dir=args.support_root)))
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
            for name in args.cases:
                out = args.out / name
                out.mkdir()
                with tempfile.TemporaryDirectory(prefix='v112-install-game-', dir=args.game_root) as temporary:
                    result['cases'].append(run_case(args, out, Path(temporary), stage, name, baseline, candidate, env,
                                                   (old, fixture, pe, lifecycle, ini), model_sizes, result))
        require(len(result['commands']) == result['expected_transactions']
                and all(row['complete'] and row['exit_code'] == 0 for row in result['commands']),
                'Expected real PowerShell transactions did not all complete')
        require(old.frozen_source(args.revision) == (snapshot, tree), 'Frozen test source changed during validation')
        checked = package_inputs(args, old, release)
        require(checked[:2] == (baseline, candidate), 'Immutable package inputs changed')
        require(fixture.verify_models(args.models) == model_inputs, 'Prepared model inputs changed')
        require(host.verified_host(args.verified_host_fixture) == host_bytes, 'Host fixture input changed')
        require(sha(args.pwsh) == pwsh_sha, 'PowerShell input changed')
        result.update(passed=True, input_immutable=True, protected_runtime_payloads_preserved=True,
                      all_owned_runtime_payloads_match_candidate=True)
    except Exception as error:
        result['error'] = str(error)
        raise
    finally:
        write(args.out / 'results.json', result)


if __name__ == '__main__':
    main()
