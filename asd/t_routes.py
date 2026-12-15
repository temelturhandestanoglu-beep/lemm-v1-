"""T. Mixed synthetic requests generated after candidate selection, with no file inputs."""
from collections import Counter
from random import Random


def _plans(rng, mask):
    # Within each colour/UV interface class exchange the two pixel programs
    # together. The all-same and all-cross matchings are excluded for T.
    pairs = [(v, v ^ (4 if mask & (1 << (v % 4)) else 0)) for v in rng.sample(range(8), 8)]
    # (depth bit, DXGI colour format, cull, reversed comparison). The
    # first two are ordinary RGBA8 and FP16 controls. The reverse-depth
    # profiles cover all three additional formats, in a hidden order.
    x, y, z = rng.sample((24, 87, 29), 3)
    a, b = rng.sample((28, 10, 24, 87, 29), 2)
    profiles = [(8, 28, 1, 0), (8, 10, 1, 0),
                (8, x, 1, 1), (8, y, 1, 1), (8, z, 3, 1),
                (8, rng.choice((x, y, z)), 3, 0),
                (0, a, 3, 0), (0, b, 3, 0)]
    # Four sample/blend combinations per profile, twice each in every
    # wave. Guarantee a combined 4x + blending + back culling + reverse
    # case among the first calls. Bit zero is unused even for FP16.
    starts = rng.sample([0, 2, 4, 6, 0, 2, 4], 7)
    starts.insert(4, 6)
    first, later = [], []
    for wave, shift in enumerate([0] + rng.sample(range(1, 8), 3)):
        for i, (v, p) in enumerate(pairs):
            k = (i + shift) % 8
            depth, fmt, cull, reverse = profiles[k]
            variant = depth | (starts[k] ^ (wave << 1))
            (first if wave == 0 else later).append((v, p, variant, fmt, cull, reverse))
    rng.shuffle(first)
    rng.shuffle(later)

    def front(rows):
        return [(v, p, s, fmt, 2, rev) for v, p, s, fmt, _, rev in rows]

    return {'mixed24': (24, first, later),
            'mixed32': (32, first.copy(), later.copy()),
            'outside': (32, front(first), front(later))}


def routes(seed):
    """Each of the 14 mixed perfect matchings has the same sampling probability."""
    rng = Random(seed)
    return _plans(rng, rng.randrange(1, 15))


def selftest():
    observed = set()
    for mask in range(1, 15):
        plans = _plans(Random(3541 + mask), mask)
        bits, first, later = plans['mixed24']
        pairs = sorted((v, p) for v, p, *_ in first)
        if (bits != 24 or plans['mixed32'] != (32, first, later) or plans['outside'][0] != 32 or
                [v for v, p in pairs] != list(range(8)) or
                sorted(p for v, p in pairs) != list(range(8)) or
                {v ^ p for v, p in pairs} != {0, 4}):
            raise ValueError('T control or matching')
        observed.add(tuple(pairs))
        for wave, rows in enumerate((first, later), 1):
            n = 1 if wave == 1 else 3
            if (Counter((v, p) for v, p, *_ in rows) != {pair: n for pair in pairs} or
                    {r[3] for r in rows} != {28, 10, 24, 87, 29} or
                    Counter(r[2] & 6 for r in rows) != {i: 2*n for i in (0, 2, 4, 6)}):
                raise ValueError('T format or pair coverage')
            if sum(fmt in (28, 10) and c == 1 and not rev for v, p, s, fmt, c, rev in rows) != 2*n:
                raise ValueError('T baseline controls')
            for v, p, s, fmt, c, rev in rows:
                if (s & ~14 or c not in (1, 3) or rev not in (0, 1) or
                        (not s & 8 and (c != 3 or rev))):
                    raise ValueError('T unsupported state')
            if plans['outside'][wave] != [r[:4] + (2, r[5]) for r in rows]:
                raise ValueError('T front culling control')
        if not any(s == 14 and c == 3 and rev for v, p, s, fmt, c, rev in first):
            raise ValueError('T missing combined first call')
        for _, start, rest in plans.values():
            if len({r[2:] for r in start + rest}) != 32:
                raise ValueError('T duplicate fixed state')
    if len(observed) != 14:
        raise ValueError('T incomplete matching domain')
    return len(observed)


if __name__ == '__main__':
    print('T MATCHINGS', selftest())
