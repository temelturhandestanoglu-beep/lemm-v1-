import unittest,numpy as np
import boughmodel as m
from summary import D,read,sha
import slopefamily as sf
import sprigfit
from sparsegrey import scalar
from groveplan import ACTIVE

class Bough(unittest.TestCase):
    def setUp(self):
        self.x,self.p,self.q=np.random.default_rng(776623).uniform(0,1,(3,8192,3))

    def test_fit(self):
        x,p,q=self.x,self.p,self.q
        lab,v=sf.features(x,p,q)
        a,b=p-x,q-p
        t=b-a
        r=scalar(x,p,q)
        gate=(t*t).sum(1)/((t*t).sum(1)+(30./255.)**2)
        spread=((x-x.mean(1,keepdims=True))**2).sum(1)
        c=spread/(spread+(18./255.)**2)
        extra=np.column_stack([b-b/np.sqrt(1.+16.*b*b),a[:,2]/(1.+8.*x[:,2]),
            t[:,2]*abs(t[:,2])/(1./32.+x[:,2]+abs(t[:,2])),c*t.mean(1)])*gate[:,None]
        B=np.column_stack([*(r[k]for k in ACTIVE),extra])
        design=v[:,[k['index']for k in read('boughfit')['paths']['slope'][:12]]]
        for key,d in zip(m.KEYS,(design,B),strict=True):
            w=np.array(m.W[key])
            y=(d@w[:-6])[:,None]+sprigfit.features(x,p,'signed')@w[-6:]
            np.testing.assert_allclose(m.centres(x,p,q)[key],y,rtol=0.,atol=1.e-12)

    def test_aligned(self):
        for val in m.pic(self.x,self.x,self.x).values():np.testing.assert_array_equal(val,self.x)
        for gap in (0.,.125,.5,1.):
            p=m.pic(self.x,self.p,self.q,gap=gap,usable=False,age=0.)
            for a,b in m.PAIRS:np.testing.assert_array_equal(p[a],p[b])
            h=m.pic(self.x,self.p,self.q,gap=gap,usable=True,age=1.)
            for a,b in m.PAIRS:np.testing.assert_array_equal(h[a],h[b])
    def test_uncertain(self):
        a,b=self.p-self.x,self.q-self.p
        for slot in (0,1):
            for gap in (0.,.25,.75,1.):
                i=m.innovation(a,b,gap,1.,slot,False)
                self.assertTrue((i>=0.).all()and (i<=.5*(1.-gap)+1.e-12).all())
                p=m.pic(self.x,self.p,self.q,gap=gap,slot=slot,age=1.,usable=False,past=np.nan)
                h=m.pic(self.x,self.p,self.q,gap=gap,slot=slot,age=1.,usable=False,past=0.)
                for n in p:
                    np.testing.assert_array_equal(p[n],h[n])
                    self.assertTrue(np.isfinite(h[n]).all()and h[n].min()>=0. and h[n].max()<=1.)
                for n,r in m.PAIRS:
                    self.assertEqual(np.array_equal(p[n],p[r]),gap==1.)
    def test_first(self):
        f=np.full_like(self.x,.04)
        for s in (0,1):
            for other in (f,2.*f):
                val=m.innovation(f,other,0.,1.,s,False)
                self.assertFalse(val.any())
            self.assertTrue((m.innovation(f,-f,0.,1.,s,False)>0.).all())
if __name__=='__main__':unittest.main()
