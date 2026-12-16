"""Conservative admission of a previously ranked, application-owned lab catalog.
The comparisons only use preceding observations, never the pending request list.
The traffic and resource pressure in the experiment are synthetic.
"""
from pathlib import Path
from itertools import permutations
from statistics import median
import sys
from time import perf_counter_ns
sys.path.insert(0, str(Path(__file__).resolve().parent))
import scene


def forecast(loads, costs):
    """Leave a quarter of the shortest recent loading window for uncertainty."""
    x, y = list(loads)[-5:], list(costs)[-5:]
    if min(len(x),len(y)) < 3 or any(type(z) is not int or z <= 0 for z in x+y):
        return False
    return 4*median(y) <= 3*min(x)


class Gate:
    """Keep independent state per validated build, device and load context."""
    def __init__(self):
        self.bad = self.skip = 0

    def begin(self, enough, cpu_idle, memory_ok):
        if self.skip:
            self.skip -= 1
            return False
        return enough is True and cpu_idle is True and memory_ok is True

    def end(self, created, hits, races):
        if not (all(type(x) is int for x in (created,hits,races)) and
                min(hits,races)>=0 and hits+races<=created<=6):
            raise ValueError('inconsistent completed batch')
        self.bad = self.bad+1 if created==0 or 2*hits<created else 0
        if races or self.bad >= 2:
            self.bad, self.skip = 0, 3


def eligible(catalog):
    if (not 0 < len(catalog) <= 12 or
            any(type(x) is not int or not 0 <= x < 12 for x in catalog) or
            len(set(catalog))!=len(catalog)):
        return ()
    return tuple(catalog)


def select(catalog, gate, enough, cpu_idle, memory_ok):
    if not gate.begin(enough,cpu_idle,memory_ok):
        return ()
    return eligible(catalog)[:6]


class History:
    """One immutable, validated catalog per context. No persisted game data."""
    def __init__(self, catalog):
        self.catalog = eligible(catalog)
        self.last = ()

    def observed(self, mask):
        if type(mask) is not int or not 0 < mask < 4096 or mask.bit_count()!=6:
            raise ValueError('invalid completed WARP observation')
        self.last = (*self.last[-1:],mask)

    def candidates(self):
        if len(self.last)<2:
            return self.catalog[:6]
        common = self.last[0] & self.last[1]
        return tuple(k for k in self.catalog if (1<<k) & common)[:6]


def compare(catalog, enough, planning):
    # The route is supplied to the renderer, never to the selection policy.
    arms = ('direct','guarded','adapt')
    orders = list(permutations(arms))*2
    n=0
    for group, routes in [('same',['same']*12), ('mixed',['mixed']*12),
                          ('changed',['changed']*12), ('flip',['same','changed']*6),
                          ('shift',['same']*4+['changed']*8)]:
        rows = {a:[] for a in arms}
        gates = {a:Gate() for a in arms}
        recent = History(catalog)
        for i,(order,route) in enumerate(zip(orders,routes,strict=True)):
            for arm in order:
                gate = gates[arm]
                if arm=='direct':
                    z = scene.sample(route,'direct',1024)
                else:
                    def schedule():
                        source = recent.candidates() if arm=='adapt' else catalog
                        return select(source,gate,enough,True,True)
                    z = scene.sample(route,'early',1024,schedule=schedule)
                start = perf_counter_ns()
                if arm=='adapt':
                    recent.observed(z['seen'])
                if z['workers']:
                    gate.end(z['created'],z['hits'],z['race'])
                z['feedback_ns'] = perf_counter_ns()-start if arm!='direct' else 0
                if ((not enough or (arm=='adapt' and group=='flip' and i>=2))
                        and (z['workers'] or z['created'])):
                    raise ValueError('inadmissible work')
                rows[arm].append(z)
                n += 1
                print(f'LRAW {group} {arm} {i} '+' '.join(f'{k}={v}' for k,v in z.items()))
            if len({rows[a][-1]['mip'] for a in arms})!=1:
                raise ValueError('different load')
        for arm,batch in rows.items():
            def total(k):
                return sum(z[k] for z in batch)
            cost = total('total_ns')+total('feedback_ns')+(0 if arm=='direct' else planning)
            print(f'LEARN {group} arm={arm} n={len(batch)} starts={total("workers")} '
                  f'hits={total("hits")} extra={total("extra")} races={total("race")} '
                  f'wc={total("worker_cycles")} pc={total("process_cycles")} '
                  f'feedback_ns={total("feedback_ns")} sum_ns={total("total_ns")} with_catalog_ns={cost}')
    print(f'LEARN PASS measurements={n} admit={int(enough)} adapter=WARP game=0')


