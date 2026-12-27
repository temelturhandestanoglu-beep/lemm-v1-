import unittest
import numpy as np
from fit import design,training
from headroom import apply

class FitTest(unittest.TestCase):
    def test_separate_positions(self):
        train={(y,x) for x in range(16) for y in range(8) if training(y,x)}
        test={(y,x) for x in range(16) for y in range(8) if (x+2*y)%4}
        self.assertEqual((len(train),len(test),len(train&test)),(32,96,0))

    def test_fixed_and_swap(self):
        rng=np.random.default_rng(79)
        x=rng.random((8,7,3))*255
        a,b=rng.normal(0,4,(2,8,7,3))
        f=design(x,a,b)
        h=design(x,b,a)
        self.assertEqual(f.shape,(8,7,3,16))
        np.testing.assert_array_equal(f[...,:8],h[...,:8])
        np.testing.assert_array_equal(f[...,8:],-h[...,8:])
        np.testing.assert_array_equal(design(x,a*0,b*0),0)

    def test_neutral(self):
        x=np.array([20.,40.,60.])
        f=design(x,np.ones(3),2*np.ones(3))
        np.testing.assert_array_equal(f[0],f[1])
        np.testing.assert_array_equal(f[0],f[2])

    def test_gamut(self):
        q=np.arange(256.)[:,None]
        c=np.arange(-510.,511.)[None,:]
        z=apply(q,c)
        self.assertTrue(np.all((z>=0)&(z<=255)))
        self.assertTrue(np.all(np.diff(z,axis=1)>=0))
        np.testing.assert_allclose(z[:,510],q[:,0])
        np.testing.assert_allclose(z,255-apply(255-q,-c),atol=1e-12)

if __name__=='__main__':unittest.main()
