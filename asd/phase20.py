"""V. Cold *source* selection, no game, no user paths and no registration."""
from dataclasses import asdict, replace
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

from compare import fingerprints, ids, rows
from experiment import TARGETS, lab, soc
from phase2 import checked
from phase11 import BASE, check_desc, field
from u_fixture import make, table
from u_library import check, digest
from v_consumer import GUID
from v_source import Release, Source, EXE, BUILD, DB, CACHE, LIB, SIDECARS, stamp


def original(name):
    path = Path(name+'.sodb')
    for ext in ('-wal', '-journal'):
        side = Path(str(path)+ext)
        check(not side.exists() or side.stat().st_size == 0, 'V uncheckpointed fixture')
    return path.read_bytes()


def payload(path, count):
    all_keys = {k for k, in rows(path, 'SELECT key FROM keys')}
    links = rows(path, 'SELECT k.key,v.type,v.value FROM keys k JOIN vals v ON v.keyid=k.keyid')
    result = {(k,t):digest(v) for k,t,v in links if v}
    check(len(result) == len(links) == 2*count and len(all_keys) == count and
          {k for k, t in result} == all_keys, 'V result count')
    return all_keys, result


def enc(x):
    if isinstance(x, bytes):
        return x.hex()
    if isinstance(x, frozenset):
        return sorted(b.hex() for b in x)
    raise TypeError(type(x))


def run_case(label, root, fixture, release, owner, expected, reference=None):
    base = root/'input'
    work = root/'work'
    base.mkdir()
    work.mkdir()
    try:
        for rel, blob in fixture.items():
            file = base/rel
            file.parent.mkdir(parents=True, exist_ok=True)
            file.write_bytes(blob)
        if label == 'hardlink':
            os.link(base/DB, base/'extra-link')
        def snapshot():
            # Decoy placeholders are never opened, even by this test harness.
            return {p.relative_to(base).as_posix(): (stamp(p.stat()),
                    digest(p.read_bytes()) if p.is_file() and
                    p.relative_to(base).as_posix() in (EXE,BUILD,DB,CACHE,LIB) else None)
                    for p in base.rglob('*')}

        before = snapshot()
        control = json.dumps({'release':asdict(release) if release else None, 'ownership':owner},
                             sort_keys=True,default=enc).encode('ascii')
        print(f'V CASE {label} files={len(fixture)} ownership={owner} control={digest(control).hex()}')
        result = subprocess.run([sys.executable, '-I', '-B', '-u',
                                  str(Path(__file__).resolve().with_name('v_consumer.py'))],
                                input=control, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=120)
        output = result.stdout.decode('utf-8', errors='replace')
        print(output.rstrip())
        check(result.returncode == 0 and before == snapshot(), ('V process or source changed', label))
        check('WARP name=' not in output and 'd3dconfig.exe' not in output and
              'enable-pso-db' not in output and 'v-session\\input' not in output, 'V source/SDK isolation')
        products = sorted(p.name for p in work.glob('*.psdb'))
        if reference is None:
            check('V BLOCK '+expected in output.splitlines() and not products and
                  'V BUILD' not in output and ' compile --plugin' not in output, ('V rejection', label))
            print(f'V VERIFIED {label} blocked={expected} compiles=0 unchanged=1')
            return
        route, g, c = expected
        check(f'V DONE {route} {g} {c}' in output.splitlines() and
              f'V SDK graphics={g} compute={c}' in output.splitlines(), ('V scope', label))
        check(products == sorted(f'output-{t}.psdb' for t in TARGETS), 'V target count')
        if route == 'sodb':
            check('u-import' not in output and 'u-roots' not in output, 'V unnecessary rebuild')
        else:
            check('u-import' in output and 'u-roots' in output, 'V missing rebuild')
        for target in TARGETS:
            stem = str(work/f'input-{target}')
            check(ids(stem) == ids(reference) and fingerprints(stem) == fingerprints(reference),
                  'V same-path SODB mismatch')
            current = payload(work/f'output-{target}.psdb', g+c)
            previous = payload(f'{reference}-{target}.psdb', g+c)
            check(current == previous, ('V compiled mismatch', label, target))
            print(f'V MATCH {label} {target} sodb={g+c} keys={len(current[0])} values={len(current[1])}')
        print(f'V VERIFIED {label} route={route} graphics={g} compute={c} compiles=3 unchanged=1')
    finally:
        # Both are owned scratch trees created exclusively by this call.
        import shutil
        shutil.rmtree(work)
        shutil.rmtree(base)


def twins():
    a,b = 'd-a-24','d-b-24'
    check(len(fingerprints(a)) == 16 and fingerprints(a) == fingerprints(b), 'V twin programs')
    check(len(ids(a)) == len(ids(b)) == 32 and not ids(a)&ids(b), 'V twin states')
    with tempfile.TemporaryDirectory(dir=Path.cwd()) as root:
        for name in (a,b):
            data = original(name)
            temp = Path(root)/(name+'.sodb')
            temp.write_bytes(data)
            info = checked(soc, 'get-identity', temp)
            check_desc(info, BASE)
            check(field(info, 'App ID').lower() == GUID, 'V twin identity')
            print(f'V TWIN {name} graphics=32 common_programs=16 common_states=0 '
                  f'bytes={len(data)} sha256={digest(data).hex()}')
    return original(a),original(b)


