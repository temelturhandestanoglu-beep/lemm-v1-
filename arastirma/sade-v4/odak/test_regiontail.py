import unittest
import numpy as np
import regiontail as t
class Tail(unittest.TestCase):
    def test_derivative(self):
        x=np.random.default_rng(79).normal(size=(192,5,5))
        f=x@x.transpose(0,2,1)
        z=np.random.default_rng(17).normal(size=5)
        value,r=t.risk(f,z)
        for i,v in enumerate(np.eye(5)*1.e-5):
            self.assertAlmostEqual(r[i],(t.risk(f,z+v)[0]-t.risk(f,z-v)[0])/(2.e-5),places=6)
    def test_at_threshold(self):
        f=np.zeros((192,2,2))
        f[:24,1,1]=2.
        v=t.risk(f,np.array([0.,1.]))[0]
        self.assertLess(abs(v-2.),1.e-7)
    def test_cut(self):
        a=np.arange(192).reshape(96,2)
        r=t.metrics(a,np.zeros_like(a))
        self.assertEqual(r['tail'],179.5)
        self.assertEqual(r['at'],[95,1])
        self.assertEqual(r['lost'],[95,96])
