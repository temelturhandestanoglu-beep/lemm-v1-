import unittest
import numpy as np
import pinion31 as p

class Pinion(unittest.TestCase):
    def test_zero_bounded(self):
        i=np.array([0.,.4,1.])
        d=np.array([.00352621/255,.05,-.00352621/255])
        z=np.array([16.,130.,240.])/255
        self.assertGreater((d*p.scale(z)/p.scale(i))[0]*255,13.)
        for k in p.NAMES[1:]:
            x=p.project(k,i,z,d)
            np.testing.assert_array_equal(x[[0,2]],d[[0,2]])
            self.assertAlmostEqual(x[1],(d*p.scale(z)/p.scale(i))[1])
    def test_deadzone(self):
        d=np.array([.0002,.0001,.0007])
        i=np.array([.0006,.9,1-p.H])
        z=np.full(3,.4)
        self.assertTrue((p.project('pinion',i,z,d)[[0,2]]!=d[[0,2]]).all())
        for k in p.NAMES[2:]:
            np.testing.assert_array_equal(p.project(k,i,z,d)[[0,2]],d[[0,2]])
    def test_interval(self):
        rng=np.random.default_rng(31013)
        for _ in range(120):
            i=rng.uniform(.003,.997,3)
            z=rng.uniform(.0,1.,3)
            d=rng.uniform(-1.,1.,3)*p.scale(i)
            y=p.project('capstan',i,z,d)
            near=i+np.sign(i-.5)*p.H
            ref=d*p.scale(z)/p.scale(i)
            unsafe=np.abs(d*p.scale(z)/p.scale(near)-ref)>p.H
            np.testing.assert_allclose(y,np.where(unsafe,d,ref),rtol=1.e-12)
    def test_outlier(self):
        i=np.array([.1,.4,.5])
        d=np.array([-.2,.1,.16])
        z=np.array([.25,.3,.55])
        for k in p.NAMES[1:]:np.testing.assert_array_equal(p.project(k,i,z,d),d)
    def test_shader(self):
        for k in p.NAMES[1:]:
            q=p.change(p.OLD,k)
            self.assertIn('greaterThan(abs(d),den)',q)
            for op in ('V3','imageLoad(','imageStore(','texture(','texelFetch(','barrier('):self.assertNotIn(op,q)
        with self.assertRaises(ValueError):p.change(p.OLD,'none')
if __name__=='__main__':unittest.main()
