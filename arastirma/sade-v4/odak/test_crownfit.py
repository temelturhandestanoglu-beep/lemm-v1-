import unittest
import numpy as np
import crownfit as c

class Shell(unittest.TestCase):
    def test_partition(self):
        g=np.random.default_rng(3268)
        x,q=g.random((2,2603,3))
        q[0]=x[0];q[1:5]=np.eye(3)[[0,1,2,0]]
        for key in c.GROUPS:
            v=c.factors(x,q,key)
            self.assertLessEqual(v.shape[1],7)
            self.assertTrue(np.all(v>=0.))
            diff=c.sg.centre(q-x)
            np.testing.assert_allclose(diff*v.sum(1,keepdims=True),diff,rtol=0.,atol=2.e-15)
            np.testing.assert_allclose(diff[0],0.)
    def test_nonnegative(self):
        x=np.arange(42).reshape(14,3)/255.
        q=x+np.array([[.3,-.19,.25]])
        for key in c.GROUPS:
            f=c.factors(x,q,key)
            k=np.arange(f.shape[1])*.04
            d=c.sg.centre(q-x)
            self.assertTrue(np.all(((f@k)[:,None]*d*d).sum(1)>=0.))
    def test_hinge(self):
        x=np.zeros((256,3))
        q=x.copy();q[:,0]=np.arange(256)/255.
        theta=c.factors(x,q,'peak')
        k=np.arange(theta.shape[1],0,-1)*.15
        corr=q[:,0]*(theta@k)
        self.assertTrue(np.all(np.diff(corr)>0.))
    def test_record(self):
        c.verify(c.read('crownfit'))
