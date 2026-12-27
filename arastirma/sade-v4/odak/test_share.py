"""Geçerli katkıların korunması ve ikinci karışım tanısı."""
import unittest
import numpy as np
import share

class Observe(unittest.TestCase):
    def test_identity(self):
        x,p,q=np.random.default_rng(47621).uniform(size=(3,80,3))
        for slot in (0,1):
            i,j=share.repair(x,p,q,slot,0.)
            np.testing.assert_array_equal(i,p)
            np.testing.assert_array_equal(j,q)
    def test_both(self):
        r=np.random.default_rng(81652)
        x,p,q=r.uniform(size=(3,1000,3))
        for slot in (0,1):
            for g in (r.uniform(size=(1000,1)),1.):
                i,j=share.repair(x,p,q,slot,g)
                self.assertTrue((i>=0.).all()and (j>=0.).all()and(i<=1.).all()and(j<=1.).all())
                if not slot:np.testing.assert_array_equal(i,p)
                else:np.testing.assert_allclose(j-i,q-p,rtol=0.,atol=3.e-16)
    def test_constant(self):
        x=np.full((40,3),.5)
        f=np.random.default_rng(4803).uniform(-.1,.1,x.shape)
        for slot in (0,1):
            for g in (0.,.125,.5,.875,1.):
                p,q=share.fake(x,f,f,slot,g)
                y,z=share.repair(x,p,q,slot,g)
                np.testing.assert_allclose(y,x+f,rtol=0.,atol=2.e-16)
                np.testing.assert_allclose(z,x+2.*f,rtol=0.,atol=3.e-16)
                u,v=share.repeat(x,p,q,slot,g)
                np.testing.assert_allclose(v,x+(2.-.4*g*(1.-g))*f,rtol=0.,atol=3.e-16)
    def test_linear(self):
        rng=np.random.default_rng(962)
        x=rng.uniform(.35,.65,(71,3))
        a,b=rng.uniform(-.15,.15,(2,71,3))
        for g in (.25,.5,.75):
            for slot in (0,1):
                p,q=share.fake(x,a,b,slot,g)
                u,v=share.repair(x,p,q,slot,g)
                f,h=(b,a) if slot else (a,b)
                np.testing.assert_allclose(v-(x+a+b),g*(f-h),rtol=0.,atol=4.e-16)
    def test_no_mutation(self):
        x,p,q=np.random.default_rng(4418).uniform(size=(3,64,3))
        for a in (x,p,q):a.flags.writeable=False
        share.repair(x,p,q,1,.5)
