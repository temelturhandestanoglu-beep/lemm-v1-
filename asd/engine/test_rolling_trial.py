"""Bounded chronological queue. No game or driver access."""
from itertools import combinations
from pathlib import Path
from random import Random
import sys
import unittest

sys.path.insert(0,str(Path(__file__).resolve().parent))
from test_seed_trial import row
import rolling_trial as rt


def run(source,target,lead=0,cost=2,busy=30,owned=frozenset()):
    return rt.rolling(rt.forecast(source),target,lead,30,cost,busy,owned)



def windows(order,target,lead,fps,cost,busy):
    # Independent event calculation. Future arrival times are used here only
    # to assign outcomes and release dates to jobs already selected.
    def ms(frame):
        return lead+frame*1000//fps
    arrivals = {r.identity:r.first for r in target if r.first<=300}
    end = ms(300)
    index = free = 0
    release = []
    counts = dict(started=0,peak=0,zero=0,post0=0,early=0,graphics=0,late=0,expired=0,unused=0)
    for window in range(200,end,100):
        for _ in range({30:6,60:3,75:1,90:0}[busy]):
            t = max(window,free)
            if len(release)==32:
                t = max(t,min(release))
            if t>=window+100:
                break
            release = [when for when in release if when>t]
            while index<len(order):
                key,prior = order[index]
                index += 1
                frame = arrivals.get(key,301)
                if ms(frame)<=t:
                    continue
                if ms(prior)<=t+cost:
                    counts['expired'] += 1
                    continue
                counts['started'] += 1
                counts['peak'] = max(counts['peak'],len(release)+1)
                free = t+cost
                release.append(max(free,ms(frame)))
                if frame==301:
                    counts['unused'] += 1
                elif ms(frame)<=free:
                    counts['late'] += 1
                elif frame==0:
                    counts['zero'] += 1
                else:
                    counts['post0'] += 1
                    counts['early'] += frame<=60
                    counts['graphics'] += key[0]=='graphics'
                break
            else:
                return counts
    return counts


class RollingTrial(unittest.TestCase):
    def test_independent_window_replay(self):
        rng=Random(932)
        for _ in range(32):
            source = [row(i,rng.randrange(350),bool(i%2)) for i in range(110)]
            target = [row(i,rng.randrange(350),bool(i%2)) for i in rng.sample(range(128),88)]
            args = (rt.forecast(source),target,rng.randrange(1000),rng.choice((30,60)),
                    rng.randrange(1,45),rng.choice((30,60,75,90)))
            self.assertEqual(rt.rolling(*args),windows(*args))


    def test_totals_use_paired_grid(self):
        source = [row(i,40 if i<33 else 140) for i in range(1,48)]
        r = rt.compare(source,source)
        summary = rt.aggregate([r,r])
        self.assertEqual(sum(summary['delta'].values()),192)
        for arm in ('rolling','fixed'):
            self.assertEqual(summary[arm]['started'],2*r['totals'][arm]['started'])

    def test_recycle_after_first_use(self):
        rows = [row(i,60 if i<=32 else 100,True) for i in range(1,61)]
        r = run(rows,rows)
        self.assertEqual((r['started'],r['peak'],r['early'],r['post0'],r['graphics']),
                         (60,32,32,60,60))
        # 32 unmatched candidates cannot be evicted using future knowledge.
        r = run(rows,rows[32:])
        self.assertEqual((r['started'],r['post0'],r['unused']),(32,0,32))

    def test_known_owner_or_request_prevents_work(self):
        source = [row(i,90) for i in range(1,5)]
        target = [row(1,0),row(2,3),row(3,80),row(4,100)]
        r = run(source,target,owned={source[2].identity})
        self.assertEqual((r['started'],r['post0']),(1,1))
        # Changing a future demand cannot suppress an already started job.
        target[-1] = row(5,10)
        r = run(source,target,owned={source[2].identity})
        self.assertEqual((r['started'],r['unused']),(1,1))

    def test_boundaries_and_busy(self):
        source = [row(1,0),row(2,6),row(3,7),row(4,300),row(5,301)]
        self.assertEqual(len(rt.forecast(source)),3)
        r = run(source,source)
        self.assertEqual((r['expired'],r['post0']),(0,2))  # frame 6 was already requested
        r = run(source,[row(2,100),row(3,90),row(4,200)],cost=32)
        self.assertEqual((r['expired'],r['post0']),(1,2))
        self.assertEqual(run(source,source,busy=90)['started'],0)

    def test_actual_completion_tie_and_prior_deadline(self):
        # 30 FPS. Frame 9 arrives exactly 100 ms after the first window opens.
        r = run([row(1,20)],[row(1,9)],cost=100)
        self.assertEqual((r['late'],r['post0']),(1,0))
        r = run([row(1,9)],[row(1,20)],cost=100)
        self.assertEqual((r['expired'],r['started']),(1,0))

    def test_forecast_uses_the_existing_tiebreak(self):
        a = [row(2,34),row(3,33),row(1,34,True,binds=99)]
        self.assertEqual([key[1] for key,_ in rt.forecast(a)],[3,1,2])
        with self.assertRaises(ValueError):
            rt.forecast(a+a)


def verify(data):
    n = 0
    for a,b in combinations(rt.REVISIONS,2):
        source,target = data[a],data[b]
        order = rt.forecast(source)
        opening = {r.identity for r in source if r.first==0}
        current = {r.identity for r in target if r.first==0}
        # In the absence of any ownership hints, no slot can be freed before
        # the opening. The timed gate must therefore agree with this two-arm
        # offline calculation. Do not use the target opening for scheduling.
        union = len(opening|current)
        match = union and len(opening&current)/union >= 0.75
        for inputs,_ in rt.st.cases(source,target,'time'):
            args = (order,target,*inputs[1:5])
            if rt.rolling(*args)!=windows(*args):
                raise AssertionError((a,b,inputs[:7]))
            expected = windows(order if match else order[:32],*args[1:])
            if rt.rolling(*args,opening=opening)!=expected:
                raise AssertionError(('opening',a,b,inputs[:7]))
            n += 1
    print(f'ROLLING ORACLE PASS rolling={n} gated={n}')


if __name__=='__main__':
    if len(sys.argv)==3 and sys.argv[1]=='--pinned':
        import third_ue
        verify(third_ue.load(sys.argv[2]))
    elif len(sys.argv)==3 and sys.argv[1]=='--ci':
        import protected_trial
        import same_frame
        import third_trial
        exe = Path(sys.argv[2]).resolve()
        data = third_trial.trial(exe,'--pinned-public')
        verify(data)
        same_frame.trial(exe,data)
        protected_trial.trial(data,rt.st.rr.rogue_pair.load('--pinned-public'))
    else:
        unittest.main()
