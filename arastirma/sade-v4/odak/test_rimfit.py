import numpy as np,unittest
import rimfit as r

class Rim(unittest.TestCase):
    def test_sign(self):
        q=np.tile([.2,.4,.8],(3,1))
        a=r.residual(q,np.array([-24.,.1,20.])/255.)
        np.testing.assert_allclose(a*255.,[10.,0.,-6.])
    def test_identity(self):
        q=np.random.default_rng(878).uniform(size=(60,3))
        np.testing.assert_array_equal(r.residual(q,np.zeros(len(q))),0.)
    def test_record(self):
        r.verify(r.read('rimfit'))
