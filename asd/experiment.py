"""Windows CI only. Outputs are local to a fresh runner, only text goes to the log."""
import hashlib
import os
from pathlib import Path
import shutil
import sqlite3
import sys

from packages import NEW, OLD, config, plugin, run, soc

lab = Path('lab.exe').resolve()
TARGETS = {
    'RDNA4': (NEW, 'AMD_NAVI48:gfx1201', '9007201353795546'),
    'RDNA3': (NEW, 'AMD_NAVI31:gfx1100', '9007201353795546'),
    'RDNA2': (OLD, 'AMD_NAVI21:gfx1030', '9007200633975115'),
}
fail = []
identity = ['--exe-filename', 'lab.exe', '--name', 'LemmylevniASD', '--app-version',
            '1.0.0.0', '--engine', 'Lab', '--engine-version', '1.0.0.0']


def inventory(file):
    if not file.exists():
        print('absent', file.name)
        return 0
    data = file.read_bytes()
    print('FILE', file.name, len(data), hashlib.sha256(data).hexdigest())
    # Count only. No bytecode or binary contents in the public logs.
    if data.startswith(b'SQLite format 3'):
        con = sqlite3.connect(file.resolve().as_uri() + '?mode=ro', uri=True)
        try:
            tables = con.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()
            print('ROWS', file.name, {t: con.execute('SELECT count(*) FROM "' + t.replace('"','""') + '"').fetchone()[0]
                                      for t, in tables})
        finally:
            con.close()
    return len(data)


def build(src, mode, target, *, wrong_abi=False, override=(), required=False):
    version, family, abi = TARGETS[target]
    if wrong_abi:
        abi = '1'
    dest = Path(f'{mode}-{target}.psdb')
    if dest.exists():
        raise RuntimeError('refuse stale output')
    rc, output, seconds = run(soc, 'compile', '--plugin', plugin(version), '--adapter-family',
                              family, '--abi', abi, *override, src, dest)
    size = inventory(dest)
    print(f'RESULT {mode} {target} rc={rc} bytes={size} seconds={seconds:.4f}')
    if required and (rc or not size):
        fail.append((mode, target, 'compiler'))


def process(mode, count, *, required=False, captured=False):
    src = Path(mode + '.sodb').resolve()
    if not captured:
        rc, _, _ = run(lab, 'write', mode, src)
        if required and rc:
            fail.append((mode, 'write'))
    if not src.exists():
        print('NO DATABASE', mode)
        if required:
            fail.append((mode, 'no database'))
        return
    run(soc, 'checkpoint-db', src)
    run(soc, 'get-identity', src)
    if not captured:
        code, _, _ = run(soc, 'set-identity', *identity, src)
        if required and code:
            fail.append((mode, 'identity'))
        run(soc, 'get-identity', src)
    inventory(src)
    rc, output, _ = run(lab, 'inspect', src)
    if required and (rc or f'replay seen={count} read={count} created={count} failed=0' not in output):
        fail.append((mode, 'replay'))
    for target in (TARGETS if count > 1 else ['RDNA4']):
        build(src, mode, target, required=required)
    if captured:
        # Preserve the original identity measurement and test a normalized copy too.
        dst = Path('normalized.sodb')
        shutil.copy2(src, dst)
        run(soc, 'set-identity', *identity, dst)
        run(soc, 'get-identity', dst)
        build(dst, 'normalized', 'RDNA4')


def capture():
    path = Path('capture.sodb').resolve()
    try:
        for argv in [('apps', '--add', lab.name), ('device', 'pso-db-path='+str(path)),
                     ('device', 'enable-pso-db=true')]:
            if run(config, *argv)[0]:
                print('Capture setup failed')
                return
        run(config, 'apps')
        run(config, 'device')
        run(lab, 'capture')
    finally:
        if run(config, '--reset')[0]:
            fail.append(('capture', 'reset'))
        run(config, 'apps')
    process('capture', 70, captured=True)


def compare(mode):
    def keys(name):
        return set(Path(name + '.sodb.keys').read_text().splitlines())
    try:
        ref = keys('compute') | keys('graphics')
        other = keys(mode)
    except FileNotFoundError:
        print('No keys to compare:', mode)
        return
    print('KEYS', mode, 'api', len(ref), 'actual', len(other), 'intersection', len(ref & other))
    if mode == 'gc' and (len(ref) != 70 or other != ref):
        fail.append((mode, 'different keys'))


def main():
    if os.environ.get('GITHUB_ACTIONS') != 'true' or os.environ.get('GITHUB_REF') != 'refs/heads/arastirma/asd':
        raise SystemExit('Requires isolated ASD runner')
    print('A1')
    process('compute', 50, required=True)
    print('A2')
    process('graphics', 20, required=True)
    print('A3')
    capture()
    compare('capture')
    print('A4')
    process('gc', 70, required=True)
    compare('gc')
    process('sm5', 2)
    print('A5')
    process('corrupt', 1)
    process('missing', 1)
    control = Path('compute.sodb')
    if control.is_file():
        conflict = ['--exe-filename', 'Other.exe', '--name', 'OtherApp', '--engine', 'OtherEngine',
                    '--app-version', '9.0.0.0', '--engine-version', '9.0.0.0']
        build(control, 'conflicting-id', 'RDNA4', override=conflict)
        run(soc, 'get-identity', control)
        build(control, 'invalid-abi', 'RDNA4', wrong_abi=True)
    print('REQUIRED FAILURES', fail)
    return int(bool(fail))


if __name__ == '__main__':
    sys.exit(main())
