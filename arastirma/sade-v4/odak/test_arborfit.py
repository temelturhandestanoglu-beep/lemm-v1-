import unittest
import numpy as np
import arborfit as a
from rgbprojection import protect

class Bounded(unittest.TestCase):
    def test_projection(self):
        g=a.read('gladepair')['experiments']['joint/7.46']['gram']
        l=np.array([7.46,14.03,1.94])
        r=a.projection(np.array(g),list(range(len(g)-4)),l)
        h=a.fixed(np.array(g),l,r['weights'][-1])
        np.testing.assert_allclose(h,r['weights'],atol=1.e-7,rtol=0.)

    def test_lipschitz(self):
        rng=np.random.default_rng(8121)
        x,p,q=rng.random((3,9000,3))
        for mode in a.MODES:
            w=a.features(x,p,q,mode)
            for j in range(3):
                dp=np.eye(3)[j]/255.
                y=a.features(x,p+dp,q,mode)
                for b in a.CAPS:
                    k=np.array((.2,-.09,-b))
                    i=protect(q,(w@k)+rng.normal(size=(len(x),1)))
                    f=protect(q,(y@k)+rng.normal(size=(len(x),1)))
                    assert np.max(abs(a.gf.opp(i-f)))*255.<=4*b/np.sqrt(3)+1.e-9

    def test_zero(self):
        rng=np.random.default_rng(713)
        x,p,q=rng.random((3,4096,3))
        for mode in a.MODES:
            np.testing.assert_array_equal(a.features(x,p,x,mode),0.)
            self.assertLess(abs(a.features(x,p,q,mode).sum(1)).max(),1.e-14)

if __name__=='__main__':unittest.main()
