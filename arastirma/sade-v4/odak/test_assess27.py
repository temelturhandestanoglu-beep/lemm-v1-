import unittest
import numpy as np
import assess27 as a


class Stats(unittest.TestCase):
    def test_events(self):
        v=np.zeros((2,6,4,3),'u1')
        v[0,0,:,0]=[0,0,1,0]
        x,y=v.copy(),v.copy()
        x[0,0,:,0]=[5,0,4,2]
        y[0,0,:,0]=[0,5,4,2]
        z=a.addresses(v,x,y)
        self.assertEqual(z['gone'],[1,0,0,0,0])
        self.assertEqual(z['added'],[1,0,0,0,0])
        self.assertEqual(z['both'],[1,0,0,0,0])
        self.assertEqual(z['clean_delta'],0)

    def test_clean(self):
        v=np.zeros((2,6,4,3),'u1')
        x=v.copy()
        x[1,2,2]=[1,2,3]
        self.assertEqual(a.addresses(v,v,x)['clean_delta'],1)

if __name__=='__main__':unittest.main()
