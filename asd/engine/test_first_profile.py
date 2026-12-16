"""Tiny independent frame-by-frame oracle for the sparse, offline experiment."""
from pathlib import Path
from random import Random
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_ue_order import capture
import first_profile as fp


def slow(rows, mode, cost, cap, delay):
    todo = list(range(len(rows)))
    seen, refs, waiting = set(), set(), set()
    ready = started = stale = peak = late = held = 0
    worker = None
    for frame in range(max(r[0] for r in rows)+1):
        for i, (first, _, keys) in enumerate(rows):
            if frame == first:
                seen.add(i)
                refs.update(keys)
                if i in waiting:
                    waiting.remove(i)
                    ready += 1
        if worker is not None and worker[0] == frame:
            i = worker[1]
            if i in seen:
                late += 1
            else:
                waiting.add(i)
                peak = max(peak,len(waiting))
            worker = None
        if len(seen) == len(rows):
            break
        held += len(waiting)
        if frame < delay or worker is not None or len(waiting) >= cap:
            continue
        if mode != 'raw':
            todo = [i for i in todo if i not in seen]
        if mode == 'shared':
            todo.sort()
            todo.sort(key=lambda i:not (rows[i][2] & refs))
        if todo:
            i = todo.pop(0)
            stale += i in seen
            started += 1
            worker = frame+cost, i
    return dict(ready=ready, started=started, stale=stale, peak=peak,
                late=late + int(worker is not None) - stale, held_frames=held)


class FirstProfile(unittest.TestCase):
    def test_live_observation_changes_priority(self):
        # Shared shader ids still refer to separate PSOs.
        a = [(0,1,{1}), (20,3,{2}), (4,1,{1})]
        self.assertEqual(fp.replay(a,'raw',2,1),
                         dict(ready=1,started=2,stale=1,late=0,peak=1,held_frames=16))
        self.assertEqual(fp.replay(a,'skip',2,1)['ready'],1)
        self.assertEqual(fp.replay(a,'shared',2,1)['ready'],2)
        # No peeking at future demand or sorting by final bind totals.
        b = [(0,1,{1}), (4,999,{2}), (20,1,{1})]
        self.assertEqual(fp.replay(b,'shared',2,1)['ready'],1)

    def test_tie_is_too_late_and_zero_is_not_an_opportunity(self):
        a = [(0,1,{1}),(4,3,{2}),(4,1,{3})]
        self.assertEqual(fp.replay(a,'skip',4,3),
                         dict(ready=0,started=1,stale=0,late=1,peak=0,held_frames=0))
        self.assertEqual(fp.replay(a[:1],'raw',1,1)['started'],0)

    def test_sparse(self):
        a = [(0,1,{1}),(2**62,1,{2}),(2**62,1,{3})]
        self.assertEqual(fp.replay(a,'skip',8,1)['ready'],1)

    def test_oracle(self):
        rng = Random(548)
        for _ in range(120):
            a = [(rng.randrange(40),rng.randrange(8),{rng.randrange(4),rng.randrange(8)})
                 for i in range(rng.randrange(1,22))]
            cap, cost = rng.randrange(1,8), rng.randrange(1,12)
            delay = rng.randrange(45)
            for mode in ('raw','skip','shared'):
                self.assertEqual(fp.replay(a,mode,cost,cap,delay),slow(a,mode,cost,cap,delay))

    def test_incomplete_has_no_prediction(self):
        a = capture([(1,0,-1,10,234,1),(2,1,0,2,1,2)])
        result = fp.profile(a)
        self.assertEqual((result['known'],result['positive_binds']),(1,2))
        self.assertIsNone(result['runs'])
        with self.assertRaises(ValueError):
            fp.profile(a[:-1])
        for mode,cost,cap in (('binds',1,1),('raw',True,1),('skip',0,1),('skip',1,0)):
            with self.assertRaises(ValueError):
                fp.replay([(0,1,{1})],mode,cost,cap)

    def test_profile(self):
        rows = [(1,0,0,1,1,1),(2,1,8,9,1,2),(3,0,80,85,1,3)]
        # The fixture shuffles its directory. In the default permutation
        # the state for frame 80 starts first and waits from 8 to 80.
        self.assertEqual(fp.profile(capture(rows))['smallest_best_cap']['held_frames'],72)
        # In this permutation the state for frame 8 starts first, arrives
        # too late, and the state for frame 80 then waits from 16 to 80.
        result = fp.profile(capture(rows,seed=5))
        self.assertEqual((result['frame0'],result['next60'],result['later']), (1,1,1))
        self.assertEqual(result['runs'][0]['skip']['ready'],2)
        self.assertEqual(result['smallest_best_cap']['cap'],1)
        self.assertEqual(result['smallest_best_cap']['held_frames'],64)


def pinned(path):
    # Local-only extra check. Release and CI inputs never need game data.
    if path.is_symlink() or not path.is_file():
        raise ValueError('expected regular file')
    with path.open('rb') as f:
        data = fp.cache_audit.verified('rogue', f.read(fp.cache_audit.PINS['rogue'][0]+1))
    rows = []
    fp.ue_index._parse(data,audit=rows)
    scenarios = [(mode,c,k,0) for c,k in fp.CASES for mode in fp.MODES]
    scenarios.extend(('skip',c,8,300) for c in (1,8,32))
    scenarios.extend(('skip',8,k,0) for k in (19,20))
    for args in scenarios:
        if fp.replay(rows,*args) != slow(rows,*args):
            raise AssertionError(args)
    print(f'FIRST ORACLE PASS rows={len(rows)} comparisons={len(scenarios)}')


if __name__ == '__main__':
    if len(sys.argv)==3 and sys.argv[1]=='--pinned':
        pinned(Path(sys.argv[2]))
    else:
        unittest.main()
