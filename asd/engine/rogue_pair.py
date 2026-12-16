"""Compare two pinned ActionRoguelike recordings offline.

The captures have distinct GUIDs and game SHK contents. Identical serialized
states are evidence of reuse potential only. No bytes are passed to a runtime,
driver or PSO builder. A separate recording is not a separate game or route.
"""
from dataclasses import dataclass
from hashlib import sha256
import json
from pathlib import Path
import sys
from urllib.request import build_opener

sys.path.insert(0, str(Path(__file__).resolve().parent))
import cache_audit
import ue_index as ue

NEW = 'tomlooman/ActionRoguelike/42a9f05f678373fddc86346b1470e3147d14ace9/CollectedPSOs/'
PINS = {k: cache_audit.PINS[k] for k in ('rogue', 'gameshk', 'globalshk')}
PINS.update({
    'rogue2': (77902, '9b723ca2556a1e2ffef5a45cc612d44b8bca936bf304b838efe4e1dba1face74',
               NEW+'++UE5+Release-5.3-CL-28051148-ActionRoguelike_PCD3D_SM6_705508C242CA8002F39BE49951E25C82.rec.upipelinecache'),
    'gameshk2': (94227, '8be33b9c48673ddcd0d4101ab669feb8077afb0604f2eff56dfdad6e3fe11296',
                 NEW+'ShaderStableInfo-ActionRoguelike-PCD3D_SM6.shk'),
    'globalshk2': (*PINS['globalshk'][:2], NEW+'ShaderStableInfo-Global-PCD3D_SM6.shk')
})


@dataclass(frozen=True)
class Row:
    kind: str
    key: int
    digest: bytes
    first: int
    binds: int
    ids: frozenset

    @property
    def identity(self):
        return self.kind, self.key, self.digest


def checked(pin, data):
    size, digest, _ = pin
    if len(data) != size or sha256(data).hexdigest() != digest:
        raise ValueError('recording or metadata does not match pin')
    return data


def parse(data, metadata):
    # The existing audit checks every span, GUID, key, reference and body
    # prefix before the second walk reads opaque bodies in directory order.
    audit = []
    ue._parse(data, audit=audit)
    _, version, build, platform, _, toc, _ = ue._HEADER.unpack_from(data)
    if (version, build, platform) != (25, 28051148, 49):
        raise ValueError('unexpected capture header')
    _, shared = ue._PREFIX.unpack_from(data, toc)
    pos = toc + ue._PREFIX.size + shared*ue._GUID.size + ue._ORDER.size
    rows = []
    for first, binds, ids in audit:
        if first is None or binds <= 0 or not ids <= metadata:
            raise ValueError('missing first use, bind history or SHK reference')
        key, at, size, *_, refs = ue._META.unpack_from(data, pos)
        pos += ue._META.size + 20*refs + ue._POST.size
        kind = ue._KINDS[ue._TYPE.unpack_from(data, at)[0]]
        digest = sha256(data[at:at+size]).digest()
        rows.append(Row(kind, key, digest, first, binds, frozenset(ids)))
    return tuple(rows)


def load(root):
    def read(name):
        pin = PINS[name]
        if root == '--pinned-public':
            path = 'https://raw.githubusercontent.com/' + pin[2]
            source = build_opener(cache_audit.NoRedirect()).open(path, timeout=25)
        else:
            path = Path(root)/(name+'.bin')
            if path.is_symlink() or not path.is_file():
                raise ValueError('expected a regular file for '+name)
            source = path.open('rb')
        with source:
            return checked(pin, source.read(pin[0]+1))

    captures, guids = [], set()
    for suffix in ('', '2'):
        metadata = cache_audit.stable_ids(read('gameshk'+suffix))
        metadata.update(cache_audit.stable_ids(read('globalshk'+suffix)))
        data = read('rogue'+suffix)
        captures.append(parse(data, metadata))
        guids.add(ue._HEADER.unpack_from(data)[4])
    if len(guids) != 2:
        raise ValueError('duplicate recording')
    return tuple(captures)


MODES = {
    'first': lambda r: (r.first, r.key),
    'binds': lambda r: (-r.binds, r.key),
    'first_binds': lambda r: (r.first, -r.binds, r.key)
}
BUDGETS = (16, 32, 48, 64, 80, 96, 128)


def order(train, mode):
    """Tie breaks never use held-out data."""
    return sorted(train, key=MODES[mode])


def compare(train, test, kind, cutoff, budgets=BUDGETS):
    """Hits at each training budget, plus identical time windows on both sides.

    A prefix can predict an earlier use even if its training first-use frame
    was later. The same-window comparison disallows that. Frame 0 is reported
    separately as its meaning can differ from steady-state gameplay.
    """
    if kind not in ('graphics','compute') or type(cutoff) is not int or cutoff < 0:
        raise ValueError('invalid kind or frame horizon')
    if not budgets or any(type(n) is not int or n < 0 for n in budgets):
        raise ValueError('invalid budgets')
    pool = tuple(r for r in train if r.kind == kind)
    ranking = {mode: order(pool, mode) for mode in MODES}
    early = {r.identity for r in pool if r.first <= cutoff}
    late = {r.identity for r in pool if 0 < r.first <= cutoff}
    actual = {r.identity for r in test if r.kind == kind and r.first <= cutoff}
    post = {r.identity for r in test if r.kind == kind and 0 < r.first <= cutoff}
    hits = {mode: [sum(r.identity in actual for r in ranked[:n]) for n in budgets]
            for mode, ranked in ranking.items()}
    return dict(kind=kind, through=cutoff, train_total=len(pool), train_window=len(early),
                target=len(actual), same_window=len(early & actual),
                post_zero=[len(late), len(post), len(late & post)],
                all_train_hits=sum(r.identity in actual for r in pool),
                selected=[min(n,len(pool)) for n in budgets], hits=hits)


def run(root):
    train, test = load(root)
    for name, (size, digest, _) in PINS.items():
        print(f'ROGUE source={name} bytes={size} sha256={digest}')
    for label, rows in [('train', train), ('test', test)]:
        unique = {k for r in rows for k in r.ids}
        print(f'ROGUE {label} rows={len(rows)} distinct_refs={len(unique)} missing_shk_refs=0')
    print('ROGUE post_zero=[train,test,shared] budgets='+json.dumps(BUDGETS))
    for kind in ('graphics', 'compute'):
        for cutoff in (0, 300, 1800, max(r.first for r in train+test if r.kind == kind)):
            print('ROGUE '+json.dumps(compare(train, test, kind, cutoff), sort_keys=True))
    print('ROGUE PASS captures=2 metadata=4 driver_calls=0 bytecode=0 game_runs=0')


if __name__ == '__main__':
    if len(sys.argv) != 2:
        raise SystemExit('Provide an offline sample directory or --pinned-public')
    run(sys.argv[1])
