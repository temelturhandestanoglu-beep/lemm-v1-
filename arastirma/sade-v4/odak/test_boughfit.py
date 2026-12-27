import unittest
import numpy as np
import boughfit as b

class SparsePaths(unittest.TestCase):
    def test_orders(self):
        for beta in b.COST:
            vals=list(b.order(b.M,beta))
            self.assertEqual(len(vals),16)
            for i,r in enumerate(vals):
                self.assertEqual(len(r['active']),i+1)
                self.assertEqual(len(set(r['active'])),i+1)
                self.assertNotIn(r['index'],r['active'][:-1])
                self.assertTrue(r['success'])
                self.assertGreater(r['drop'],0.)

    def test_local(self):
        for i in (10,16):
            size=i+7
            a=np.random.default_rng(864).normal(size=(15,size,size))
            m=a@a.transpose(0,2,1)
            v=np.rint(np.random.default_rng(327).uniform(0,1,size-1)*8192.)/8192.
            w,n=b.local(m,v)
            self.assertTrue(b.valid(w))
            self.assertGreater(n,0)
            self.assertLess(b.peak(m,w),b.peak(m,v))

    def test_no_reversal(self):
        r=b.synth()
        self.assertEqual(r.shape,(130,130))
        np.testing.assert_allclose(r,r.T,atol=1.e-10,rtol=0.)
        self.assertGreaterEqual(np.linalg.eigvalsh(r).min(),-1.e-10)
        for label,v in zip(b.terms,r.diagonal(),strict=True):
            if label.startswith('s/'):self.assertLess(v,1.e-19)

if __name__=='__main__':unittest.main()
