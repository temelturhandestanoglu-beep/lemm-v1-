import unittest
import numpy as np
import sprigfit as s

class Monotone(unittest.TestCase):
    def test_columnwise(self):
        a=np.random.default_rng(9).uniform(-1.,1.,(900,3))
        for k in s.MODES:
            y=s.segments(a,k)
            self.assertTrue(np.all(y.sum(-1)<=a+1.e-14))
            np.testing.assert_allclose(y.sum(-1),a,rtol=0.,atol=1.e-14)
            for j in range(3):
                d=s.segments(a+np.eye(3)[j]/255.,k)-y
                self.assertTrue(np.all(d>=-1.e-15))
                self.assertTrue(np.all(d[:,np.arange(3)!=j]==0.))
                np.testing.assert_allclose(d[:,j].sum(-1),1./255.,rtol=0.,atol=1.e-14)

    def test_steps(self):
        x,p,q=np.random.default_rng(44).random((3,4096,3))
        for k in s.MODES:
            w=np.linspace(0.,1.,s.features(x,p,k).shape[-1])
            y=q+s.features(x,p,k)@w
            for u,v in [(1.,0.),(0.,1.),(1.,-1.)]:
                for channel in range(3):
                    a=np.eye(3)[channel]/255.
                    yy=q+v*a+s.features(x,p+u*a,k)@w
                    self.assertLessEqual(abs(s.a.gf.opp(y-yy)).max()*255.,1.+1.e-10)
if __name__=='__main__':unittest.main()
