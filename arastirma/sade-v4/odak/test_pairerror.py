import unittest,numpy as np
import pairerror as e

class Parts(unittest.TestCase):
    def test_cancel(self):
        x=np.ones((2,4,3))
        d=e.moments(3*x,2*x,x)
        np.testing.assert_allclose(d['contribution'],[[3.]*4,[-1.]*4,[-1.]*4])
        np.testing.assert_allclose(d['mse'],[1.]*4)
        self.assertTrue(np.isfinite(e.moments(x,-x,x*0.)['mse']).all())

    def test_batch(self):
        a,b,c=np.random.default_rng(1294).normal(size=(3,128,12,3))
        row=e.moments(a,b,c)
        for i,t in enumerate((a,b-a,c-b)):
            np.testing.assert_allclose(row['part_mse'][i],np.mean(t*t,axis=(0,2)))
        np.testing.assert_allclose(np.sum(row['contribution'],0),np.mean(c*c,axis=(0,2)))

    def test_history(self):
        t=np.random.default_rng(333).uniform(size=(3,7,6,3))
        x,p,q=t
        for slot in (0,1):
            z=e.neutral((x,p,q,None,slot,q,p,q[...,0],p[...,0],p[...,:2]))
            for r,v in zip(z[:3],t):np.testing.assert_array_equal(r,v)
            np.testing.assert_array_equal(z[6],q-p if slot else p-x)
            self.assertEqual(z[4],slot)
            self.assertTrue(np.all(z[7]==1.)and np.all(z[8]==0.))
