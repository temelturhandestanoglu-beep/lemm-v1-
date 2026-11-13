#!/usr/bin/env python3
"""Run the real shipped PowerShell installer; game PE fixtures are never executed."""
import argparse
import hashlib
import importlib.util
import json
import os
import re
from pathlib import Path
import shutil
import subprocess
import tempfile
import time

ROOT = Path(__file__).resolve().parents[2]


def sha(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def read(path):
    return json.loads(path.read_text(encoding='utf-8-sig'))


def require(value, message):
    if not value:
        raise AssertionError(message)


def inventory(game):
    return {p.relative_to(game).as_posix(): sha(p) for p in game.rglob('*')
            if p.is_file() and 'lemmylevni-h024-history' not in p.parts}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('package', 'pwsh', 'out'):
        parser.add_argument('--' + name, type=Path, required=True)
    parser.add_argument('--base', type=Path)
    parser.add_argument('--cases', nargs='+', choices=['fresh-64', 'fresh-32', 'upgrade-64', 'upgrade-32', 'tampered-anr-rejected', 'missing-anr-rejected'])
    args = parser.parse_args()
    require(not args.out.exists(), 'Choose a fresh evidence directory')
    args.out.mkdir(parents=True)
    spec = importlib.util.spec_from_file_location('pefixtures', ROOT / 'packaging/v11/tests/fixtures.py')
    fx = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(fx)
    package = args.package.resolve()
    info = read(package / 'BUILD-INFO.json')
    require(info['product_version'] == '1.5.5', 'wrong package version')
    manifest = read(package / 'installer/release-manifest.json')
    vendor = [r for r in manifest['runtime'] if r['source'].startswith('bundled/')]
    require(vendor and any('/dlssg/nvngx_dlssg.dll' in r['destination'] for r in vendor), 'ANR missing from default runtime')
    selected = args.cases or ['fresh-64', 'fresh-32', *(['upgrade-64', 'upgrade-32'] if args.base else []), 'tampered-anr-rejected', 'missing-anr-rejected']
    require(args.base or not any(c.startswith('upgrade-') for c in selected), 'upgrade cases require --base')
    result = dict(schema=1, version='1.5.5', source_revision=info['source_revision'], passed=False, cases=[], commands=[], expected_cases=selected,
                  test_dotnet_gc_heap_limit_bytes=536870912,
                  powershell_executed=True, windows_executed=os.name == 'nt', gpu_executed=False,
                  game_executed=False, scope='Real installer and release DLL bytes; nonexecuted synthetic game PEs.')

    def run(label, candidate, exe, action='install', success=True, mode='mfg'):
        print(label, flush=True)
        started = time.monotonic()
        proc = subprocess.run([str(args.pwsh), '-NoProfile', '-NonInteractive', '-File',
            str(candidate / 'installer/h024/install.ps1'), '-Target', str(exe), '-Mode', mode, '-Action', action],
            env=dict(os.environ, POWERSHELL_TELEMETRY_OPTOUT='1', POWERSHELL_UPDATECHECK='Off', DOTNET_GCHeapHardLimit='0x20000000'),
            capture_output=True, text=True, encoding='utf-8', errors='replace')
        (args.out / (label + '.log')).write_text(proc.stdout + proc.stderr, encoding='utf-8')
        result['commands'].append(dict(label=label, exit_code=proc.returncode, seconds=round(time.monotonic()-started, 3), log=label + '.log'))
        require((proc.returncode == 0) == success, label + ': unexpected PowerShell exit ' + str(proc.returncode) + '; see log')

    def case(bits, previous=False):
        name = ('upgrade-' if previous else 'fresh-') + str(bits)
        with tempfile.TemporaryDirectory(prefix='l155-' + name + '-') as temp:
            game = Path(temp) / 'game'
            game.mkdir()
            exe = game / 'Game.exe'
            exe.write_bytes(fx.pe_bytes(['d3d9.dll'] if bits == 32 else ['d3d12.dll'], 0x14c if bits == 32 else 0x8664))
            (game / 'user-save.txt').write_bytes(b'user save')
            before = inventory(game)
            runtime = game / 'OptiScaler64' if bits == 32 else game
            if previous:
                run(name + '-base', args.base, exe)
                before_upgrade = inventory(game)
            run(name, package, exe, mode='auto' if previous else 'mfg')
            for row in vendor:
                require(sha(runtime / row['destination']) == row['sha256'], 'vendor not installed: ' + row['destination'])
            registry = read(runtime / 'OptiScaler/components.json')
            for component in ('anr', 'streamline', 'xefg', 'mochi'):
                require(any(c['id'] == component and c['installed'] for c in registry['components']), 'component absent: ' + component)
            anr_ini = runtime / 'OptiScaler/custom/Apex Neural Rendering FG/dlssg/nr_fg.ini'
            if previous:
                anr_ini.write_bytes(anr_ini.read_bytes() + b'\n; user edit after upgrade, before rollback\n')
                post_upgrade_config = sha(anr_ini)
                run(name + '-rollback', package, exe, 'rollback')
                host = runtime / ('OptiScaler.dll' if bits == 32 else 'dxgi.dll')
                old_host = 'OptiScaler64/OptiScaler.dll' if bits == 32 else 'dxgi.dll'
                require(sha(host) == before_upgrade[old_host], 'rollback did not restore old core')
                require(not (runtime / 'OptiScaler/custom/Apex Neural Rendering FG/dlssg/nvngx_dlssg.dll').exists(), 'rollback left newly bundled ANR')
                require(anr_ini.is_file() and sha(anr_ini) == post_upgrade_config, 'rollback lost post-upgrade ANR settings')
                config_relative = anr_ini.relative_to(game)
                require(any((tx / 'rollback' / config_relative).is_file() and sha(tx / 'rollback' / config_relative) == post_upgrade_config
                            for tx in (game / 'lemmylevni-h024-history').glob('transaction-*')), 'rollback did not archive edited ANR settings')
                run(name + '-reupgrade', package, exe, mode='auto')
            ini = runtime / 'OptiScaler.ini'
            text = ini.read_text(encoding='utf-8-sig')
            text, count = re.subn(r'(?m)^FGOutput=[^\r\n]*', 'FGOutput=dlssg', text, count=1)
            require(count == 1, 'FG output setting missing')
            ini.write_text(text, encoding='utf-8-sig')
            ini.write_bytes(ini.read_bytes() + b'\n[User155]\nKeep=unchanged\n')
            settings_hash = sha(ini)
            anr_ini.write_bytes(anr_ini.read_bytes() + b'\n; user ANR setting retained\n')
            anr_hash = sha(anr_ini)
            run(name + '-repeat', package, exe, mode='auto')
            require(sha(ini) == settings_hash, 'repeat changed user settings')
            require(sha(anr_ini) == anr_hash, 'repeat changed ANR user settings')
            if not previous:
                run(name + '-undo', package, exe, 'undo')
                require(inventory(game) == before, 'fresh rollback did not restore original files')
            return dict(name=name, passed=True, bits=bits, default_vendor_install=True, user_settings_preserved=True)

    try:
        for previous in ([False, True] if args.base else [False]):
            for bits in (64, 32):
                if ('upgrade-' if previous else 'fresh-') + str(bits) in selected:
                    result['cases'].append(case(bits, previous))
        for missing in (False, True):
            name = 'missing-anr-rejected' if missing else 'tampered-anr-rejected'
            if name not in selected:
                continue
            with tempfile.TemporaryDirectory(prefix='l155-reject-') as temp:
                work = Path(temp)
                candidate = work / 'package'
                # Candidate and temporary fixtures can live on different volumes.
                shutil.copytree(package, candidate)
                target = next(r for r in vendor if r['destination'].endswith('/nvngx_dlssg.dll'))
                bad = candidate / target['source']
                bad.unlink()
                if not missing:
                    bad.write_bytes(b'tampered')
                game = work / 'game'
                game.mkdir()
                exe = game / 'Game.exe'
                exe.write_bytes(fx.pe_bytes(['d3d12.dll'], 0x8664))
                before = inventory(game)
                run(name, candidate, exe, success=False)
                require(inventory(game) == before and not (game / 'lemmylevni-h024-history').exists(), 'rejection touched target')
                result['cases'].append(dict(name=name, passed=True, rejected_before_write=True))
        result['passed'] = True
    except Exception as exc:
        result['error'] = str(exc)
        raise
    finally:
        (args.out / 'results.json').write_text(json.dumps(result, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')


if __name__ == '__main__':
    main()
