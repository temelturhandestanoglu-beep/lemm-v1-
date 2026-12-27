import unittest
import numpy as np
from isolate import compare

class Regions(unittest.TestCase):
    def test_controls(self):
        a=np.zeros((8,320,320,3),'u1')
        row=compare(a,a)
        self.assertEqual(row['changed'],0)
        self.assertIsNone(row['peak_t_y_x_c'])
        b=a.copy()
        b[3,60,48,2]=2
        b[3,60,56,0]=3
        b[3,60,250,1]=4
        r=compare(a,b)
        self.assertEqual(r['in_opening'],1)
        self.assertEqual(r['seen_on_object'],1)
        self.assertEqual(r['never_covered'],1)
        self.assertEqual(r['peak_t_y_x_c'],[3,60,250,1])
        self.assertEqual(r['maximum'],4)
