#!/usr/bin/env python3
"""Kurucuyu gecici oyunlarda dogrular; --package gercek DLL baytlarini kullanir."""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import tempfile


def sha(data):
    return hashlib.sha256(data).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--pwsh', required=True, type=Path)
    parser.add_argument('--out', required=True, type=Path)
    parser.add_argument('--package', type=Path, help='Kur.ps1, OptiScaler.dll ve BUILD-INFO.json iceren gercek paket; DLL calistirilmaz.')
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    source = args.package.resolve() if args.package else Path(__file__).resolve().parent
    results = []
    actual_dll = source / 'OptiScaler.dll'
    if args.package and not actual_dll.is_file():
        parser.error('--package icinde OptiScaler.dll bulunamadi')
    if actual_dll.exists():
        actual_info = json.loads((source / 'BUILD-INFO.json').read_text(encoding='utf-8-sig'))
        assert actual_info['dll_sha256'].lower() == sha(actual_dll.read_bytes()), 'actual package DLL hash'
        results.append('actual packaged DLL matches BUILD-INFO.json PASS')
    with tempfile.TemporaryDirectory(prefix='fgfps-installer-') as temp:
        root = Path(temp)
        package = root / 'paket'
        package.mkdir()
        for file in source.glob('*'):
            if file.suffix.lower() in ('.ps1', '.bat'):
                shutil.copyfile(file, package / file.name)
        new_dll = actual_dll.read_bytes() if args.package else b'new-test-dll-20261115'
        old_dll = b'old-test-dll-1.6.0'
        (package / 'OptiScaler.dll').write_bytes(new_dll)
        if args.package:
            shutil.copyfile(source / 'BUILD-INFO.json', package / 'BUILD-INFO.json')
        else:
            (package / 'BUILD-INFO.json').write_text(json.dumps({'dll_sha256': sha(new_dll)}))

        def game(name, ini):
            path = root / name
            target = path / 'OptiScaler64'
            target.mkdir(parents=True)
            (target / 'OptiScaler.dll').write_bytes(old_dll)
            (target / 'OptiScaler.ini').write_bytes(ini)
            return path, target

        def run(path, rollback=False, success=True):
            command = [str(args.pwsh), '-NoLogo', '-NoProfile', '-NonInteractive', '-File',
                       str(package / 'Kur.ps1'), '-Oyun', str(path)]
            if rollback:
                command.append('-GeriAl')
            result = subprocess.run(command, capture_output=True, text=True, timeout=20)
            if (result.returncode == 0) != success:
                raise AssertionError(f'{command}: {result.returncode}\n{result.stdout}\n{result.stderr}')
            return (result.stdout + result.stderr).strip()

        def pair(target):
            return ((target / 'OptiScaler.dll').read_bytes(), (target / 'OptiScaler.ini').read_bytes())

        cases = {
            'utf8': ('; Türkçe kedi\r\n[Menu]\r\nMfgTelemetryEnabled = false ; koru\r\n[Other]\r\nVsync=1\r\n').encode(),
            'utf8-bom': b'\xef\xbb\xbf' + '[Menu]\nMfgTelemetryEnabled=false\nNR=Türkçe\n'.encode(),
            'utf16-le': b'\xff\xfe' + '[Menu]\r\nMfgTelemetryEnabled=false\r\nName=Çağrı'.encode('utf-16-le'),
            'utf16-be': b'\xfe\xff' + '[Menu]\nMfgTelemetryEnabled=false\nName=Çağrı\n'.encode('utf-16-be'),
            'ansi': '; Çağrı\r\n[Menu]\r\nMfgTelemetryEnabled=false\r\n'.encode('cp1254'),
            'missing-key': b'[Menu]\nOther=9\n[NR]\nMode=2\n',
            'missing-section': b'[Other]\r\nFlipQueue=3',
        }
        for name, original in cases.items():
            path, target = game(name, original)
            expected = original
            if name.startswith('utf16'):
                codec = 'utf-16-le' if name.endswith('le') else 'utf-16-be'
                expected = original[:2] + original[2:].decode(codec).replace('false', 'true').encode(codec)
            elif name == 'missing-key':
                expected = b'[Menu]\nMfgTelemetryEnabled=true\nOther=9\n[NR]\nMode=2\n'
            elif name == 'missing-section':
                expected = original + b'\r\n[Menu]\r\nMfgTelemetryEnabled=true\r\n'
            else:
                expected = original.replace(b'false', b'true')
            run(path)
            assert pair(target) == (new_dll, expected), name
            backups = list(target.glob('FG-FPS-20261115-Yedek*'))
            assert len(backups) == 1
            snapshot = {f.name: f.read_bytes() for f in backups[0].iterdir()}
            run(path)
            assert pair(target) == (new_dll, expected), name + ' reinstall'
            assert {f.name: f.read_bytes() for f in backups[0].iterdir()} == snapshot
            run(path, rollback=True)
            assert pair(target) == (old_dll, original), name + ' rollback byte exact'
            run(path, rollback=True)
            assert pair(target) == (old_dll, original), name + ' second rollback'
            results.append(name + ': install/reinstall/rollback byte exact PASS')

        path, target = game('changed-config', cases['utf8'])
        run(path)
        changed = (target / 'OptiScaler.ini').read_bytes() + b'; kullanici degisimi\r\n'
        (target / 'OptiScaler.ini').write_bytes(changed)
        run(path, rollback=True, success=False)
        assert pair(target) == (new_dll, changed)
        run(path, success=False)
        assert pair(target) == (new_dll, changed)
        results.append('user changed INI: rollback/reinstall refuse without modification PASS')

        path, target = game('changed-dll', cases['utf8'])
        run(path)
        installed_ini = (target / 'OptiScaler.ini').read_bytes()
        changed_dll = b'user-replaced-dll'
        (target / 'OptiScaler.dll').write_bytes(changed_dll)
        run(path, rollback=True, success=False)
        assert pair(target) == (changed_dll, installed_ini)
        results.append('user changed DLL: rollback refuses without modification PASS')

        path, target = game('bad-hash', cases['utf8'])
        (package / 'OptiScaler.dll').write_bytes(b'tampered')
        run(path, success=False)
        assert pair(target) == (old_dll, cases['utf8'])
        assert not list(target.glob('FG-FPS*'))
        (package / 'OptiScaler.dll').write_bytes(new_dll)
        results.append('bad package hash: untouched PASS')

        for name, missing in [('missing-dll', 'OptiScaler.dll'), ('missing-ini', 'OptiScaler.ini')]:
            path, target = game(name, cases['utf8'])
            (target / missing).unlink()
            before = {f.name: f.read_bytes() for f in target.iterdir()}
            run(path, success=False)
            assert {f.name: f.read_bytes() for f in target.iterdir()} == before
            results.append(name + ': refuse untouched PASS')
        wrong = root / 'wrong'
        wrong.mkdir()
        run(wrong, success=False)
        assert list(wrong.iterdir()) == []
        results.append('wrong folder: refuse untouched PASS')

        # Real IO failure after the first atomic replacement: the debugger removes
        # the staged INI just before its replacement, simulating a vanished temp.
        # No production test hook or replacement of transaction logic is used.
        path, target = game('transaction-failure', cases['utf8'])
        injection = root / 'inject-failure.ps1'
        escaped_target = str(target).replace("'", "''")
        escaped_script = str(package / 'Kur.ps1').replace("'", "''")
        escaped_game = str(path).replace("'", "''")
        injection.write_text("$global:atomicCalls=0\n"
            "Set-PSBreakpoint -Command Set-AtomicFile -Action {\n"
            "  $global:atomicCalls++\n"
            "  if ($global:atomicCalls -eq 2) {\n"
            f"    Get-ChildItem -LiteralPath '{escaped_target}' -Directory -Filter 'FG-FPS-islem-*' | "
            "ForEach-Object { Remove-Item -LiteralPath (Join-Path $_.FullName 'ini.yeni') }\n"
            "  }\n} | Out-Null\n"
            f"& '{escaped_script}' -Oyun '{escaped_game}'\nexit $LASTEXITCODE\n")
        failed = subprocess.run([str(args.pwsh), '-NoLogo', '-NoProfile', '-NonInteractive',
                                 '-File', str(injection)], capture_output=True, text=True, timeout=20)
        assert failed.returncode != 0, failed.stdout + failed.stderr
        assert pair(target) == (old_dll, cases['utf8']), 'partial DLL install must roll back'
        assert not list(target.glob('FG-FPS*')), 'failed first install must clean its own new state'
        results.append('second-file IO failure: first replacement rolled back byte exact PASS')

        path, target = game('readonly', cases['utf8'])
        protect = target / 'OptiScaler.ini'
        command = f"[IO.File]::SetAttributes('{protect}',[IO.FileAttributes]::ReadOnly)"
        subprocess.run([str(args.pwsh), '-NoProfile', '-Command', command], check=True)
        run(path, success=False)
        assert pair(target) == (old_dll, cases['utf8'])
        subprocess.run([str(args.pwsh), '-NoProfile', '-Command',
                        f"[IO.File]::SetAttributes('{protect}',[IO.FileAttributes]::Normal)"], check=True)
        results.append('readonly INI: transaction refuses untouched PASS')

    (args.out / 'results.json').write_text(json.dumps(results, indent=2) + '\n')
    print('\n'.join(results))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
