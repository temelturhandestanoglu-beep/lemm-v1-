import unittest
import numpy as np
import tangentfit as t

class Rotation(unittest.TestCase):
    def setUp(self):
        self.x,self.p,self.q=np.random.default_rng(47289).uniform(size=(3,2048,3))
    def test_orthogonal(self):
        v=t.opp(self.q)
        for w in t.vectors(self.x,self.p,self.q).values():
            np.testing.assert_allclose(w.sum(1),0.,rtol=0.,atol=2.e-15)
            np.testing.assert_allclose((v*t.opp(w)).sum(1),0.,rtol=0.,atol=2.e-15)
            self.assertTrue((np.linalg.norm(t.opp(w+self.q),axis=1)>=np.linalg.norm(v,axis=1)-1.e-12).all())
    def test_neutral(self):
        grey=self.q.mean(-1,keepdims=True)*np.ones((1,3))
        for x,p,q in ((self.x,self.x,self.x),(self.x,self.p,grey)):
            for w in t.vectors(x,p,q).values():np.testing.assert_array_equal(w,0.)
    def test_preserve(self):
        k=np.random.default_rng(14569)
        q=np.vstack([self.q,np.eye(3),np.zeros((1,3)),np.ones((1,3))])
        v=np.vstack([t.vectors(self.x,self.p,self.q)['s4'],np.zeros((5,3))])
        g=k.normal(size=(len(q),1))
        u=t.admit(q,g,v)
        live=q+u
        lo,hi=t.fit.rgb.bounds(q)
        self.assertTrue((u>=lo-1.e-14).all()and(u<=hi+1.e-14).all())
        self.assertTrue((np.linalg.norm(t.opp(live),axis=1)>=np.linalg.norm(t.opp(q),axis=1)-1.e-14).all())
        np.testing.assert_allclose(t.admit(q,g,np.zeros_like(q)),np.broadcast_to(np.clip(g,lo.max(1,keepdims=True),hi.min(1,keepdims=True)),q.shape),rtol=0.,atol=0.)
    def test_record(self):
        t.verify(t.read('tangentfit'))
