"""Y. Transfer synthetic U states by exact shader content, then score against W0 V.

The fixed fixtures are public. This is a withheld-input regression, not a blind
prediction. No registration, game data or output outside ephemeral CI scratch.
"""
from contextlib import chdir
from dataclasses import replace
from hashlib import sha1
from pathlib import Path
from random import Random
from struct import pack, unpack_from
from tempfile import TemporaryDirectory

from compare import ids
from experiment import TARGETS, lab, plugin, run, soc
from phase2 import checked
from phase4 import stored
from phase19 import reflected
from phase20 import payload
from u_fixture import table
from u_library import Profile, check, digest, emit, read_library, resolve
from ue28 import parse
from v_consumer import check_output, scope
from w_baseline import CACHE, PINS, ROOT, guard, input_files, pinned


def current():
    # Only the first 48 token draws in u_fixture.make. The permutation is the
    # historical shader table order (index = 3*shader + stage slot). Never
    # call make('v') or draw a V graphics state during candidate generation.
    v = PINS['v']
    rng = Random(int(v['seed']))
    order = bytes.fromhex('1918262714290b051b111a030d1e222e16282b12040e232c'
                          '1f0025022a01242f200617082d0f070c1509131c21100a1d')
    entries = []
    for i in range(16):
        for f, stage in ((0, 'vs'), (3, 'ps'), (5, 'cs')):
            name = stage+str(i)
            blob = (ROOT/f'shaders/e-{name}.bin').read_bytes()
            check(digest(blob).hex() == PINS['shaders'][name], 'Y changed shader')
            entries.append((sha1(rng.randbytes(32)).digest(), f, blob))
    entries = [entries[i] for i in order]
    inventory = [(k, f, digest(blob)) for k, f, blob in entries]
    cue = digest(b''.join(k+bytes([f])+h for k,f,h in inventory))
    check(cue.hex() == v['cue'] and digest(table(entries)).hex() == v['lib'], 'Y V library')
    return Profile(bytes.fromhex(v['build']), b'', tuple(sorted(inventory)), 24), entries


def transfer(old, cache, new, library):
    base = resolve(new, new.build, [library], None)
    check(not base.draws and digest(cache) == old.cache, 'Y cache provenance')
    source = {k: (f, h) for k, f, h in old.inventory}
    lookup = {(f, digest(blob)): (k, blob) for k, (f, blob) in read_library(library).items()}
    check(len(source) == len(set(source.values())) == len(old.inventory), 'Y old ambiguity')
    draws, excluded = [], []
    for row in parse(cache):
        vs, ps = source[row.vs], source[row.ps]
        check((vs[0], ps[0]) == (0, 3), 'Y stage')
        if vs not in lookup or ps not in lookup:
            excluded.append('unmatched')
        elif row.depth and not (old.depth == new.depth == 24):
            excluded.append('depth')
        else:
            (vk, vb), (pk, pb) = lookup[vs], lookup[ps]
            draws.append((replace(row, vs=vk, ps=pk), vb, pb, 45 if row.depth else 0))
    check(len({(r.vs,r.ps,r.perm) for r,*_ in draws}) == len(draws) <= 64, 'Y duplicate or budget')
    return replace(base, draws=tuple(sorted(draws, key=lambda d: (d[0].vs,d[0].ps,d[0].perm))),
                   excluded=tuple(excluded))


def candidate():
    old, cache = pinned('u'), input_files('u')[CACHE]
    new, entries = current()
    check(not {k for k,_,_ in old.inventory} & {k for k,_,_ in new.inventory}, 'Y reused ID')
    lib = table(entries)
    plan = transfer(old, cache, new, lib)
    check(len(plan.compute) == 16 and len(plan.draws) == 64 and not plan.excluded, 'Y transfer')
    check(transfer(old, cache, new, table(entries[::-1])) == plan, 'Y order')
    a,b = [r for r in entries if r[1] == 0][:2]
    partial = transfer(old, cache, new, table([r for r in entries if r not in (a,b)]))
    check(len(partial.draws) == 56 and partial.excluded == ('unmatched',)*8, 'Y absent')
    check(len(transfer(old, cache, replace(new,depth=32), lib).draws) == 32, 'Y depth')
    changed = table([(a[0],0,b[2]), b])
    duplicate = replace(new, inventory=((a[0],0,digest(b[2])),(b[0],0,digest(b[2]))))
    for profile, reason in ((new, 'unapproved mapping'), (duplicate, 'ambiguous payload')):
        try:
            transfer(old, cache, profile, changed)
        except ValueError as exc:
            check(str(exc) == reason, 'Y rejection')
        else:
            raise ValueError('Y accepted '+reason)
    print('Y SOURCE U_states=64 V_programs=48 shared_ids=0 V_cache_input=0 compute=16 graphics=64')
    print('Y CONTROLS order=ok missing_two_vs_excluded=8 changed_depth_excluded=32 swap=blocked duplicate=blocked')
    return plan


