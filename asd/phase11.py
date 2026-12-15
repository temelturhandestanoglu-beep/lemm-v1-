"""K. Synthetic offline identity, target and ABI controls on SDK 621. No registration."""
from dataclasses import dataclass
from hashlib import sha256
from itertools import combinations
import os
from pathlib import Path
import shutil

from compare import rows
from experiment import TARGETS, identity, plugin, run, soc
from phase2 import GUID, N, checked

SOURCE = Path('p2-api.sodb')
BASE = dict(zip(identity[::2], identity[1::2]))
FIELDS = {'--exe-filename': 'Exe Filename', '--name': 'Name', '--app-version': 'Version',
          '--engine': 'Engine Name', '--engine-version': 'Engine Version'}
CHANGES = {'--exe-filename': 'AlternateLab.exe', '--name': 'AlternateLab',
           '--app-version': '2.3.4.5', '--engine': 'AlternateEngine',
           '--engine-version': '6.7.8.9'}


def need(ok, label):
    if not ok:
        raise RuntimeError('K: ' + str(label))


def field(output, name):
    prefix = name + ': '
    hits = [line.strip()[len(prefix):] for line in output.splitlines() if line.strip().startswith(prefix)]
    need(len(hits) == 1, ('missing or ambiguous field', name))
    return hits[0]


def check_desc(output, desc):
    for flag, name in FIELDS.items():
        need(field(output, name) == desc[flag], ('CLI identity', name))


def metadata(db, table):
    need(table in ('app_id', 'compiler_id'), table)
    names = [r[1] for r in rows(db, f'PRAGMA table_info({table})')]
    data = rows(db, f'SELECT * FROM {table}')
    need(names and len(data) == 1, (db, table))
    return dict(zip(names, data[0]))


def show(meta):
    # No raw database blobs in logs. Only names, scalars and opaque digests.
    return {k: ('sha256:' + sha256(v).hexdigest() if isinstance(v, bytes) else v)
            for k, v in meta.items()}


def version_matches(value, version):
    packed = sum(int(x) << (48 - 16*i) for i, x in enumerate(version.split('.')))
    return value in (packed, str(packed), version, packed.to_bytes(8, 'little'))


@dataclass
class Snapshot:
    app: dict
    compiler: dict
    keys: set
    values: dict


def inspect(db, desc):
    need(rows(db, 'PRAGMA quick_check') == [('ok',)], (db, 'integrity'))
    app = metadata(db, 'app_id')
    compiler = metadata(db, 'compiler_id')
    text = (app['exe_path'], app['app_name'], app['engine_name'])
    need(text == (desc['--exe-filename'], desc['--name'], desc['--engine']), (db, 'app_id'))
    keys = {k for k, in rows(db, 'SELECT key FROM keys')}
    pairs = rows(db, 'SELECT k.key,v.type,v.value FROM keys k JOIN vals v ON v.keyid=k.keyid')
    values = {(k, kind): sha256(blob).digest() for k, kind, blob in pairs if blob}
    need(len(keys) == N and len(values) == len(pairs) == 2*N and
         {k for k, kind in values} == keys, (db, 'key/value count'))
    return Snapshot(app, compiler, keys, values)


def fixture_fits(snapshot, target):
    # Strict equality to the pinned synthetic fixture. This intentionally
    # makes no prediction about a real driver's identity heuristics.
    version, family, abi = TARGETS[target]
    c, a = snapshot.compiler, snapshot.app
    return (c['family'] == family and c['abi'] == int(abi) and
            version_matches(c['version'], version) and a['app_profile_version'] == 0 and
            a['exe_path'] == BASE['--exe-filename'] and a['app_name'] == BASE['--name'] and
            a['engine_name'] == BASE['--engine'] and version_matches(a['app_version'], BASE['--app-version']) and
            version_matches(a['engine_version'], BASE['--engine-version']))


def compare(label, ref, trial):
    shared = ref.keys & trial.keys
    slots = ref.values.keys() & trial.values.keys()
    same = sum(ref.values[k] == trial.values[k] for k in slots)
    print(f'K MATCH {label} keys={len(shared)} slots={len(slots)} identical={same} '
          f'changed={len(slots)-same} app_equal={int(ref.app == trial.app)} '
          f'compiler_equal={int(ref.compiler == trial.compiler)}')
    return len(shared) == N and same == 2*N


def compile_case(src, target, tag, axis=None):
    version, family, abi = TARGETS[target]
    dest = Path(f'k-{tag}-{target}.psdb')
    need(not dest.exists(), dest)
    desc = dict(BASE)
    if axis:
        desc[axis] = CHANGES[axis]
    # Supply *all* five fields in every explicit case to avoid partial override semantics.
    args = [] if tag == 'auto' else [a for pair in desc.items() for a in pair]
    requested = '0' if tag == 'auto' else abi
    rc, out, elapsed = run(soc, 'compile', '--plugin', plugin(version), '--adapter-family', family,
                           '--abi', requested, *args, src, dest)
    need(rc == 0 and dest.is_file() and f'Create PSO: {N} (0 failed)' in out, (target, tag))
    check_desc(out, desc)
    actual = tuple(field(out, s) for s in ('Compiler Version', 'Adapter Family', 'ABI Version'))
    need(actual == TARGETS[target], ('unexpected compiler', target, actual))
    profile = field(out, 'Application Profile Version')
    result = inspect(dest, desc)
    print(f'K BUILD {target} {tag} profile={profile} keys={len(result.keys)} '
          f'bytes={dest.stat().st_size} seconds={elapsed:.4f} sha256={sha256(dest.read_bytes()).hexdigest()}')
    if not axis:
        print('K META', target, tag, show(result.app), show(result.compiler))
    return result


