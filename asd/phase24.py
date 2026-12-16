"""AA. Compile before the new references, then verify one PSDB per target and WARP pixels."""
from collections import Counter
from hashlib import sha1, sha256
from pathlib import Path
from struct import pack_into, unpack_from
import os
import shutil
import time

from compare import ids, rows
from experiment import config, lab, TARGETS, run
from f_select import require
from o_select import packet
from phase2 import checked, recording
from phase4 import compile_db
from phase6 import measure
from phase19 import seal
from phase23 import record, source_reference
import aa_profile
import z_select
import z_source


# Only mode 0 comes from the Microsoft renderer. Other modes are controlled variations.
MODES = tuple((fmt, count) for count in (1, 4) for fmt in (28, 10, 24, 87))
LIMITS = (2, 4, 8)
EXE = Path('z-tools/lab.exe').resolve()


def variant(pair, root, settings):
    fmt, samples = settings
    raw, body = record(*pair, root, 28)
    item = bytearray(body)
    require(len(item) in (685, 688) and unpack_from('<I', item, 480)[0] == 0 and
            unpack_from('<I', item, len(item)-52)[0] == 28 and
            unpack_from('<I', item, len(item)-16)[0] == 1, 'AA record shape')
    pack_into('<I', item, 480, int(samples == 4))  # RasterizerState.MultisampleEnable
    pack_into('<I', item, len(item)-52, fmt)
    pack_into('<I', item, len(item)-16, samples)
    return raw[:-len(body)] + bytes(item), bytes(item)


def plan(blobs, root, sources):
    verified = aa_profile.verify(blobs, root, sources)
    links = z_select.choose(verified)
    require(len(links) == 11 and len({(v,p) for v,p,_ in links}) == 11, 'AA links')
    items = [variant(pair, root, mode) for mode in MODES for pair in links]
    require(len({b for _,b in items}) == 88, 'AA duplicate')
    return links, items


def fields(name):
    # This projection is checked in addition to the complete raw witness.
    baseline = ids('f-empty')
    values = rows(name+'.sodb', '''
        SELECT p.Key,p.ByteCode_VS,p.ByteCode_PS,p.InputLayout,f.RTFormat0,
               p.SampleDesc_Count,p.SampleDesc_Quality,p.PrimitiveTopology,p.SampleMask
          FROM pipeline_states p JOIN render_target_formats f ON f.Key=p.RenderTargetFormats
         WHERE f.NumRenderTargets=1 AND p.ByteCode_VS IS NOT NULL AND p.ByteCode_PS IS NOT NULL''')
    return {row[1:] for row in values if row[0] not in baseline}


def build(name, items):
    start = time.perf_counter()
    n = len(items)
    path = Path(name+'.batch')
    binary = packet([raw for raw, _ in items])
    with path.open('xb') as f:
        f.write(binary)
    try:
        result = checked(lab, 'd-import', path, name+'.sodb')
        require(f'D IMPORT count={n}' in result and result.count('roundtrip=ok') == n, 'AA import')
    finally:
        path.unlink(missing_ok=True)
    written = time.perf_counter()-start
    compile_db(name, n)
    require(len(fields(name)) == n, 'AA stored state count')
    print(f'AA BUILD name={name} rows={n} batch={len(binary)} sha256={sha256(binary).hexdigest()} '
          f'writer_s={written:.4f} with_validation_s={time.perf_counter()-start:.4f}')
    return measure(name, False)


def schedule(route):
    if route <= 8:
        return [(route, i) for i in range(11)]
    return [(m,i) for m in range(8) for i in range(11) if (i+1) & (1 << (route-9))]


def observe(route, ref):
    name = 'aa-ref'+str(route)
    db = Path(name+'.sodb').resolve()
    raw = Path('z-reference.raw')
    require(not db.exists() and not raw.exists(), 'AA stale output')
    with recording(db):
        output = checked(EXE, 'aa', route)
    trial = schedule(route)
    n = len(trial)
    require(output.count('Z WARP effect=') == n, 'AA incomplete WARP reference')
    data = raw.read_bytes()
    raw.unlink()
    pos, cells = 0, {}
    for mode, i in trial:
        vs, ps, layout = ref[i]
        width, = unpack_from('<I', data, pos)
        pos += 4
        body = data[pos:pos+width]
        pos += width
        require(width == (688 if layout else 685) and len(body) == width and
                body[20:60] == sha1(vs).digest()+sha1(ps).digest(), 'AA native pair')
        fmt, samples = MODES[mode] if mode < 8 else (29, 1)
        require(unpack_from('<I', body, width-52)[0] == fmt and
                unpack_from('<I', body, width-16)[0] == samples, 'AA native setting')
        cells[mode,i] = body
    require(pos == len(data) and len(set(cells.values())) == n, 'AA native records')
    compile_db(name, n+2, True)
    actual = measure(name, True)
    require(len(fields(name)) == n, 'AA captured state count')
    counts = {}
    for t, (keys, _) in actual.items():
        groups = rows(f'{name}-{t}.psdb',
                      'SELECT k.key FROM groups g JOIN keys k ON k.keyid=g.valuekeyid')
        counts[t] = Counter(k for k, in groups if k in keys)
        require(len(groups) == n+2 and sum(counts[t].values()) == n and set(counts[t]) == keys,
                'AA WARP groups')
    return cells, actual, counts