def compile_plan(home, plan):
    plugins = {t: plugin(v) for t,(v,_,_) in TARGETS.items()}
    home.mkdir()
    with chdir(home):
        g,c = len(plan.draws),len(plan.compute)
        Path('input.batch').write_bytes(emit(plan, reflected(plan)))
        status = checked(lab, 'u-import', 'input.batch', 'derived.sodb')
        check(status.count('roundtrip=ok') == g+c and f'D IMPORT count={g+c}' in status, 'Y import')
        checked(soc, 'checkpoint-db', 'derived.sodb')
        wal = Path('derived.sodb-wal')
        check(not wal.exists() or not wal.stat().st_size, 'Y active WAL')
        data = Path('derived.sodb').read_bytes()
        count = scope(data,g,c)
        for tag, (_,family,abi) in TARGETS.items():
            src, dst = Path(f'input-{tag}.sodb'), Path(f'output-{tag}.psdb')
            src.write_bytes(data)
            rc, log, seconds = run(soc, 'compile', '--plugin', plugins[tag], '--adapter-family',
                                   family, '--abi', abi, src, dst)
            check(not rc and f'Create PSO: {count} (0 failed)' in log, 'Y compile')
            check_output(dst,tag,count)
            print(f'Y BUILD {tag} inputs={count} bytes={dst.stat().st_size} seconds={seconds:.4f}')


def raw(home):
    batch = (home/'input.batch').read_bytes()
    check(unpack_from('<I',batch) == (80,), 'Y batch size')
    pos, bodies = 4, set()
    for i in range(80):
        size, = unpack_from('<I',batch,pos)
        pos += 4+size
        if i >= 16:
            check(batch[pos-769:pos-764] == pack('<cI',b'G',764), 'Y framing')
            bodies.add(batch[pos-764:pos])
    check(pos == len(batch) and len(bodies) == 64, 'Y raw')
    return bodies


def compare(home, cs):
    u, v = ROOT/'w-u', ROOT/'w-v'
    counts = {}
    for label,get,n in (('raw',raw,64), ('stored',lambda p:stored(str(p/'derived')),64),
                        ('sodb',lambda p:ids(str(p/'derived')),80)):
        actual, reference = get(home), get(v)
        check(len(actual) == len(reference) == n, 'Y '+label)
        if label != 'sodb':
            check(actual == get(u), 'Y source '+label)
        counts[label] = len(actual & reference)
    hits = counts['raw']
    print(f'Y OVERLAP raw={hits}/64 stored={counts["stored"]}/64 sodb={counts["sodb"]}/80 '
          f'extra_graphics={64-hits} missing_graphics={64-hits}')
    check(hits == counts['stored'], 'Y state disagreement')
    for tag in TARGETS:
        name = f'output-{tag}.psdb'
        keys, vals = payload(home/name,80)
        check((keys, vals) == payload(u/name,80), 'Y source mismatch')
        ref, rvals = payload(v/name,80)
        ck, cv = payload(cs/name,16)
        check(ck <= keys & ref and cv.items() <= vals.items() & rvals.items(), 'Y compute')
        common = len((keys & ref)-ck)
        matched = len((vals.items() & rvals.items())-cv.items())
        print(f'Y AMD {tag} graphics_keys={common}/64 graphics_values={matched}/128 compute_keys=16/16 '
              f'compute_values=32/32 total_keys={common+16}/80 total_values={matched+32}/160')
        check(common == hits and matched == 2*common, 'Y AMD disagreement')


def main():
    guard()
    plan = candidate()
    with TemporaryDirectory(dir=ROOT) as tmp:
        home, cs = Path(tmp)/'transfer', Path(tmp)/'compute'
        compile_plan(home, plan)
        compile_plan(cs, replace(plan,draws=()))
        def seal():
            return digest(b''.join(digest((p/name).read_bytes()) for p in (home,cs)
                                   for name in ['input.batch','derived.sodb']+
                                   [f'output-{t}.psdb' for t in TARGETS])).hex()
        locked = seal()
        print('Y SEALED', locked, flush=True)
        compare(home, cs)
        check(locked == seal(), 'Y candidate changed')
    print('Y PASS fixed synthetic U/V only, no registration or runtime measurement')


if __name__ == '__main__':
    main()
