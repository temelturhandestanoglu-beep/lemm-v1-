"""Training basis checks independent of JPEG inputs."""
import unittest
import numpy as np
import gladefit as gf

class GladeFit(unittest.TestCase):
    def setUp(self):
        self.x,self.q=np.random.default_rng(204165).random((2,2001,3))
    def test_axis(self):
        u=gf.axis(self.x,self.q)
        self.assertLess(abs(u.sum(1)).max(),1.e-12)
        for t in (self.q,self.q-self.x):
            self.assertGreaterEqual((gf.opp(u)*gf.opp(t)).sum(1).min(),-1.e-12)
        np.testing.assert_allclose(gf.axis(self.x,self.x),0.)
    def test_neutral(self):
        grey=self.q.mean(1,keepdims=True)*np.ones_like(self.q)
        np.testing.assert_allclose(gf.axis(self.x,grey),gf.centre(grey-self.x),atol=1.e-12)
    def test_room(self):
        for choice in gf.MODES:
            w=gf.room(self.q,choice)
            self.assertTrue(np.isfinite(w).all()and w.min()>=0 and w.max()<=1)
            np.testing.assert_allclose(gf.room(1.-self.q,choice),w,atol=1.e-13)
    def test_gram(self):
        rng=np.random.default_rng(7012)
        x,p,q,n1,n3=rng.random((5,900,3))
        m=rng.normal(size=(len(x),16))
        z=gf.terms(x,q,'peak')
        u=gf.axis(x,q)
        g=gf.block(m,z,u,(x,p,q,n1,n3))
        w=rng.normal(size=16+z.shape[1])
        e=(m@w[:16])[:,None]+u*(z@w[16:])[:,None]
        for j,t in enumerate((n1,n3,x,p)):
            a=np.r_[w,-np.eye(4)[j]]
            np.testing.assert_allclose(a@g@a,np.square(255.*(q+e-t)).mean(),rtol=1.e-11)

if __name__=='__main__':unittest.main()
