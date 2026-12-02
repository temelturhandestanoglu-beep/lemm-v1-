"""Run the sealed 1.1.7 installer on Windows against unexecuted synthetic PEs."""

import argparse
import hashlib
import importlib.util
import json
import subprocess
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FIXTURE = ROOT / 'packaging/v11/tests/fixtures.py'
SPEC = importlib.util.spec_from_file_location('game_fixtures', FIXTURE)
fixtures = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(fixtures)


def digest(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def snapshot(game):
    return {
        path.relative_to(game).as_posix(): digest(path)
        for path in game.rglob('*')
        if path.is_file() and 'lemmylevni-h024-history' not in path.relative_to(game).parts
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--package', type=Path, required=True)
    parser.add_argument('--out', type=Path, required=True)
    routes = [
        ('x64-dxgi', 0x8664, ['d3d12.dll', 'dxgi.dll'], '-Entry', 'dxgi', 'dxgi.dll'),
        ('x86-d3d9', 0x14c, ['d3d9.dll'], '-X86Api', 'dx9', 'd3d9.dll'),
        ('x86-dxgi', 0x14c, ['d3d11.dll', 'dxgi.dll'], '-X86Api', 'dxgi', 'dxgi.dll'),
        ('x86-opengl', 0x14c, ['opengl32.dll'], '-X86Api', 'opengl', 'opengl32.dll'),
    ]
    parser.add_argument('--route', choices=[row[0] for row in routes])
    args = parser.parse_args()
    if args.route:
        routes = [row for row in routes if row[0] == args.route]
    package = args.package.resolve()
    info = json.loads((package / 'BUILD-INFO.json').read_text(encoding='utf-8-sig'))
    installer = package / 'installer/h024/install.ps1'
    results = []
    args.out.mkdir(parents=True)

    with tempfile.TemporaryDirectory(prefix='lemmylevni117-installer-') as work:
        for name, machine, imports, flag, api, proxy in routes:
            game = Path(work) / name
            game.mkdir()
            (game / 'Game.exe').write_bytes(fixtures.pe_bytes(imports, machine))
            (game / 'save.dat').write_bytes(b'Existing user save\0')
            before = snapshot(game)
            runtime = game if machine == 0x8664 else game / 'OptiScaler64'
            checks = {
                runtime / (proxy if machine == 0x8664 else 'OptiScaler.dll'): package / 'opennr/OptiScaler.dll',
                runtime / 'OpenSrRuntime.dll': package / 'runtime-opensr/OpenSrRuntime.dll',
                runtime / 'opensr/osr_ingest.spv': package / 'runtime-opensr/opensr/osr_ingest.spv',
            }
            if machine == 0x14c:
                checks[game / proxy] = package / 'opennr/x86' / proxy
                checks[runtime / 'OptiScalerDx9Host.exe'] = package / 'opennr/x86/OptiScalerDx9Host.exe'

            settings = runtime / 'OptiScaler.ini'
            saved_paths = [
                runtime / relative for relative in (
                    'OptiScaler.ini', 'dlssnr-amd.ini', 'RTXMFG-Universal.json',
                    'OptiScaler/plugins/RTXMFG-Universal.json',
                    'OptiScaler/custom/Apex Neural Rendering FG/dlssg/nr_fg.ini',
                )
            ]
            marker = b'UserFixtureSetting=preserve'
            expected = dict(before)
            record = {'route': name, 'commands': [], 'passed': False}
            try:
                for label, action in [('fresh', 'install'), ('repeat', 'install'), ('undo', 'undo')]:
                    command = [
                        'pwsh', '-NoLogo', '-NoProfile', '-NonInteractive', '-File', str(installer),
                        '-Target', str(game / 'Game.exe'), '-Action', action, flag, api,
                    ]
                    result = subprocess.run(command, capture_output=True, text=True,
                                            encoding='utf-8', errors='replace', timeout=240)
                    log = args.out / f'{name}-{label}.log'
                    log.write_text(result.stdout + result.stderr, encoding='utf-8')
                    record['commands'].append({'label': label, 'exit_code': result.returncode, 'log': log.name})
                    print(name, label, result.returncode, flush=True)
                    if result.returncode:
                        raise RuntimeError(f'Installer returned {result.returncode} at {label}')
                    record.setdefault('snapshots', {})[label] = sorted(snapshot(game))
                    if label == 'fresh':
                        with settings.open('ab') as ini:
                            ini.write(b'\r\n[RC3InstallerFixture]\r\n' + marker + b'\r\n')
                    if label == 'repeat':
                        if marker not in settings.read_bytes():
                            raise RuntimeError('Repeat install changed the user setting')
                        expected.update({path.relative_to(game).as_posix(): digest(path)
                                         for path in saved_paths if path.is_file()})
                    if action == 'install':
                        for target, source in checks.items():
                            if not target.is_file() or digest(target) != digest(source):
                                raise RuntimeError(f'Installed file differs: {target.relative_to(game)}')
                after = snapshot(game)
                if after != expected:
                    differences = {
                        'unexpected': sorted(after.keys() - expected.keys()),
                        'missing': sorted(expected.keys() - after.keys()),
                        'changed': sorted(path for path in after.keys() & expected.keys()
                                          if after[path] != expected[path]),
                    }
                    record['undo_differences'] = differences
                    raise RuntimeError(f'Undo inventory differs: {differences}')
                record['passed'] = True
            except (OSError, RuntimeError, subprocess.TimeoutExpired) as error:
                record['error'] = str(error)
                print(name, str(error), flush=True)
            results.append(record)
    (args.out / 'results.json').write_text(json.dumps(
        {'source_revision': info['source_revision'], 'routes': results}, indent=2) + '\n', encoding='utf-8')
    return int(any(not row['passed'] for row in results))


if __name__ == '__main__':
    raise SystemExit(main())
