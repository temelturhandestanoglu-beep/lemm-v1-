"""Keep the previously selected 32 and compare extra-candidate budgets.

Exploratory controls after observing both recording families. The historical
source order is frozen before any target request is consulted by the worker.
"""
from collections import Counter
from itertools import combinations
import json
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parent))
import rolling_trial as rt
from test_rolling_trial import windows


def pair(source,target,extra):
    order = rt.protected(source,extra)
    opening = {r.identity for r in source if r.first==0}
    current = {r.identity for r in target if r.first==0}
    size = len(opening|current)
    # Offline cross-check only. Never passed to the chronological worker.
    expected = order if size and len(opening&current)/size >= 0.75 else order[:32]
    counts = Counter()
    for inputs,masks in rt.st.cases(source,target,'mixed'):
        args = target,*inputs[1:5]
        base = rt.fixed(inputs,masks)
        result = rt.rolling(order,*args,opening=opening)
        if result!=windows(expected,*args):
            raise AssertionError('independent replay disagrees')
        if extra==0 and any(result[k]!=base[k] for k in base):
            raise AssertionError('lost the baseline')
        if any(result[k]<base[k] for k in ('early','post0','graphics','zero','started')):
            raise AssertionError('extra work displaced a protected choice')
        if extra is not None and result['started']>base['started']+extra:
            raise AssertionError('extra work exceeds budget')
        counts.update({k:result[k] for k in base})
        counts['cases'] += 1
        counts['nominal_ms'] += inputs[3]*result['started']
        counts['wins'] += result['post0']>base['post0']
        if inputs[1:5]==[500,30,8,30]:
            sample = {k:result[k] for k in base}
    return counts,sample


def trial(data,rogue):
    for extra in (0,8,32,None):
        totals = Counter()
        for a,b in combinations(rt.REVISIONS,2):
            counts,sample = pair(data[a],data[b],extra)
            totals.update(counts)
            print('PROTECTED',extra,a,b,json.dumps(dict(counts=counts,sample=sample),sort_keys=True))
        print('PROTECTED',extra,'atelier_total',json.dumps(totals,sort_keys=True))
        for mode,(a,b) in (('forward',rogue),('reverse',rogue[::-1])):
            counts,sample = pair(a,b,extra)
            print('PROTECTED',extra,'rogue',mode,json.dumps(dict(counts=counts,sample=sample),sort_keys=True))
    print('PROTECTED PASS pairs=8 budgets=4 cases=3072 posthoc=1 ms=assumed game=0')


if __name__=='__main__':
    import third_ue
    if len(sys.argv)!=3:
        raise SystemExit('Expected third_ue root and rogue_pair root')
    trial(third_ue.load(sys.argv[1]),rt.st.rr.rogue_pair.load(sys.argv[2]))
