"""Prospective next-set predictions for approved lab states. No game telemetry."""
from pathlib import Path
from random import Random
from time import perf_counter_ns
import sys
sys.path.insert(0, str(Path(__file__).resolve().parent))
import scene
from window import Gate, History, forecast, select


class Transition(History):
    """Reuse a recurring suffix. Otherwise admit only stable shared states."""
    def observed(self, mask):
        old=self.last
        super().observed(mask)  # validate the completed set before modifying history
        self.last=(*old[-11:],mask)

    def candidates(self):
        h=self.last
        if len(h)<2:
            return self.catalog[:6]
        common=h[-1] & h[-2]
        # For a period p, require two complete copies ending right now.
        # A fresh deviation breaks that period immediately. No route labels.
        for p in range(1, len(h)//2+1):
            if h[-p:]==h[-2*p:-p]:
                common=h[-p]
                break
        else:
            # When a route is changing, avoid starting a whole worker for
            # chance overlaps that did not persist across the preceding visit.
            if len(h)>2:
                common &= h[-3]
        return tuple(i for i in self.catalog if (1<<i)&common)[:6]


def mask(name):
    return sum(1<<i for i in scene.ROUTES[name])


def cases():
    a,b,c='same','changed','mixed'
    return dict(match=[a]*12,flip=[a,b]*6,triangle=[a,b,c]*4,
                branch=[a,b,a,c]*3,shift=[a]*4+[b]*8,
                broken=[a,b,a,b,c,c,c,a,a,c,b,b],
                irregular=[b,c,a,c,c,b,a,b,b,c,a,b])


def trace(seq, policy):
    return replay((mask(name) for name in seq),policy)


def replay(sequence,policy):
    pred,gate=policy(scene.HISTORY),Gate()
    hits=extra=0
    for seen in sequence:
        ids=select(pred.candidates(),gate,True,True,True)
        used=sum((seen>>i)&1 for i in ids)
        hits+=used
        extra+=len(ids)-used
        if ids:
            gate.end(len(ids),used,0)
        pred.observed(seen)
    return hits,extra


def stress():
    # Distinct legal draw sets, unrelated to the three registered routes.
    # All admitted work finishes on time here. This is a coverage test only.
    for label in ('recurring','interrupted','uncorrelated'):
        totals={History:[0,0],Transition:[0,0]}
        for seed in range(128):
            rng=Random(40009+seed)
            def draw():
                return sum(1<<i for i in rng.sample(range(8),4)+rng.sample(range(8,12),2))
            period=2+seed%5
            pat=[draw() for _ in range(period)]
            sequence=[pat[i%period] if label=='recurring' or
                      (label=='interrupted' and rng.random()>=0.15) else draw() for i in range(72)]
            for method in totals:
                h,e=replay(sequence,method)
                totals[method][0]+=h
                totals[method][1]+=e
        for method,(h,e) in totals.items():
            print(f'ROUTE CPU {label} arm={method.__name__} visits={128*72} requests={128*72*6} hits={h} extra={e}')


def bench():
    start=perf_counter_ns()
    catalog=scene.order()
    planning=perf_counter_ns()-start
    if tuple(catalog)!=scene.HISTORY:
        raise ValueError('unrecognized WARP catalog')
    controls=[scene.sample('same','direct',1024) for _ in range(5)]
    enabled=forecast((r['load_ns'] for r in controls),(r['demand_ns'] for r in controls))
    print(f'ROUTE START catalog_ns={planning} admit={int(enabled)} controls=5')
    arms=('direct','fixed','previous','cycle')
    # Williams design: balance every arm and immediate predecessor.
    orders=[tuple(arms[(i+j)%4] for j in (0,1,3,2)) for i in range(4)]
    count=0
    for group,seq in cases().items():
        rows={arm:[] for arm in arms}
        history=dict(previous=History(catalog),cycle=Transition(catalog))
        gates={arm:Gate() for arm in arms}
        for i,route in enumerate(seq):
            for arm in orders[i%4]:
                if arm=='direct':
                    z=scene.sample(route,'direct',1024)
                else:
                    def plan():
                        source=history[arm].candidates() if arm in history else catalog
                        return select(source,gates[arm],enabled,True,True)
                    z=scene.sample(route,'early',1024,schedule=plan)
                start=perf_counter_ns()
                if arm in history:
                    history[arm].observed(z['seen'])
                if z['workers']:
                    gates[arm].end(z['created'],z['hits'],z['race'])
                z['feedback_ns']=perf_counter_ns()-start if arm!='direct' else 0
                if z['workers'] and (not enabled or arm=='direct'):
                    raise ValueError('admission')
                rows[arm].append(z)
                count+=1
                print(f'RRAW {group} {arm} {i} '+' '.join(f'{k}={v}' for k,v in z.items()))
            if len({rows[a][-1]['mip'] for a in arms})!=1:
                raise ValueError('workload mismatch')
        for arm,batch in rows.items():
            def total(k):
                return sum(r[k] for r in batch)
            cost=total('total_ns')+total('feedback_ns')+(0 if arm=='direct' else planning)
            print(f'ROUTE {group} arm={arm} n={len(batch)} starts={total("workers")} hits={total("hits")} '
                  f'extra={total("extra")} races={total("race")} wc={total("worker_cycles")} '
                  f'pc={total("process_cycles")} feedback_ns={total("feedback_ns")} with_catalog_ns={cost}')
    print(f'ROUTE PASS processes={count} pixels={count*128} values={count*2} game=0 adapter=WARP')


if __name__=='__main__':
    stress()
    if '--cpu' not in sys.argv:
        bench()
