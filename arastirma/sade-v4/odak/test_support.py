import unittest
import numpy as np
import supportmodel as m
import gapmodel as g
from share import repair
from gapfit import step

NAMES=('cairn','talus','mica','shale')

class Support(unittest.TestCase):
    def setUp(self):
        rng=np.random.default_rng(110124)
        self.x,self.p,self.q,self.past=rng.uniform(size=(4,331,3))
        self.level=rng.uniform(size=(331,1))
    def test_single(self):
        for j in (0,1):
            for dt in (np.float32,np.float64):
                x,p,q=(z.astype(dt) for z in (self.x,self.p,self.q))
                v=m.pic(x,p,q,slot=j)
                ref=g.pic(x,p,q,slot=j)['galena']
                self.assertEqual(tuple(v),NAMES)
                for y in v.values():
                    self.assertEqual(y.dtype,dt)
                    np.testing.assert_array_equal(y,ref)
    def test_support(self):
        for s in (0,1):
            x,p,q=self.x,self.p,self.q
            f=q-p if s else p-x
            np.testing.assert_allclose(m.estimate(x,f,s),step(x,f,m.W[s]),atol=1.e-15,rtol=0.)
            u,v=repair(x,p,q,s,self.level)
            for name,(a,b)in m.restore(x,p,q,s,self.level).items():
                if name=='cairn':
                    np.testing.assert_allclose(a,u,atol=3.e-16,rtol=0.)
                    np.testing.assert_allclose(b,v,atol=3.e-16,rtol=0.)
                np.testing.assert_allclose(b-a if s else a-x,f,atol=3.e-16,rtol=0.)
                self.assertGreaterEqual(min(a.min(),b.min()),0.)
                self.assertLessEqual(max(a.max(),b.max()),1.)
    def test_endpoints(self):
        for j in (0,1):
            past=self.past
            for level in (0.,1.):
                y=m.pic(self.x,self.p,self.q,slot=j,gap=level,past=past)
                for a,b in zip(NAMES[:2],NAMES[2:]):
                    np.testing.assert_array_equal(y[a],y[b])
                if level==0.:np.testing.assert_array_equal(y['cairn'],y['talus'])
                else:
                    z=m.pic(self.x,self.p,self.q,slot=j,gap=level,past=None)
                    for n in NAMES:np.testing.assert_array_equal(y[n],z[n])
    def test_cauchy(self):
        f=.01*self.past
        for level in (self.level,.375):
            base=(1.-level)*f+.6*level*f
            d=m.correction(f,base,f,level,(1.,.5))
            np.testing.assert_allclose(d,.4*level*f,atol=1.e-16,rtol=0.)
            other=base+.75*self.p
            new=other+m.correction(f,other,f,level,(1.,.5))
            self.assertTrue((abs(new-f)<=abs(other-base)+1.e-15).all())
    def test_hue(self):
        for s in (0,1):
            y=m.pic(self.x,self.p,self.q,slot=s,gap=self.level,past=self.past)
            z=m.pic(self.x,self.p,self.q,slot=s,gap=self.level,past=None)
            for n in NAMES:
                diff=y[n]-z[n]
                np.testing.assert_allclose(diff-diff[:,1:2],0.,atol=2.e-16,rtol=0.)
                self.assertTrue(np.any(abs(diff)>1.e-8))
    def test_no_display_dependency(self):
        for s in (0,1):
            t=self.x,self.p,self.q,None,s,None,self.past,1.-self.level.ravel(),0.,None
            u,v=m.batch(t),m.batch((*t[:3],np.nan,*t[4:]))
            for k in u:np.testing.assert_array_equal(u[k],v[k])
