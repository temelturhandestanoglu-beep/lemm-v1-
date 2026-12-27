import unittest
import numpy as np
import harborphase30 as m

class Phases(unittest.TestCase):
    def test_motion(self):
        out=m.motion([0,0,3,5,5,5,4,2,2])
        self.assertEqual([next(k for k,v in out.items()if v[i])for i in range(8)],
               ['hold','forward','braking','stop','hold','reverse','reverse','stop'])
    def test_signed(self):
        a=np.zeros((2,6,1,3),np.uint8)
        a[0,1,0]=[0,255,255]
        self.assertEqual(m.diff(a[0])[:,0].tolist(),[255,255,0,0,0])
        self.assertEqual(m.energy(a)[1,0],2*255**2)
        a[1]=a[0]
        self.assertEqual(int(m.energy(a).sum()),0)
    def test_singular(self):
        v=np.full((6,1,3),150,np.uint8)
        v[1,0]=[149,151,150]
        self.assertEqual(m.diff(v)[0,0],2)
        self.assertEqual(m.count(np.ones((2,3),bool),{'x':np.eye(2,3,dtype=bool)}),{'n':6,'x':2})
if __name__=='__main__':unittest.main()
