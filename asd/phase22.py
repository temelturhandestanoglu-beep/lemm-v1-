"""X: keep graphics lists out of selection. Compare against exhaustive WARP observations."""
from collections import Counter
from hashlib import sha256
from itertools import permutations
from pathlib import Path
from random import Random
from struct import pack
import json
import os

from experiment import config, TARGETS
from f_select import require
from phase2 import checked
from phase4 import stored
from phase6 import capture, catalog, measure, stage, witness
from phase15 import fingerprint
import u_check
import x_maps
from x_select import select


# Publisher and scorer share only the definition of this deliberately cyclic test.
# No route can be inferred without an extra assumption about map co-occurrence.
ORDER = (3, 6, 0, 7, 1, 5, 2, 4)


def opaque(kind, i):
    return sha256(b'X/opaque/'+kind.encode('ascii')+bytes([i])).digest()[:20]


def fixture(vs, ps):
    rng = Random(220016)
    entries = [(opaque(k, i), f, blob) for k, f, seq in [('vs', 0, vs), ('ps', 3, ps)]
               for i, blob in enumerate(seq)]
    groups = []
    for i in range(8):
        keys = [opaque(s, j if s == 'vs' else ORDER[j])
                for j in (i, (i+1) % 8) for s in ('vs', 'ps')]
        rng.shuffle(keys)
        groups.append((opaque('map', i), tuple(keys)))
    rng.shuffle(entries)
    rng.shuffle(groups)
    return entries, groups


def prepare(entries, groups, root, trust):
    inv = tuple((bytes.fromhex(k), f, bytes.fromhex(h)) for k, f, h in trust['programs'])
    pins = bytes.fromhex(trust['root']), bytes.fromhex(trust['layout'])
    data = x_maps.encode(entries, groups)
    programs, maps = x_maps.read(data, inv)
    stream = sha256()
    for k, group in maps.items():
        stream.update(k + pack('<I', len(group)))
        for idx in group:
            f, blob = programs[idx]
            stream.update(idx + bytes([f]) + sha256(blob).digest())
    choices = select(data, inv, root, *pins)
    alternate = x_maps.encode(entries[::-1], [(k, g[::-1]) for k, g in groups[::-1]])
    require(data != alternate and choices == select(alternate, inv[::-1], root, *pins),
            'X unstable under reordering')
    rejected = x_maps.controls(entries, groups)
    require(rejected == 34, 'X negative coverage')

    # Swap two whole, valid assignments. Program authentication alone cannot catch this.
    alt = list(groups)
    (a, left), (b, right) = alt[:2]
    alt[:2] = [(a, right), (b, left)]
    swapped = x_maps.encode(entries, alt)
    require(x_maps.read(swapped, inv)[0] == programs, 'X changed program')
    for binary, rs, reason in ((swapped, root, 'X changed membership'),
                               (data, root+b'x', 'X changed root')):
        try:
            select(binary, inv, rs, *pins)
        except ValueError as err:
            require(str(err) == reason, 'X unexpected rejection')
        else:
            raise ValueError('X accepted '+reason)
    print('X INPUT bytes', len(data), 'sha256', sha256(data).hexdigest(),
          'programs=16 maps=8 refs=32 pins_job', trust['job'])
    print('X CHECK unchanged_after_reorder=1 negative=34+2 support=40/16/8')
    return choices, data, stream.hexdigest()


def summarize(cells):
    # These are counts derived from previously validated WARP rows, not 40320 captures.
    for label, table in cells.items():
        require(len(table) == 64 and sum(table.values()) == 128, 'X pair coverage')
        hist = Counter(sum(table[i, p] for i, p in enumerate(order))
                       for order in permutations(range(8)))
        total = sum(hist.values())
        require(total == 40320 and sum(n*v for n, v in hist.items()) == 16*total,
                'X uniform expectation')
        low, same, high = [sum(v for n, v in hist.items() if sign(n))
                           for sign in (lambda x: x < 16, lambda x: x == 16, lambda x: x > 16)]
        print(f'X ENUM {label} bijections={total} min={min(hist)} max={max(hist)} mean=16 '
              f'below_flat={low} equal_flat={same} above_flat={high} zero={hist[0]} '
              f'pairs_represented={sum(n > 0 for n in table.values())} '
              f'pairs_complete={sum(n == 16 for n in table.values())}')