def run():
    # Charge the one-off synthetic catalog and pin check, including reading the
    # lab source. The direct arm has no catalog. No per-frame parsing.
    start = perf_counter_ns()
    history = scene.order()
    planning = perf_counter_ns()-start
    if history != list(scene.HISTORY):
        raise ValueError('unrecognized WARP fixture')
    # Separate controls collected before the comparison. A real loader without
    # equivalent observations must abstain, never launch extra calibration passes.
    predicted = {}
    for side in (1024,256):
        rows = [scene.sample('same','direct',side) for _ in range(5)]
        delay = [row['load_ns'] for row in rows]
        cost = [row['demand_ns'] for row in rows]
        predicted[side] = forecast(delay,cost)
        print(f'WINDOW train side={side} load_min_ns={min(delay)} demand_median_ns={median(cost)} '
              f'admit={int(predicted[side])} load_series={delay} demand_series={cost}')
    print(f'WINDOW catalog_ns={planning} recipes={len(history)}')
    count = 0
    for group, route, side, passes in [
            ('match','same',1024,8),('partial','mixed',1024,8),
            ('miss','changed',1024,8),('short','same',256,8),
            ('sudden','same',256,4),('pressure','same',1024,4)]:
        gates = Gate()
        # In 'sudden' only, simulate a transition that unexpectedly becomes
        # shorter than the previous observations. No access to future hits.
        enough = predicted[1024 if group=='sudden' else side]
        arms={'direct':[], 'guarded':[]}
        starts=0
        for i in range(passes):
            cpu_idle = not(group=='pressure' and i%2==0)
            memory_ok = not(group=='pressure' and i%2==1)
            for arm in (('guarded','direct') if i%2 else ('direct','guarded')):
                if arm=='direct':
                    z = scene.sample(route,'direct',side)
                else:
                    z = scene.sample(route,'early',side,
                         schedule=lambda: select(history,gates,enough,cpu_idle,memory_ok))
                    if z['workers']:
                        starts+=1
                        gates.end(z['created'],z['hits'],z['race'])
                    if not (enough and cpu_idle and memory_ok) and (z['workers'] or z['created']):
                        raise ValueError('forbidden speculative work')
                arms[arm].append(z)
                count += 1
                print(f'GRAW {group} {arm} {i} '+' '.join(f'{k}={v}' for k,v in z.items()))
            if arms['guarded'][-1]['mip'] != arms['direct'][-1]['mip']:
                raise ValueError('different load')
        if group=='miss' and starts>4:
            raise ValueError('consecutive misses did not back off')
        if group=='pressure' and starts:
            raise ValueError('pressure gate')
        if group=='sudden' and arms['guarded'][0]['race'] and starts != 1:
            raise ValueError('late result did not trigger cooldown')
        for arm,rows in arms.items():
            def mid(k):
                return median(r[k] for r in rows)
            def total(k):
                return sum(r[k] for r in rows)
            wins=sum(a['total_ns']<b['total_ns'] for a,b in zip(rows,arms['direct']))
            print(f'WINDOW {group} arm={arm} n={len(rows)} starts={total("workers")} hits={total("hits")} '
                  f'extra={total("extra")} races={total("race")} wins={wins} '
                  f'wc={total("worker_cycles")} pc={total("process_cycles")} '
                  f'first_us={mid("first_total_ns")/1000:.1f} demand_us={mid("demand_ns")/1000:.1f} '
                  f'total_us={mid("total_ns")/1000:.1f} sum_ns={total("total_ns")} '
                  f'with_catalog_ns={total("total_ns")+(planning if arm=="guarded" else 0)}')
    print(f'WINDOW PASS measurements={count} controls=10 game=0 adapter=WARP')
    compare(history,predicted[1024],planning)


if __name__=='__main__':
    run()
