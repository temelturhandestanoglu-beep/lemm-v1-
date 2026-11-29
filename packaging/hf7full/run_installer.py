#!/usr/bin/env python3
"""Run the sealed HF7-Full and R5 installer scripts against disposable game PE fixtures."""
from __future__ import annotations

import argparse
from contextlib import ExitStack
from datetime import datetime, timezone
import fcntl
from pathlib import Path
import os
import re
import shlex
import shutil
import subprocess
import tempfile
import time

import release
from release import REPO, read, require, sha, write

HISTORY = 'lemmylevni-h024-history'
INSTALLER = 'installer/h024/install.ps1'
ROUTES = {'x64': ('version.dll', ['vulkan-1.dll', 'version.dll']),
          'dx9': ('d3d9.dll', ['d3d9.dll']),
          'dxgi': ('dxgi.dll', ['d3d11.dll', 'dxgi.dll']),
          'opengl': ('opengl32.dll', ['opengl32.dll'])}
CASE_ROUTES = {**{route: route for route in ROUTES}, 'active': 'x64', 'empty-x64': 'x64',
               'daniel-x64': 'x64', 'daniel-dxgi': 'dxgi', 'manual-hotfix-dxgi': 'dxgi'}
MANUAL_HOTFIX = {release.CORE: 'be2de73cad48d02f6d53d5540c4abeae03b465855fd4cab22b9a1316d6fb189b',
                 release.NR: release.HF4_NR['sha256'],
                 release.HOST: 'e82c7773fec9ad5ebabd0f9bd9bb7448ba095812f6073c1f077b3497cf007552',
                 release.DXGI: '3d642eb87d8db1e0813b33d802b198e1f811081192a0641f1d9116fedaf312e2'}
DANIEL_SETTINGS = {
    'DlssNr': {'NrBackend': 'daniel', 'Enabled': 'true', 'ApplyAfterRR': 'false',
               'PresentWithoutUpscaler': 'true', 'H024ProfileVersion': '1',
               'DanielEnabled': 'true', 'DanielApplyAfterRR': 'false', 'DanielPresentWithoutUpscaler': 'true',
               'DanielNrModel': 'CC', 'DanielNrPasses': '2', 'DanielNrQuality': 'reference',
               'DanielNrStructure': '0.75', 'DanielNrTone': '0.25', 'DanielNrFastEnabled': 'true',
               'DanielNrFastStrength': '1.5', 'WorkingScale': '0.75',
               'MochiEnabled': 'false', 'MochiApplyAfterRR': 'true', 'MochiPresentWithoutUpscaler': 'false',
               'MochizukiRenoResolutionScale': '0.875', 'MochizukiRenoPasses': '2', 'MochizukiRenoLookTone': '0.85'},
    'FrameGen': {'Enabled': 'true', 'External': 'false', 'FGInput': 'Upscaler',
                 'FGOutput': 'XeFG', 'FGNvngxReplacement': 'None'},
}
USER_CONFIGS = ('OptiScaler.ini', 'dlssnr-amd.ini', 'RTXMFG-Universal.json',
                'OptiScaler/plugins/RTXMFG-Universal.json', 'OptiScaler/custom/Apex Neural Rendering FG/dlssg/nr_fg.ini')
VENDOR = {'nr': ('Ekler/NeuralHub-NR/nvngx_dlssnr.dll',
                 '2bc19bc09a7b89dd44f73e2ac0108fcc586e2154bdd0830f242f4f040e28789f'),
          'fg': ('bundled/OptiScaler/streamline/nvngx_dlssg.dll',
                 '8d59d49b36410dd6b62fef2503a5871d347415bd85d943fa0848563a95dd50c7')}
ACTIVE_SELECTED = {'dlssnr-amd/CC_SILVER_AARDWOLD.bin', 'dlssnr-amd/CC_SILVER_AARDWOLD_OPTIMIZED.bin',
                   'dlssnr-amd/CC_SILVER_AARDWOLD_OPTIMIZED_INT4.bin'}
