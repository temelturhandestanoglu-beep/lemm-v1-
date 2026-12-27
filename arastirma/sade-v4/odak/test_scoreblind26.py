import unittest
import numpy as np
import scoreblind26 as z

class Score(unittest.TestCase):
    def test_same_event_change(self):
        a=np.zeros((2,6,2,3),np.uint8)
        b=a.copy()
        b[:,3,1,0]=255
        q=z.effect(a,b)
        self.assertEqual(q['event']['mae_units'],[0,0,0,255,0,0])
        self.assertEqual(q['event']['mae_units'],q['bare']['mae_units'])
        self.assertEqual(q['residual']['peak'],0)
        self.assertEqual(q['event']['squared'][3],65025)
    def test_signed(self):
        a=np.zeros((2,6,2,3),np.uint8)
        b=a.copy()
        a[0,2,0,0]=a[1,2,0,1]=255
        b[0,2,0,1]=b[1,2,0,0]=255
        q=z.effect(a,b)
        self.assertEqual(q['residual']['peak'],510)
        self.assertEqual(q['residual']['mae_units'][2],1020)
        self.assertEqual(q['residual']['opponent_peak'],1020)
        self.assertEqual(sum(q['residual']['moving']),4*510**2)
    def test_address(self):
        import blind26run as h
        for k,series in h.TWINS.items():
            for one,two in series:self.assertEqual(len(z.match(one,two,k)),8486)
        with self.assertRaises(ValueError):z.match('warm_near/clear','warm_near/jitter','color')
