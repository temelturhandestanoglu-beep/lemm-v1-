"""Numerical and physical invariants for the affine transport experiments."""
import unittest
import numpy as np

from summary import D,read,sha
from transportfit import forward, GOAL, SIGN
from agreementfit import coordinates


class Transport(unittest.TestCase):
    def setUp(self):
        rng=np.random.default_rng(889913)
        self.a,self.b=rng.uniform(-.23,.23,(2,64,80,3))
        self.x=rng.uniform(0.,1.,self.a.shape)

    def test_identical(self):
        for v in forward(self.a,self.a).values():
            np.testing.assert_array_equal(v,self.a)

    def test_zeros(self):
        z=np.zeros_like(self.a)
        for v in forward(self.a,z).values():
            np.testing.assert_array_equal(v,z)
        for v in forward(z,self.a).values():
            np.testing.assert_array_equal(v,self.a)

    def test_trust(self):
        for v in coordinates(self.x,self.a,self.b).values():
            self.assertTrue(np.isfinite(v).all() and np.all((v>=0.)&(v<=1.)))
        coord=coordinates(np.zeros_like(self.x),self.a,-self.a)
        for name in ('aligned','matched','meet'):
            self.assertTrue((coord[name][np.linalg.norm(self.a,axis=-1)>.01]==0.).all())
        for v in coordinates(np.ones_like(self.x),self.a,self.b).values():
            self.assertTrue(np.all(v==0.))

    def test_rank_one_bound(self):
        d=forward(self.a,self.b)['transport']
        self.assertTrue(np.all(np.linalg.norm(d-self.b,axis=-1)<=.5*np.linalg.norm(self.b,axis=-1)+1e-12))

    def test_blocked(self):
        doc=read('transportfit')
        self.assertEqual((doc['phase'],doc['tiles']),(0,96))
        for p,h in doc['inputs'].items():self.assertEqual(sha(D/p),h)
        for cases in doc['trials'].values():
            for attempts in cases.values():
                self.assertFalse(attempts[-1]['passed'])
                self.assertLess(attempts[0]['XQceiling'][0],GOAL[1])

    def test_constraints(self):
        doc=read('agreementfit')
        self.assertEqual((doc['phase'],doc['tiles']),(0,96))
        for p,h in doc['inputs'].items():self.assertEqual(sha(D/p),h)
        self.assertEqual(len(doc['trials']),4)
        for cases in doc['trials'].values():
            self.assertEqual(len(cases),4)
            for configs in cases.values():
                self.assertEqual(set(configs),{'initial','reserve'})
                for attempts in configs.values():
                    for r in attempts:
                        self.assertTrue(np.all(SIGN*(r['levels']-GOAL)>=0.))
                        if r['passed']:
                            for stage in ('raw','final'):
                                self.assertTrue(np.all(SIGN*(np.array(r[stage][:3])-attempts[0]['levels'])>=0.))
