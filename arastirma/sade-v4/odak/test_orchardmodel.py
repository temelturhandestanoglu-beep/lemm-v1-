import unittest,numpy as np
import orchardmodel as m
from summary import read
import slopefamily as sf
from forkedaxis import channel

class Orchard(unittest.TestCase):
    def setUp(self):
        self.x,self.p,self.q=np.random.default_rng(776623).uniform(0,1,(3,8192,3))

    def test_fit(self):
        x,p,q=self.x,self.p,self.q
        lab,v=sf.features(x,p,q)
        fit=read('regiontail')
        design=v[:,[lab.index(term) for term in fit['terms']]]
        for key,ref in zip(m.KEYS,('single/0','fork/1'),strict=True):
            w=np.array(fit['trials'][ref][-1]['w'])
            z=channel(x,p,q)[...,:len(w)-16]@w[16:]
            y=(design@w[:16])[:,None]+(z-z.mean(1,keepdims=True))
            np.testing.assert_allclose(m.centres(x,p,q)[key],y,rtol=0.,atol=1.e-12)

    def test_project(self):
        for slot in (0,1):
            f=self.p-self.x
            r=self.q-self.p
            diff=f-r
            delta=m.project(f,r,0.,1.,slot)
            np.testing.assert_allclose(np.cross(f,delta),0.,atol=1.e-15)
            self.assertTrue((np.linalg.norm(delta,axis=1)<=np.linalg.norm(diff,axis=1)+1.e-15).all())
            np.testing.assert_array_equal(m.project(0.*f,r,0.,1.,slot),0.)
            np.testing.assert_array_equal(m.project(f,r,r,0.,slot),r)
            t=np.cross(f,r)
            np.testing.assert_allclose(m.project(f,f-t,0.,1.,slot),0.,atol=1.e-15)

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
