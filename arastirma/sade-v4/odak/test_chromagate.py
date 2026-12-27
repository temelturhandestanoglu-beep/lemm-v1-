import unittest
import numpy as np
import chromagate as c

class Gate(unittest.TestCase):
    def test_identity(self):
        x=np.random.default_rng(3142).uniform(size=(400,3))
        for z in c.directions(x,x).values():
            np.testing.assert_array_equal(z,0.)
    def test_monochrome(self):
        x=np.random.default_rng(567).uniform(size=(40,1))*np.ones((1,3))
        q=np.random.default_rng(183).uniform(size=x.shape)
        for key,a in c.directions(x,q).items():
            np.testing.assert_allclose(a.mean(-1),0.,atol=3e-16)
            if key!='s':np.testing.assert_allclose(a,0.,atol=3e-16)
    def test_gram(self):
        x,p,q,n1,n3=np.random.default_rng(333).uniform(size=(5,500,3))
        m,indices=c.inputs(x,p,q)
        h,refs=c.block(m,indices,x,p,q,n1,n3)
        mat=np.column_stack((np.repeat(m,3,axis=0),*[k.ravel()for k in indices.values()],*[(v-q).ravel()for v in (n1,n3,x,p)]))
        np.testing.assert_allclose(h,mat.T@mat*255.**2/x.size,rtol=0.,atol=1.e-8)
    def test_record(self):
        c.verify(c.read('chromagate'))
