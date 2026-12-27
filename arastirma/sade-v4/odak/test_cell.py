import unittest
import numpy as np
import cell
from itertools import product

class Discrete(unittest.TestCase):
    def test_exhaustive(self):
        rng=np.random.default_rng(24013)
        lo=rng.integers(0,250,size=(600,3))
        hi=lo+rng.integers(0,6,size=lo.shape)
        z=rng.uniform(0,255,size=lo.shape)
        target=rng.integers(-255,256,size=(len(z),2))
        actual=cell.joint(z,lo,hi,target)
        def score(y):
            a=cell.opp(y)-d
            return int(a@a),float(np.sum((y-t)**2))
        for a,b,d,t,k in zip(lo,hi,target,z,actual,strict=True):
            best=min(score(np.array(v))for v in product(*(range(u,v+1)for u,v in zip(a,b))))
            np.testing.assert_allclose(score(k),best,rtol=0.,atol=1.e-9)
    def test_every_half(self):
        # Check every nonnegative binary16 input through 1, including subnormals.
        q=np.arange(15361,dtype=np.uint16).view(np.float16).astype(float)
        lo=np.maximum(0.,q-.0625/255.)
        hi=np.minimum(1.,q+.0625/255.)
        for z in (lo,hi):
            for k in (cell.encode(lo),cell.encode(hi)):
                y=cell.carry(z,k,lo,hi)
                np.testing.assert_array_equal(cell.encode(y),k)
    def test_fixed(self):
        q=np.array([[0.,.5,1.],[.2,.3,.6]])
        y,k=cell.store(q,q)
        np.testing.assert_array_equal(y,q)
        np.testing.assert_array_equal(k,cell.encode(q))
