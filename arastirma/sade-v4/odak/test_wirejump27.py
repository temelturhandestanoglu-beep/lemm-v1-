import unittest
import wirejump27 as w
import numpy as np


class Steps(unittest.TestCase):
    def test_colour(self):
        a=np.zeros((2,6,4,3),'u1')
        p=a.copy()
        p[0,0]=[[2,0,0],[1,0,0],[7,7,7],[0,3,0]]
        a[0,0,3,1]=1
        z=w.events(a,p)
        self.assertEqual(z[0].tolist(),[True,False,False,False])
        self.assertEqual(z.sum(),1)
        p[1]=255
        self.assertTrue(np.array_equal(w.events(a,p),z))
if __name__=='__main__':unittest.main()
