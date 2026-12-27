import unittest
import itertools
import numpy as np
import neutral39 as n
class Bound(unittest.TestCase):
    def test_oracle(self):
        x=np.array(list(itertools.product(range(-8,9),repeat=3)))
        best=np.min([n.energy(x+i)for i in range(-10,11)],axis=0)
        np.testing.assert_array_equal(n.energy(x+n.oracle(x)[:,None]),best)
    def test_projection(self):
        rng=np.random.default_rng(539)
        x=rng.integers(0,256,size=(700,3))
        z=rng.integers(0,256,size=x.shape)
        for mode in ('sum','middle','range','common'):
            a=n.neutral(x,z,mode)
            self.assertTrue(np.logical_and(a>=0,a<=255).all())
            np.testing.assert_array_equal(np.diff(a,axis=-1),np.diff(x,axis=-1))
            np.testing.assert_array_equal(n.neutral(x,x,mode),x)
        self.assertTrue((n.energy(n.neutral(x,z,'sum')-z)<=n.energy(x-z)).all())
    def test_signed(self):
        x=np.array([[0,1,255],[2,4,4],[190,190,200]])
        z=np.array([[15,15,250],[0,1,2],[200,190,250]])
        np.testing.assert_array_equal(n.neutral(x,z,'common'),[[0,1,255],[0,2,2],[190,190,200]])
        with self.assertRaises(ValueError):n.neutral(x,z,'x')
