import unittest
import curvstats as a
import numpy as np
from summary import read

class Support(unittest.TestCase):
    def test_gate(self):
        bits=np.arange(64)
        flags=np.stack([bits>>j&1 for j in range(6)],axis=1).astype(bool)
        np.testing.assert_array_equal(a.mask(flags), (bits & 45)==1)
    def test_support(self):
        ref=np.zeros((2,6,1,3),np.uint8)
        x=ref.copy()
        gate=np.zeros((6,1),bool)
        x[0,0,0,0]=1
        with self.assertRaises(AssertionError):a.delta(gate,ref,x)
        gate[0]=1
        self.assertEqual(a.delta(gate,ref,x)['changes'],[1,0,0,0,0,0])
        x[1,0]=1
        with self.assertRaises(AssertionError):a.delta(gate,ref,x)
    def test_summary(self):
        r=read('curvstats')
        self.assertTrue(a.verify(r))
        r['records']['alt/dark/rise']['sha']['witness']='bad'
        with self.assertRaises(AssertionError):a.verify(r)