def identity_cases(src, target):
    prior = inspect(Path(f'p2-api-{target}.psdb'), BASE)
    auto = compile_case(src, target, 'auto')
    explicit = compile_case(src, target, 'base')
    for name, obj in [('auto', auto), ('base', explicit)]:
        need(compare(f'{target} original-{name}', prior, obj), (target, name, 'baseline not repeatable'))
    need(all(fixture_fits(x, target) for x in (prior, auto, explicit)), (target, 'positive fixture check'))
    # Identify the packed app/engine version columns separately, even if the two
    # original version numbers are equal. No dependency on private column names.
    version_fields = set()
    for axis in CHANGES:
        trial = compile_case(src, target, axis[2:], axis)
        diff = {k: v for k, v in trial.app.items() if v != explicit.app[k]}
        print('K DELTA', target, axis, show(diff))
        need(len(diff) == 1, (target, axis, 'not a single stored field'))
        if axis.endswith('version'):
            k, v = next(iter(diff.items()))
            need(k not in version_fields and version_matches(v, CHANGES[axis]) and
                 version_matches(explicit.app[k], BASE[axis]), (target, axis, 'version readback'))
            version_fields.add(k)
        need(not fixture_fits(trial, target), (target, axis, 'identity guard'))
        print('K GUARD expected=base reject=',target,axis)
        # A profile change may legitimately affect compiled data. Measure, do not assume.
        compare(f'{target} {axis[2:]}', explicit, trial)
    return explicit


def reject(src, tag, version, family, abi):
    dest = Path('k-reject-' + tag + '.psdb')
    need(not dest.exists(), dest)
    rc, output, elapsed = run(soc, 'compile', '--plugin', plugin(version), '--adapter-family',
                              family, '--abi', abi, src, dest)
    print(f'K NEG {tag} rc={rc} file={int(dest.exists())} seconds={elapsed:.4f}')
    need(rc > 0 and not dest.exists() and ('abi' in output.lower() or 'family' in output.lower()),
         ('control was not rejected cleanly', tag))


def main():
    need(os.environ.get('GITHUB_REF') == 'refs/heads/arastirma/asd' and
         os.environ.get('GITHUB_ACTIONS') == 'true', 'isolated CI only')
    print('K START')
    need(BASE.keys() == FIELDS.keys() == CHANGES.keys(), 'identity axes')
    # Use the SDK's checkpoint after the read-only inspections of B. An
    # existing empty WAL is not an active writer and carries no pages.
    wal = Path(str(SOURCE)+'-wal')
    print('K WAL before checkpoint', wal.stat().st_size if wal.exists() else 'absent')
    checked(soc, 'checkpoint-db', SOURCE)
    print('K WAL after checkpoint', wal.stat().st_size if wal.exists() else 'absent')
    original = sha256(SOURCE.read_bytes()).hexdigest()
    src = Path('k-input.sodb')
    need(not src.exists() and (not wal.exists() or wal.stat().st_size == 0), 'unexpected input or live WAL')
    shutil.copyfile(SOURCE, src)
    out = checked(soc, 'get-identity', src)
    check_desc(out, BASE)
    need(GUID in field(out, 'App ID').lower(), 'source GUID')
    print('K INPUT', src, original, 'mixed=128')
    observations = {}
    errors = []
    for target in TARGETS:
        try:
            observations[target] = identity_cases(src, target)
        except RuntimeError as err:
            print('K ERROR',target,str(err))
            errors.append(str(err))
    need(not errors, errors)
    for left, right in combinations(TARGETS, 2):
        compare(left+'-'+right, observations[left], observations[right])
    v4, f4, a4 = TARGETS['RDNA4']
    v3, f3, a3 = TARGETS['RDNA3']
    v2, f2, a2 = TARGETS['RDNA2']
    need(v4 == v3 and a4 == a3 and f4 != f3, 'shared ABI premise')
    # This tests the lab's refusal to interchange successful outputs, NOT a driver lookup.
    for expected, wrong in [('RDNA4', 'RDNA3'), ('RDNA3', 'RDNA4')]:
        ref, other = observations[expected], observations[wrong]
        changed = sorted(k for k in ref.compiler if ref.compiler[k] != other.compiler[k])
        need(ref.app == other.app and changed == ['family'] and not fixture_fits(other, expected), ('shared ABI not discriminated', expected))
        print(f'K LOCAL REJECT expected={expected} supplied={wrong} shared_abi={a4} '
              f'compiler_fields={",".join(changed)}')
    rounded = str(int(float(a2)))
    need(rounded != a2, 'binary64 precision control')
    reject(src, 'rounded2', v2, f2, rounded)
    reject(src, 'abi2-on4', v4, f4, a2)
    reject(src, 'abi4-on2', v2, f2, a4)
    reject(src, 'family4-on2', v2, f4, a2)
    reject(src, 'family2-on4', v4, f2, a4)
    need(sha256(SOURCE.read_bytes()).hexdigest() == original == sha256(src.read_bytes()).hexdigest(),
         'source changed')
    print('K PASS offline identity and target controls only')


if __name__ == '__main__':
    main()
