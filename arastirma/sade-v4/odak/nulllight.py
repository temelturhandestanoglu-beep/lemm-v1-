"""Replay the locked 18 lighting cases and retain the six ages independently."""
from functools import lru_cache
from itertools import product
from statistics import mean

import replay
from summary import D, E, groups, read, sha, write

PHASES = ('centre', 'jointfit', 'tonal', 'band', 'nullspace')
SURFACES = ('dark', 'mid', 'colour')
EVENTS = ('rise', 'fall', 'flash5')
AGES = tuple(f'age{i}' for i in range(1, 7))
METRICS = (*AGES, 'first6', 'peak', 'p99', 'chroma', 'temporal')


def run():
    decoder = replay.records
    prior, parser = decoder.variants, decoder.parsed
    try:
        decoder.variants = {k: tuple(groups[k][1].split()) for k in PHASES}
        decoder.parsed = lru_cache(None)(replay.read)
        lighting = decoder.gather(PHASES)[0][3]
    finally:
        decoder.variants, decoder.parsed = prior, parser
    check = read('nullspace_motion')
    files = [g + '-' + net + '.txt' for g in PHASES for net in decoder.nets]
    hashes = {f: sha(E / f) for f in files}
    assert len(hashes) == 10 and all(check['files'][f]['hash'] == h for f, h in hashes.items())
    keys = tuple(product(decoder.nets, SURFACES, EVENTS))
    assert len(set(keys)) == 18
    results = {}
    for name in ('V3', 'shield', 'relief', 'ochre', 'ellipse', *groups['nullspace'][1].split()):
        rows = {}
        for k in keys:
            sample = lighting[name][k]
            assert sample['pixels'] == 77044
            assert abs(mean(sample[a] for a in AGES) - sample['first6']) < 1.e-10
            rows[k] = {m: sample[m] for m in METRICS}

        def aggregate(subset):
            diffs = {k: rows[k]['first6'] - lighting['V3'][k]['first6'] for k in subset}
            worst = max(diffs, key=diffs.get)
            return dict(n=len(diffs), avg=mean(rows[k]['first6'] for k in diffs),
                        ages=[mean(rows[k][age] for k in diffs) for age in AGES],
                        worse=sum(d > 1.e-10 for d in diffs.values()),
                        better=sum(d < -1.e-10 for d in diffs.values()),
                        worst=diffs[worst], where=list(worst))

        totals = aggregate(keys)
        locked = check['scores']['light18'][name]['first6']
        assert locked['n'] == totals['n'] and abs(locked['avg'] - totals['avg']) < 1.e-12
        for field in ('better', 'worse', 'worst'):
            assert abs(totals[field] - locked['V3'][field]) < 1.e-12
        assert abs(max(v['first6'] for v in rows.values()) - locked['max']) < 1.e-12
        results[name] = dict(all=totals, rows={'/'.join(k): v for k, v in rows.items()},
                             surface={s: aggregate(k for k in keys if k[1] == s) for s in SURFACES},
                             event={e: aggregate(k for k in keys if k[2] == e) for e in EVENTS})
    return dict(inputs={**hashes, 'nulllight.py': sha(D/'nulllight.py'),
                        'nullspace_motion.json': sha(E/'nullspace_motion.json')}, methods=results)


if __name__ == '__main__':
    if not __debug__:
        raise RuntimeError('Assertions required')
    doc = run()
    write('nulllight', doc)
    for n, r in doc['methods'].items():
        print(n, r['all']['where'], *[(round(s['avg'], 5), s['worse'])
                                      for group in ('surface', 'event') for s in r[group].values()])
