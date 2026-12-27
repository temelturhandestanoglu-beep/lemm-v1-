import unittest
import numpy as np
import wallreader as r


class ReaderTests(unittest.TestCase):
    def test_code_range(self):
        y=np.zeros((2,6,3,3),np.uint8)
        y[0,::2,:,0]=255
        y[1,1::2,:,0]=255
        a=r.measure(y)
        self.assertEqual(a['movement'],[3*510**2]*5)
        self.assertEqual(a['absolute'],[3*255]*6)
        self.assertEqual(a['chroma'],[3*255**2]*6)

    def test_tamper(self):
        original=bytes([0,255,5])
        with self.assertRaises(ValueError):r.checked(bytes([0,255,6]),r.digest(original))
        self.assertEqual(r.checked(original,r.digest(original)),original)

    def test_truncated(self):
        with self.assertRaises(ValueError):list(r.blocks(b'\\0'*32,7))


if __name__=='__main__':
    unittest.main()
