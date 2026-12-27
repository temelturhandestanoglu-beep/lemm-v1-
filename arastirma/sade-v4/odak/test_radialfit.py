import unittest
import numpy as np
import radialfit as r
class Radius(unittest.TestCase):
    def test_aligned(self):
        x,p,q=np.random.default_rng(98413).uniform(size=(3,340,3))
        q[:9]=np.eye(3)[np.arange(9)%3]
        dirs=r.radials(x,p,q)
        for k,v in dirs.items():
            self.assertTrue(((r.t.opp(v)*r.t.opp(q)).sum(1)>=-1.e-13).all())
            np.testing.assert_allclose(v.mean(1),0.,atol=5.e-15,rtol=0.)
            np.testing.assert_array_equal(r.radials(x,x,x)[k],0.)
            w=v+r.t.vectors(x,p,q)['s4']
            z=q+r.t.admit(q,x[:,:1]-.5,w)
            self.assertTrue((np.linalg.norm(r.t.opp(z),axis=1)>=np.linalg.norm(r.t.opp(q),axis=1)-1.e-14).all())
    def test_neutral(self):
        x,p,q=np.random.default_rng(44457).uniform(size=(3,200,3))
        for v in r.radials(x,p,np.repeat(q[:,:1],3,axis=1)).values():np.testing.assert_array_equal(v,0.)
    def test_record(self):
        r.verify(r.read('radialfit'))