DEFAULT_SELECTED = ACTIVE_SELECTED - {'dlssnr-amd/CC_SILVER_AARDWOLD_OPTIMIZED_INT4.bin'}


def utc():
    return datetime.now(timezone.utc).isoformat()


def inventory(game):
    values = {}
    for parent, directories, filenames in os.walk(game, followlinks=False):
        parent = Path(parent)
        if parent == game and HISTORY in directories:
            directories.remove(HISTORY)
        for name in directories + filenames:
            require(not (parent / name).is_symlink(), 'Linked game fixture path: ' + name)
        for name in filenames:
            path = parent / name
            require(path.is_file(), 'Nonregular game fixture path: ' + name)
            values[path.relative_to(game).as_posix()] = {'bytes': path.stat().st_size, 'sha256': sha(path)}
    return dict(sorted(values.items()))


def prefix(route):
    return '' if route == 'x64' else 'OptiScaler64/'


def binary_routes(route):
    proxy = ROUTES[route][0]
    if route == 'x64':
        return {proxy: release.CORE}
    return {proxy: f'opennr/x86/{proxy}', prefix(route) + 'OptiScaler.dll': release.CORE,
            prefix(route) + 'OptiScalerDx9Host.exe': release.HOST}


def projected(live, manifest, files, route, model_sizes):
    values = {name: row['bytes'] for name, row in live.items()}
    values.update({prefix(route) + row['destination']: files[row['source']]['bytes'] for row in manifest['runtime']})
    values.update({name: files[path]['bytes'] for name, path in binary_routes(route).items()})
    values.update({prefix(route) + name: nbytes for name, nbytes in model_sizes.items()})
    return values


def compare_inventory(actual, expected, label):
    differences = [name for name in sorted(set(actual) | set(expected)) if actual.get(name) != expected.get(name)]
    require(not differences, label + ': different files: ' + ', '.join(differences[:20]))


def rollback_expected(before, edits, route):
    editable = {prefix(route) + name for name in ('OptiScaler.ini', 'dlssnr-amd.ini')}
    require(edits.keys() <= editable and edits.keys() <= before.keys(), 'Rollback edit outside user configuration')
    return {**before, **edits}


def assert_preferences(data, ini, expected, label):
    parsed = ini.parse_ini(data)
    for section, values in expected.items():
        for key, value in values.items():
            require(parsed.get(section, {}).get(key) == value, f'{label}: {section}.{key} value differs')


def require_space(game, stage, live, planned, new_generation, budget, label):
    # Reserve space for receipts and filesystem rounding in addition to the
    # existing H024 snapshot/copy budget.
    reserve = 4 * 1024 * 1024
    game_need, stage_need = budget(live, planned + reserve, new_generation)
    game_free, stage_free = shutil.disk_usage(game).free, shutil.disk_usage(stage).free
    shared = game.stat().st_dev == stage.stat().st_dev
    enough = game_free >= game_need + stage_need if shared else game_free >= game_need and stage_free >= stage_need
    return dict(name=label, game_additional_bytes=game_need, temporary_additional_bytes=stage_need,
                game_free_bytes=game_free, temporary_free_bytes=stage_free, shared_volume=shared, enough=enough)


def verify_models(model_root):
    helper = (REPO / 'packaging/v110/mochi-assets.ps1').read_text(encoding='utf-8-sig')
    pins = dict(re.findall(r"^  '(dlssnr-amd/[^']+)'='([a-f0-9]{64})'$", helper, re.M))
    require(len(pins) == 7, 'Incorrect count of official model inputs')
    sizes = {}
    for name, digest in pins.items():
        path = model_root / name.removeprefix('dlssnr-amd/')
        require(path.is_file() and not path.is_symlink() and sha(path) == digest, 'Model fixture differs: ' + name)
        sizes[name] = path.stat().st_size
    return pins, sizes


