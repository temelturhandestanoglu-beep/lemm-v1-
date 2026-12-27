import numpy as np
import unittest
import orbitfit as o

class Orbit(unittest.TestCase):
    def test_ideal_rotation(self):
        x,p,q,z=o.synthetic(2048,27)
        c=o.actions(p-x,q-p,regular=False)
        np.testing.assert_allclose(c['turn'],z-q,atol=1.e-13,rtol=0.)
        self.assertTrue((abs(c['rank']-c['turn'])>1.e-5).any())

    def test_translation_and_zero(self):
        a=np.random.default_rng(27).uniform(-.3,.3,(512,3))
        for k,z in o.actions(a,a).items():
            np.testing.assert_allclose(z,a,rtol=0.,atol=2.e-16)
            self.assertTrue(np.isfinite(o.actions(np.zeros_like(a),a)[k]).all())
            self.assertFalse(o.actions(a,np.zeros_like(a))[k].any())

    def test_quarter(self):
        a,b=np.eye(3)[:2,None,:]
        c=o.actions(a,b,regular=False)
        np.testing.assert_array_equal(c['turn'],-a)
        np.testing.assert_array_equal(c['rank'],b)

    def test_linear_basis(self):
        x,p,q,z=o.synthetic(512,2936)
        for key in o.KEYS:
            m,h=o.design(x,p,q,key)
            w=np.zeros(24)
            w[16]=w[23]=1.
            c=o.output(m,h,w)
            np.testing.assert_allclose(c,o.actions(p-x,q-p)[key],atol=1.e-14)
            R=o.objective(m,h,z-q)
            v=np.r_[w,1.]
            self.assertAlmostEqual(v@R@v,np.mean(((z-q-c)*255.)**2),places=9)
