"""X. Closed graphics experiment: no PSO list, trace, file names or shader ordinals."""
from collections import Counter
from hashlib import sha1, sha256
from struct import pack

from f_select import materialize, require
from o_select import matrix, packet
from x_maps import read


# Number of variants for each (VS, PS) sharing 0, 1 or 2 maps.
# Specific to the frozen fixture distribution, not a runtime heuristic.
RULES = {'flat': (2, 2, 2), 'focus': (0, 0, 16),
         'shared': (0, 4, 8), 'guard': (1, 3, 5)}


def layout(members):
    h = sha256(b'X/map-set/v1')
    for key, group in sorted(members.items()):
        h.update(key + pack('<I', len(group)) + b''.join(sorted(group)))
    return h.digest()


def select(data, inventory, root, expected_root, expected_maps):
    programs, members = read(data, inventory)
    require(layout(members) == expected_maps, 'X changed membership')
    require(sha256(root).digest() == expected_root, 'X changed root')
    entries = [('vs' if f == 0 else 'ps', blob, root) for f, blob in programs.values()]
    catalog, decisions = matrix(entries)
    require(len(decisions) == 64 and set(decisions.values()) == {'link'}, 'X link domain')
    ids = {k: sha1(blob).digest() for k, (_, blob) in programs.items()}
    counts = Counter(dict.fromkeys(decisions, 0))
    for group in members.values():
        vs, ps = [[ids[k] for k in group if programs[k][0] == f] for f in (0, 3)]
        require(len(vs) == len(ps) == 2, 'X map shape')
        counts.update((v, p) for v in vs for p in ps)
    require(Counter(counts.values()) == {0: 40, 1: 16, 2: 8}, 'X support histogram')
    selections = {}
    for label, rule in RULES.items():
        records = {}
        for (v, p), support in sorted(counts.items()):
            take = rule[support]
            # One common, fixed order. Never use a route to pick a preferred state.
            order = sorted(range(16), key=lambda s: sha256(b'X/state'+v+p+bytes([s])).digest())
            for s in order[:take]:
                raw = materialize((v, p, s), catalog)
                records[raw[-764:]] = raw
        require(len(records) == 128, 'X exact unique budget')
        selections[label] = packet([records[k] for k in sorted(records)]), frozenset(records)
    return selections