def verify_manual_hotfix(root):
    require({path.name for path in root.iterdir()} == {Path(name).name for name in MANUAL_HOTFIX},
            'Manual hotfix fixture must contain exactly the four delivered files')
    for name, digest in MANUAL_HOTFIX.items():
        path = root / Path(name).name
        require(path.is_file() and not path.is_symlink() and sha(path) == digest,
                'Published hotfix binary differs: ' + name)
    return MANUAL_HOTFIX.copy()


def assert_installed(path, route, info, current, model_pins, stock=False, manual=None):
    package, manifest, files = info
    runtime = prefix(route)
    expected = {name: files[source]['sha256'] for name, source in binary_routes(route).items()}
    expected.update({runtime + row['destination']: files[row['source']]['sha256'] for row in manifest['runtime']
                     if row['destination'] not in USER_CONFIGS})
    expected.update({runtime + name: digest for name, digest in model_pins.items()})
    if manual:
        expected.update(manual)
    for name, digest in expected.items():
        require(current.get(name, {}).get('sha256') == digest, 'Installed payload differs: ' + name)
    state = read(path / HISTORY / 'state.json')
    receipt = read(path / (runtime + 'OptiScaler/h024-assets.json'))
    registry = read(path / (runtime + 'OptiScaler/components.json'))
    critical = files[release.CRITICAL]['sha256']
    require(state['status'] == 'installed' and state['packageHash'] == critical
            and receipt['package_sha256'] == critical and registry['source_revision'] == manifest['source_revision']
            and state['layout']['proxy'] == ROUTES[route][0], 'Installed package ownership record differs')
    if model_pins:
        mochi = receipt['mochi110']
        require(receipt['available']['mochizuki'] is True and mochi['missing_selected'] == []
                and mochi['adapter'] == 'compatibility'
                and mochi['selected'] == [{'model': 'CC_SILVER_AARDWOLD_OPTIMIZED', 'layers': 0 if stock else 3}]
                and set(mochi['required_model_files']) == (DEFAULT_SELECTED if stock else ACTIVE_SELECTED),
                'Active model/profile selection differs')
        if not stock:
            require(all(all(mochi['levels'][family]) for family in ('CC_SILVER_AARDWOLD_OPTIMIZED', 'CC_SMALL_FP8_OPTIMIZED')),
                    'Optimized model families unavailable')
    return state, receipt, registry


