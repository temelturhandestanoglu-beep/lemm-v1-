import unittest
import numpy as np
import roundpaths as r

class Paths(unittest.TestCase):
    def test_charge(self):
        x=np.array([[[[1.,2.,3.]]],[[[3.,1.,4.]]]])
        np.testing.assert_array_equal(r.delta(x),[[[[3.,2.]]]])
        np.testing.assert_array_equal(r.delta(x+18.),r.delta(x))

    def test_half_boundary(self):
        x=np.array([127.49999,127.50001])
        self.assertEqual(np.rint(x).tolist(),[127.,128.])
        self.assertEqual(np.rint(r.half(x)).tolist(),[128.,128.])

    def test_flag(self):
        self.assertEqual(r.flags([True,False,True,True]),13)
        self.assertEqual(r.flags([False]*4),0)

if __name__=='__main__':unittest.main()
