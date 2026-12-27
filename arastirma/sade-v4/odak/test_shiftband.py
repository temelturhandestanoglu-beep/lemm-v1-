import unittest
import numpy as np
import shiftband as s

class ShiftBand(unittest.TestCase):
    def test_band(self):
        for step in (-1,0,1):
            u=np.arange(-16,17)/8.
            lo,hi=s.interval(step)
            np.testing.assert_array_equal((lo<=u)&(u<=hi),s.j.safe(u,step))
    def test_difference(self):
        x,p,q=s.draw(501,200)
        for width in (12,16):
            a=s.columns(width)
            cases=s.probes(a,x,p,q)
            self.assertEqual(len(cases),3)
            for m,offset,d in cases.values():
                self.assertEqual(m.shape,(600,width))
                self.assertTrue(np.isin(d,[-1,0,1]).all())
                self.assertTrue((abs(offset)<=2/3+1.e-9).all())
    def test_gradient(self):
        a=np.random.default_rng(901).normal(size=(438,6))
        d=np.arange(len(a))%3-1
        off=np.cos(d)
        z=np.array([1.,-.04,.2,.4,.91,.01])
        f=lambda x:s.cost(x,a,off,*s.interval(d))
        df=np.array([(f(z+v)[0]-f(z-v)[0])*5.e5 for v in np.eye(6)*1.e-6])
        np.testing.assert_allclose(f(z)[1],df,atol=1.e-9,rtol=0.)
    def test_gram(self):
        for i in (12,16):
            x=s.columns(i)
            z=np.r_[np.arange(i)*.01,1.]
            y=np.r_[z[:-1],s.colour,1.]
            cols=x+list(range(130,137))
            np.testing.assert_allclose(s.gram(x)@z@z,s.b.M[:,cols][:,:,cols]@y@y,atol=1.e-10,rtol=0.)
