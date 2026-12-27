import unittest
import numpy as np
import curvature25 as c
class Recast(unittest.TestCase):
    def test_recover(self):
        rng=np.random.default_rng(133)
        x=rng.uniform(.05,.95,(600,5,3))
        l=rng.uniform(-.08,.08,x.shape)
        gain=rng.uniform(-.2,.2,(len(x),1,3))
        for mode,h in [('diffuse',.15),('tensor',np.array([-.2,.15,.03]))]:
            f=gain*c.area(x)+l*h
            y=c.slope(x,f,l,mode,0.)
            np.testing.assert_allclose(y,np.broadcast_to(h,y.shape),atol=1.e-11)
    def test_flat(self):
        x=np.ones((5,5,3))*.04
        for mode in ('diffuse','tensor'):
            self.assertFalse(c.slope(x,x/3.,x*0.,mode).any())
    def test_book(self):
        self.assertEqual(c.NAMES,('plum','radial','diffuse','tensor'))
        for k in c.NAMES[1:]:
            s=c.fragment(k)
            self.assertIn('v4_gap>0.',s)
            self.assertIn('pc.slot==0u',s)
            self.assertNotIn('imageLoad',s)
            self.assertNotIn('imageStore',s)
            self.assertNotIn('v4_gap=',s)
            self.assertNotIn('mix(',s)
            self.assertEqual('now_at('in s,k!='radial')
if __name__=='__main__':unittest.main()
