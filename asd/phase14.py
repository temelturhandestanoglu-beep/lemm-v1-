"""N. Equal PSO counts, different pair coverage. Run after C in the same CI scratch directory."""
from collections import Counter
from hashlib import sha256
import os
from pathlib import Path

from compare import ids, keys, rows
from experiment import TARGETS
from phase3 import FAILURES, generate

ROUTES = ('full', 'a', 'b', 'single')


def need(ok, reason):
    if not ok:
        raise RuntimeError(f'N: {reason}')


def payload(name, target, expected):
    file = f'{name}-{target}.psdb'
    entries = rows(file, 'SELECT k.key, v.type, v.value FROM keys k JOIN vals v ON k.keyid=v.keyid')
    hashes = {(key, kind): sha256(blob).digest() for key, kind, blob in entries if blob}
    need(len(entries) == len(hashes) == 2*len(expected) and
         Counter(key for key, kind in hashes) == Counter({key: 2 for key in expected}),
         (file, 'expected two distinct nonempty values per key'))
    return hashes


def measure(pair, routes, offer, mode, count):
    # Pair attribution comes from the full SODB's VS/PS references, independent
    # of key hashes in a driver's PSDB. One uncovered pair means at least one
    # requested state is missing for that pair. It is not a latency prediction.
    cluster = mode == 'cluster'
    need(offer <= routes['full'] and len(offer) == count, (mode, count, 'invalid selection'))
    groups = Counter(pair[k] for k in offer)
    want = [16]*(count//16) if cluster else [count//8]*8
    if mode=='keep':
        k=(count-8)//15
        q,r=divmod(count-k*16,8-k)
        want=[q]*(8-k-r)+[q+1]*r+[16]*k
        need(routes['single'] <= offer, 'existing states not preserved')
    need(sorted(groups.values()) == want, (mode, count, 'selection distribution'))
    common, uncovered = [], []
    for route in ROUTES:
        selected = routes[route]
        common.append(len(selected & offer))
        uncovered.append(len({pair[k] for k in selected - offer}))
    need(common == [count, count//4, count//4, count//16 if cluster else 8],
         (mode, count, 'unexpected route overlaps', common))
    expected = [8-count//16]*4 if cluster else [8,8,8,0]
    if mode=='keep':
        expected = [8-k]*3+[0]
    need(uncovered == expected,
         (mode, count, 'unexpected pair counts', uncovered))
    return common, uncovered


def main():
    print('N START synthetic route order=full,a,b,single requested=128,32,32,8 '
          'incomplete=number_of_pairs_missing_at_least_one_requested_state')
    pair = {k: (vs, ps) for k, vs, ps in rows('c-full.sodb',
            'SELECT Key, ByteCode_VS, ByteCode_PS FROM pipeline_states')}
    routes = {r: ids('c-'+r) for r in ROUTES}
    need(set(pair) == routes['full'], 'full state set')
    for route, per_pair in zip(ROUTES, (16, 4, 4, 1)):
        need(sorted(Counter(pair[k] for k in routes[route]).values()) == [per_pair]*8,
             (route, 'pair distribution'))
    refs, values = {}, {}
    for target in TARGETS:
        refs[target] = {r: keys('c-'+r, target) for r in ROUTES}
        for route in ROUTES:
            reference = refs[target][route]
            need(reference <= refs[target]['full'] and len(reference) == len(routes[route]),
                 (target, route, 'reference'))
        values[target] = payload('c-full', target, refs[target]['full'])
    for count in (32, 64, 96):
        for mode in ('cluster', 'spread','keep'):
            label = f'n-{mode}{count}'
            name = 'c-' + label
            need(not Path(name+'.sodb').exists(), 'stale SODB')
            # C verifies WARP replay from a copy and compiles the original
            # for the three pinned targets, checking integrity and group links.
            generate(label, count)
            need(not FAILURES, FAILURES)
            common, uncovered = measure(pair, routes, ids(name), mode, count)
            for target in TARGETS:
                offer = keys(name, target)
                overlaps = [len(offer & refs[target][r]) for r in ROUTES]
                need(len(offer) == count and overlaps == common, (name, target, 'key overlap', overlaps))
                data = payload(name, target, offer)
                need(data.items() <= values[target].items(), (name, target, 'different value'))
                print(f'N AMD {mode} n={count} {target} overlap={overlaps} values_identical={len(data)}')
            print(f'N ROUTES {mode} n={count} common={common} incomplete_pairs={uncovered}')
    print('N PASS synthetic_only=1 candidates=9 warp=576 amd_builds=27 '
          'basis=offline_key_intersections no_runtime_hits_or_frame_times=1')


if __name__ == '__main__':
    need(os.environ.get('GITHUB_ACTIONS') == 'true' and os.environ.get('GITHUB_REF') == 'refs/heads/arastirma/asd'
         and os.name == 'nt' and Path.cwd() == Path(os.environ['RUNNER_TEMP']) / 'asd', 'Windows research CI only')
    main()
