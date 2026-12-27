import numpy as np
import unittest
import observe as o
import score

class TestTrace(unittest.TestCase):
    def test_order(self):
        self.assertEqual([x[2] for x in o.spec('v3','3')],['bare']+5*['stripe'])
        self.assertRaises(ValueError,o.spec,'aralik','3')
    def test_splice(self):
        a=np.zeros((5,3,320,320,1),'u1')
        z={'clean':a+1,'event':a,'history':a.copy()}
        r={k:dict(frame_sha256=['a']*8) for k in z}
        z['history'][4,1,21:300,48:56]=1
        o.audit(z,r)
        z['history'][4,1,22,47]=1
        self.assertRaises(ValueError,o.audit,z,r)
        z['history'][4,1,22,47]=0
        z['history'][3,2,5,5]=1
        self.assertRaises(ValueError,o.audit,z,r)
    def test_direction(self):
        x=np.array([[3,4,0]],float)
        self.assertAlmostEqual(score.metrics(x,x)['trail'],5)
        self.assertAlmostEqual(score.metrics(-x,x)['reverse'],5)
        self.assertEqual(score.metrics(x-x,x)['mae'],0)
    def test_slot_mask(self):
        for t in range(1,8):
            y,x=score.window(t)
            self.assertEqual((x.start,x.stop),(32+8*(t-1),32+8*t))
            self.assertEqual((y.stop-y.start)*(x.stop-x.start),2152)
        self.assertRaises(ValueError,score.window,0)
    def test_spill(self):
        a=np.zeros((320,320,3),np.uint8)
        b=a.copy()
        b[26:295,56:64,0]=1
        d=score.affected(a,b,3)
        self.assertEqual(d['reused']['absolute'],2152)
        self.assertEqual(d['moving']['changed'],2152)
        self.assertEqual(d['outside']['changed'],0)
        self.assertEqual(d['opening']['changed'],0)
    def test_damage(self):
        v={'clean':{'f':np.zeros(1)},'event':{'f':np.ones(1)}}
        self.assertRaises(ValueError,score.same,{'rows':v},{'rows':{}})