def decode(refs, target):
    # The effect numbers 1..11 are four-bit codes. For every key demand that
    # all its occurrences go to the same effect, including when modes alias.
    mult = sum((refs[m][2][target] for m in range(8)), Counter())
    codes = {}
    for key, total in mult.items():
        code = 0
        for bit in range(4):
            count = refs[9+bit][2][target][key]
            require(count in (0, total), 'AA effect alias')
            if count:
                code |= 1 << bit
        require(1 <= code <= 11, 'AA effect code')
        codes[key] = code-1
    expected = {}
    for mode in range(8):
        keys, values = refs[mode][1][target]
        require(len(keys) == 11 and {codes[k] for k in keys} == set(range(11)), 'AA effect domain')
        for key in keys:
            expected[mode,codes[key]] = key
    for bit in range(4):
        keys, values = refs[9+bit][1][target]
        wanted = {expected[k] for k in schedule(9+bit)}
        payload = {row for m in range(8) for row in refs[m][1][target][1] if row[0] in wanted}
        require(keys == wanted and payload == values, 'AA partition values')
    return expected


def compare_sets(refs, built, items, slots):
    observed = {k:b for m in range(8) for k,b in refs[m][0].items()}
    require(len(observed) == 88 and all(observed[m,i] == items[m*11+slots[i]][1]
            for m,i in observed), 'AA exact state identity')
    for bit in range(4):
        require(all(observed[k] == b for k,b in refs[9+bit][0].items()), 'AA partition witness')
    for t in TARGETS:
        expected = decode(refs, t)
        for size, measurements in built.items():
            name = f'aa-{size}'
            keys, values = measurements[t]
            wanted = {expected[m,i] for m in range(size) for i in range(11)}
            payload = {row for m in range(size) for row in refs[m][1][t][1]}
            require((keys, values) == (wanted, payload), 'AA AMD output set')
            # This pinned compiler exposes the input group's bytes and version.
            data = rows(f'{name}-{t}.psdb', '''
                  SELECT a.key,a.version,k.key FROM groups g JOIN groupkeys a ON a.keyid=g.groupkeyid
                  JOIN keys k ON k.keyid=g.valuekeyid''')
            links = {(f'P{11*m+slots[i]}'.encode('ascii'),1,expected[m,i])
                     for m in range(size) for i in range(11)}
            print(f'AA GROUPS {name} {t} total={len(data)} matched={len(set(data)&links)}')
            require(len(data) == len(links) and set(data) == links, 'AA group association')
            print(f'AA MATCH {name} {t} raw={size*11}/88 groups={len(links)} '
                  f'keys={len(keys)} aliases={len(links)-len(keys)} values={len(values)}')
        unseen, values = refs[8][1][t]
        keys, payload = built[8][t]
        print(f'AA OUTSIDE srgb {t} raw=0/11 keys={len(unseen & keys)}/11 '
              f'values={len(values & payload)}/22')
    for size in LIMITS:
        active = {b for _, b in items[:size*11]}
        stored = fields('aa-'+str(size))
        require(stored == set().union(*(fields(f'aa-ref{m}') for m in range(size))),
                'AA stored mode union')
        for m in range(9):
            n = 11 if m < size else 0
            require(len(active & set(refs[m][0].values())) == n and
                    len(stored & fields('aa-ref'+str(m))) == n, 'AA uncovered case')
    print('AA SCOPE modes=8 pairs=11 full=88/88 excluded_srgb=0/11 per_descriptor_verified=1')


