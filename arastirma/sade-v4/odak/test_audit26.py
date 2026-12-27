import unittest
import numpy as np
import audit26 as a

class Audit(unittest.TestCase):
    def test_exclusive_threshold(self):
        x=np.zeros((2,6,3,3),np.uint8)+10
        y=x.copy()
        y[0,0,0,:]=[11,9,10]
        y[0,0,1,:]=[10,11,10]
        y[0,0,2,:]=[12,12,12]
        z=a.new(x,y)
        self.assertEqual(z['colour'],[1,0,0,0,0])
        self.assertEqual(z['step'],[1,0,0,0,0])
        self.assertEqual(z['colour_any'],[2,0,0,0,0])
    def test_asymmetry(self):
        x=np.zeros((2,6,5,3),np.uint8)
        y=x.copy()
        y[0,0,0,0]=2
        self.assertEqual(sum(a.new(x,y)['step']),1)
        self.assertEqual(sum(a.new(y,x)['step']),0)
    def test_stillpair(self):
        x=np.zeros((2,6,3,3),np.uint8)
        y=x.copy()
        y[:,:,2,:]=200
        self.assertEqual(sum(a.new(x,y)['colour_any']),0)

if __name__=='__main__':unittest.main()