def run_case(args, out, game, stage, case, base, candidate, model_inputs, fixture, lifecycle, ini, env, result):
    route = CASE_ROUTES[case]
    model_pins, model_sizes = model_inputs
    active = case == 'active'
    empty = case == 'empty-x64'
    manual_hotfix = case == 'manual-hotfix-dxgi'
    daniel = case.startswith('daniel-') or manual_hotfix
    mode = 'auto' if daniel or empty else ('nr' if active else 'mfg')
    runtime = game / prefix(route)
    runtime.mkdir(parents=True, exist_ok=True)
    exe = game / 'Game.exe'
    imports = ['d3d12.dll', 'version.dll'] if case == 'daniel-x64' else ROUTES[route][1]
    exe.write_bytes(fixture.pe_bytes(imports, 0x8664 if route == 'x64' else 0x14c))
    profile = runtime / 'OptiScaler.ini'
    network = runtime / 'dlssnr-amd.ini'
    profile_user = None
    daniel_expected = {section: dict(keys) for section, keys in DANIEL_SETTINGS.items()}
    network_expected = {'Lemmylevni': {'SettingsSchema': '110', 'Adapter': 'compatibility'},
                        'Network': {'Model': 'CC_SILVER_AARDWOLD_OPTIMIZED', 'Optimized': '1', 'Reset Warm-up': '0'},
                        'CC_SILVER_AARDWOLD_OPTIMIZED': {'Layers': '3'}, 'NRFast': {'Mode': '1', 'Passes': '2'}}
    settings = ('\ufeff; User preferences\r\n[Lemmylevni]\r\nSettingsSchema=110\r\nAdapter=compatibility\r\n'
                '[Network]\r\nModel=CC_SILVER_AARDWOLD_OPTIMIZED\r\nOptimized=1\r\nReset Warm-up=0\r\n'
                '[CC_SILVER_AARDWOLD_OPTIMIZED]\r\nLayers=3\r\n[NRFast]\r\nMode=1\r\nPasses=2\r\n'
                '[User]\r\nKeep=all bytes\r\n').encode('utf-8')
    if not empty:
        data = (base[0] / 'opennr/OptiScaler.ini').read_bytes()
        values = {'DanielMFG': {'DataPath': env['HF7FULL_DANIEL_FIXTURE']}, 'HF7-FullUser': {'Keep': 'custom profile'},
                  'Libraries': {'XeFGPath': 'relative/xefg', 'XeLLPath': 'relative/xell'},
                  'FrameGen': {'FGInput': 'Upscaler', 'FGOutput': 'XeFG', 'FGNvngxReplacement': 'None'}}
        if daniel:
            values.update(daniel_expected)
            daniel_expected['DanielMFG'] = values['DanielMFG']
        elif active:
            values['DlssNr'] = {'Enabled': 'true', 'NrBackend': 'mochizuki', 'PresentWithoutUpscaler': 'true',
                                 'MochiEnabled': 'true', 'MochiPresentWithoutUpscaler': 'true',
                                 'MochizukiRenoIntensity': '1.125', 'MochizukiHistoryStrength': '0.75'}
        for section, keys in values.items():
            for key, value in keys.items():
                data = ini.put_ini(data, section, key, value)
        profile.write_bytes(data + b'\r\n; HF7-Full user profile comment\r\n')
        profile_user = lifecycle.profile_user_bytes(profile.read_bytes())
        for name, value in {'dlssnr-amd.ini': settings, 'Profiller/User.lmp': settings,
                            'dlssnr-amd/user-assets/known.bin': b'private model\x00',
                            'DanielMFG/store/settings.ini': b'[Overlay]\r\nToggleKey=255\r\n'}.items():
            path = runtime / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(value)
        (game / 'save.dat').write_bytes(b'user save\x00\xff')
    initial = inventory(game)
    write(out / '00-user-inventory.json', initial)
    protected = {name: row for name, row in initial.items() if name != prefix(route) + 'OptiScaler.ini'}
    profile_baseline = sha(profile) if daniel else None

    def run(label, package, action='install', command_mode=mode):
        live = inventory(game)
        live_bytes = sum(row['bytes'] for row in live.values())
        planned = sum(projected(live, package[1], package[2], route, model_sizes).values()) if action == 'install' else live_bytes
        if empty and action == 'install':
            planned += sum(package[2][name]['bytes'] for name, _ in VENDOR.values())
        new = action == 'install' and not (game / HISTORY / 'state.json').exists()
        budget = require_space(game, stage, live_bytes, planned, new, lifecycle.transaction_budget, label)
        result['disk_budgets'].append(budget)
        require(budget['enough'], 'Insufficient transaction capacity before ' + label + ': ' + str(budget))
        command = [str(args.pwsh), '-NoProfile', '-NonInteractive', '-File', str(package[0] / INSTALLER),
                   '-Target', str(exe), '-Action', action, '-Mode', command_mode]
        if action == 'install' and case == 'daniel-x64':
            command += ['-Entry', 'version']
        if action == 'install' and model_sizes:
            command += ['-Models', str(args.models) if active else env['HF7FULL_STOCK_MODELS']]
        log = out / (label + '.log')
        row = dict(name=label, action=action, argv=command, complete=False, log=str(log.relative_to(args.out)),
                   started_utc=utc(), package_critical_sha256=package[2][release.CRITICAL]['sha256'],
                   installer_sha256=package[2][INSTALLER]['sha256'])
        result['commands'].append(row)
        started = time.monotonic()
        with log.open('xb') as stream:
            done = subprocess.run(command, env=env, stdout=stream, stderr=subprocess.STDOUT, timeout=900)
        row.update(complete=True, exit_code=done.returncode, seconds=round(time.monotonic() - started, 3), log_sha256=sha(log))
        write(out / (label + '-command.json'), row)
        result['powershell_executed'] = True
        require(done.returncode == 0 and not Path(env['HF7FULL_MODEL_TOOL_ATTEMPT']).exists(),
                'PowerShell transaction failed or model tool attempted: ' + str(log))
        current = inventory(game)
        write(out / (label + '-inventory.json'), current)
        require(all(current.get(name) == expected for name, expected in protected.items()), 'User bytes changed: ' + label)
        require(profile_user is None or lifecycle.profile_user_bytes(profile.read_bytes()) == profile_user,
                'User profile changed: ' + label)
        require(profile_baseline is None or sha(profile) == profile_baseline, 'Saved profile bytes changed: ' + label)
        if daniel:
            assert_preferences(profile.read_bytes(), ini, daniel_expected, label)
            assert_preferences(network.read_bytes(), ini, network_expected, label)
        print(label + ': actual PowerShell succeeded', flush=True)
        return current

    def installed(label, package, current, manual=None):
        state, receipt, registry = assert_installed(game, route, package, current, model_pins, stock=empty, manual=manual)
        for filename, data in (('state', state), ('assets', receipt), ('components', registry)):
            write(out / f'{label}-{filename}.json', data)

    def removed(current, before):
        # First install normalizes activation/entry settings. Its legitimate
        # user configuration outputs may survive uninstall byte-for-byte.
        expected = dict(initial)
        for name in (*USER_CONFIGS, *model_pins):
            relative = prefix(route) + name
            if relative in before:
                expected[relative] = before[relative]
        compare_inventory(current, expected, 'Uninstall or first-install rollback')
        require(read(game / HISTORY / 'state.json')['status'] in ('undone', 'uninstalled'), 'Removal state differs')

    if empty:
        require(set(initial) == {'Game.exe'}, 'Stock fixture does not start empty')
        current = run('01-stock-hf7full-install', candidate)
        installed('01-stock-hf7full-install', candidate, current)
        assert_preferences(profile.read_bytes(), ini,
                           {'DlssNr': {'NrBackend': 'mochizuki', 'Enabled': 'true', 'ApplyAfterRR': 'false',
                                       'PresentWithoutUpscaler': 'false', 'MochiEnabled': 'true',
                                       'MochiPresentWithoutUpscaler': 'false', 'H024ProfileVersion': '1'},
                            'Plugins': {'Path': 'OptiScaler/plugins', 'LoadAsiPlugins': 'true'},
                            'FrameGen': {'Enabled': 'false'}, 'Menu': {'Language': 'tr'}}, 'Stock x64 defaults')
        require(sha(network) == candidate[2]['opennr/dlssnr-amd.ini']['sha256'], 'Stock network template differs')
        for tag, (_, digest) in VENDOR.items():
            name = 'nvngx_dlssnr.dll' if tag == 'nr' else 'nvngx_dlssg.dll'
            installed_model = 'OptiScaler/DanielMFG/lemmylevni-data/' + name
            require(current.get(installed_model, {}).get('sha256') == digest, 'Stock Daniel companion differs: ' + name)
        removed(run('02-stock-hf7full-uninstall', candidate, 'uninstall'), current)
        return dict(route=route, passed=True, initial_files=list(initial), empty_install_defaults_verified=True,
                    prepared_model_inputs=len(model_pins), uninstall_verified=True)

    if not active and not daniel:
        current = run('01-hf7full-fresh', candidate)
        installed('01-hf7full-fresh', candidate, current)
        profile_baseline = sha(profile)
        removed(run('02-hf7full-fresh-rollback', candidate, 'rollback'), current)
        current = run('03-hf7full-reinstall', candidate, command_mode='auto')
        installed('03-hf7full-reinstall', candidate, current)
        (runtime / 'dlssnr-amd/lemmylevni/MochizukiNative.dll').unlink()
        repaired = run('04-hf7full-repair', candidate, command_mode='auto')
        installed('04-hf7full-repair', candidate, repaired)
        removed(run('05-hf7full-uninstall', candidate, 'uninstall'), repaired)
        # A distinct empty history ensures the following R5 baseline is a
        # genuine first installation, independent of the HF7-Full fresh cycle.
        shutil.rmtree(game / HISTORY)
        for name in USER_CONFIGS:
            relative = prefix(route) + name
            if relative not in initial:
                (game / relative).unlink(missing_ok=True)
        profile_baseline = None
    before = run('06-r5-baseline', base)
    installed('06-r5-baseline', base, before)
    profile_baseline = sha(profile)
    manual = {}
    if manual_hotfix:
        replacements = binary_routes(route) | {prefix(route) + 'MochizukiNrRuntime.dll': release.NR}
        require(set(replacements.values()) == MANUAL_HOTFIX.keys(), 'Manual hotfix destination inventory differs')
        expected = dict(before)
        for destination, source in replacements.items():
            item = args.installed_hotfix_dir / Path(source).name
            shutil.copyfile(item, game / destination)
            expected[destination] = {'bytes': item.stat().st_size, 'sha256': MANUAL_HOTFIX[source]}
            manual[destination] = MANUAL_HOTFIX[source]
        seeded = inventory(game)
        compare_inventory(seeded, expected, 'Manual hotfix changed files outside the four byte replacements')
        before = seeded
        write(out / '06-r5-with-published-manual-hotfixes.json', before)
    upgraded = run('07-hf7full-upgrade', candidate, command_mode='auto')
    installed('07-hf7full-upgrade', candidate, upgraded)
    core_path, = [name for name, source in binary_routes(route).items() if source == release.CORE]
    require(upgraded != before and (manual_hotfix or upgraded[core_path] != before[core_path]), 'Upgrade did not change the installed package')
    if not active and not manual_hotfix:
        repeated = run('08-hf7full-repeat', candidate, command_mode='auto')
        compare_inventory(repeated, upgraded, 'Equivalent reinstall changed bytes')
    edits = {}
    if daniel:
        # H024 install rollback leaves these current user files untouched.
        # Change actual preferences after the last install so restoring old
        # bytes cannot accidentally satisfy the observation.
        profile.write_bytes(ini.put_ini(profile.read_bytes(), 'DlssNr', 'DanielNrTone', '0.625'))
        network.write_bytes(ini.put_ini(network.read_bytes(), 'NRFast', 'Passes', '3'))
        daniel_expected['DlssNr']['DanielNrTone'] = '0.625'
        network_expected['NRFast']['Passes'] = '3'
        profile_user = lifecycle.profile_user_bytes(profile.read_bytes())
        profile_baseline = sha(profile)
        for config in (profile, network):
            edits[config.relative_to(game).as_posix()] = dict(bytes=config.stat().st_size, sha256=sha(config))
        require(all(before.get(name) != row for name, row in edits.items()), 'Rollback preferences must differ from baseline')
        protected[prefix(route) + 'dlssnr-amd.ini'] = edits[prefix(route) + 'dlssnr-amd.ini']
        write(out / '08-post-upgrade-preference-edits.json', edits)
    restored = run('09-hf7full-rollback-to-r5', candidate, 'rollback')
    compare_inventory(restored, rollback_expected(before, edits, route),
                      'Rollback did not restore the R5 inventory with current user preferences')
    installed('09-hf7full-rollback-to-r5', base, restored, manual=manual)
    if not active and not manual_hotfix:
        removed(run('10-r5-uninstall', base, 'uninstall'), restored)
    return dict(route=route, passed=True, active_models=len(model_pins), r5_installed_files=len(before),
                restored_files=len(restored), exact_rollback_inventory_with_user_edits=True,
                rollback_inventory_user_edits=edits, daniel_user_profile_verified=daniel,
                manual_hotfixes_restored=manual,
                repair_verified=not active and not daniel, fresh_and_uninstall_verified=not active and not daniel,
                uninstall_verified=not active and not manual_hotfix)


