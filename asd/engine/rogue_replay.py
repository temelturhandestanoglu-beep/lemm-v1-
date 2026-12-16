"""Fixed-budget simulation across recordings. No compilation or device calls.

Rank only the source. Missing targets still occupy a slot, and a request for
a target-only state cannot teach the worker a new recipe. Matching a row
does not grant permission to construct a PSO or establish build compatibility.
"""
from collections import defaultdict, deque
import json
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parent))
import rogue_pair

MODES = ('file','first','later','frequent','early')
# Hypothetical frames per job, completed-slot capacity, already filled before 0.
CASES = ((1,8,0),(8,8,0),(32,8,0),(8,2,0),(8,32,0),
         (8,8,8),(8,16,16),(8,24,24),(8,32,32))


def check(rows):
    if (not rows or any(type(r.first) is not int or r.first < 0 for r in rows)
            or len({r.identity for r in rows}) != len(rows)):
        raise ValueError('incomplete or duplicate rows')


def plan(source,mode):
    check(source)
    if mode not in MODES:
        raise ValueError('unknown order')
    rows = list(source)
    if mode in ('later','frequent','early'):
        rows = [r for r in rows if r.first > 0 and (mode!='early' or r.first<=60)]
    if mode == 'frequent':
        rows.sort(key=lambda r:(-r.binds,r.first,r.key))
    elif mode != 'file':
        rows.sort(key=lambda r:(r.first,-r.binds,r.key))
    return tuple(r.identity for r in rows)


def simulate(order,target,cost,cap,pre):
    """One worker. Same-frame completion misses. No evictions or retries.

    A prefilled slot models a job already completed before the counter
    started, even when that row is absent in the target. Neither prefill
    nor the order can see any target row. The interval ends at last demand.
    """
    if (any(type(x) is not int for x in (cost,cap,pre)) or cost<=0 or cap<=0
            or not 0<=pre<=cap or len(set(order))!=len(order)):
        raise ValueError('invalid budget or schedule')
    held = set(order[:pre])
    pending = deque(order[pre:])
    result = dict(started=len(held),peak=len(held),ready0=0,early=0,later=0,late=0,unused=0)
    check(target)
    demand = defaultdict(set)
    for r in target:
        demand[r.first].add(r.identity)
    frames = sorted(demand,reverse=True)
    seen = set()
    worker = None
    t = 0
    while frames:
        if frames[-1]==t:
            batch = demand.pop(frames.pop())
            seen.update(batch)
            result['ready0' if t==0 else 'early' if t<=60 else 'later'] += len(held & batch)
            held.difference_update(batch)
        if worker and worker[0]==t:
            if worker[1] in seen:
                result['late'] += 1
            else:
                held.add(worker[1])
                result['peak'] = max(result['peak'],len(held))
            worker = None
        if not frames:
            break
        if not worker and len(held)<cap:
            while pending and pending[0] in seen:
                pending.popleft()
            if pending:
                worker = t+cost,pending.popleft()
                result['started'] += 1
        t = min(frames[-1],worker[0]) if worker else frames[-1]
    result['unused'] = len(held)
    if worker:
        result['late' if worker[1] in seen else 'unused'] += 1
    return result


def compare(source,target):
    orders = {m:plan(source,m) for m in MODES}
    observed = {r.identity for r in target}
    runs = []
    for cost,cap,pre in CASES:
        outcomes = {m:simulate(order,target,cost,cap,pre) for m,order in orders.items()}
        runs.append(dict(cost=cost,cap=cap,pre=pre,outcomes=outcomes))
    # Descriptive overlap is computed after simulation and never used to rank.
    overlap = {}
    for kind in ('graphics','compute'):
        old = {k for k in orders['early'] if k[0]==kind}
        new = {r.identity for r in target if 0<r.first<=60 and r.identity[0]==kind}
        overlap[kind] = dict(source=len(old),target=len(new),both=len(old & new))
    return dict(source=len(source),target=len(target),early_overlap=overlap,
                absent=len(set(orders['file'])-observed),
                absent_source_zero=sum(r.first==0 and r.identity not in observed for r in source),
                unseen=len(observed-set(orders['file'])),
                frame0=sum(r.first==0 for r in target),
                early=sum(0<r.first<=60 for r in target),
                later=sum(r.first>60 for r in target),runs=runs)


if __name__ == '__main__':
    if len(sys.argv)!=2:
        raise SystemExit('Expected rogue_pair input directory or --pinned-public')
    a,b = rogue_pair.load(sys.argv[1])
    for label,src,dst in (('forward',a,b),('reverse',b,a)):
        print('TRANSFER '+label+' '+json.dumps(compare(src,dst),sort_keys=True))
    print('TRANSFER PASS recordings=2 directions=2 game=0 driver_calls=0')
