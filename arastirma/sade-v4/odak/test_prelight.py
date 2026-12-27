import unittest
import numpy as np
import prelight as p

class Five(unittest.TestCase):
    def test_flat(self):
        u=np.full((13,5,3),21.)
        b,d,e=p.gates(u,u+20.)
        np.testing.assert_array_equal(d,0.)
        np.testing.assert_array_equal(e,b)
        self.assertGreater(b.min(),.99)

    def test_double(self):
        u,v=next(iter(p.draw().values()))
        a=p.turn(u,u,v)
        b=p.turn(v,u,v)
        self.assertTrue((a==0.).all())
        self.assertTrue((b>0.).all())
        self.assertLessEqual(b.max(),1.)
        np.testing.assert_allclose(b,p.turn(v,u,v))

    def test_bounds(self):
        for u,v in p.draw().values():
            for y in p.gates(u,v):
                self.assertTrue(((0.<=y)&(y<=1.)).all())
                r=p.summary(y,y,y)
                self.assertAlmostEqual(r['mean'],.5)
                self.assertGreaterEqual(r['mse'],.25-1.e-12)
    def test_zero(self):
        u=np.zeros((8,5,3))
        np.testing.assert_array_equal(p.turn(u,u,u),0.)
        for y in p.gates(u,u):np.testing.assert_array_equal(y,0.)
