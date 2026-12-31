import unittest,numpy as np
import score32 as m, game32 as g
class Compare(unittest.TestCase):
    def groups(self,n=8,support=64):
        return {i:{'a':dict(mae=.01,mae_n=support),'b':dict(mae=.02,mae_n=support)} for i in range(n)}
    def test_minimum(self):
        for r in [self.groups(7),self.groups(8,63)]:
            self.assertEqual(m.compare(r,'a','b','mae',0)['protection'],'BELİRSİZ')
        self.assertEqual(m.nvalid({'clip_n':189},'clip'),63)
    def test_gain_sign(self):
        r=self.groups()
        self.assertTrue(m.compare(r,'a','b','mae',0)['gain'])
        self.assertFalse(m.compare(r,'a','b','mae',.02)['gain'])
        self.assertFalse(m.compare(r,'b','b','mae',0)['gain'])
        self.assertEqual(m.compare(r,'b','a','mae',0)['protection'],'KALDI')
        r[0]['a']['mae']=.022
        self.assertEqual(m.compare(r,'a','b','mae',0)['protection'],'KALDI')
    def test_energy(self):
        x=np.ones((8,8,3))
        y=x*0
        self.assertIsNone(g.bands(x,x)['detail_fraction'])
        self.assertEqual(g.bands(x,y)['detail_fraction'],0)
        x[:,::2]*=-1
        self.assertEqual(g.bands(x,y)['detail_fraction'],1)
        self.assertEqual(g.bands(x,.2+x*2)['total_mse'],g.bands(.2+x*2,x)['total_mse'])
