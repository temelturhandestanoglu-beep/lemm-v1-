import unittest
import numpy as np
from far import analyse,delta

class FarField(unittest.TestCase):
    def test_channels(self):
        v=np.array([[[0,1,-1],[2,2,-1],[0,0,0]]],dtype='i4')
        self.assertEqual(delta(v),{'n':3,'changed':2,'over1':1,'over2':0,'max':2.,'mae':7/9})

    def test_field(self):
        p=np.zeros((9,3,320,320,4),dtype='f2')
        a=np.zeros((8,320,320,3),dtype='u1')
        y=a.copy()
        x=p.copy()
        x[6,2,0,191:194,0]=.5
        x[6,1,0,193,1]=.25
        y[6,100,192,2]=1
        rows=analyse(p,x,a,y)
        self.assertEqual(rows[2]['N_changes_same_local_inputs'],1)
        self.assertEqual(rows[2]['N']['changed'],2)
        self.assertEqual(rows[3]['Y']['changed'],1)
        self.assertEqual(rows[3]['Y']['over1'],0)
        self.assertEqual(rows[3]['N']['changed'],0)
