import unittest
import numpy as np
import component as c

class Split(unittest.TestCase):
    def test_identity(self):
        q=np.random.default_rng(1774).uniform(0.,1.,(600,3))
        v=np.clip(np.sin(q*18.),*c.rgb.bounds(q))
        g,h=c.axes(q+v,q)
        np.testing.assert_allclose(c.combine(q,g,h),q+v,rtol=0.,atol=3.e-16)
    def test_colour(self):
        q=np.random.default_rng(334).uniform(0.,1.,(600,3))
        v=np.clip(np.sin(q*25.),*c.rgb.bounds(q))
        g,h=c.axes(q+v,q)
        y=c.combine(q,-4.*g,h)
        np.testing.assert_allclose(c.opp(y),c.opp(q+v),rtol=0.,atol=4.e-16)
    def test_record(self):
        c.check(c.read('component'))
