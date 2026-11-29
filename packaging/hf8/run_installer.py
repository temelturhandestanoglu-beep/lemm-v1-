#!/usr/bin/env python3
"""Run the sealed HF8 and R5 installer scripts against disposable game PE fixtures."""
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
USER_CONFIGS = ('OptiScaler.ini', 'dlssnr-amd.ini', 'RTXMFG-Universal.json',
                'OptiScaler/plugins/RTXMFG-Universal.json', 'OptiScaler/custom/Apex Neural Rendering FG/dlssg/nr_fg.ini')
VENDOR = {'nr': ('Ekler/NeuralHub-NR/nvngx_dlssnr.dll',
                 '2bc19bc09a7b89dd44f73e2ac0108fcc586e2154bdd0830f242f4f040e28789f'),
          'fg': ('bundled/OptiScaler/streamline/nvngx_dlssg.dll',
                 '8d59d49b36410dd6b62fef2503a5871d347415bd85d943fa0848563a95dd50c7')}
ACTIVE_SELECTED = {'dlssnr-amd/CC_SILVER_AARDWOLD.bin', 'dlssnr-amd/CC_SILVER_AARDWOLD_OPTIMIZED.bin',
                   'dlssnr-amd/CC_SILVER_AARDWOLD_OPTIMIZED_INT4.bin'}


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


def assert_installed(path, route, info, current, model_pins):
    package, manifest, files = info
    runtime = prefix(route)
    expected = {name: files[source]['sha256'] for name, source in binary_routes(route).items()}
    expected.update({runtime + row['destination']: files[row['source']]['sha256'] for row in manifest['runtime']
                     if row['destination'] not in USER_CONFIGS})
    expected.update({runtime + name: digest for name, digest in model_pins.items()})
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
                and mochi['selected'] == [{'model': 'CC_SILVER_AARDWOLD_OPTIMIZED', 'layers': 3}]
                and set(mochi['required_model_files']) == ACTIVE_SELECTED,
                'Active model/profile selection differs')
        require(all(all(mochi['levels'][family]) for family in ('CC_SILVER_AARDWOLD_OPTIMIZED', 'CC_SMALL_FP8_OPTIMIZED')),
                'Optimized model families unavailable')
    return state, receipt, registry


