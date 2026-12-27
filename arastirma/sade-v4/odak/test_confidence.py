"""Check order statistics without using any fixture to select a threshold."""
import unittest
import numpy as np
from confidence import auc,paired

class Ranks(unittest.TestCase):
    def test_ties(self):
        z=np.array([True,False,True,False])
        self.assertEqual(auc(z,np.ones(4)),.5)
        self.assertEqual(auc(z,np.array([3,1,1,0])),.875)
        self.assertEqual(auc(~z,np.array([3,1,1,0])),.125)

    def test_direction(self):
        z=np.array([False,True,False])
        self.assertEqual(auc(z,z),1.)
        self.assertEqual(auc(z,~z),0.)
        with self.assertRaises(ValueError):auc(z[:1],z[:1])
        with self.assertRaises(ValueError):auc(z,np.array([1.,2.,np.nan]))

    def test_pair(self):
        d=paired(np.array([1,0,2,4]),np.array([2,2,2,3]))
        self.assertEqual(d,dict(higher=2,tied=1,lower=1,score=.625))
