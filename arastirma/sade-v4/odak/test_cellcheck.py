import unittest
import numpy as np
import cellcheck as c

class Test(unittest.TestCase):
    def test_equal_counts_can_mask_lost_events(self):
        r=c.change(np.array([True,True,True,False]),np.array([2,1,3,1]),np.array([0,2,2,4]))
        self.assertEqual((r['old'],r['new'],r['remaining'],r['removed'],r['introduced']),(2,2,1,1,1))
        self.assertEqual(r['first_added'],1)
    def test_stable_only(self):
        r=c.change(np.array([False,True]),np.array([1,1]),np.array([3,1]))
        self.assertIsNone(r['first_added'])
        self.assertEqual(r['new'],0)
    def test_record(self):
        c.verify(c.read('cellcheck'))
