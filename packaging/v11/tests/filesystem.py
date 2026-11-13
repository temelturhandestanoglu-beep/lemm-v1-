#!/usr/bin/env python3
"""Exercise the real installer and real package bytes with parser-only game EXEs.

No model, provider, hash, or native-process substitution is used. The MFG-only
mode must install without NR material. These are Linux PowerShell filesystem
tests, not Windows, rendering, frame generation or latency measurements.
"""
from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import shutil
import subprocess
import time


def sha(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def inventory(root):
    result = {}
    for file in sorted(root.rglob('*')):
        relative = file.relative_to(root).as_posix()
        if relative.split('/')[0] == 'lemmylevni-h024-history':
            continue
        if file.is_symlink():
            result[relative] = ('link', str(file.readlink()))
        elif file.is_file():
            result[relative] = ('file', sha(file))
        elif file.is_dir():
            result[relative] = ('directory',)
    return result


def require(condition, message):
    if not condition:
        raise AssertionError(message)


def module(path):
    spec = importlib.util.spec_from_file_location('v11_pe_fixture', path)
    value = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(value)
    return value


def write_json(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('package', 'pwsh', 'output'):
        parser.add_argument('--' + name, required=True, type=Path)
    parser.add_argument('--source', type=Path, default=Path(__file__).resolve().parents[3])
    parser.add_argument('--faults', action='store_true')
    parser.add_argument('--cases', nargs='+', help='Only the explicitly named regression cases.')
    args = parser.parse_args()
    for name in ('package', 'pwsh', 'output', 'source'):
        setattr(args, name, getattr(args, name).resolve())
    require(not args.output.exists(), 'Use a fresh output path.')
    args.output.mkdir(parents=True)
    temp = args.output / 'geçici [TEMP]'
    temp.mkdir()
    env = dict(os.environ, TMPDIR=str(temp), TMP=str(temp), TEMP=str(temp),
               POWERSHELL_TELEMETRY_OPTOUT='1', DOTNET_CLI_TELEMETRY_OPTOUT='1',
               POWERSHELL_UPDATECHECK='Off')
    pe = module(args.source / 'packaging/v11/tests/fixtures.py')
    package_identity = sha(args.package / 'installer/critical-files.txt')
    results = []

    def execute(name, game, action='install', mode='mfg', extra=None, script=None):
        command = [str(args.pwsh), '-NoProfile', '-NonInteractive', '-File',
                   str(script or args.package / 'installer/h024/install.ps1'),
                   '-Target', str(game / 'Game.exe'), '-Action', action, '-Mode', mode]
        if extra:
            command += extra
        run = subprocess.run(command, env=env, capture_output=True, text=True)
        (args.output / (name + '.log')).write_text(run.stdout + run.stderr, encoding='utf-8')
        return run

    def make_game(name, bits=64, imported='d3d12.dll'):
        game = args.output / ('oyun [çığ] ' + name)
        game.mkdir()
        imports = [imported] if isinstance(imported, str) else imported
        (game / 'Game.exe').write_bytes(pe.pe_bytes(imports, 0x14c if bits == 32 else 0x8664))
        (game / 'kayıt.txt').write_text('Kullanıcı kaydı çığ\n', encoding='utf-8')
        return game

    def save_case(name, fn):
        if args.cases and name not in args.cases:
            return
        try:
            details = fn() or {}
            result = dict(case=name, passed=True, **details)
        except Exception as error:
            result = dict(case=name, passed=False, error=str(error))
        results.append(result)
        write_json(args.output / 'results.json', {'passed': all(r['passed'] for r in results),
            'cases': results, 'windows_executed': False, 'gpu_executed': False,
            'model_provider_or_hash_substitution': False})
        print(name + ': ' + ('PASS' if result['passed'] else 'FAIL ' + result['error']), flush=True)

    for name, bits, imported, proxy in [('x64', 64, 'd3d12.dll', 'dxgi.dll'),
            ('x64-dx9', 64, 'd3d9.dll', 'd3d9.dll'),
            ('x64-opengl', 64, 'opengl32.dll', 'opengl32.dll'),
            ('x64-vulkan-version', 64, ['vulkan-1.dll', 'version.dll'], 'version.dll'),
            ('x64-vulkan-winmm', 64, ['vulkan-1.dll', 'winmm.dll'], 'winmm.dll'),
            ('x64-vulkan-winhttp', 64, ['vulkan-1.dll', 'winhttp.dll'], 'winhttp.dll'),
            ('x86-dx9', 32, 'd3d9.dll', 'd3d9.dll'),
            ('x86-dx11', 32, 'd3d11.dll', 'dxgi.dll'),
            ('x86-gl', 32, 'opengl32.dll', 'opengl32.dll')]:
        def install_case(name=name, bits=bits, imported=imported, proxy=proxy):
            game = make_game(name, bits, imported)
            # A selected pre-existing proxy belongs in the immutable backup.
            # It is never loaded by these parser/filesystem fixtures.
            (game / proxy).write_bytes(('ORIGINAL '+proxy+'\n').encode())
            before = inventory(game)
            try:
                run = execute(name + '-install', game)
                require(run.returncode == 0, run.stdout + run.stderr)
                runtime = game / 'OptiScaler64' if bits == 32 else game
                host = runtime / 'OptiScaler.dll' if bits == 32 else game / proxy
                require(sha(host) == sha(args.package / 'opennr/OptiScaler.dll'), 'Wrong actual host bytes.')
                state = json.loads((game / 'lemmylevni-h024-history/state.json').read_text(encoding='utf-8-sig'))
                require(state['layout']['proxy'] == proxy and proxy in state['roots'], 'Selected proxy is outside the saved transaction footprint.')
                registry = json.loads((runtime / 'OptiScaler/components.json').read_text(encoding='utf-8-sig'))
                core = next(row for row in registry['components'] if row['id'] == 'core')
                expected_host = 'OptiScaler64/OptiScaler.dll' if bits == 32 else proxy
                require(any(row['path'] == expected_host for row in core['files']), 'Core component points to the wrong proxy.')
                if bits == 32:
                    require(sha(game / proxy) == sha(args.package / 'opennr/x86' / proxy), 'Wrong proxy bytes.')
                    require(sha(runtime / 'OptiScalerDx9Host.exe') == sha(args.package / 'opennr/x86/OptiScalerDx9Host.exe'), 'Wrong helper bytes.')
                require(sha(runtime / 'OptiScaler/plugins/MFGUnlocker.asi') ==
                        'e6b6e6b70a6ed3af839c9647a32fc22660ae6b2d655062c5c072246c91fc10c7', 'MFG 1.7.0 changed.')
                receipt = json.loads((runtime / 'OptiScaler/h024-assets.json').read_text(encoding='utf-8-sig'))
                require(receipt['available'] == {'mochizuki': False}, 'Model-less NR falsely reported ready.')
                require(not (runtime / 'OptiScaler/Daniel09').exists(), 'Retired adapter was installed.')
                require(not (runtime / 'OptiScaler/NeuralHub09Present').exists(), 'Retired private FFX was installed.')
                text = (runtime / 'OptiScaler.ini').read_text(encoding='utf-8-sig')
                require('Language=tr' in text and 'NrBackend=mochizuki' in text, 'Wrong language or engine.')
                undo = execute(name + '-undo', game, action='undo')
                require(undo.returncode == 0, undo.stdout + undo.stderr)
                require(inventory(game) == before, 'Undo failed to restore exact original files.')
                return {'layout': bits, 'proxy': proxy, 'real_runtime_bytes_verified': True}
            finally:
                shutil.rmtree(game)
        save_case(name, install_case)

    for name, bits, imported, mode, message in [
            ('missing-model-nr', 64, 'd3d12.dll', 'nr', 'Gerekli Mochi modeli eksik'),
            ('ambiguous-x64-api', 64, ['d3d9.dll', 'opengl32.dll'], 'mfg', 'birden fazla'),
            ('ambiguous-x64-bootstrap', 64, ['vulkan-1.dll', 'version.dll', 'winmm.dll'], 'mfg', 'birden fazla'),
            ('unsupported-x64-vulkan-entry', 64, 'vulkan-1.dll', 'mfg', 'Desteklenmiyor'),
            ('unsupported-x86-vulkan', 32, 'vulkan-1.dll', 'mfg', '32 bit oyunun grafik API'),
            ('unsupported-x86-dx12', 32, 'd3d12.dll', 'mfg', '32 bit oyunun grafik API')]:
        def rejected(name=name, bits=bits, imported=imported, mode=mode, message=message):
            game = make_game(name, bits, imported)
            before = inventory(game)
            try:
                run = execute(name, game, mode=mode)
                require(run.returncode != 0 and message in run.stdout + run.stderr, 'Expected localized rejection was not returned.')
                require(inventory(game) == before and not (game / 'lemmylevni-h024-history').exists(), 'Rejected install mutated game/history.')
            finally:
                shutil.rmtree(game)
        save_case(name, rejected)

    def concurrent():
        game = make_game('mutex')
        before = inventory(game)
        held = args.output / 'mutex-held'
        script = args.output / 'lock-holder.ps1'
        # .NET OrdinalIgnoreCase/ToUpperInvariant intentionally differs from
        # Python upper() for Turkish dotless i. Use the installer's platform
        # string semantics when emulating an external owner of its named lock.
        script.write_text("param($Game,$Marker)\n$s=[Security.Cryptography.SHA256]::Create();try{$id=[BitConverter]::ToString($s.ComputeHash([Text.Encoding]::UTF8.GetBytes($Game.ToUpperInvariant()))).Replace('-','')}finally{$s.Dispose()};$Name='Local\\LemmylevniH024-'+$id\n$m=New-Object Threading.Mutex($false,$Name);$m.WaitOne()|Out-Null;[IO.File]::WriteAllText($Marker,'held');try{Start-Sleep -Seconds 45}finally{$m.ReleaseMutex();$m.Dispose()}\n", encoding='utf-8-sig')
        process = subprocess.Popen([str(args.pwsh), '-NoProfile', '-File', str(script), str(game), str(held)], env=env,
                                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        try:
            for _ in range(100):
                if held.exists():
                    break
                time.sleep(.05)
            require(held.exists(), 'Mutex holder did not start.')
            run = execute('mutex', game, action='recover')
            require(run.returncode != 0 and 'başka bir kurulum veya geri alma işlemi' in run.stdout + run.stderr,
                    'Concurrent installation was not rejected.')
            require(inventory(game) == before, 'Busy operation mutated game.')
        finally:
            process.terminate(); process.wait()
            shutil.rmtree(game)
    save_case('shared-mutex', concurrent)

    if args.faults:
        routes = [('', ['d3d12.dll'], 'dxgi.dll'),
                  ('x64-dx9', ['d3d9.dll'], 'd3d9.dll'),
                  ('x64-opengl', ['opengl32.dll'], 'opengl32.dll'),
                  ('x64-vulkan-version', ['vulkan-1.dll', 'version.dll'], 'version.dll')]
        for route, imported, proxy in routes:
            for fault in ('prepared', 'pending', 'write-1', 'written', 'receipt'):
                label = (route + '-' if route else '') + fault
                def fault_case(fault=fault, label=label, imported=imported, proxy=proxy):
                    game = make_game('crash-' + label, imported=imported)
                    (game / proxy).write_bytes(('ORIGINAL ' + proxy + '\n').encode())
                    before = inventory(game)
                    script = args.output / ('crash-' + label + '.ps1')
                    quote = lambda s: "'" + str(s).replace("'", "''") + "'"
                    script.write_text("param($Target,$Action,$Mode)\n$ErrorActionPreference='Stop'\n" +
                        '. ' + quote(args.package / 'installer/h024/transaction.ps1') + '\n' +
                        '. ' + quote(args.package / 'installer/h024/assets.ps1') + '\n' +
                        "function H024-Checkpoint($Name){if($Name -eq " + quote(fault) + "){[Environment]::Exit(99)}}\n" +
                        'Invoke-H024 -Package ' + quote(args.package) + ' -Target $Target -Action $Action -Mode $Mode\n', encoding='utf-8-sig')
                    try:
                        run = execute('crash-' + label, game, script=script)
                        require(run.returncode == 99, 'Fault boundary not reached: ' + run.stdout + run.stderr)
                        recovery = execute('recovery-' + label, game, action='recover')
                        require(recovery.returncode == 0, recovery.stdout + recovery.stderr)
                        require(inventory(game) == before, 'Recovery failed to restore actual pre-commit bytes.')
                        require(not (game / 'lemmylevni-h024-history/pending.json').exists(), 'Recovered pending record remains.')
                    finally:
                        shutil.rmtree(game)
                save_case('interrupted-' + label, fault_case)
    require(sha(args.package / 'installer/critical-files.txt') == package_identity, 'Input package changed.')
    require(bool(results), 'No selected case was executed.')
    shutil.rmtree(temp)
    return int(any(not row['passed'] for row in results))


if __name__ == '__main__':
    raise SystemExit(main())
