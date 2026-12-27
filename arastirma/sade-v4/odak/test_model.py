import unittest
import numpy as np
import model, fitmodel, gradmodel, mixmodel

class Invariants(unittest.TestCase):
    impl=model
    def test_centre(self):
        rng = np.random.default_rng(928)
        x, p, q = rng.random((3, 92, 157, 3))
        z = np.zeros(x.shape[:2])
        states = [self.impl.batch((x,p,q,unused,s,None,h,1-z,z,None))
                  for s,unused,h in [(0,None,p-x),(1,np.nan,x-q)]]
        self.assertGreaterEqual(len(states[0]),3)
        for name,y in self.impl.pic(x,p,q).items():
            self.assertTrue(np.isfinite(y).all())
            self.assertGreaterEqual(y.min(),0)
            self.assertLessEqual(y.max(),1)
            self.assertLessEqual(abs(y-q).max(),14/255+1.e-12)
            for other in states:
                np.testing.assert_array_equal(y,other[name])
            np.testing.assert_array_equal(y[::2,::3],self.impl.pic(x[::2,::3],p[::2,::3],q[::2,::3])[name])
            self.assertGreater(abs(y-q).max(),1/255)
    def test_identity(self):
        ramp = np.arange(256)[:,None,None]/255.
        x = np.broadcast_to(ramp,(256,3,3))
        for y in self.impl.pic(x,x,x).values():
            np.testing.assert_array_equal(y,x)

class FitInvariants(Invariants):
    impl=fitmodel

class GradientInvariants(Invariants):
    impl=gradmodel

class MixedInvariants(Invariants):
    impl=mixmodel

if __name__=='__main__': unittest.main()
