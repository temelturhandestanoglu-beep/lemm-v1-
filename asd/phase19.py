"""U: synthetic v2 table + separate v28 -> reflection -> mixed C/G -> one SODB."""
from collections import Counter
from dataclasses import replace
from pathlib import Path
from struct import pack, unpack_from
import os

from compare import fingerprints, ids, keys
from experiment import config, lab, TARGETS, inventory
from packages import kits
from phase2 import checked, recording
from phase4 import compile_db, stored, values
from u_library import check, digest, emit, resolve
from u_fixture import controls, make, table
import u_check


def reflected(plan):
    pairs = plan.roots()
    packet = bytearray(pack('<I', len(pairs)))
    for stages in pairs:
        packet.extend(pack('<I', len(stages)))
        for b in stages:
            packet.extend(pack('<I', len(b)))
            packet.extend(b)
    src, dest = Path('u-reflect.in'), Path('u-reflect.out')
    check(not dest.exists() and len(packet) <= 16777216, 'reflection request')
    with src.open('xb') as f:
        f.write(packet)
    try:
        dll = (kits()[0].parent/'dxcompiler.dll').resolve(strict=True)
        output = checked(lab, 'u-roots', dll)
        check(f'U ROOTS count={len(pairs)}' in output, 'root count')
        data = dest.read_bytes()
    finally:
        src.unlink()
        dest.unlink(missing_ok=True)
    result = {}
    pos = 0
    for stages in pairs:
        length, = unpack_from('<I', data, pos)
        pos += 4
        check(0 < length <= len(data)-pos, 'root length')
        result[stages] = data[pos:pos+length]
        pos += length
    check(pos == len(data), 'trailing roots')
    return result


def publish_candidate(label, plan):
    # No oracle IDs or original shader paths available to the converter.
    root_map = reflected(plan)
    batch = emit(plan, root_map)
    name = 'e-u-'+label
    path = Path(name+'.batch')
    with path.open('xb') as out:
        out.write(batch)
    n = len(plan.compute)+len(plan.draws)
    inventory(path)
    check(not Path(name+'.sodb').exists(), 'stale candidate')
    result = checked(lab, 'u-import', path, name+'.sodb')
    check(f'D IMPORT count={n}' in result and result.count('roundtrip=ok') == n and
          result.count('gc tag=C ') == len(plan.compute) and
          result.count('gc tag=G ') == len(plan.draws), 'roundtrip')
    compile_db(name, n)
    programs = {digest(b) for stages in root_map for b in stages}
    check(fingerprints(name) == programs, 'stored program set')
    print(f'U MATERIALIZED {name} records={n} programs={len(programs)} '
          f'groups={len(root_map)} unique_roots={len(set(root_map.values()))}')
    # Independent raw witness from the batch just accepted by the C++ decoder.
    pos = 4
    raw = set()
    for i in range(n):
        size, = unpack_from('<I', batch, pos)
        pos += 4+size
        if i >= len(plan.compute):
            check(batch[pos-769:pos-764] == pack('<cI', b'G', 764), 'graphics framing')
            raw.add(batch[pos-764:pos])
    check(pos == len(batch) and len(raw) == len(plan.draws), 'raw records')
    path.unlink()
    return name, root_map, raw


def seal(names):
    return digest(b''.join(digest(Path(n+ext).read_bytes()) for n in names
                           for ext in ['.sodb']+[f'-{a}.psdb' for a in TARGETS])).hex()