def run_case(args, out, game, stage, route, base, candidate, model_inputs, fixture, lifecycle, ini, env, result):
    model_pins, model_sizes = model_inputs
    active = bool(model_pins)
    mode = 'nr' if active else 'mfg'
    runtime = game / prefix(route)
    runtime.mkdir(parents=True, exist_ok=True)
    exe = game / 'Game.exe'
    exe.write_bytes(fixture.pe_bytes(ROUTES[route][1], 0x8664 if route == 'x64' else 0x14c))
    profile = runtime / 'OptiScaler.ini'
    data = (base[0] / 'opennr/OptiScaler.ini').read_bytes()
    values = {'DanielMFG': {'DataPath': env['HF8_DANIEL_FIXTURE']}, 'HF8User': {'Keep': 'custom profile'},
              'Libraries': {'XeFGPath': 'relative/xefg', 'XeLLPath': 'relative/xell'},
              'FrameGen': {'FGInput': 'Upscaler', 'FGOutput': 'XeFG', 'FGNvngxReplacement': 'None'}}
    if active:
        values['DlssNr'] = {'Enabled': 'true', 'NrBackend': 'mochizuki', 'PresentWithoutUpscaler': 'true',
                             'MochiEnabled': 'true', 'MochiPresentWithoutUpscaler': 'true',
                             'MochizukiRenoIntensity': '1.125', 'MochizukiHistoryStrength': '0.75'}
    for section, keys in values.items():
        for key, value in keys.items():
            data = ini.put_ini(data, section, key, value)
    profile.write_bytes(data + b'\r\n; HF8 user profile comment\r\n')
    profile_user = lifecycle.profile_user_bytes(profile.read_bytes())
    settings = ('\ufeff; User preferences\r\n[Lemmylevni]\r\nSettingsSchema=110\r\nAdapter=compatibility\r\n'
                '[Network]\r\nModel=CC_SILVER_AARDWOLD_OPTIMIZED\r\nOptimized=1\r\n'
                '[CC_SILVER_AARDWOLD_OPTIMIZED]\r\nLayers=3\r\n[NRFast]\r\nMode=1\r\nPasses=2\r\n'
                '[User]\r\nKeep=all bytes\r\n').encode('utf-8')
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
    profile_baseline = None

    def run(label, package, action='install', command_mode=mode):
        live = inventory(game)
        live_bytes = sum(row['bytes'] for row in live.values())
        planned = sum(projected(live, package[1], package[2], route, model_sizes).values()) if action == 'install' else live_bytes
        new = action == 'install' and not (game / HISTORY / 'state.json').exists()
        budget = require_space(game, stage, live_bytes, planned, new, lifecycle.transaction_budget, label)
        result['disk_budgets'].append(budget)
        require(budget['enough'], 'Insufficient transaction capacity before ' + label + ': ' + str(budget))
        command = [str(args.pwsh), '-NoProfile', '-NonInteractive', '-File', str(package[0] / INSTALLER),
                   '-Target', str(exe), '-Action', action, '-Mode', command_mode]
        if action == 'install' and active:
            command += ['-Models', str(args.models)]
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
        require(done.returncode == 0 and not Path(env['HF8_MODEL_TOOL_ATTEMPT']).exists(),
                'PowerShell transaction failed or model tool attempted: ' + str(log))
        current = inventory(game)
        write(out / (label + '-inventory.json'), current)
        require(all(current.get(name) == expected for name, expected in protected.items()), 'User bytes changed: ' + label)
        require(lifecycle.profile_user_bytes(profile.read_bytes()) == profile_user, 'User profile changed: ' + label)
        require(profile_baseline is None or sha(profile) == profile_baseline, 'Saved profile bytes changed: ' + label)
        print(label + ': actual PowerShell succeeded', flush=True)
        return current

    def installed(label, package, current):
        state, receipt, registry = assert_installed(game, route, package, current, model_pins)
        for filename, data in (('state', state), ('assets', receipt), ('components', registry)):
            write(out / f'{label}-{filename}.json', data)

    def removed(current, before):
        # First install normalizes activation/entry settings. Its legitimate
        # user configuration outputs may survive uninstall byte-for-byte.
        expected = dict(initial)
        for name in USER_CONFIGS:
            relative = prefix(route) + name
            if relative in before:
                expected[relative] = before[relative]
        compare_inventory(current, expected, 'Uninstall or first-install rollback')
        require(read(game / HISTORY / 'state.json')['status'] in ('undone', 'uninstalled'), 'Removal state differs')

    if not active:
        current = run('01-hf8-fresh', candidate)
        installed('01-hf8-fresh', candidate, current)
        profile_baseline = sha(profile)
        removed(run('02-hf8-fresh-rollback', candidate, 'rollback'), current)
        current = run('03-hf8-reinstall', candidate, command_mode='auto')
        installed('03-hf8-reinstall', candidate, current)
        (runtime / 'dlssnr-amd/lemmylevni/MochizukiNative.dll').unlink()
        repaired = run('04-hf8-repair', candidate, command_mode='auto')
        installed('04-hf8-repair', candidate, repaired)
        removed(run('05-hf8-uninstall', candidate, 'uninstall'), repaired)
        # A distinct empty history ensures the following R5 baseline is a
        # genuine first installation, independent of the HF8 fresh cycle.
        shutil.rmtree(game / HISTORY)
        for name in USER_CONFIGS:
            relative = prefix(route) + name
            if relative not in initial:
                (game / relative).unlink(missing_ok=True)
        profile_baseline = None
    before = run('06-r5-baseline', base)
    installed('06-r5-baseline', base, before)
    profile_baseline = sha(profile)
    upgraded = run('07-hf8-upgrade', candidate, command_mode='auto')
    installed('07-hf8-upgrade', candidate, upgraded)
    require(upgraded != before and upgraded[next(name for name, src in binary_routes(route).items() if src == release.CORE)]
            != before[next(name for name, src in binary_routes(route).items() if src == release.CORE)], 'Upgrade did not change the core')
    if not active:
        repeated = run('08-hf8-repeat', candidate, command_mode='auto')
        compare_inventory(repeated, upgraded, 'Equivalent reinstall changed bytes')
    restored = run('09-hf8-rollback-to-r5', candidate, 'rollback')
    compare_inventory(restored, before, 'Rollback did not restore the exact R5 installed inventory')
    installed('09-hf8-rollback-to-r5', base, restored)
    if not active:
        removed(run('10-r5-uninstall', base, 'uninstall'), restored)
    return dict(route=route, passed=True, active_models=len(model_pins), r5_installed_files=len(before),
                restored_files=len(restored), exact_rollback_inventory=True, repair_verified=not active,
                fresh_and_uninstall_verified=not active)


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
        index.extend((f'[{tag}]', f'File={dest.name}', f'Sha256={digest}', ''))
    (daniel / 'index.ini').write_text('\r\n'.join(index), encoding='utf-16')
    attempt = work / 'unexpected-model-tool.txt'
    guard = work / 'reject-model-tool'
    guard.write_text('#!/bin/sh\nprintf "%s\\n" "blocked model tool" >> ' + shlex.quote(str(attempt)) + '\nexit 86\n')
    guard.chmod(0o700)
    return dict(os.environ, LOCALAPPDATA=str(local), HF8_DANIEL_FIXTURE=str(daniel),
                POWERSHELL_TELEMETRY_OPTOUT='1', POWERSHELL_UPDATECHECK='Off', DOTNET_GCHeapHardLimit='0x20000000',
                TMPDIR=str(stage), TMP=str(stage), TEMP=str(stage), LEMMYLEVNI_WINDOWS_RUNNER=str(guard),
                HF8_MODEL_TOOL_ATTEMPT=str(attempt))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('base', 'base-zip', 'package', 'archive', 'readobj', 'pwsh', 'verified-host-fixture',
                 'out', 'game-root', 'temp-root'):
        parser.add_argument('--' + name, type=Path, required=True)
    parser.add_argument('--models', type=Path)
    parser.add_argument('--revision', required=True)
    parser.add_argument('--cases', choices=(*ROUTES, 'active'), nargs='+', default=[*ROUTES, 'active'])
    args = parser.parse_args()
    require(os.name == 'posix', 'The fixture must run on POSIX and never execute the Windows PE')
    require(len(set(args.cases)) == len(args.cases), 'Duplicate installer case')
    require('active' not in args.cases or args.models is not None, 'The active case needs all seven official weights')
    for key, value in vars(args).items():
        if isinstance(value, Path):
            require(not value.is_symlink(), f'Symlink not accepted for {key}')
            setattr(args, key, value.resolve())
    require(not args.out.exists(), 'Installer evidence output must be fresh')
    immutable = [REPO, args.base, args.base_zip, args.package, args.archive, args.verified_host_fixture]
    if args.models:
        immutable.append(args.models)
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
    models = verify_models(args.models) if 'active' in args.cases else ({}, {})
    args.out.mkdir()
    result = dict(schema=1, package=identity, archive=archive, expected_cases=args.cases, cases=[], commands=[],
                  disk_budgets=[], passed=False, powershell_executed=False, windows_executed=False,
                  physical_gpu_executed=False, game_executed=False, model_tools_executed=False)
    try:
        with ExitStack() as stack:
            lock = stack.enter_context(Path('/tmp/lemmylevni-heavy-validation.lock').open('a+'))
            fcntl.flock(lock.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
            stage = Path(stack.enter_context(tempfile.TemporaryDirectory(prefix='hf8-installer-stage-', dir=args.temp_root)))
            support = Path(stack.enter_context(tempfile.TemporaryDirectory(prefix='hf8-installer-support-', dir=args.package.parent)))
            env = setup_environment(support, args.package, host_input, host_bytes, stage)
            for case in args.cases:
                out = args.out / case
                out.mkdir()
                with tempfile.TemporaryDirectory(prefix='hf8-game-', dir=args.game_root) as temporary:
                    row = run_case(args, out, Path(temporary), stage, 'x64' if case == 'active' else case,
                                   base, candidate, models if case == 'active' else ({}, {}), fixture, lifecycle, ini, env, result)
                    result['cases'].append(dict(name=case, **row))
        require(release.frozen_source(args.revision) == (snapshot, tree), 'Source changed during installer validation')
        require(release.verify_base(args.base, args.base_zip) == (base_manifest, old_files), 'R5 changed during validation')
        require(release.verify_stage(args.package, args.base, base_manifest, old_files, snapshot, tree, args.readobj)
                == (candidate_files, identity), 'HF8 package changed during validation')
        require(release.verify_zip(args.archive, candidate_files) == archive, 'HF8 archive changed during validation')
        require(host_input.verified_host(args.verified_host_fixture) == host_bytes, 'Host fixture changed')
        if 'active' in args.cases:
            require(verify_models(args.models) == models, 'Model fixture changed')
        result.update(passed=True, input_immutable=True, host_fixture_sha256=host_input.HOST_SHA256,
                      official_model_pins=models[0])
    except Exception as error:
        result['error'] = str(error)
        raise
    finally:
        write(args.out / 'results.json', result)


if __name__ == '__main__':
    main()
