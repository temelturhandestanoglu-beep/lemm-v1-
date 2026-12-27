import unittest
import numpy as np
import phasecapture as p


class Capture(unittest.TestCase):
    def test_roundtrip(self):
        v=np.arange(65536,dtype='<u2')
        h=v.view('<f2')
        good=np.isfinite(h)
        lo,hi=(v[good]&255).astype('u1'),(v[good]>>8).astype('u1')
        self.assertTrue(np.array_equal(p.unpack(lo,hi).view('<u2'),v[good]))
        with self.assertRaises(AssertionError):p.unpack(np.array([0],np.uint8),np.array([124],np.uint8))

    def test_layout(self):
        a=np.arange(2*12*4*6*3).reshape(2,12,4,6,3)
        xyz=np.array([[1,1,6],[5,2,3],[1,3,1]])
        dat=p.centres(a,xyz)
        self.assertEqual(dat.shape,(2,6,3,3))
        for i,(x,y,t) in enumerate(xyz):
            np.testing.assert_array_equal(dat[:,:,i],a[:,t:t+6,y,x])

    def test_changed_display_only(self):
        src='start\n'+p.TARGET+'\nend'
        for k,code in p.variants(src).items():
            self.assertTrue(code.endswith(p.TARGET+'\nend'))
            self.assertTrue(code.startswith('start\n'))
            self.assertEqual(code.count('imageStore('),1)
            self.assertNotIn('imageLoad(',code)
        with self.assertRaises(AssertionError):p.variants(src+src)


if __name__=='__main__':unittest.main()
