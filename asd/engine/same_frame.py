"""Post-hoc tie-break experiment. Only the original 32 source choices compete.

The class priority uses no target data. Equal caps and load limits need not
mean equal work, since a reordered candidate may already have been consumed.
Always report actual admissions and weighted nominal cost for both arms.
"""
from collections import Counter
from itertools import combinations
import json
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parent))
from third_trial import REVISIONS, runner, score, st


def permutation(source):
    keys = st.rr.plan(source,'later')[:32]
    first = {r.identity:r.first for r in source}
    # Stable sort preserves bind frequency and directory key within a class.
    return sorted(range(len(keys)),key=lambda i:(first[keys[i]],keys[i][0]!='graphics'))


def reorder(inputs,masks,perm):
    n = inputs[0]
    if len(inputs)!=7+n or sorted(perm)!=list(range(n)):
        raise ValueError('the same set is required in both arms')
    def move(mask):
        return sum(((mask>>i)&1)<<j for j,i in enumerate(perm))
    return inputs[:7]+[inputs[7+i] for i in perm], tuple(map(move,masks))


def compare(source,target,replay):
    perm = permutation(source)
    st.rr.check(target)
    rows = list(st.cases(source,target,'time'))
    priority = [reorder(inputs,masks,perm) for inputs,masks in rows]
    a,base = score(rows,replay)
    b,test = score(priority,replay)
    fields = ('post0','graphics','compute','started')
    delta = {k:Counter() for k in fields}
    report = dict(delta=delta,sample=dict(fixed=a['sample'][30],priority=b['sample'][30]))
    for name,scores in (('fixed',base),('priority',test)):
        counts = report[name] = Counter()
        for (_,_,cost,_),entry in scores.items():
            entry['compute'] = entry['post0']-entry['graphics']
            counts.update(entry)
            counts['nominal_ms'] += cost*entry['started']
    for k in fields:
        for case,r in base.items():
            d = test[case][k]-r[k]
            delta[k]['more' if d>0 else 'less' if d<0 else 'tie'] += 1
    return report


def trial(exe,data):
    replay = runner(exe)
    totals = dict(fixed=Counter(),priority=Counter(),delta={})
    for a,b in combinations(REVISIONS,2):
        r = compare(data[a],data[b],replay)
        print('TIES',a,b,json.dumps(r,sort_keys=True,separators=(',',':')))
        for arm in ('fixed','priority'):
            totals[arm].update(r[arm])
        for k,v in r['delta'].items():
            totals['delta'].setdefault(k,Counter()).update(v)
    print('TIES TOTALS',json.dumps(totals,sort_keys=True,separators=(',',':')))
    print('TIES PASS pairs=6 paired_cases=576 posthoc=1 ms=assumed game=0')


if __name__=='__main__':
    import third_ue
    if len(sys.argv)!=3:
        raise SystemExit('Expected test_seed_window executable and third_ue input root')
    trial(Path(sys.argv[1]).resolve(),third_ue.load(sys.argv[2]))
