"""Independent synthetic requests for S. No access to selectors or lab files."""
from collections import Counter
from random import Random


def _plans(rng, swaps):
    # Matching interface types (colour and UV) have two copies each. A
    # swap exchanges the two pixel programs in that class, preserving a
    # bijection even when the selected root differs from the embedded one.
    first, later = [], []
    slots = [0, 1, 2, 3] * 2
    rng.shuffle(slots)
    for i, start in zip(rng.sample(range(8), 8), slots):
        j = i ^ (4 if swaps & (1 << (i % 4)) else 0)
        first.append((i, j, start))
        later.extend((i, j, k) for k in range(4) if k != start)
    rng.shuffle(later)

    # Use the same shader order and blend bit in every experiment. The
    # regular group toggles depth. With depth forced on, vary format instead.
    colour = (0, 4, 8, 12)
    msaa = (2, 6, 10, 14)
    depth = (8, 12, 9, 13)

    def plan(command, states, bits=24):
        return (command, bits, [(v, p, states[k]) for v, p, k in first],
                [(v, p, states[k]) for v, p, k in later])

    return {
        'base1': plan('o-ref', colour),
        'base4': plan('o-ref', msaa),
        'rt10x1': plan('o-rt10', colour),
        'rt10x4': plan('o-rt10', msaa),
        'depth': plan('o-ref', depth),
        'd32': plan('o-ref', depth, 32),
        'bgra': plan('s-bgra', colour),
        'srgb': plan('s-srgb', colour),
        'back': plan('s-back', colour),
        'reverse': plan('s-reverse', depth),
    }


def routes(seed):
    """Call after sealing candidates. One independent swap bit per interface."""
    rng = Random(seed)
    return _plans(rng, rng.getrandbits(4))


def selftest():
    matchings = set()
    for mask in range(16):
        plans = _plans(Random(1064 + mask), mask)
        first = plans['base1'][2]
        matching = tuple(sorted((i, j) for i, j, _ in first))
        if (sorted(i for i, j in matching) != list(range(8)) or
                sorted(j for i, j in matching) != list(range(8)) or
                any(i % 4 != j % 4 for i, j in matching)):
            raise ValueError('S shader matching')
        matchings.add(matching)
        for name, (command, bits, initial, rest) in plans.items():
            if name in ('depth', 'd32', 'reverse'):
                states = {8, 9, 12, 13}
            elif name in ('base4', 'rt10x4'):
                states = {2, 6, 10, 14}
            else:
                states = {0, 4, 8, 12}
            expected = {(v, p, k) for v, p in matching for k in states}
            if (len(initial) != 8 or len(rest) != 24 or
                    Counter(k for _, _, k in initial) != {s: 2 for s in states} or
                    set(initial + rest) != expected or bits != (32 if name == 'd32' else 24)):
                raise ValueError('S state schedule ' + name)
            for wave in (2, 3):
                seq = [(v, p, s & 4) for v, p, s in plans[name][wave]]
                if seq != [(v, p, s & 4) for v, p, s in plans['base1'][wave]]:
                    raise ValueError('S pair order ' + name)
        for control, variants in [('base1', ('bgra', 'srgb', 'back', 'rt10x1')),
                                  ('base4', ('rt10x4',)), ('depth', ('d32', 'reverse'))]:
            if any(plans[control][2:] != plans[name][2:] for name in variants):
                raise ValueError('S unmatched control ' + control)
    if len(matchings) != 16:
        raise ValueError('S missing matching')
    return len(matchings)


if __name__ == '__main__':
    print('S MATCHINGS', selftest())
