"""Cross-profile tests. The target cannot add or prune forecast candidates."""
from pathlib import Path
from random import Random
import sys
from types import SimpleNamespace
import unittest

sys.path.insert(0,str(Path(__file__).resolve().parent))
import rogue_replay as rr


def row(key,first,binds=1,digest=b'a'):
    return SimpleNamespace(identity=('graphics',key,digest),first=first,key=key,binds=binds)


def slow(order,target,cost,cap,pre):
    pending = list(order[pre:])
    held = set(order[:pre])
    worker = None
    seen = set()
    result = dict(started=pre,peak=pre,ready0=0,early=0,later=0,late=0,unused=0)
    for t in range(max(r.first for r in target)+1):
        for r in target:
            if r.first == t:
                seen.add(r.identity)
                if r.identity in held:
                    held.remove(r.identity)
                    result['ready0' if t==0 else 'early' if t<=60 else 'later'] += 1
        if worker is not None and t == worker[0]:
            if worker[1] in seen:
                result['late'] += 1
            else:
                held.add(worker[1])
                result['peak'] = max(result['peak'],len(held))
            worker = None
        if len(seen)==len(target):
            break
        pending = [k for k in pending if k not in seen]
        if worker is None and pending and len(held)<cap:
            worker = t+cost,pending.pop(0)
            result['started'] += 1
    result['unused'] = len(held)
    if worker:
        result['late' if worker[1] in seen else 'unused'] += 1
    return result


class Replay(unittest.TestCase):
    def test_previous_zero_can_block_a_slot(self):
        train = [row(1,0),row(2,20),row(3,10)]
        target = [row(3,0),row(2,100)]
        a = rr.simulate(rr.plan(train,'first'),target,8,1,0)
        self.assertEqual((a['started'],a['unused'],a['later']),(1,1,0))
        b = rr.simulate(rr.plan(train,'later'),target,8,1,0)
        self.assertEqual((b['started'],b['unused'],b['later']),(1,0,1))

    def test_prefill_is_blind_and_identity_is_exact(self):
        order = rr.plan([row(1,3),row(2,4)],'later')
        target = [row(1,0,digest=b'b'),row(2,2)]
        result = rr.simulate(order,target,8,1,1)
        self.assertEqual((result['unused'],result['early'],result['ready0']),(1,0,0))
        target = [row(1,0),row(2,2)]
        result = rr.simulate(order,target,8,1,1)
        self.assertEqual((result['unused'],result['ready0'],result['late']),(0,1,1))
        result = rr.simulate(order,target,8,1,0)
        self.assertEqual((result['started'],result['late']),(1,1))

    def test_order_and_ties(self):
        train = [row(1,0),row(2,3),row(3,3,99),row(4,300,100)]
        for mode,want in [('file',[1,2,3,4]),('first',[1,3,2,4]),
                          ('later',[3,2,4]),('frequent',[4,3,2]),('early',[3,2])]:
            self.assertEqual([i[1] for i in rr.plan(train,mode)],want)

    def test_early_reference_is_not_a_graphics_match(self):
        train = [row(1,3),row(2,4),row(4,80)]
        target = [row(1,7),row(2,2,digest=b'b'),row(3,0)]
        result = rr.compare(train,target)
        self.assertEqual(result['early_overlap']['graphics'],dict(source=2,target=2,both=1))
        self.assertEqual((result['absent'],result['unseen']),(2,2))
        self.assertEqual(result['runs'][-1]['outcomes']['early']['started'],2)

    def test_sparse_oracle(self):
        rng = Random(366)
        for _ in range(120):
            order = tuple(row(k,1).identity for k in rng.sample(range(18),11))
            target = [row(k,rng.randrange(100)) for k in rng.sample(range(18),12)]
            cost, cap = rng.randrange(1,13),rng.randrange(1,8)
            args = order,target,cost,cap,rng.randrange(cap+1)
            self.assertEqual(rr.simulate(*args),slow(*args))

    def test_bad_inputs(self):
        r = row(1,3)
        for args in ((0,1,0),(1,2,3),(1,True,0),(8,1,-1)):
            with self.assertRaises(ValueError):
                rr.simulate([r.identity],[r],*args)
        for bad in ([],[row(1,None)],[r,r]):
            with self.assertRaises(ValueError):
                rr.plan(bad,'first')
            with self.assertRaises(ValueError):
                rr.simulate([r.identity],bad,8,1,0)


def pinned(root):
    a,b = rr.rogue_pair.load(root)
    comparisons = 0
    for source,target in ((a,b),(b,a)):
        for mode in rr.MODES:
            order = rr.plan(source,mode)
            for c,k,n in rr.CASES:
                # A budget can exceed the number of available candidates.
                expected = slow(order,target,c,k,min(n,len(order)))
                if rr.simulate(order,target,c,k,n) != expected:
                    raise AssertionError((mode,c,k,n))
                comparisons += 1
    print(f'TRANSFER ORACLE PASS comparisons={comparisons}')


if __name__ == '__main__':
    if len(sys.argv)==3 and sys.argv[1]=='--pinned':
        pinned(sys.argv[2])
    else:
        unittest.main()