def score(choices, built):
    # The prior I run provides an extra check of exhaustive equivalence, not selector input.
    all_rows = stored('I1024')
    universe = measure('I1024', False)
    require(len(all_rows) == 1024, 'X full SODB domain')
    axes = {label: stored('f-X-'+label) for label in choices}
    require(all(len(s) == 128 and s < all_rows for s in axes.values()), 'X stored subsets')
    cells = {label: {} for label in choices}
    raw_union, observed = set(), set()
    combined = {t: (set(), set()) for t in TARGETS}
    for offset in range(8):
        name = f'x-rot{offset}'
        order = [ORDER[(i+offset) % 8] for i in range(8)]
        plan = [(i, s) for i in range(8) for s in range(16)]
        raw = capture(name, plan, None, pixels=[order[i] for i, s in plan])
        bodies, rows = witness(raw), stored(name)
        require(len(rows) == len(bodies) == 128 and not (raw_union & bodies or observed & rows),
                'X duplicate rotation')
        raw_union.update(bodies)
        observed.update(rows)
        actual = measure(name, True)
        for t, (keys, vals) in actual.items():
            require(len(keys) == 128 and not keys & combined[t][0], 'X rotation aliases')
            combined[t][0].update(keys)
            combined[t][1].update(vals)
        expected = {'flat': 16, 'focus': 128, 'shared': 64, 'guard': 40} if not offset else (
            {'flat': 16, 'focus': 0, 'shared': 32, 'guard': 24} if offset in (1, 7)
            else {'flat': 16, 'focus': 0, 'shared': 0, 'guard': 8})
        for label, (_, offer) in choices.items():
            for i, p in enumerate(order):
                cells[label][i, p] = len(offer & witness(raw[i*16*764:(i+1)*16*764]))
            n = len(bodies & offer)
            require(n == expected[label] == len(rows & axes[label]), 'X descriptor disagreement')
            for t, (keys, vals) in actual.items():
                proposed, content = built[label][t]
                common = keys & proposed
                require(len(common) == n and len(vals & content) == 2*n and
                        {v for v in vals if v[0] in common} == {v for v in content if v[0] in common},
                        ('X AMD disagreement', label, t))
            print(f'X COVER rotation={offset} {label} offered=128 requested=128 raw={n} '
                  f'stored={n} keys_per_target={n} values_per_target={2*n} families={len(actual)}')
    require(len(raw_union) == 1024 and observed == all_rows and combined == universe and
            all(offer < raw_union for _, offer in choices.values()), 'X full comparison')
    print('X COMPLETE disjoint=8 raw=1024 stored=1024 per_target_keys=1024 per_target_values=2048 '
          'same_as_I1024=1')
    summarize(cells)


def main():
    require(os.environ.get('GITHUB_REF') == 'refs/heads/arastirma/asd' and
            os.environ.get('GITHUB_ACTIONS') == 'true' and
            Path.cwd() == Path(os.environ['RUNNER_TEMP'])/'asd', 'X CI only')
    programs, vs, ps = catalog()
    trust = json.loads(Path(__file__).with_name('x_inventory.json').read_text(encoding='ascii'))
    choices, data, expected = prepare(*fixture(vs, ps), programs[0][2], trust)
    with Path('x-fixture.bin').open('xb') as f:
        f.write(data)
    u_check.run_maps(expected, 16, 8, 32)
    built = {k: stage('X-'+k, batch, len(bodies)) for k, (batch, bodies) in choices.items()}
    locked = fingerprint(choices, 'X')
    print('X SEALED', locked, 'policies=4 budget_each=128')
    score(choices, built)
    require(fingerprint(choices, 'X') == locked, 'X seal broken')
    require('<no apps>' in checked(config, 'apps'), 'X recording settings')
    print('X PASS synthetic shared maps only, no driver hit or frame measurement')


if __name__ == '__main__':
    main()
