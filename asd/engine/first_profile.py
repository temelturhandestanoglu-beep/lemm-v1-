"""Read-only first-use replay. Local pinned files, no driver or PSO output.

All candidates and the order of the directory come from the same capture.
Even an algorithm blind to future frames can benefit from this information.
Slots count PSOs, not bytes. Costs are hypothetical frame counts, not timings.
"""
from collections import defaultdict
from heapq import heappop, heappush
import json
from pathlib import Path
from random import Random
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
import cache_audit
import ue_index
import ue_pair

MODES = ('raw', 'skip', 'shared')
CASES = ((1,8), (8,8), (32,8), (8,2), (8,32))


class Queue:
    """Directory positions only. Never receives frame numbers or bind counts."""
    def __init__(self, mode, catalog):
        self.mode = mode
        self.catalog = catalog
        self.cursor = 0
        self.seen = set()
        self.issued = set()
        self.related = []
        self.index = defaultdict(list)
        if mode == 'shared':
            for i, refs in enumerate(catalog):
                for key in refs:
                    self.index[key].append(i)

    def observe(self, batch):
        self.seen.update(batch)
        if self.mode == 'shared':
            for i in batch:
                for key in self.catalog[i]:
                    # Every reference enters the heap at most once.
                    for j in self.index.pop(key, ()):
                        heappush(self.related, j)

    def take(self):
        while self.related:
            i = heappop(self.related)
            if i not in self.seen and i not in self.issued:
                self.issued.add(i)
                return i
        while self.cursor < len(self.catalog):
            i = self.cursor
            self.cursor += 1
            if self.mode == 'raw' or (i not in self.seen and i not in self.issued):
                self.issued.add(i)
                return i
        return None


def replay(rows, mode, cost, cap, delay=0):
    """One serial worker. Start after requests, finish after cost frames.

    Any completion in the frame of first use is already late. A completed
    reservation holds its slot until first use. The naive raw arm spends
    a full job even on a stale entry, a counterfactual control only.
    held_frames integrates occupancy of completed, unused slots. It cannot
    estimate GPU memory consumption or driver retention.
    """
    if (mode not in MODES or type(cost) is not int or cost <= 0 or
            type(cap) is not int or cap <= 0 or type(delay) is not int or delay < 0 or not rows):
        raise ValueError('invalid replay parameters')
    requests = defaultdict(list)
    for i, (frame, _, _) in enumerate(rows):
        if type(frame) is not int or frame < 0:
            raise ValueError('missing first use')
        # Time zero of the replay clock is the first permitted start.
        # All earlier demand has already been observed when the gate opens.
        requests[max(0,frame-delay)].append(i)
    frames = sorted(requests, reverse=True)
    queue = Queue(mode, [refs for _,_,refs in rows])
    waiting = set()
    now = started = ready = stale = peak = held = 0
    worker = None
    # Jump between requests and completions, never iterate a frame gap.
    while frames:
        if frames[-1] == now:
            batch = requests.pop(frames.pop())
            queue.observe(batch)
            ready += len(waiting.intersection(batch))
            waiting.difference_update(batch)
        if worker and worker[0] == now:
            if worker[1] not in queue.seen:
                waiting.add(worker[1])
                peak = max(peak, len(waiting))
            worker = None
        if not frames:
            break
        if not worker and len(waiting) < cap:
            i = queue.take()
            if i is not None:
                started += 1
                stale += i in queue.seen
                worker = now+cost, i
        following = min(frames[-1],worker[0]) if worker else frames[-1]
        held += (following-now)*len(waiting)
        now = following
    return dict(ready=ready, started=started, stale=stale,
                late=started-ready-stale, peak=peak, held_frames=held)


def profile(blob):
    rows = []
    stats = ue_index._parse(blob, audit=rows)
    known = [f for f,_,_ in rows if f is not None]
    result = dict(version=stats['version'], rows=len(rows), known=len(known),
                  positive_binds=sum(b>0 for _,b,_ in rows), runs=None)
    if len(known) != len(rows):
        return result
    runs = []
    for cost,cap in CASES:
        runs.append(dict(cost=cost, cap=cap,
                         **{mode:replay(rows,mode,cost,cap) for mode in MODES}))
    # Fixed start delay reuses the 300-frame cutoff in ue_index. The slot
    # sweep below describes this capture, never a production recommendation.
    delayed = {str(cost):replay(rows,'skip',cost,8,300) for cost in (1,8,32)}
    sweep = [dict(cap=k, cost=8, **replay(rows,'skip',8,k)) for k in range(1,33)]
    # A sensitivity check, not 32 independent playthroughs. Only directory
    # positions change, with the same permutation used for both methods.
    tests = {'skip':[], 'shared':[]}
    for seed in range(32):
        moved = rows.copy()
        Random(seed).shuffle(moved)
        for mode in tests:
            tests[mode].append(replay(moved,mode,8,8)['ready'])
    result.update(frame0=known.count(0),next60=sum(0 < f <= 60 for f in known),
                  later=sum(f>60 for f in known),runs=runs,
                  skip_at_300_cap8=delayed,
                  skip_cost8_caps_1_to_32=[r['ready'] for r in sweep],
                  smallest_best_cap=max(sweep,key=lambda r:r['ready']),
                  shuffled_8_8={m:dict(n=len(a),low=min(a),high=max(a),total=sum(a))
                                for m,a in tests.items()})
    return result


def run(public, pair):
    results = {}
    for name in ('com','rogue','weird'):
        path = public/(name+'.bin')
        size = cache_audit.PINS[name][0]
        if path.is_symlink() or not path.is_file():
            raise ValueError('expected regular cache')
        with path.open('rb') as f:
            results[name] = profile(cache_audit.verified(name,f.read(size+1)))
    for name,platform in (('data1.verified',0),('sm6.verified',49)):
        blob = ue_pair.verified(pair/name,ue_pair.PINS[name])
        ue_pair.cache(blob,platform)
        results['a2_sm5' if platform==0 else 'a2_sm6'] = profile(blob)
    for name,result in results.items():
        print('FIRST '+name+' '+json.dumps(result,sort_keys=True))
    simulated = sum(r['runs'] is not None for r in results.values())
    print(f'FIRST PASS captures={len(results)} simulated={simulated} game=0 emitted=0 driver_calls=0')


if __name__ == '__main__':
    if len(sys.argv) != 3:
        raise SystemExit('Expected cache_audit and ue_pair input directories')
    run(Path(sys.argv[1]),Path(sys.argv[2]))