def draw(slots):
    # Never present a PSDB as a rendering input. WARP reads only a copy of the SODB.
    with Path('aa-slots.txt').open('x', encoding='ascii') as f:
        f.write(' '.join(map(str, slots)))
    shutil.copyfile('aa-8.sodb', 'aa-images.sodb')
    path = Path('aa-images.bin')
    require(not path.exists(), 'AA stale pixels')
    first = render(13, path)
    second = render(14, path)
    for m in range(8):
        combined = list(zip(first[m], second[m]))
        require(len(set(combined)) == 11, 'AA unresolved visual ambiguity')
        print(f'AA DISTINCT mode={m} two_scenes=11/11')
    # If the first scene aliases two post-processing effects, target exactly
    # that pair. Otherwise use Blit and Invert. Both share a vertex layout.
    pair = next(((i,j) for i in range(1,11) for j in range(i+1,11)
                 if first[0][i] == first[0][j]), (2,3))
    i,j = pair
    require(second[0][i] != second[0][j], 'AA unsuitable negative pair')
    wrong = slots.copy()
    wrong[i], wrong[j] = wrong[j], wrong[i]
    mapping = Path('aa-slots.txt')
    try:
        mapping.write_text(' '.join(map(str, wrong)), encoding='ascii')
        rc, out, _ = run(EXE, 'aa', '14')
        require(rc == 1 and f'AA mismatch mode=0 effect={i} slot={wrong[i]}' in out and
                'AA readback mismatch' in out and 'AA DRAW pairs=' not in out, 'AA wrong swap outcome')
    finally:
        mapping.write_text(' '.join(map(str, slots)), encoding='ascii')
        path.unlink(missing_ok=True)
    print(f'AA SWAP effects={i},{j} first_same={int(first[0][i]==first[0][j])} '
          'second_different=1 rejected_at_first_changed_draw=1 restored=1')


def render(scene, path):
    result = checked(EXE, 'aa', scene)
    all_hashes = []
    require('AA DRAW pairs=88 calls=176 mismatch=0' in result, 'AA missing draws')
    data = path.read_bytes()
    path.unlink()
    digest = sha256()
    pos = 0
    for m, (fmt, count) in enumerate(MODES):
        size = 4096*(8 if fmt == 10 else 4)
        images = []
        for i in range(11):
            original = data[pos:pos+size]
            copy = data[pos+size:pos+size*2]
            require(len(copy) == size and original == copy, 'AA pixel difference')
            images.append(sha256(original).digest())
            digest.update(original)
            pos += size*2
        require(images[2] != images[3] and len(set(images)) >= 5, 'AA image negative control')
        all_hashes.append(images)
        equal = [(i,j) for i in range(11) for j in range(i+1,11) if images[i]==images[j]]
        print(f'AA PIXELS scene={scene} mode={m} fmt={fmt} samples={count} same=11/11 '
              f'unique={len(set(images))} equal={equal} blit_vs_invert=different')
    require(pos == len(data), 'AA excess image bytes')
    print(f'AA READBACK scene={scene} dimensions=64x64 pairs=88 pixels={4096*88} '
          f'compared_bytes={pos//2} sha256={digest.hexdigest()}')
    return all_hashes


def main():
    require(os.name == 'nt' and os.environ.get('GITHUB_REF') == 'refs/heads/arastirma/asd'
            and os.environ.get('GITHUB_ACTIONS') == 'true' and
            Path.cwd() == Path(os.environ['RUNNER_TEMP'])/'asd', 'AA CI only')
    folder = Path('z-sample')
    inputs = {name:(folder/name).read_bytes() for name in z_source.FILES}
    root = Path('z.rs').read_bytes()
    blobs = tuple(p.read_bytes() for p in folder.glob('*.bin'))
    negative = aa_profile.controls(blobs, root, inputs)
    links, items = plan(blobs, root, inputs)
    require(negative == 42 and plan(blobs[::-1], root, inputs) == (links,items), 'AA controls')
    print('AA PROFILE sources=19 blobs=13 roots=1 negatives=42 reordered=ok')
    built = {n:build('aa-'+str(n), items[:n*11]) for n in LIMITS}
    names = ['aa-'+str(n) for n in LIMITS]
    locked = seal(names)
    print('AA SEALED', locked)
    ref = source_reference(folder)
    require(set(ref) == set(links), 'AA source inventory')
    slots = [links.index(pair) for pair in ref]
    # The Z run left one original witness in the same workspace. Keep it under its own name.
    Path('z-reference.raw').rename('z-only.raw')
    refs = [observe(i, ref) for i in range(13)]
    compare_sets(refs, built, items, slots)
    require('<no apps>' in checked(config,'apps'), 'AA capture cleanup')
    draw(slots)
    require(locked == seal(names), 'AA changed plan')
    print('AA PASS paired WARP pixels, SDK rows and offline AMD outputs. No hardware hit or timing.')


if __name__ == '__main__':
    main()
