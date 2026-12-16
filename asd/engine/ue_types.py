"""Offline stage cross-check for four pinned UE ShaderTypeInfo files.

Observed unversioned layout only. Type tokens are opaque and shared across
projects. A match is never evidence of release identity or PSO eligibility.
No shader decompression, code publication, network or driver access.
"""
from io import BytesIO
from pathlib import Path
from struct import unpack_from
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
import cache_audit
import cooked_lab
import ue_index
from ue_inputs import Budget, FORMATS, MAX_BYTES, MAX_ROWS, Reader, _library, require

# The cooked Content siblings of the archives in MOTOR-ARSIV.md. Replace
# ShaderArchive- with ShaderTypeInfo- and .ushaderbytecode with .stinfo.
PINS = {
    'sm5/types.bin': (19324, '5331b5a34e513cc39b4f987499a2119db7b1856311b06e740469f9d79af3db71'),
    'genome5/types.bin': (19344, '1cae58303495d0aba97ab7d5a4e72316c7d02f15807a0b29051b02742136ef7c'),
    'plunder/types.bin': (34096, 'cca3632dc786ada603ee09a5f14dd668c3b10375f9192c719cc530fbe49b7b8f'),
    'genome/types.bin': (38064, '397eefee7a3b896aeea147e14cdb3fb71bb490478d95e87f241d611dcfb84829'),
}


def parse(data, expected):
    require(type(data) is bytes and 4 <= len(data) <= 2 << 20, 'type-size')
    require(0 < expected <= MAX_ROWS and unpack_from('<I', data)[0] == expected, 'type-count')
    rows, pos = [], 4
    for _ in range(expected):
        require(pos+4 <= len(data), 'type-truncated')
        n, = unpack_from('<I', data, pos)
        pos += 4
        require(1 <= n <= 16 and pos+8*n <= len(data), 'type-span')
        tokens = unpack_from(f'<{n}Q', data, pos)
        require(len(set(tokens)) == n, 'type-duplicate')
        rows.append(tokens)
        pos += 8*n
    require(pos == len(data), 'type-trailing')
    return tuple(rows)


def _table(raw):
    require(type(raw) is bytes and len(raw) <= MAX_BYTES, 'archive-size')
    return _library(Reader(BytesIO(raw), len(raw), Budget()), {})


def inventory(raw, info):
    # _library inserts unique program IDs in physical archive order.
    stages = _table(raw)
    return tuple(stages), tuple(stages.values()), parse(info, len(stages))


def learn(stages, rows):
    mapping = {}
    for stage, tokens in zip(stages, rows, strict=True):
        for token in tokens:
            require(mapping.setdefault(token, stage) == stage, 'type-stage-conflict')
    return mapping


def compare(mapping, stages, rows):
    # Abstain for the entire row if even one token is unseen. No fitting on
    # the target data. Count any disagreement among known types as an error.
    right = wrong = unknown = 0
    for stage, tokens in zip(stages, rows, strict=True):
        if any(t not in mapping for t in tokens):
            unknown += 1
        elif all(mapping[t] == stage for t in tokens):
            right += 1
        else:
            wrong += 1
    return right, wrong, unknown


def paired_maps(raw, pairs):
    """Count foreign VS+PS references that even share an archive map."""
    ids = tuple(_table(raw))
    # Bounds, references, spans and counts have all been validated by _table.
    pos, tables = 4, {}
    for i, fmt in enumerate(FORMATS):
        count, = unpack_from('<I', raw, pos)
        pos += 4
        if i in (2, 5):
            tables[i] = memoryview(raw)[pos:pos+count*fmt.size]
        pos += count*fmt.size
    members = {key:set() for pair in pairs for key in pair}
    for index, (at, count, _, _) in enumerate(FORMATS[2].iter_unpack(tables[2])):
        for (slot,) in FORMATS[5].iter_unpack(tables[5][4*at:4*(at+count)]):
            if ids[slot] in members:
                members[ids[slot]].add(index)
    return sum(bool(members[a] & members[b]) for a, b in pairs)


def run(root):
    all_rows, all_stages = [], []
    for first, second in [('sm5', 'genome5'), ('plunder', 'genome')]:
        samples = []
        for name in (first, second):
            raw = cooked_lab.verified(root, cooked_lab.SAMPLES, name+'/archive.bin')
            info = cooked_lab.verified(root, PINS, name+'/types.bin')
            ids, stages, rows = inventory(raw, info)
            samples.append((ids, stages, rows))
            all_rows.extend(rows)
            all_stages.extend(stages)
            print(f'TYPES {name} records={len(rows)} tokens={len(learn(stages, rows))} '
                  f'multi={sum(len(row)>1 for row in rows)}')
        (train_ids, train_stages, train), (ids, stages, rows) = samples
        known = learn(train_stages, train)
        right, wrong, unknown = compare(known, stages, rows)
        rotated = compare(known, stages, rows[1:]+rows[:1])
        shared = dict(zip(train_ids, map(frozenset, train)))
        overlap = sum(key in shared for key in ids)
        same = sum(shared.get(k) == frozenset(t) for k, t in zip(ids, rows))
        require(right > overlap and not wrong and unknown and rotated[1] and overlap == same,
                'cross-project-control')
        print(f'TYPES {first}->{second} known_correct={right} wrong={wrong} unknown={unknown} '
              f'new_ids_correct={right-overlap} shared_same_types={same}/{overlap} '
              f'rotated_wrong={rotated[1]}/{rotated[0]+rotated[1]}')

    # Final target above is GenomeTracker SM6. Do not use type tokens or map
    # co-membership to upgrade a cross-project hit into a release match.
    with (root/'weird.bin').open('rb') as f:
        cache = cache_audit.verified('weird', f.read(cache_audit.PINS['weird'][0]+1))
    audit = []
    ue_index._parse(cache, audit=audit)
    by_id = dict(zip(ids, stages))
    pairs = [refs for _, _, refs in audit if sorted(by_id.get(k, -1) for k in refs) == [0, 3]]
    together = paired_maps(raw, pairs)
    require(together == len(pairs) == 34, 'foreign-map-control')
    print(f'TYPES PASS records={len(all_rows)} tokens={len(learn(all_stages, all_rows))} '
          f'foreign_pairs_sharing_map={together}/{len(pairs)} emitted=0')


if __name__ == '__main__':
    if len(sys.argv) != 2:
        raise SystemExit('Expected one local directory of pinned samples')
    run(Path(sys.argv[1]))
