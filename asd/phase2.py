"""Phase 2. Synthetic input only. Run after the first phase on a fresh Windows job."""
import contextlib
import hashlib
import os
from pathlib import Path
import shutil
import sys

from compare import fingerprints, ids, keys, rows
from experiment import TARGETS, build, config, fail, inventory, lab, run, soc

GUID = '46ba39ad-8652-4c0c-89e2-ee46988094ca'
N = 128
CAPTURE = ['empty', 'native', 'stream-warp', 'ref-gc', 'ref-s', 'mixed']
DIRECT = ['api', 'gc', 'stream', 'changed']
MODES = DIRECT + CAPTURE


def check(value, context):
    if not value:
        print('P2 CHECK FAILED', context)
        fail.append(context)


def checked(*args):
    rc, out, _ = run(*args)
    if rc:
        raise RuntimeError(f'{args[0]} {args[1:]} rc={rc}')
    return out


@contextlib.contextmanager
def recording(path):
    if '<no apps>' not in checked(config, 'apps'):
        raise RuntimeError('Expected a clean ephemeral runner')
    try:
        checked(config, 'apps', '--add', lab.name)
        checked(config, 'device', 'pso-db-path=' + str(path))
        checked(config, 'device', 'enable-pso-db=true')
        if 'enable-pso-db=true' not in checked(config, 'device'):
            raise RuntimeError('Capture not enabled')
        yield
    finally:
        run(config, 'device', 'enable-pso-db=false')
        rc, output, _ = run(config, '--reset', stdin=b'y\r\n')
        if rc or 'Settings have been reset' not in output or '<no apps>' not in checked(config, 'apps'):
            raise RuntimeError('d3dconfig cleanup failed')


def generate(mode):
    name = 'p2-' + mode
    source = Path(name + '.sodb').resolve()
    if source.exists():
        raise RuntimeError('Unexpected existing file')
    if mode in CAPTURE:
        with recording(source):
            rc, out, _ = run(lab, 'p2', mode)
    else:
        rc, out, _ = run(lab, 'p2', mode, source)
    want = 0 if mode == 'empty' else N
    calls = 2 * N if mode == 'mixed' else want
    check(rc == 0 and f'completed={want} calls={calls} rejected=0' in out, (mode, 'generation'))
    if not source.exists():
        fail.append((mode, 'missing SODB'))
        return
    checked(soc, 'checkpoint-db', source)
    app = checked(soc, 'get-identity', source)
    stamped = all(v in app.lower() for v in [GUID, 'lemmylevniasd', 'lab.exe', '1.0.0.0', 'engine name: lab'])
    print('P2 ID', mode, 'complete', stamped)
    check(stamped, (mode, 'initial identity'))
    inventory(source)
    total = len(ids(name))
    shaders = len(fingerprints(name))
    roots = rows(source, 'SELECT count(*) FROM root_signatures')[0][0]
    print(f'P2 DB {mode} pso={total} shaders={shaders} roots={roots}')
    if mode in DIRECT:
        check(total == N and shaders == 192 and roots == (9 if mode == 'changed' else 8), (mode, 'SODB counts'))
    copy = Path(name + '-read.sodb')
    shutil.copy2(source, copy)
    rc, report, _ = run(lab, 'inspect', copy)
    check(rc == 0 and f'replay seen={total} read={total} created={total} failed=0' in report,
          (mode, 'WARP round trip'))
    for target in TARGETS:
        build(source, name, target, expected=total)
        psdb = f'{name}-{target}.psdb'
        if not Path(psdb).exists():
            fail.append((psdb, 'missing PSDB'))
            continue
        desc = rows(psdb, 'SELECT exe_path,app_name,engine_name FROM app_id')
        check(desc == [('lab.exe', 'LemmylevniASD', 'Lab')], (psdb, 'output identity'))


def digest(values):
    h = hashlib.sha256()
    for v in sorted(values):
        h.update(len(v).to_bytes(4, 'little'))
        h.update(v)
    return h.hexdigest()


def compare(label, get, count):
    base, empty = get('p2-api'), get('p2-empty')
    check(len(base) == count and not (base & empty), (label, 'reference cardinality'))
    for mode in MODES:
        values = get('p2-' + mode)
        clean = values
        if mode in CAPTURE:
            check(empty <= values, (label, mode, 'empty control missing'))
            clean = values - empty
        missing, extra = len(base - clean), len(clean - base)
        print(f'P2 MATCH {label} {mode} raw={len(values)} baseline_overlap={len(values & empty)} '
              f'common={len(clean & base)} missing={missing} extra={extra} digest={digest(clean)}')
        if mode == 'empty':
            continue
        if label == 'SODB-key':
            # Raw database keys can change as descriptors are normalized by D3D12.
            if mode == 'gc':
                check(base == clean, (label, mode))
            continue
        expect = (1, 1) if mode == 'changed' else (0, 0)
        check((missing, extra) == expect, (label, mode, 'set difference'))


def main():
    if os.environ.get('GITHUB_REF') != 'refs/heads/arastirma/asd' or os.environ.get('GITHUB_ACTIONS') != 'true':
        raise RuntimeError('Requires isolated ASD runner')
    print('P2 START')
    checked(lab, 'p2', 'parser')
    for mode in MODES:
        generate(mode)
    compare('SODB-key', ids, N)
    compare('shader', fingerprints, 192)
    for target in TARGETS:
        compare(target, lambda name: keys(name, target), N)
    print('P2 REQUIRED FAILURES', fail)
    return int(bool(fail))


if __name__ == '__main__':
    sys.exit(main())
