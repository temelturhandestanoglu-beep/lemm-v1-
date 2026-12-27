import unittest
import numpy as np
import colourfloor as cf

class Conditional(unittest.TestCase):
    def test_orthogonal(self):
        r=np.random.default_rng(1622)
        x=r.integers(0,6,(4096,3))
        y=r.integers(0,256,(4096,3,4)).astype(float)
        h,z,counts=cf.split(x,y)
        full=y.reshape(-1,4)
        np.testing.assert_allclose(h+z,full.T@full/len(full),rtol=1.e-12)
        self.assertEqual(counts['rows'],4096)
        pred=y.mean(1,keepdims=True)
        c=y-pred
        keys,inv=np.unique(x,return_inverse=True,axis=0)
        inv=inv.reshape(-1)
        p=pred+np.array([c[inv==i].mean(0)for i in range(len(keys))])[inv]
        mat=p.reshape(-1,4)
        np.testing.assert_allclose(mat.T@mat/len(mat),h,rtol=1.e-12)
        np.testing.assert_allclose(mat.T@(full-mat)/len(mat),0.,atol=1.e-10)
    def test_unique(self):
        y=np.random.default_rng(221).normal(size=(125,3,4))
        x=np.indices((5,5,5)).reshape(3,-1).T
        h,z,counts=cf.split(x,y)
        np.testing.assert_allclose(z,0.,atol=1.e-12)
        self.assertEqual(counts['singletons'],125)
    def test_cannot_reach(self):
        h=np.diag([4.,1.,0.,1.])
        r=np.diag([0.,1.,0.,1.])
        self.assertEqual(cf.best(h,r,0.,[1.,4.,1.])['reason'],'X')
        self.assertEqual(cf.best(h,r,0.,[.9,4.,1.])['reason'],'N1')
    def test_archive(self):
        cf.verify(cf.read('colourfloor'))