def verify_reference(label, result, rows, programs, ids_to_index, entries):
    name, roots, raw = result
    oracle = {blob: ids_to_index[k] for k, _, blob in entries}
    for group, root in roots.items():
        choices = {oracle[blob] for blob in group}
        check(len(choices) == 1, 'mixed pair')
        i = choices.pop()
        check(root == Path(f'shaders/e-ref{i}.rs').read_bytes(), 'root mismatch')
    base = 'e-empty'
    cs = 'e-u-capture-c'
    refs = [cs]
    if rows:
        ref = 'e-u-capture-'+label
        file = Path(ref+'.txt')
        with file.open('x', encoding='ascii') as f:
            f.write(f'{len(rows)} 24\n'+''.join(f'{i} {v}\n' for i, v in rows))
        with recording(Path(ref+'.sodb').resolve()):
            response = checked(lab, 'e-ref', file)
        check(f'D REFERENCE count={len(rows)} depthBits=24' in response, 'reference count')
        compile_db(ref, len(rows)+2, True)
        source = Path(str(file)+'.raw').read_bytes()
        check(len(source) == 764*len(rows) and raw == {
            source[i:i+764] for i in range(0, len(source), 764)}, 'WARP raw mismatch')
        check(len(stored(name)) == len(rows) and stored(name) == stored(ref), 'stored fields')
        refs.append(ref)
    else:
        check(not raw and not stored(name), 'unexpected graphics')
    expected = {digest(programs[i, s]) for i, _ in rows for s in ('vs', 'ps')}
    expected.update(digest(programs[i, 'cs']) for i in range(16))
    check(fingerprints(name) == expected, 'wrong selected bytes')
    n = 16+len(rows)
    def union(get):
        empty = get(base)
        seen = set()
        for item in refs:
            all_items = get(item)
            check(empty <= all_items, 'missing WARP controls')
            new = all_items-empty
            check(not new & seen, 'overlapping CS/G reference')
            seen.update(new)
        return seen
    wanted = union(ids)
    check(len(wanted) == len(ids(name)) == n, 'SODB size')
    print(f'U MATCH {label} raw_graphics={len(rows)} reference_roots={len(roots)} '
          f'shader_hashes={len(expected)} store_vs_warp_sodb_keys={len(wanted & ids(name))}/{n}')
    for target in TARGETS:
        required = union(lambda mode: keys(mode, target))
        actual = keys(name, target)
        expect_values = set().union(*(values(mode, target) for mode in refs))
        check(actual == required and len(actual) == n, 'AMD keys')
        check(values(name, target) == expect_values and len(expect_values) == 2*n, 'AMD payloads')
        print(f'U AMD {label} {target} keys={len(actual)} values={len(expect_values)} missing=0 extra=0')


def main():
    check(os.environ.get('GITHUB_REF') == 'refs/heads/arastirma/asd' and
          os.environ.get('GITHUB_ACTIONS') == 'true' and
          Path.cwd() == Path(os.environ['RUNNER_TEMP'])/'asd', 'research CI only')
    print('U START')
    seed = int.from_bytes(digest(('U-v1-'+os.environ['GITHUB_RUN_ID']).encode())[:8], 'little')
    programs = {(i, stage): Path(f'shaders/e-{stage}{i}.bin').read_bytes()
                for i in range(16) for stage in ('vs', 'ps', 'cs')}
    profile, cache, entries, idx, rows = make(programs, seed)
    raw, expected = controls(profile, cache, entries)
    print(f'U SOURCE seed={seed} build={profile.build.hex()} cache_bytes={len(cache)} '
          f'cache_sha256={digest(cache).hex()} bytes={len(raw)} sha256={digest(raw).hex()}')
    fixture = Path('u-fixture.bin')
    with fixture.open('xb') as f:
        f.write(raw)
    try:
        u_check.run(expected, len(entries))
        check(fixture.read_bytes() == raw, 'modified fixture')
    finally:
        fixture.unlink()
    partial = table([e for e in entries if (idx[e[0]], e[1]) not in ((1, 0), (5, 3))])
    controls_by_name = {
        'all': (profile, raw, cache, 64, {}),
        'missing': (profile, partial, cache, 56, {'missing program': 8}),
        'unknown': (replace(profile, depth=0), raw, cache, 32, {'unknown depth': 32}),
        'compute': (profile, raw, None, 0, {})
    }
    candidates = {}
    for label, (trusted, library, data, expected_count, skipped) in controls_by_name.items():
        plan = resolve(trusted, profile.build, [library], data)
        check(len(plan.compute) == 16 and len(plan.draws) == expected_count and
              Counter(plan.excluded) == skipped, 'eligible states')
        print(f'U PLAN {label} compute={len(plan.compute)} graphics={len(plan.draws)} '
              f'cache={int(data is not None)} excluded={len(plan.excluded)} details={skipped}')
        candidates[label] = publish_candidate(label, plan)
    names = [x[0] for x in candidates.values()]
    locked = seal(names)
    print('U SEALED', locked)
    # Only now generate the run-specific WARP responses with independent C# roots.
    ref = 'e-u-capture-c'
    with recording(Path(ref+'.sodb').resolve()):
        response = checked(lab, 'e-cs', 'ref', '-')
    check('E COMPUTE ref count=16' in response, 'compute reference')
    compile_db(ref, 18, True)
    for label, draws in (
        ('all', rows), ('missing', [(i,v) for i,v in rows if i not in (1,5)]),
        ('unknown', [(i,v) for i,v in rows if not v & 8]), ('compute', [])):
        verify_reference(label, candidates[label], draws, programs, idx, entries)
    check(locked == seal(names), 'changed candidate')
    check('<no apps>' in checked(config, 'apps'), 'leftover capture settings')
    print('U IMMUTABLE', locked)
    print('U PASS synthetic data only, no game, no D3DSCR or frame measurements')


if __name__ == '__main__':
    main()