def setup_environment(work, candidate, host_input, host_bytes, stage):
    local = work / 'local-app-data'
    host = local / host_input.HOST_RELATIVE
    host.parent.mkdir(parents=True)
    host.write_bytes(host_bytes)
    daniel = work / 'daniel'
    daniel.mkdir()
    index = []
    for tag, (name, digest) in VENDOR.items():
        source = candidate / name
        require(sha(source) == digest, 'Daniel model fixture differs: ' + name)
        dest = daniel / source.name
        if daniel.stat().st_dev == source.stat().st_dev:
            os.link(source, dest)
        else:
            shutil.copyfile(source, dest)
        index.extend((f'[{tag}]', f'File={dest.name}', f'Sha256={digest}'))
        if tag == 'nr':
            index.append('Models=HT, CC')
        index.append('')
    (daniel / 'index.ini').write_text('\r\n'.join(index), encoding='utf-16')
    attempt = work / 'unexpected-model-tool.txt'
    guard = work / 'reject-model-tool'
    guard.write_text('#!/bin/sh\nprintf "%s\\n" "blocked model tool" >> ' + shlex.quote(str(attempt)) + '\nexit 86\n')
    guard.chmod(0o700)
    return dict(os.environ, LOCALAPPDATA=str(local), HF7FULL_DANIEL_FIXTURE=str(daniel),
                POWERSHELL_TELEMETRY_OPTOUT='1', POWERSHELL_UPDATECHECK='Off', DOTNET_GCHeapHardLimit='0x20000000',
                TMPDIR=str(stage), TMP=str(stage), TEMP=str(stage), LEMMYLEVNI_WINDOWS_RUNNER=str(guard),
                HF7FULL_MODEL_TOOL_ATTEMPT=str(attempt))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('base', 'base-zip', 'package', 'archive', 'readobj', 'pwsh', 'verified-host-fixture',
                 'out', 'game-root', 'temp-root'):
        parser.add_argument('--' + name, type=Path, required=True)
    parser.add_argument('--models', type=Path)
    parser.add_argument('--installed-hotfix-dir', type=Path)
    parser.add_argument('--revision', required=True)
    parser.add_argument('--cases', choices=tuple(CASE_ROUTES), nargs='+')
    args = parser.parse_args()
    if args.cases is None:
        args.cases = [case for case in CASE_ROUTES if case != 'manual-hotfix-dxgi' or args.installed_hotfix_dir]
    require(os.name == 'posix', 'The fixture must run on POSIX and never execute the Windows PE')
    require(len(set(args.cases)) == len(args.cases), 'Duplicate installer case')
    needs_models = bool({'active', 'empty-x64'} & set(args.cases))
    require(not needs_models or args.models is not None, 'Active or stock x64 requires the verified model input pool')
    manual_case = 'manual-hotfix-dxgi' in args.cases
    require(not manual_case or args.installed_hotfix_dir is not None, 'Manual case requires the four published hotfix files')
    for key, value in vars(args).items():
        if isinstance(value, Path):
            require(not value.is_symlink(), f'Symlink not accepted for {key}')
            setattr(args, key, value.resolve())
    require(not args.out.exists(), 'Installer evidence output must be fresh')
    immutable = [REPO, args.base, args.base_zip, args.package, args.archive, args.verified_host_fixture]
    if args.models:
        immutable.append(args.models)
    if manual_case:
        immutable.append(args.installed_hotfix_dir)
    for output in (args.out, args.game_root, args.temp_root):
        require(all(not output.is_relative_to(path) for path in immutable), 'Installer output overlaps an immutable input')
    snapshot, tree = release.frozen_source(args.revision)
    base_manifest, old_files = release.verify_base(args.base, args.base_zip)
    candidate_files, identity = release.verify_stage(args.package, args.base, base_manifest, old_files, snapshot, tree, args.readobj)
    archive = release.verify_zip(args.archive, candidate_files)
    base = (args.base, base_manifest, old_files)
    candidate = (args.package, read(args.package / release.MANIFEST), candidate_files)
    host_input = release.load('installer_host', REPO / 'packaging/v238/integrated_fixtures.py')
    fixture = release.load('installer_pe', REPO / 'packaging/v11/tests/fixtures.py')
    lifecycle = release.load('installer_lifecycle', REPO / 'packaging/v110/test_mochi_lifecycle.py')
    ini = release.load('installer_profile', REPO / 'packaging/v236/test_nr_daniel_install.py')
    host_bytes = host_input.verified_host(args.verified_host_fixture)
    models = verify_models(args.models) if needs_models else ({}, {})
    manual_input = verify_manual_hotfix(args.installed_hotfix_dir) if manual_case else {}
    args.out.mkdir()
    result = dict(schema=1, package=identity, archive=archive, expected_cases=args.cases, cases=[], commands=[],
                  disk_budgets=[], passed=False, powershell_executed=False, windows_executed=False,
                  physical_gpu_executed=False, game_executed=False, model_tools_executed=False)
    try:
        with ExitStack() as stack:
            lock = stack.enter_context(Path('/tmp/lemmylevni-heavy-validation.lock').open('a+'))
            fcntl.flock(lock.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
            stage = Path(stack.enter_context(tempfile.TemporaryDirectory(prefix='hf7full-installer-stage-', dir=args.temp_root)))
            support = Path(stack.enter_context(tempfile.TemporaryDirectory(prefix='hf7full-installer-support-', dir=args.package.parent)))
            env = setup_environment(support, args.package, host_input, host_bytes, stage)
            stock = ({}, {})
            if 'empty-x64' in args.cases:
                model_root = support / 'stock-models'
                model_root.mkdir()
                # The unedited x64 template selects optimized Silver at level 0.
                # Including its supported INT4 companion avoids optional model-tool runs.
                stock = tuple({name: group[name] for name in ACTIVE_SELECTED} for group in models)
                for name in stock[0]:
                    item = args.models / Path(name).name
                    target = model_root / item.name
                    if item.stat().st_dev == model_root.stat().st_dev:
                        os.link(item, target)
                    else:
                        shutil.copyfile(item, target)
                env['HF7FULL_STOCK_MODELS'] = str(model_root)
            for case in args.cases:
                out = args.out / case
                out.mkdir()
                with tempfile.TemporaryDirectory(prefix='hf7full-game-', dir=args.game_root) as temporary:
                    case_models = models if case == 'active' else stock if case == 'empty-x64' else ({}, {})
                    row = run_case(args, out, Path(temporary), stage, case,
                                   base, candidate, case_models, fixture, lifecycle, ini, env, result)
                    result['cases'].append(dict(name=case, **row))
        require(release.frozen_source(args.revision) == (snapshot, tree), 'Source changed during installer validation')
        require(release.verify_base(args.base, args.base_zip) == (base_manifest, old_files), 'R5 changed during validation')
        require(release.verify_stage(args.package, args.base, base_manifest, old_files, snapshot, tree, args.readobj)
                == (candidate_files, identity), 'HF7-Full package changed during validation')
        require(release.verify_zip(args.archive, candidate_files) == archive, 'HF7-Full archive changed during validation')
        require(host_input.verified_host(args.verified_host_fixture) == host_bytes, 'Host fixture changed')
        if needs_models:
            require(verify_models(args.models) == models, 'Model fixture changed')
        if manual_case:
            require(verify_manual_hotfix(args.installed_hotfix_dir) == manual_input, 'Manual hotfix inputs changed')
        result.update(passed=True, input_immutable=True, host_fixture_sha256=host_input.HOST_SHA256,
                      official_model_pins=models[0], published_manual_hotfix_pins=manual_input)
    except Exception as error:
        result['error'] = str(error)
        raise
    finally:
        write(args.out / 'results.json', result)


if __name__ == '__main__':
    main()
