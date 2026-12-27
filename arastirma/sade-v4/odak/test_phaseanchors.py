import unittest
import numpy as np
import phaseanchors as a
from summary import read
class Anchor(unittest.TestCase):
    def test_donor(self):
        x=np.array([[2.,3.,4.]])
        # invalid first vote, two agreeing sources and conflicting current phase
        cols=np.repeat(x[:,None],4,1)
        n=cols*2
        n[:,1]+=2.
        valid=np.array([[0,1,1,1]],bool)
        h=a.match(x,x*2,cols,n,cols,valid)
        self.assertEqual(h['source'].sum(),3)
        self.assertEqual(h['both'].sum(),2)
        self.assertFalse(h['swapped'].any())
        self.assertTrue(h['consensus'].sum()==0)
        self.assertTrue(a.match(x,x*2,cols,n,cols,valid&h['both'])['consensus'].sum()==2)
    def test_table(self):
        self.assertTrue(a.verify(read('phaseanchors')))
