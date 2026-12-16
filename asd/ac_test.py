"""Offline logic checks for AC. No DXC, GPU, source downloads or reference capture."""
from itertools import product
from unittest.mock import patch
from random import Random
import unittest

import ab_plan as ab


class Tests(unittest.TestCase):
    def setUp(self):
        s = ab.Shader
        self.cs = [s(bytes([k]), b'cs', 5, {}, False) for k in range(20)]
        self.v = s(b'vs', b'root', 1, {}, False)
        self.ps = [s(b'ps'+bytes([k]), b'root', 0, {}, k < 2) for k in range(4)]
        self.links = [(self.v, p) for p in self.ps]

    def test_inventory(self):
        for shaders, expected in [([self.v],1), (self.ps,4), ([self.v]+self.ps,0),
                                  ([self.v, ab.Shader(b'v2', b'root', 1, {}, False)]+self.ps,6),
                                  ([ab.Shader(b'v3', b'other', 1, {}, False)]+self.ps,5)]:
            lookup = {s.data:s for s in shaders}
            with self.subTest(skipped=expected), patch.object(ab,'inspect',lambda blob, **_: lookup[blob]):
                _, pairs, missing = ab.select(tuple(lookup))
                self.assertEqual(missing, expected)
                self.assertEqual(len(pairs), 0 if expected else 4)

    def test_budget(self):
        plans = ab.plans(self.cs, self.links, {b'root':b'embedded',b'cs':b'cs-root'}, b'engine')
        old = {b for _,b in plans['ab-wide']}
        new = {b for _,b in plans['ac-dual']}
        self.assertEqual((len(old), len(new), len(old & new)), (52,52,28))
        self.assertEqual(len([b for b in new if len(b)==48]),20)
        for root, fmt, blend, (v,p) in product((b'embedded',b'engine'),(24,29,28,87,10),
                                               (True,False), self.links):
            state = ab.graphics(v,p,root,fmt,blend)[1]
            self.assertEqual(state in new, fmt in (24,29))
            self.assertEqual(state in old, root == b'embedded' and fmt != 29)

    def test_mapping(self):
        import phase26 as ac
        rng = Random(26)
        for n in (20,24,32,48,52):
            for _ in range(50):
                keys = rng.sample(range(100000), n)
                def data(order):
                    return set(order), {(k,t,k+t) for k in order for t in range(2)}
                refs = [data(keys)] + [data([keys[i] for i in ac.slots(n, r)])
                                      for r in range(1,n.bit_length()+1)]
                self.assertEqual(ac.decode(n,refs),keys)
                for part in (0,1):
                    bad = [(k.copy(),v.copy()) for k,v in refs]
                    bad[1][part].pop()
                    with self.assertRaises(ValueError):
                        ac.decode(n,bad)


if __name__ == '__main__':
    unittest.main()