def main():
    check(os.environ.get('GITHUB_REF') == 'refs/heads/arastirma/asd' and
          os.environ.get('GITHUB_ACTIONS') == 'true' and
          Path.cwd() == Path(os.environ['RUNNER_TEMP'])/'asd', 'V isolated Windows lab only')
    print('V START')
    # Fixture publisher. No worker gets the seed, source files or expected
    # answers as arguments. Only profile metadata is sent over stdin.
    seed = int.from_bytes(digest(('U-v1-'+os.environ['GITHUB_RUN_ID']).encode())[:8], 'little')
    programs = {(i, stage): Path(f'shaders/e-{stage}{i}.bin').read_bytes()
                for i in range(16) for stage in ('vs', 'ps', 'cs')}
    profile, cache, entries, indices, _ = make(programs, seed)
    lib = table(entries)
    cropped = table([e for e in entries if (indices[e[0]], e[1]) not in ((1, 0), (5, 3))])
    cs = original('e-u-compute')
    full = original('e-u-all')
    a, b = twins()
    source = Source(digest(full), 64, 16)
    cs_only = Source(digest(cs), 0, 16, frozenset(digest(programs[i,'cs']) for i in range(16)))
    twin_a = Source(digest(a), 32, 0)
    root = Path.cwd()/'v-session'
    base = {EXE:lab.read_bytes(), BUILD:profile.build}
    release = Release(digest(base[EXE]), digest(base[BUILD]), (source,cs_only,twin_a), profile)
    print(f'V RELEASE executable={release.exe.hex()} revision={release.revision.hex()} '
          f'full={source.sha.hex()} compute={cs_only.sha.hex()}')
    loose = {LIB:lib, CACHE:cache}
    # Independent identities with identical program count are deliberate.
    foreign = original('p2-api')
    other = replace(release, ready=(Source(digest(foreign),64,64),))
    swapped = entries.copy()
    one,two = [i for i,e in enumerate(entries) if e[1] == 3][:2]
    for left,right in ((one,two),(two,one)):
        swapped[left] = (*entries[left][:2],entries[right][2])
    positives = [
        ('ready', {DB:full}, replace(release,loose=None), ('sodb',64,16), 'e-u-all'),
        ('loose', loose, replace(release,ready=()), ('loose',64,16), 'e-u-all'),
        ('incomplete', {LIB:cropped,CACHE:cache}, release, ('loose',56,16), 'e-u-missing'),
        ('no-cache', {LIB:lib}, release, ('loose',0,16), 'e-u-compute'),
        ('priority', {DB:full,LIB:b'',CACHE:b''}, release, ('sodb',64,16), 'e-u-all'),
        ('more-complete', {**loose,DB:cs}, release, ('loose',64,16), 'e-u-all'),
        ('compute-file', {DB:cs}, release, ('sodb',0,16), 'e-u-compute'),
        ('twin-a', {DB:a}, release, ('sodb',32,0), 'd-a-24')
    ]
    rejected = [
        ('untrusted', {DB:full}, None,'clear','no-profile'),
        ('owned', {DB:full}, release,'existing','already-managed'),
        ('unknown', {DB:full}, release,'unknown','registration-unknown'),
        ('new-binary', {DB:full,EXE:base[EXE]+b'!'}, release,'clear','executable'),
        ('new-content', {DB:full,BUILD:b'unrelated build'}, release,'clear','revision'),
        ('no-files', {}, release,'clear','no-verified-input'),
        ('containers', {'Paks/Fake.'+x:b'' for x in ('pak','utoc','ucas')},release,'clear','no-verified-input'),
        ('decoys', {'Saved/CollectedPSOs/Fake.rec.upipelinecache':cache, 'ASD/default.psdb':b'',
                    'Build/Fake.spc':b'', 'Build/Fake.shk':b'', 'Elsewhere/default.sodb':full},
                    release,'clear','no-verified-input'),
        ('cache-only', {CACHE:cache}, release,'clear','missing-library'),
        ('wrong-cache', {LIB:lib,CACHE:cache[:-1]}, release,'clear','loose-cache revision'),
        ('wrong-table', {LIB:table(swapped), CACHE:cache},release,'clear','loose-unapproved mapping'),
        ('empty', {DB:b''},release,'clear','input-size'),
        ('truncated', {DB:full[:-1]},release,'clear','unapproved-sodb'),
        ('hardlink', {DB:full},release,'clear','file'),
        ('twin-b', {DB:b,'ASD/untrusted.txt':digest(b).hex().encode('ascii')},
                   release,'clear','unapproved-sodb'),
        ('wrong-file-no-fallback', {**loose, DB:b},release,'clear','unapproved-sodb'),
        ('foreign-guid', {DB:foreign},other,'clear','app-guid'),
        ('false-counts', {DB:full},replace(release,ready=(replace(source,graphics=63,compute=17),)),
                         'clear','scope'),
        ('ambiguous', {DB:full},replace(release,ready=(source,source)), 'clear','unapproved-sodb')
    ]
    for name in SIDECARS:
        rejected.append((name.split('-')[-1], {DB:full,name:b'pending'}, release, 'clear','sidecar'))
    root.mkdir()
    try:
        for label, files, trusted, owner, reason in rejected:
            run_case(label, root, base|files, trusted, owner, reason)
        for label, files, trusted, expected, ref in positives:
            run_case(label, root, base|files, trusted, 'clear', expected, ref)
        check(not list(root.iterdir()), 'V cleanup')
    finally:
        root.rmdir()
    print(f'V PASS accepted={len(positives)} blocked={len(rejected)} unchanged={len(positives)+len(rejected)} '
          'no game, no registration, no WARP in V')


if __name__ == '__main__':
    main()
