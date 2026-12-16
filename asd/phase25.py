"""AB. Program-only inputs under fixed MiniEngine profile hypotheses, then WARP."""
from hashlib import sha1
from pathlib import Path
from struct import unpack_from
import re
import time

from ab_plan import plans, roots, select
from compare import fingerprints, rows
from experiment import config, lab, TARGETS
from f_select import require
from o_select import packet
from phase2 import checked, recording
from phase4 import compile_db
from phase6 import measure
from phase19 import seal
from u_library import digest
import ab_gsource
import ab_source
import ab_strip
import ab_plan
import phase26
import phase27

EXE = Path('z-tools/lab.exe').resolve()


def candidate(blobs):
    compute, links, skipped = select(blobs)
    require((len(compute), len(links), skipped) == (20, 4, 0), 'AB stage counts')
    require(select(blobs[::-1]) == (compute, links, skipped), 'AB order')
    pool = roots(compute, links)
    require(len(pool) == 5, 'AB unique roots')
    print(f'AB SELECT blobs={len(blobs)} cs={len(compute)} pairs={len(links)} '
          f'alpha={sum(p.alpha for v,p in links)} roots={len(pool)} reversed=ok')
    inp, dest = Path('ab-input.rs'), Path('ab-alt.rs')
    require(not dest.exists(), 'AB stale alternate')
    with inp.open('xb') as f:
        f.write(pool[links[0][1].root])
    try:
        require('device=0' in checked(EXE, 'ab-alt'), 'AB alternate')
        alternate = dest.read_bytes()
    finally:
        inp.unlink()
        dest.unlink(missing_ok=True)
    print('AB ROOT embedded', digest(pool[links[0][1].root]).hex(), 'alternate', digest(alternate).hex())
    return plans(compute, links, pool, alternate), {s.data for pair in links for s in pair}, alternate


def negatives(blobs):
    for seq in ((blobs[0],)*2, (blobs[0][:-1],), (blobs[0]+b'0',), (), blobs*4):
        try:
            select(seq)
        except ValueError:
            continue
        raise ValueError('AB malformed input accepted')
    old = tuple(p.read_bytes() for p in Path('z-sample').glob('*.bin'))
    require(len(old) == 13 and select(old) == ([], [], 13), 'AB external signature')
    stripped = ab_strip.strip(blobs)
    require(select(stripped) == ([], [], 25), 'AB stripped selection')
    require(select(stripped+blobs) == (*select(blobs)[:2], 25), 'AB mixed input')
    vertex, pixels = (tuple(b for b in blobs if ab_plan.inspect(b).kind == kind) for kind in (1,0))
    require(select(vertex) == ([],[],1) and select(pixels) == ([],[],4), 'AB unused inventory')
    print('AB NEGATIVE malformed=5/5 external=13/13 stripped=25/25 mixed=ok unused=5/5')


def build(name, items, programs):
    start = time.perf_counter()
    n = len(items)
    require(len(set(body for _,body in items)) == n, 'AB duplicate state')
    batch = packet([raw for raw,_ in items])
    path = Path(name+'.batch')
    with path.open('xb') as f:
        f.write(batch)
    try:
        result = checked(lab, 'u-import', path, name+'.sodb')
        require(f'D IMPORT count={n}' in result and result.count('roundtrip=ok') == n,
                'AB write roundtrip')
    finally:
        path.unlink(missing_ok=True)
    elapsed = time.perf_counter()-start
    compile_db(name, n)
    require(fingerprints(name) == set(map(digest, programs)), 'AB stored shader set')
    print(f'AB BUILD name={name} rows={n} programs={len(programs)} batch={len(batch)} '
          f'sha256={digest(batch).hex()} writer_s={elapsed:.4f} with_validation_s={time.perf_counter()-start:.4f}')
    return measure(name, False)


def indices(route):
    if route >= 6:
        return list(range(20,24))
    return [i for i in range(24) if route == 0 or (i+1) & (1 << (route-1))]


def observe(route, inputs):
    name = 'ab-ref'+str(route)
    path, raw = Path(name+'.sodb').resolve(), Path('ab-reference.raw')
    require(not path.exists() and not raw.exists(), 'AB stale WARP output')
    with recording(path):
        out = checked(EXE, 'ab', route)
    order = indices(route)
    require([int(i) for i in re.findall(r'AB WARP index=(\d+) created=1', out)] == order, 'AB WARP')
    data = raw.read_bytes()
    raw.unlink()
    pos, states = 0, {}
    for i in order:
        size, = unpack_from('<I', data, pos)
        pos += 4
        body = data[pos:pos+size]
        pos += size
        shaders = [i] if i < 20 else [20,i+1]
        codes = b''.join(sha1(inputs[k][1]).digest() for k in shaders)
        require(size == len(body) == (48 if i < 20 else 616) and body[20:20+len(codes)] == codes,
                'AB WARP program or size')
        if route != 6:
            require(body[:20] == sha1(inputs[shaders[0]][2]).digest(), 'AB WARP root')
        states[i] = body
    require(pos == len(data) and len(set(states.values())) == len(order), 'AB WARP witness')
    compile_db(name, len(order)+2, True)
    return states, measure(name, True)


