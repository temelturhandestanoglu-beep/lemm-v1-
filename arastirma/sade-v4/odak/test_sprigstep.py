import unittest
import sprigstep as s
import numpy as np

class Stages(unittest.TestCase):
    def test_identity(self):
        x=np.eye(3)
        w=np.ones((2,17))
        m=np.zeros((len(x),16))
        for row in s.outputs(x,x,x,m,'linear',w):
            np.testing.assert_allclose(row,np.broadcast_to(x[:,None],row.shape),rtol=0.,atol=1.e-14)

    def test_opposed(self):
        rng=np.random.default_rng(2312)
        x,p,q=rng.random((3,1024,3))
        m=np.zeros((len(x),16))
        w=np.ones((2,17))
        w[0,-1]=0.
        u=s.outputs(x,p,q,m,'linear',w)
        dp=np.eye(3)[0]/255.
        v=s.outputs(x,p+dp,q-dp,m,'linear',w)
        row=s.compare(u,v,np.ones(len(x),bool))
        self.assertEqual(row.shape,(1024,2,4))
        np.testing.assert_allclose(row[:,1,0],0.,rtol=0.,atol=1.e-10)
        np.testing.assert_allclose(row[:,0,0],1.,rtol=0.,atol=1.e-10)
if __name__=='__main__':unittest.main()
