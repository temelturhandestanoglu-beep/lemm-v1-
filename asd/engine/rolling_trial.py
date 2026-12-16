"""Exploratory follow-up chosen after inspecting the last Atelier recording.

One simulated worker. Counts of submitted jobs measure work volume, not CPU
time. This is neither a new held-out test nor an estimate of frame-time gain.
"""
from collections import Counter, defaultdict, deque
from itertools import combinations
import json
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parent))
from third_trial import REVISIONS, st

CAP = 32
LIMIT = {30:6,60:3,75:1,90:0}


def forecast(source):
    frames = {r.identity:r.first for r in source}
    return tuple((key,frames[key]) for key in st.rr.plan(source,'later') if frames[key]<=300)


def protected(source,extra):
    """Keep the mixed launch window even when a source ordinal exceeds 300.

    The observation horizon limits only additional predictions. Extra counts
    candidates, not slots. The runtime admission cap is still 32 including
    the worker. Extra jobs cannot displace any of the original choices.
    """
    if extra is not None and (type(extra) is not int or extra<0):
        raise ValueError('bad extra candidate budget')
    initial = st.mixed(source,CAP)
    chosen = set(initial)
    tail = tuple(item for item in forecast(source) if item[0] not in chosen)
    return tuple((key,60) for key in initial)+tail[:extra]


def similar(prior,current):
    # Post-hoc selection only. Never substitutes for a trusted build binding.
    union=prior|current
    return bool(union) and len(prior&current)*4>=len(union)*3


def rolling(order,target,lead,fps,cost,busy,owned=frozenset(),*,opening=None):
    """Use only requests observed through the current simulated tick.

    The source first frame is the estimated deadline. Unknown future
    demand cannot remove an entry. An unused ready slot stays occupied
    through frame 300. No cancellation, eviction, duplicate or retry.
    """
    def tick(frame):
        return lead+1000*frame//fps
    queue = deque((k,tick(frame)) for k,frame in order)
    allow_extra = opening is None
    demand = defaultdict(list)
    for r in target:
        if r.first<=300:
            demand[tick(r.first)].append(r)
    held,seen = set(),set(owned)
    worker = None
    result = dict(started=0,peak=0,zero=0,post0=0,early=0,graphics=0,late=0,expired=0)
    # Two 100 ms intervals precede the first grant, matching seed_trial.
    limit = LIMIT[busy]
    credits = 0
    for t in range(tick(300)+1):
        if t>=200 and t%100==0:
            credits = limit
        for r in demand.get(t,()):
            k = r.identity
            seen.add(k)
            if k in held:
                held.remove(k)
                result['zero' if r.first==0 else 'post0'] += 1
                result['early'] += 0<r.first<=60
                result['graphics'] += r.first>0 and r.kind=='graphics'
        # Before the first batch there is no evidence about this run. Commit
        # at most the initial 32 candidates. Never consult a future batch.
        if opening is not None and t==lead:
            allow_extra=similar(opening,{r.identity for r in demand.get(t,())})
        if worker and worker[0]==t:
            if worker[1] in seen:
                result['late'] += 1
            else:
                held.add(worker[1])
            worker = None
        if worker or not credits or len(held)>=CAP:
            continue
        while queue:
            if not allow_extra and len(order)-len(queue)>=CAP:
                break
            key,deadline = queue.popleft()
            if key in seen:
                continue
            if t+cost>=deadline:
                result['expired'] += 1
                continue
            worker = t+cost,key
            credits -= 1
            result['started'] += 1
            result['peak'] = max(result['peak'],len(held)+1)
            break
    result['unused'] = len(held)
    if (worker or result['peak']>CAP or
            result['started']!=sum(result[k] for k in ('zero','post0','late','unused'))):
        raise ValueError('broken slot accounting')
    return result


def fixed(inputs,masks):
    # Same chronological first 32, launch until 60, observe until 300.
    started,used,late = st.reference(inputs)
    early,zero,graphics,after = masks
    post = used & (early|after)
    return dict(started=started.bit_count(),post0=post.bit_count(),zero=(used&zero).bit_count(),
                early=(used&early).bit_count(),graphics=(post&graphics).bit_count(),
                late=late.bit_count(),unused=(started & ~(used|late)).bit_count())


def compare(source,target):
    st.rr.check(target)
    order = forecast(source)
    opening = {r.identity for r in source if r.first==0}
    sample = {}
    delta = dict(win=0,tie=0,loss=0)
    totals = {arm:defaultdict(int) for arm in ('fixed','rolling','gated')}
    gate_delta = Counter()
    peak = 0
    for inputs,masks in st.cases(source,target,'time'):
        lead,fps,cost,busy = inputs[1:5]
        a = fixed(inputs,masks)
        b = rolling(order,target,lead,fps,cost,busy)
        g = rolling(order,target,lead,fps,cost,busy,opening=opening)
        peak = max(peak,b['peak'])
        if (lead,fps,cost)==(500,30,8):
            sample[busy] = dict(fixed=a,rolling=b,gated=g)
        for arm,result in (('fixed',a),('rolling',b),('gated',g)):
            for key in a:
                totals[arm][key] += result[key]
        d = b['post0']-a['post0']
        delta['win' if d>0 else 'loss' if d<0 else 'tie'] += 1
        gain = g['post0']-a['post0']
        gate_delta['win' if gain>0 else 'loss' if gain<0 else 'tie'] += 1
    observed={r.identity for r in target if r.first==0}
    return dict(candidates=len(order),target_post0=sum(0<r.first<=300 for r in target),
                common=len(opening&observed),union=len(opening|observed),gate_delta=gate_delta,
                target_graphics=sum(0<r.first<=300 and r.kind=='graphics' for r in target),
                sample=sample,totals=totals,delta=delta,peak=peak)


def aggregate(reports):
    # Repeated scenarios, not unique PSOs or independent playthroughs.
    totals = dict(fixed=Counter(),rolling=Counter(),delta=Counter(),gated=Counter(),gate_delta=Counter())
    for r in reports:
        totals['delta'].update(r['delta'])
        totals['gate_delta'].update(r['gate_delta'])
        for arm in ('fixed','rolling','gated'):
            totals[arm].update(r['totals'][arm])
    return totals


if __name__=='__main__':
    import third_ue
    if len(sys.argv)!=2:
        raise SystemExit('Expected third_ue input root')
    data = third_ue.load(sys.argv[1])
    reports = []
    for a,b in combinations(REVISIONS,2):
        r = compare(data[a],data[b])
        print('ROLLING',a,b,json.dumps(r,sort_keys=True,separators=(',',':')))
        reports.append(r)
    totals = aggregate(reports)
    print('ROLLING TOTALS',json.dumps(totals,sort_keys=True,separators=(',',':')))
    cases = sum(totals['delta'].values())
    print(f'ROLLING PASS paired_cases={cases} posthoc=1 load=synthetic ms=assumed game=0')
