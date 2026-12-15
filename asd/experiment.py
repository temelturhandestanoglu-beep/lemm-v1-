"""Windows CI only. Outputs are local to a fresh runner, only text goes to the log."""
import hashlib
import os
from pathlib import Path
import shutil
import re
import sqlite3
import sys

from compare import check_all, rows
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
            counts = {t: con.execute('SELECT count(*) FROM "' + t.replace('"','""') + '"').fetchone()[0]
                      for t, in tables}
            print('ROWS', file.name, {k: v for k, v in counts.items() if v or k in
                                      ['keys','vals','pipeline_states','app_id','root_signatures']})
            if file.suffix == '.psdb':
                desc = con.execute('SELECT exe_path, app_name, engine_name FROM app_id').fetchall()
                print('PSDB identity', file.name, desc)
                if file.name.startswith(('compute-', 'graphics-', 'gc-', 'normalized-', 'sm5-')):
                    if desc != [('lab.exe', 'LemmylevniASD', 'Lab')]:
                        fail.append((file.name, 'unexpected identity'))
        finally:
            con.close()
    return len(data)


def build(src, mode, target, *, wrong_abi=False, override=(), expected=None, unique=None):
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
    if mode in ('missing', 'corrupt'):
        if 'Create PSO: 0 (1 failed)' not in output or not size or rows(dest, 'SELECT count(*) FROM keys') != [(0,)]:
            fail.append((mode, 'negative control changed'))
    if wrong_abi and (not rc or size or 'ABI version is not supported' not in output):
        fail.append((mode, 'ABI rejection changed'))
    if expected is not None:
        # Create PSO counts input descriptors. Equivalent descriptions can share
        # a compiled key. Only phase 2's mixed replay supplies a separate oracle.
        if unique is None:
            unique = expected
        ok = rc == 0 and size and f'Create PSO: {expected} (0 failed)' in output
        if ok:
            con = sqlite3.connect(dest.resolve().as_uri() + '?mode=ro', uri=True)
            try:
                ok = con.execute('SELECT count(*) FROM keys').fetchone()[0] == unique
                ok &= con.execute('SELECT COUNT(DISTINCT keyid) FROM vals WHERE length(value)>0').fetchone()[0] == unique
                ok &= con.execute('PRAGMA quick_check').fetchone()[0] == 'ok'
            finally:
                con.close()
        if not ok:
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
    if run(soc, 'checkpoint-db', src)[0]:
        fail.append((mode, 'checkpoint'))
    run(soc, 'get-identity', src)
    if not captured:
        code, _, _ = run(soc, 'set-identity', *identity, src)
        if required and code:
            fail.append((mode, 'identity'))
        desc_rc, text, _ = run(soc, 'get-identity', src)
        if desc_rc or 'LemmylevniASD' not in text or 'lab.exe' not in text:
            fail.append((mode, 'identity readback'))
    inventory(src)
    copy = Path(mode + '-read.sodb')
    shutil.copy2(src, copy)
    rc, output, _ = run(lab, 'inspect', copy)
    if captured and 'database pso=' in output:
        count = int(re.search('database pso=([0-9]+)', output)[1])
    if mode in ('corrupt', 'missing') and (rc != 1 or 'replay seen=1 read=1 created=0 failed=1' not in output):
        fail.append((mode, 'WARP rejection changed'))
    if required and (rc or f'replay seen={count} read={count} created={count} failed=0' not in output):
        fail.append((mode, 'replay'))
    for target in (TARGETS if count > 1 else ['RDNA4']):
        build(src, mode, target, expected=count if required else None)
    if mode == 'capture':
        # Preserve the original identity measurement and test a normalized copy too.
        dst = Path('normalized.sodb')
        shutil.copy2(src, dst)
        if run(soc, 'set-identity', *identity, dst)[0]:
            fail.append(('normalized', 'identity'))
        run(soc, 'get-identity', dst)
        inventory(dst)
        for target in TARGETS:
            build(dst, 'normalized', target, expected=count)


def capture(mode, action):
    path = Path(mode + '.sodb').resolve()
    if '<no apps>' not in run(config, 'apps')[1]:
        raise RuntimeError('requires an unused runner profile')
    try:
        for argv in [('apps', '--add', lab.name), ('device', 'pso-db-path='+str(path)),
                     ('device', 'enable-pso-db=true')]:
            if run(config, *argv)[0]:
                fail.append((mode, 'capture setup'))
                return
        run(config, 'apps')
        run(config, 'device')
        if run(lab, action)[0]:
            fail.append((mode, 'capture generation'))
    finally:
        run(config, 'device', 'enable-pso-db=false')
        rc = run(config, '--reset', stdin=b'y\r\n')[0]
        status, apps, _ = run(config, 'apps')
        if rc or status or '<no apps>' not in apps:
            raise RuntimeError('d3dconfig cleanup failed')
    if action == 'empty':
        if path.exists():
            run(soc, 'checkpoint-db', path)
            inventory(path)
            for target in TARGETS:
                build(path, mode, target)
        else:
            print('No empty-device database')
    else:
        process(mode, 70, captured=True, required=True)


def compare(mode):
    def keys(name):
        return set(Path(name + '-read.sodb.keys').read_text().splitlines())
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
    capture('empty', 'empty')
    capture('capture', 'capture')
    compare('capture')
    print('A4')
    process('gc', 70, required=True)
    compare('gc')
    capture('capture-gc', 'capture-gc')
    process('sm5', 2, required=True)
    print('A5')
    process('corrupt', 1)
    process('missing', 1)
    control = Path('compute.sodb')
    if control.is_file():
        conflict = ['--exe-filename', 'Other.exe', '--name', 'OtherApp', '--engine', 'OtherEngine',
                    '--app-version', '9.0.0.0', '--engine-version', '9.0.0.0']
        build(control, 'conflicting-id', 'RDNA4', override=conflict, expected=50)
        if rows('conflicting-id-RDNA4.psdb','SELECT app_name FROM app_id') != [('OtherApp',)]:
            fail.append(('conflicting-id','CLI identity not written'))
        if 'LemmylevniASD' not in run(soc, 'get-identity', control)[1]:
            fail.append(('conflicting-id', 'source identity changed'))
        build(control, 'invalid-abi', 'RDNA4', wrong_abi=True)
    fail.extend(check_all(TARGETS))
    print('REQUIRED FAILURES', fail)
    return int(bool(fail))


if __name__ == '__main__':
    sys.exit(main())
