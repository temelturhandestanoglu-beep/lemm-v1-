#!/usr/bin/env python3
"""Interrupt the sealed installer at each commit checkpoint, then run it again.

For every checkpoint (pending, write-1, written, receipt):
  A. fresh install killed -> next install recovers and installs -> undo
  B. install -> user adds a model and edits settings -> undo killed -> undo again
The game folder must end equal to the pre-install files plus the user's own
files; save.dat and the user's model must never be lost. Windows only.
"""
import argparse, json, os, subprocess, sys, tempfile
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_installer_windows117 as base

POINTS = ('pending', 'write-1', 'written', 'receipt')
ROUTES = {
    'x64-dxgi': (0x8664, ['d3d12.dll', 'dxgi.dll'], '-Entry', 'dxgi'),
    'x86-d3d9': (0x14c, ['d3d9.dll'], '-X86Api', 'dx9'),
}

def run(installer, game, action, flag, api, crash, log):
    env = dict(os.environ)
    env.pop('LEMMYLEVNI_CRASH_AT', None)
    if crash:
        env['LEMMYLEVNI_CRASH_AT'] = crash
    command = ['pwsh', '-NoLogo', '-NoProfile', '-NonInteractive', '-File',
               str(Path(__file__).resolve().parent / 'installer_crash_wrapper1171.ps1'),
               '-Installer', str(installer), '-Target', str(game / 'Game.exe'),
               '-Action', action, '-Flag', flag, '-Api', api]
    result = subprocess.run(command, capture_output=True, text=True, encoding='utf-8',
                            errors='replace', timeout=300, env=env)
    log.write_text(result.stdout + result.stderr, encoding='utf-8')
    return result.returncode

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--package', type=Path, required=True)
    parser.add_argument('--out', type=Path, required=True)
    parser.add_argument('--route', choices=sorted(ROUTES), required=True)
    args = parser.parse_args()
    package = args.package.resolve()
    installer = package / 'installer/h024/install.ps1'
    machine, imports, flag, api = ROUTES[args.route]
    args.out.mkdir(parents=True)
    rows = []
    with tempfile.TemporaryDirectory(prefix='lemmylevni1171-recovery-') as work:
        for point in POINTS:
            for scenario in ('A-install-killed', 'B-undo-killed'):
                name = f'{args.route}-{scenario}-{point}'
                game = Path(work) / name
                game.mkdir()
                (game / 'Game.exe').write_bytes(base.fixtures.pe_bytes(imports, machine))
                (game / 'save.dat').write_bytes(b'Existing user save\0')
                runtime = game if machine == 0x8664 else game / 'OptiScaler64'
                before = base.snapshot(game)
                row = {'case': name, 'steps': [], 'passed': False}
                try:
                    def step(label, action, crash, expect):
                        code = run(installer, game, action, flag, api, crash, args.out / f'{name}-{label}.log')
                        row['steps'].append({'label': label, 'exit_code': code})
                        if expect == 'crash' and code != 99:
                            raise RuntimeError(f'{label}: expected the simulated kill (99), got {code}')
                        if expect == 'ok' and code != 0:
                            raise RuntimeError(f'{label}: installer returned {code}')
                    expected = dict(before)
                    saved = [runtime / rel for rel in (
                        'OptiScaler.ini', 'dlssnr-amd.ini', 'RTXMFG-Universal.json',
                        'OptiScaler/plugins/RTXMFG-Universal.json',
                        'OptiScaler/custom/Apex Neural Rendering FG/dlssg/nr_fg.ini')]
                    def keep_settings():
                        # Undo keeps the user's settings files (same rule as the route test).
                        expected.update({p.relative_to(game).as_posix(): base.digest(p) for p in saved if p.is_file()})
                    if scenario.startswith('A'):
                        step('install-killed', 'install', point, 'crash')
                        if (game / 'save.dat').read_bytes() != b'Existing user save\0':
                            raise RuntimeError('save.dat changed by an interrupted install')
                        step('install-recovered', 'install', None, 'ok')
                        keep_settings()
                        step('undo', 'undo', None, 'ok')
                    else:
                        step('install', 'install', None, 'ok')
                        keep_settings()
                        user_model = runtime / 'dlssnr-amd/user-custom.bin'
                        user_model.parent.mkdir(parents=True, exist_ok=True)
                        user_model.write_bytes(b'USER MODEL\0')
                        expected[user_model.relative_to(game).as_posix()] = base.digest(user_model)
                        step('undo-killed', 'undo', point, 'crash')
                        if user_model.read_bytes() != b'USER MODEL\0' and user_model.exists():
                            raise RuntimeError('user model changed by an interrupted undo')
                        step('undo-recovered', 'undo', None, 'ok')
                    after = base.snapshot(game)
                    if after != expected:
                        row['differences'] = {
                            'unexpected': sorted(after.keys() - expected.keys()),
                            'missing': sorted(expected.keys() - after.keys()),
                            'changed': sorted(p for p in after.keys() & expected.keys() if after[p] != expected[p])}
                        raise RuntimeError(f'final inventory differs: {row["differences"]}')
                    row['passed'] = True
                except (OSError, RuntimeError, subprocess.TimeoutExpired) as error:
                    row['error'] = str(error)
                print(name, 'PASS' if row['passed'] else 'FAIL ' + row.get('error', ''), flush=True)
                rows.append(row)
    (args.out / 'recovery.json').write_text(json.dumps({'route': args.route, 'cases': rows,
        'gpu_executed': False, 'game_executed': False}, indent=2) + '\n', encoding='utf-8')
    return int(any(not r['passed'] for r in rows))

if __name__ == '__main__':
    raise SystemExit(main())
