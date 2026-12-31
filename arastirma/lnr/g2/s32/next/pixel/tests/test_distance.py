import unittest,torch,numpy as np
from reach import choose
from multiscale import taps
from dilated import centre
from pnet import features,r
from native_probe import window

class Distance(unittest.TestCase):
    def test_centre(self):
        x=np.random.default_rng(391).random((1,204,204,3),dtype='f')
        z=r.tensor(x)
        torch.testing.assert_close(features(z),taps(1,1)(z),atol=0.,rtol=0.)
        a=taps(3,3)(z).permute(0,2,3,1)[:,94:110,94:110]
        torch.testing.assert_close(centre(x,3),a,rtol=0.,atol=0.)
    def test_priority(self):
        self.assertEqual(choose({1.:0.,3.:1.}),2.)
        self.assertEqual(choose({1.:0.,2.:.1,3.:1.}),2.5)
    def test_resolution(self):
        for width in (320,1920,2560):
            d,pos=window(1,0,width,[.5,.5])
            self.assertEqual(pos,[width//2,width*9//32])
            self.assertEqual(d['x'].shape,(108,108,3))
