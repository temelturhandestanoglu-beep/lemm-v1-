"""Boundary behaviour for display quantisation diagnostics."""
import unittest
import numpy as np
from quantguard import guard,ideal

class QuantGuard(unittest.TestCase):
    def test_thresholds(self):
        t=np.arange(255,dtype=float)+.5
        z=np.concatenate((t,np.nextafter(t,-np.inf),np.nextafter(t,np.inf),np.array([0.,255.])))
        y=guard(z,0.,255.)
        self.assertLessEqual(abs(y-z).max(),.0625)
        self.assertTrue(np.array_equal(ideal(z),np.rint((y/255.).astype(np.float16).astype(float)*255.)))
        self.assertTrue(np.all(ideal(t)==np.arange(1,256)))

    def test_fixed(self):
        self.assertEqual(float(guard(np.array(160.51),160.51,160.51)),160.51)

    def test_common(self):
        x=np.arange(-48,49)*.125
        a=np.array([117.5,107.5,125.25])
        y=guard(a+x[:,None],0.,255.)
        q=np.rint((y/255.).astype(np.float16).astype(float)*255.)
        self.assertTrue(np.all(np.ptp(q-q[:,1:2],axis=0)<=1))