def associations(name, target, items):
    rows_ = rows(f'{name}-{target}.psdb', '''
        SELECT a.key,a.version,k.key FROM groups g JOIN groupkeys a ON a.keyid=g.groupkeyid
        JOIN keys k ON k.keyid=g.valuekeyid''')
    keys = {(a,v):k for a,v,k in rows_}
    require(len(rows_) == len(keys) == len(items), 'AB group count')
    return {body: keys[((b'C' if len(body)==48 else b'P')+str(i).encode(), 1)]
            for i,(_,body) in enumerate(items)}


def validate(proposals, built, refs):
    original = refs[0][0]
    for route in range(1,6):
        require(refs[route][0] == {i:original[i] for i in indices(route)}, 'AB WARP partition')
    for name, items in proposals.items():
        # Exact native descriptors, including the serialized root token.
        raw = {b for _,b in items}
        scores = [len(raw & set(refs[r][0].values())) for r in (0,6,7,8)]
        print(f'AB EXACT {name} embedded={scores[0]}/24 runtime_root={scores[1]}/4 '
              f'blend_off={scores[2]}/4 srgb={scores[3]}/4')
        if name == 'ac-dual':
            require(scores == [24,4,4,4], 'AC dual profile')
        elif name == 'ab-v1':
            require(scores == [0,4,0,0], 'AB alternate signature profile')
        else:
            require(scores[0] == 24 and scores[1] == 0 and scores[2] == (2 if name=='ab-auto' else 4)
                    and scores[3] == 0, 'AB hypothesis test')
    for target in TARGETS:
        full, payload = refs[0][1][target]
        require(len(full) == 24, 'AB alias in positive reference')
        lookup = {}
        for key in full:
            code = sum(1 << bit for bit in range(5) if key in refs[bit+1][1][target][0])
            require(1 <= code <= 24 and code-1 not in lookup, 'AB partition code')
            lookup[code-1] = key
        for route in range(1,6):
            want = {lookup[i] for i in indices(route)}
            require(refs[route][1][target] == (want, {p for p in payload if p[0] in want}),
                    'AB partition key or value mismatch')
        for name, items in proposals.items():
            keys, vals = built[name][target]
            links = associations(name, target, items)
            require(set(links.values()) == keys, 'AB unlinked key')
            if name != 'ab-v1':
                require(all(links[original[i]] == lookup[i] for i in original), 'AB group mapping')
                require((keys, vals) == (full, payload) if name=='ab-auto'
                        else (keys >= full and vals >= payload), 'AB primary content')
                print(f'AB MAPPED {name} {target} compute=20/20 graphics=4/4 '
                      f'groups={len(links)} keys={len(keys)} values={len(vals)}')
            else:
                require((keys, vals) == refs[6][1][target], 'AB alternate content')
            for r, label in ((6, 'runtime_root'), (7, 'blend_off'), (8, 'srgb')):
                want, expected = refs[r][1][target]
                print(f'AB CONTROL {name} {target} {label} keys={len(keys & want)}/{len(want)} '
                      f'values={len(vals & expected)}/{len(expected)}')
                if name == 'ab-wide' and r == 7:
                    require(keys >= want and vals >= expected, 'AB wide blend coverage')


def main():
    inputs = ab_source.prepare()+ab_gsource.prepare()
    blobs = tuple(sorted((b for _,b,_ in inputs), key=lambda b:digest(b'order'+b)))
    proposals, graphics, graphics_root = candidate(blobs)
    negatives(blobs)
    built = {k:build(k, items, graphics if k=='ab-v1' else blobs) for k, items in proposals.items()}
    locked = seal(list(built))
    print('AB SEALED', locked)
    # Only now expose the independent source order and original root files to WARP.
    folder = ab_source.init_folder('ab-oracle')
    for i, (label, data, root) in enumerate(inputs):
        (folder/f'{i}.bin').write_bytes(data)
        (folder/f'{i}.rs').write_bytes(root)
        print('AB ORACLE', i, label)
    refs = [observe(route, inputs) for route in range(9)]
    validate(proposals, built, refs)
    phase26.compare(EXE, inputs, proposals, built, refs, associations)
    phase26.implicit(EXE, refs)
    require('<no apps>' in checked(config, 'apps'), 'AB cleanup')
    report = checked(EXE, 'ab', 9)
    m = re.search(r'AB IMPLICIT created=(\d+) failed=(\d+)', report)
    require(m and sum(map(int,m.groups())) == 24 and report.count('AB IMPLICIT index=') == 24
            and not Path('ab-reference.raw').exists(), 'AB implicit probe')
    phase27.main(EXE, inputs, graphics_root, build, associations, *refs[0])
    require(locked == seal(list(built)), 'AB seal changed')
    print('AC PASS matrix=48 partitions=6 budget=52 sealed=1 cleanup=1')
    print('AB PASS sealed=1 cleanup=1 native_replay=1 game=0 hardware=0 timing_claim=0')


if __name__ == '__main__':
    main()
