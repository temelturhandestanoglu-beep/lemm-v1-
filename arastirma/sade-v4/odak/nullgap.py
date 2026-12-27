"""Independent line diagnostic, varying only the weight of the light term."""
import numpy as np
import nullmodel
from summary import read, sha, D

LEVELS = (0, 25, 50, 75, 100)


def batch(t):
    x, p, q, _, slot, _, past, trust, age, _ = t
    assert np.all(trust == 1) and np.all(age == 0)
    out = {}
    for level in LEVELS:
        r = nullmodel.pic(x, p, q, slot=slot, past=past, usable=False, gap=level/100.)
        out.update({f'{n}_g{level}': v for n, v in r.items()})
    return out


def verify():
    original = read('lines_nullspace')
    parts = read('nullparts')
    gap = read('nullgap')
    names = original['names'][2:]
    assert parts['names'] == original['names'] + [n + s for s in ('_no_history', '_centre') for n in names]
    assert gap['names'] == original['names'][:2] + [f'{n}_g{g}' for g in LEVELS for n in names]
    for key, doc in [('nullparts.py', parts), ('nullgap.py', gap)]:
        assert doc['sha256'] == {**original['sha256'], 'candidate': sha(D / key)}
    for kind in ('groups', 'regions', 'terrain'):
        for k, row in original[kind].items():
            for code in ('raw', 'fp16_rgb8'):
                for ref in ('hue', 'empty'):
                    b = parts[kind][k][code][ref]
                    c = gap[kind][k][code][ref]
                    for field, a in row[code][ref].items():
                        if isinstance(a, list):
                            assert a == b[field][:6] and a[:2] == c[field][:2]
                            assert b[field][6:10] == b[field][10:] == c[field][2:6], (k, code, ref, field)
                        else:
                            assert a == b[field] == c[field]
    result = {}
    for ref in ('hue', 'empty'):
        data = gap['groups']['normal']['fp16_rgb8'][ref]['new_over1'][2:]
        result[ref] = {n: data[i::len(names)] for i, n in enumerate(names)}
    return result


if __name__ == '__main__':
    if not __debug__:
        raise RuntimeError('Assertions required')
    print(verify())
