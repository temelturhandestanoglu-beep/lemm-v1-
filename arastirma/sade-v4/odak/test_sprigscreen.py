import unittest
import numpy as np
import sprigscreen as s
class Match(unittest.TestCase):
    def test_two_masks(self):
        a=np.array([[10,1,3],[30,40,50],[10,20,30]])
        b=a+np.array([[0,0,0],[2,2,2],[2,0,0]])
        x=np.stack([a,a],1)
        y=x+np.array([[[2,0,0],[0,2,0]],[[0,1,0],[0,2,0]],[[1,0,0],[1,0,0]]])
        r=s.measure(a,b,x/255.,y/255.)
        self.assertEqual(r['colour']['over'],[1,2])
        self.assertEqual(r['rgb']['over'],[1,1])
        self.assertEqual(r['raw']['stable'],2)
        self.assertEqual(r['rgb']['stable'],1)
if __name__=='__main__':unittest.main()
