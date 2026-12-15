"""Phase 2. Synthetic input only. Run after the first phase on a fresh Windows job."""
from collections import Counter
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
MIXED = ['mixed', 'reversed']
CAPTURE = ['empty', 'native', 'stream-warp', 'ref-gc', 'ref-s', *MIXED]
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


def check_groups(psdb, total, unique):
    # groupkeys.keyid and keys.keyid are independent identifiers. The link is
    # in groups. Discover its columns from this pinned SDK's actual schema.
    fields = [r[1] for r in rows(psdb, 'PRAGMA table_info(groups)')]
    links = rows(psdb, 'SELECT * FROM groups')
    print('P2 GROUP SCHEMA', rows(psdb, "SELECT sql FROM sqlite_master WHERE name='groups'"))
    group_ids = {r[0] for r in rows(psdb, 'SELECT keyid FROM groupkeys')}
    key_ids = {r[0] for r in rows(psdb, 'SELECT keyid FROM keys')}
    # Each of the 194 input groups must occur exactly once, and the two
    # single-path compilations establish the full expected output key set.
    columns = [Counter(col) for col in zip(*links)]
    group_cols = [i for i, col in enumerate(columns) if set(col) == group_ids]
    key_cols = [i for i, col in enumerate(columns) if set(col) == key_ids]
    print('P2 GROUP DOMAINS', psdb, list(zip(fields, map(len, columns))), group_cols, key_cols)
    check(len(group_ids) == total and len(key_ids) == unique and len(group_cols) == 1
          and len(key_cols) == 1 and group_cols != key_cols, (psdb, 'group and key coverage'))
    if len(key_cols) == 1:
        distribution = Counter(columns[key_cols[0]].values())
        print('P2 GROUP FANIN', psdb, sorted(distribution.items()))
        check(distribution == Counter({1: 2 * unique - total, 2: total - unique}), (psdb, 'shared key counts'))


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
    calls = 2 * N if mode in MIXED else want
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
        # Independent oracle from two single-path compilations on the same family.
        unique = total
        if mode in MIXED:
            union = keys('p2-ref-gc', target) | keys('p2-ref-s', target)
            unique = len(union)
            check(ids(name) == ids('p2-ref-gc') | ids('p2-ref-s'), (mode, 'SODB union'))
        build(source, name, target, expected=total, unique=unique)
        psdb = f'{name}-{target}.psdb'
        if not Path(psdb).exists():
            fail.append((psdb, 'missing PSDB'))
            continue
        if mode in MIXED:
            check(keys(name, target) == union, (mode, target, 'PSDB union'))
            for table in ['groups', 'groupkeys']:
                check(rows(psdb, f'SELECT count(*) FROM {table}')[0][0] == total, (psdb, table))
            check_groups(psdb, total, unique)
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


def verify_paths():
    # A raw SODB key can represent the calling form. Compare actual stored
    # fields grouped by shader references, separately from database keys.
    check(ids('p2-native') == ids('p2-ref-gc'), 'typed reader mismatch')
    check(ids('p2-stream-warp') == ids('p2-ref-s'), 'stream reader mismatch')
    check(ids('p2-api') == ids('p2-stream'), 'stream serialization mismatch')
    def records(mode):
        db = 'p2-' + mode + '.sodb'
        names = [r[1] for r in rows(db, 'PRAGMA table_info(pipeline_states)')]
        data = {}
        for row in rows(db, 'SELECT * FROM pipeline_states'):
            d = dict(zip(names, row))
            key = tuple(d['ByteCode_'+stage] for stage in ['CS', 'VS', 'PS'])
            if key in data:
                raise RuntimeError('unexpected repeated shader tuple')
            data[key] = d
        return data
    typed, streamed = records('ref-gc'), records('ref-s')
    check(typed.keys() == streamed.keys(), 'shader references')
    differences, stages = Counter(), Counter()
    for k in typed.keys() & streamed.keys():
        a, b = typed[k], streamed[k]
        differences.update(n for n in a if a[n] != b[n])
        if a['Key'] != b['Key']:
            stages[tuple(bool(t) for t in k)] += 1
    check(stages == Counter({(True, False, False): 64}), 'typed vs stream CS difference')
    print('P2 DIFFERENT SODB FIELDS', sorted(differences.items()), 'CS/VS/PS presence', stages)


def inspect_values(target):
    # Compare opaque PSDB value contents in memory. Publish counts only.
    def payloads(mode):
        pairs = rows(f'p2-{mode}-{target}.psdb', 'SELECT k.key,v.type,v.value FROM keys k JOIN vals v ON k.keyid=v.keyid')
        hashes = {(key, kind): hashlib.sha256(blob).digest() for key, kind, blob in pairs}
        check(len(hashes) == len(pairs), (mode, target, 'ambiguous payload'))
        return hashes
    ref = payloads('api')
    check(len(ref) == 2 * N, (target, 'reference payload count'))
    for mode in ['gc', 'stream', 'native', 'stream-warp', 'ref-gc', 'ref-s', *MIXED]:
        trial = payloads(mode)
        matched = sum(trial.get(k) == value for k, value in ref.items())
        check(matched == len(ref), (mode, target, 'value mismatch'))
        print('P2 VALUES', target, mode, 'reference', len(ref), 'identical', matched, 'different', len(ref)-matched)


def main():
    if os.environ.get('GITHUB_REF') != 'refs/heads/arastirma/asd' or os.environ.get('GITHUB_ACTIONS') != 'true':
        raise RuntimeError('Requires isolated ASD runner')
    print('P2 START')
    checked(lab, 'p2', 'parser')
    for mode in MODES:
        generate(mode)
    verify_paths()
    compare('SODB-key', ids, N)
    compare('shader', fingerprints, 192)
    for target in TARGETS:
        compare(target, lambda name: keys(name, target), N)
        inspect_values(target)
    print('P2 REQUIRED FAILURES', fail)
    return int(bool(fail))


if __name__ == '__main__':
    sys.exit(main())
