import unittest
import numpy as np
import jointmodel as g
class Joint(unittest.TestCase):
    def setUp(self):
        rng=np.random.default_rng(238415)
        self.x=rng.uniform(.02,.98,(17,25,3))
        self.p=np.clip(self.x+rng.normal(0,.02,self.x.shape),0,1)
        self.q=np.clip(self.p+rng.normal(0,.02,self.x.shape),0,1)
        self.args=self.x,self.p,self.q
    def test_neutral(self):
        for z in g.pic(self.x,self.x,self.x,slot=1,past=self.p,gap=.2).values():
            np.testing.assert_array_equal(z,self.x)
    def test_fresh_only(self):
        for slot in (0,1):
            a=g.pic(*self.args,slot=slot,past=self.x,gap=1.)
            b=g.pic(*self.args,slot=slot,past=self.q,gap=1.)
            for k,v in a.items():np.testing.assert_array_equal(v,b[k])
    def test_missing(self):
        for slot in (0,1):
            for opt in (dict(usable=False),dict(age=1.)):
                a=g.pic(*self.args,slot=slot,past=self.x,**opt)
                b=g.pic(*self.args,slot=slot,past=self.q,**opt)
                for k,v in a.items():np.testing.assert_array_equal(v,b[k])
    def test_independent(self):
        x,p,q=self.args
        base=(x,p,q,None,1,p-x,q,.5,0.,np.zeros_like(x[...,:2]))
        a=g.batch(base)
        b=g.batch((*base[:3],np.ones_like(x),*base[4:]))
        for k,v in a.items():
            np.testing.assert_array_equal(v,b[k])
            self.assertTrue((v>=0).all()and(v<=1).all())
    def test_change_is_evidence(self):
        a=g.pic(*self.args,slot=0,past=self.x,change=0.)
        b=g.pic(*self.args,slot=0,past=self.x,change=.5)
        np.testing.assert_array_equal(a['plane'],b['plane'])
        for k in ('facet','rivet','relief'):
            self.assertGreater(abs(a[k]-b[k]).max(),1/255.)
