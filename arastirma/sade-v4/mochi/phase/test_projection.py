import numpy as np
import unittest
from projection import group

class Cases(unittest.TestCase):
    def test_alternating(self):
        z=np.zeros((8,2,3),dtype='i4')
        z[::2]+=2
        r=group(z)
        self.assertEqual(r['step_sq'],168)
        self.assertEqual(r['alternating_fraction'],1)
        self.assertEqual(r['floor_rms'],0)
        self.assertEqual(r['forward_corrected_sq'],0)
    def test_switch_sign(self):
        z=np.zeros((8,2,3),dtype='i4')
        z[2]+=2
        z[4]-=2
        z[6]-=2
        r=group(z)
        self.assertEqual(r['forward_corrected_sq'],4*r['forward_sq'])
        self.assertEqual(r['forward_worse'],4)
    def test_flat(self):
        r=group(np.zeros((8,1,2),dtype='i4'))
        self.assertEqual(r['step_sq'],0)
        self.assertIsNone(r['alternating_fraction'])
        self.assertEqual(r['forward_corrected_sq'],0)
    def test_short(self):
        self.assertRaises(ValueError,group,np.zeros((7,1,2),dtype='i4'))
