import unittest
import numpy as np
import gladepair as p
class Directions(unittest.TestCase):
    def test_zero(self):
        z=np.zeros((17,3))
        t=np.random.default_rng(5102).random(z.shape)
        for key in p.MODES:
            for x,y in ((z,t),(t,z)):
                u=p.colour(x,y,key)
                self.assertEqual(u.shape[:2],x.shape)
                self.assertLess(abs(u.sum(1)).max(),1.e-12)
                if key!='net':np.testing.assert_array_equal(u,0.)
    def test_rotation(self):
        a,b=np.random.default_rng(458).random((2,43,3))
        for key in p.MODES:
            z=p.colour(a,b,key)
            np.testing.assert_allclose(p.colour(a[:,::-1],b[:,::-1],key),z[:,::-1],atol=1.e-14)
    def test_moments(self):
        rng=np.random.default_rng(719)
        x,p0,q,n1,n3=ref=rng.random((5,56,3))
        m=rng.random((56,16))
        for k in p.MODES:
            b=p.colour(p0-x,q-p0,k)
            w=rng.normal(size=16+b.shape[-1])
            z=p.output(m,b,w)
            g=p.block(m,b,ref)
            for i,v in enumerate((n1,n3,x,p0)):
                r=np.r_[w,-np.eye(4)[i]]
                np.testing.assert_allclose(r@g@r,((255.*(q+z-v))**2).mean(),rtol=1.e-10)
if __name__=='__main__':unittest.main()
