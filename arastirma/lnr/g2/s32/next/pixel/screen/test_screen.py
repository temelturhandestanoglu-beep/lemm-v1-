from pathlib import Path
import json,unittest
import numpy as np
from screen import paired


class PairTests(unittest.TestCase):
    def test_missing(self):
        self.assertRaises(ValueError,paired.summary,[])
    def test_control(self):
        gate=paired.distribution(np.zeros((2,3,1),'f'))
        self.assertEqual(gate['zero'],1.)
        self.assertRaises(ValueError,paired.distribution,np.full((1,1,1),np.nan))
    def test_limits(self):
        base={'single':{'Y_T':.1,'X_T':.1,'Y_L':.1,'X_L':.1},
              'normal':{'Y_T':.1,'X_T':.1,'F_T':.1}}
        self.assertEqual(paired.thresholds(base)['status'],'BELİRSİZ')
        for k,v in [('single','Y_L'),('single','Y_T'),('normal','Y_T')]:
            base[k][v]=.1011
            self.assertEqual(paired.thresholds(base)['status'],'KALDI')
            base[k][v]=.1


if __name__=='__main__':unittest.main()
