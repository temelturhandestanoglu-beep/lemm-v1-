import unittest
import numpy as np
import invariantmodel as m

class Invariance(unittest.TestCase):
    def test_same_sum(self):
        gen=np.random.default_rng(91427)
        for dtype in (np.float32,np.float64):
            x=gen.random((96,64,3)).astype(dtype)
            q=gen.random(x.shape).astype(dtype)
            base=m.pic(x,x,q,slot=0)
            self.assertEqual(len(base),4)
            for k in (0,1):
                y=m.pic(x,gen.random(x.shape).astype(dtype),q,slot=k,past=1.-x,gap=1.,age=1.)
                for name,z in y.items():
                    np.testing.assert_array_equal(z,base[name])
                    self.assertTrue(np.isfinite(z).all() and (z>=0).all() and (z<=1).all())
            for z in m.pic(x,q,x).values():np.testing.assert_array_equal(z,x)
