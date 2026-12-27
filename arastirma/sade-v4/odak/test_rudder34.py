import unittest
import numpy as np
import rudder34 as r

class History(unittest.TestCase):
    def test_active(self):
        args=[True,1.,-1.,0.,1.,True,3.]
        self.assertTrue(r.eligible(*args))
        for j,k in enumerate([False,.9999,0.,.0001,0.,False,2.]):
            self.assertFalse(r.eligible(*(args[:j]+[k]+args[j+1:])))
    def test_boundaries(self):
        z=np.array([0.,.25,1.])
        self.assertFalse(r.crossing(z,z))
        self.assertFalse(r.crossing(z,np.array([.01,.1,.99])))
        for v in [0.,1.]:self.assertTrue(r.crossing(z,np.array([.02,v,.98])))
        self.assertTrue(r.crossing(np.array([2.,8.,8.])/255,np.array([0.,10.,9.])/255))
    def test_scope(self):
        s='\n'.join([r.WALL,r.MIX,r.LAST])
        for name in r.NAMES[1:]:
            q=r.change(s,name)
            self.assertIn(r.GATE,q)
            self.assertEqual(q.count('measured34'),2)
            for op in ('V3','imageLoad(','imageStore(','texture(','texelFetch(','barrier('):self.assertNotIn(op,q)
            if name=='skeg':self.assertIn(r.LIMIT,q)
            if name=='tiller':self.assertNotIn(r.MIX,q)
            if name=='rudder':self.assertNotIn(r.WALL,q)
        with self.assertRaises(ValueError):r.change(s,'never')
if __name__=='__main__':unittest.main()
