"""Veri dosyası gerektirmeyen kutu, işaret, normalizasyon ve tam aritmetik testleri."""
import unittest
from fractions import Fraction as F

import greybox as gb
import numpy as np


class GreyBox(unittest.TestCase):
    def test_intersection(self):
        q=np.array([[0,128,128],[31,255,233],[24,128,231],[1,5,254],[244,200,150]],dtype=np.int64)
        lo,hi=gb.bounds5(q)
        self.assertEqual(lo.tolist(),[0,0,-70,-2,-55])
        self.assertEqual(hi.tolist(),[0,0,70,2,52])

    def test_exact_minimum(self):
        sums=np.array([[2,50,-60,2],[-4,45,-47,-1],[-1,-1,0,5]],dtype=np.int64)
        lo=np.array([-15,-7,-9,0],dtype=np.int64)
        hi=np.array([9,8,8,0],dtype=np.int64)
        nums=[27,14,7]
        g,den=gb.minimum(sums,lo,hi,nums,100)
        self.assertLess(5*int(g[0]),int(hi[0])*den)
        self.assertGreater(5*int(g[0]),int(lo[0])*den)
        self.assertEqual(5*int(g[1]),int(hi[1])*den)
        self.assertEqual(5*int(g[2]),int(lo[2])*den)
        self.assertEqual(g[3],0)
        for i,v in enumerate(g.tolist()):
            def value(z):
                a,b,d=[F(int(t),3) for t in sums[:,i]]
                return 100*(z-a)**2+27*(z-b)**2-14*(z-d)**2-7*z*z
            y=F(v,den)
            for j in range(20*int(lo[i]),20*int(hi[i])+1):
                self.assertGreaterEqual(value(F(j,100)),value(y))

    def test_curvature(self):
        s=np.zeros((3,1),dtype=np.int64)
        a=np.array([0],dtype=np.int64)
        for x in (100,101):
            with self.assertRaises(ValueError):
                gb.minimum(s,a,a,[0,x,0],100)

    def test_large_integer(self):
        g=np.array([10**16,-10**16,2*10**16],dtype=np.int64)
        d=np.arange(27).reshape(3,3,3)-17
        n=10**16
        z=gb.moments(g,d)
        self.assertEqual(z["g2"],6*10**32)
        refs=[sum((F(v,n)-t)**2 for v,x in zip(g.tolist(),r.tolist(),strict=True) for t in x)/9
              for r in [*d,np.zeros((3,3),dtype=np.int64)]]
        self.assertEqual(gb.squared(z,n),refs)

    def test_outward(self):
        for x in (F(0),F(1,9),F(5,7),F(173,13),F(4)):
            lo,hi=(F(gb.endpoint(x,b)) for b in (False,True))
            self.assertLessEqual(lo**2,x)
            self.assertLessEqual(x,hi**2)
            self.assertLessEqual(hi-lo,F(1,10**gb.DIGITS))


if __name__=="__main__":
    unittest.main()
