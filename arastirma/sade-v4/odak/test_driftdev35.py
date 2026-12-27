import unittest
import numpy as np
import driftdev35 as d

class Replay(unittest.TestCase):
    def setUp(self):
        self.frames={m:np.zeros((2,6,3,3),np.uint8) for m in ('V3','pinion','changed')}
        self.frames['pinion'][0,0,2,1]=2
        self.frames['changed'][0,0,0,2]=3
        self.frames['changed'][1,0,1,2]=4
        self.masks={k:np.arange(3)==i for i,k in enumerate(d.SURFACE)}
        self.rec={'scores':{},'regressions':{}}
        for m,n,total in [('V3',0,0),('pinion',1,4),('changed',1,25)]:
            self.rec['scores'][m]={'all':{'movement':[total,0,0,0,0]}}
            self.rec['regressions'][m]={'new':{'scene_colour':n}}
    def test_counts(self):
        r=d.surfaces(self.frames,self.masks,self.rec)['changed']
        self.assertEqual(r['dark']['new'],1)
        self.assertEqual(r['grain']['new'],0)
        self.assertEqual(r['grain']['clean_changes'],1)
        self.assertEqual(r['line']['gone'],1)
        self.assertEqual(r['grain']['spent'],16)
        self.assertEqual(r['line']['saved'],4)
        self.assertEqual(r['dark']['stable'],5)
    def test_errors(self):
        with self.assertRaises(ValueError):d.surfaces(self.frames,{**self.masks,'dark':self.masks['line']},self.rec)
        self.frames['V3'][1,2,1,1]=2
        with self.assertRaises(ValueError):d.surfaces(self.frames,self.masks,self.rec)
    def test_threshold(self):
        zero=np.zeros((2,1,3),np.uint8)
        zero[1,0]=[254,255,254]
        self.assertEqual(d.stain(zero).item(),1)
        zero[1,0,2]=0
        self.assertEqual(d.stain(zero).item(),255)
if __name__=='__main__':unittest.main()
