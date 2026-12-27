import unittest
import numpy as np
import pairbrake38 as p
class Check(unittest.TestCase):
    def test_ends(self):
        x=np.zeros((2,6,3,3),dtype=np.uint8)
        y=x.copy()
        y[0,1,:,0]=255
        y[1,2,:,:]=4
        y[0,4,:,0]=254
        mask=np.zeros((5,3),dtype=bool)
        mask[:2,0]=True
        a=p.changed(y,x,mask)
        self.assertEqual(a,dict(anchors=3,scene_touched=1,clean_touched=1,scene_hue=1,clean_hue=0))
    def test_signed(self):
        np.testing.assert_array_equal(p.opponent(np.array([[0,255,254]],dtype=np.uint8)),[[-255,-1]])
    def test_mask(self):
        x=np.zeros((2,6,1,3),dtype=np.uint8)
        y=x.copy()
        y[0,5,0]=[8,5,3]
        self.assertEqual(p.changed(x,y,np.ones((5,1),dtype=bool))['scene_hue'],1)
        self.assertEqual(p.changed(x,y,np.zeros((5,1),dtype=bool))['anchors'],0)
