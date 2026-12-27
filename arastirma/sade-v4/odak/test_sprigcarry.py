import unittest
import numpy as np
import sprigcarry as s
import cell
class Carrier(unittest.TestCase):
    def test_identity(self):
        q=np.arange(1021.)[:,None]*np.ones((1,3))/1020.
        for method in s.MODES:
            np.testing.assert_array_equal(s.carry(q,np.zeros_like(q),q,method),q)

    def test_possible(self):
        rng=np.random.default_rng(411)
        q=rng.uniform(.25,.75,(1039,3))
        e=rng.uniform(-.008,.008,q.shape)
        z=q+e+.02
        y=s.carry(q,e,z,'common')
        k=cell.opp(cell.nearest(255.*q+255.*e))
        np.testing.assert_array_equal(cell.opp(cell.encode(y)),k)
        np.testing.assert_allclose(cell.opp(y)*255.,k,rtol=0.,atol=1.e-12)

    def test_edges(self):
        rng=np.random.default_rng(7156)
        q=rng.integers(0,1021,(2500,3))/1020.
        e=rng.normal(size=q.shape)*.043
        z=q+s.protect(q,e)
        lo,hi=cell.bounds(q)
        for key in s.MODES:
            y=s.carry(q,e,z,key)
            self.assertTrue(np.all((y>=q+lo)&(y<=q+hi)))
            if key=='local':self.assertLessEqual(np.max(abs(y-z))*255.,.5+1.e-10)
if __name__=='__main__':unittest.main()
