import unittest
import numpy as np
import secant as s

class SecantTest(unittest.TestCase):
    def test_fixed(self):
        z=np.zeros((2,3))
        for v in s.rules(z,z).values():np.testing.assert_array_equal(v,z)

    def test_same_step(self):
        a=np.array([[5.,-3.,-2.],[-5.,2.,17.]])
        for c in s.rules(a,a).values():np.testing.assert_allclose(c,a,rtol=0,atol=1.e-12)

    def test_rotation(self):
        a=np.array([[100.,0.,0.]])
        b=np.array([[0.,100.,0.]])
        c=s.rules(a,b)
        np.testing.assert_allclose(c['yay'],-a,atol=.04)
        np.testing.assert_allclose(c['kiris'],b,atol=1.e-12)

    def test_bound(self):
        rng=np.random.default_rng(41)
        a,b=rng.normal(size=(2,5000,3))*np.array([1,3,40])
        for k,c in s.rules(a,b).items():
            if k in ('kiris','yay'):
                self.assertTrue(np.all(np.linalg.norm(c,axis=1)<=2*np.linalg.norm(b,axis=1)+1.e-10))
        np.testing.assert_array_equal(s.rules(a,b)['ortak'],s.rules(b,a)['ortak'])

if __name__=='__main__':unittest.main()
