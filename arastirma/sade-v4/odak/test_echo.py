import unittest
import numpy as np
import echomodel as m

class TestEcho(unittest.TestCase):
    def setUp(self):
        r=np.random.default_rng(349512)
        self.x=x=r.uniform(.02,.75,(24,36,3))
        self.p=p=np.clip(x+r.normal(0,.015,x.shape),0,1)
        self.q=np.clip(p+r.normal(0,.012,x.shape),0,1)
        self.past=r.normal(0,.02,x.shape)
    def test_energy(self):
        delta=np.array([2.,1.,3.])/255.
        a=m.support(delta,delta, np.sum(delta**2))
        b=m.support(delta,delta, 4*np.sum(delta**2))
        self.assertGreater(a,.9999)
        self.assertAlmostEqual(b.item(),.25,places=4)
        self.assertEqual(m.support(delta,-delta,np.sum(delta**2)),0)
        self.assertEqual(m.support(delta*0,delta*0,0),0)
    def test_still(self):
        for slot in [0,1]:
            out=m.pic(self.x,self.p,self.q,slot=slot)
            self.assertEqual(list(out),'bridge chord slew lead'.split())
            for v in out.values():np.testing.assert_array_equal(v,out['bridge'])
    def test_invalid_history(self):
        for slot in [0,1]:
            for kw in [dict(age=1),dict(gap=1),dict(mv=np.ones((24,36,2))),dict(mv=np.full((24,36,2),np.nan))]:
                out=m.pic(self.x,self.p,self.q,slot=slot,past=self.past,**kw)
                for v in out.values():np.testing.assert_array_equal(v,out['bridge'])
    def test_no_external_reference(self):
        for slot in [0,1]:
            chain=(slot,None,self.past,1.,0.,np.zeros((24,36,2)))
            a,b=(m.batch((self.x,self.p,self.q,t,*chain)) for t in [None,self.p])
            for k,v in a.items():
                np.testing.assert_array_equal(v,b[k])
                self.assertTrue(np.isfinite(v).all() and v.min()>=0 and v.max()<=1)
                if k!='bridge':self.assertGreater(abs(v-a['bridge']).max(),0)
    def test_unchanged_center(self):
        k=(12,12)
        for slot in [0,1]:
            old=self.past.copy()
            old[k]=(self.q-self.p if slot else self.p-self.x)[k]
            a=m.batch((self.x,self.p,self.q,None,slot,None,old,1.,0.,np.zeros((24,36,2))))
            for v in a.values():np.testing.assert_array_equal(v[k],a['bridge'][k])

if __name__=='__main__':unittest.main()
