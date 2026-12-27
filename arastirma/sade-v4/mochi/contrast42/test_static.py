import unittest
import numpy as np
import static as s

class Split(unittest.TestCase):
    def test_constant_and_alternating(self):
        x=np.full((8,7,3),3,dtype='i4')
        y=x.copy()
        y[::2]+=4
        y[1::2]-=4
        m=s.decompose(y,x)
        self.assertEqual((m['constant_rms'],m['temporal_rms'],m['total_rms']),(3,4,5))
        self.assertEqual(m['signed_projection_on_v3'],1)
    def test_no_spatial_cancellation(self):
        x=np.array([[[2,-3,1],[-2,3,-1]]]*8,dtype='i4')
        d=s.decompose(-x,x)
        self.assertGreater(d['constant_rms'],0)
        self.assertEqual(d['stable_opposite'],2)
        self.assertEqual(d['temporal_rms'],0)
        self.assertEqual(d['signed_projection_on_v3'],-1)
    def test_loss(self):
        src=np.ones((8,2,3),'i4')
        a=s.decompose(src*0,src)
        self.assertEqual(a['lost'],2)
        self.assertEqual(a['fewer_than_half_length'],2)
        with self.assertRaises(ValueError):s.decompose(src,src*0)
        with self.assertRaises(ValueError):s.decompose(src.astype('u1'),src)
    def test_evidence(self):
        for m in ('small','silver'):
            for power in ('1','2','3'):
                r=s.g.load(s.D/(m+'-'+power+'.json'))['results']
                self.assertEqual(r['v3']['signed_projection_on_v3'],1)
                for t in r.values():
                    self.assertAlmostEqual(t['constant_rms']**2+t['temporal_rms']**2,t['total_rms']**2)
                    self.assertEqual(t['points'],320**2-(24+7*8)*279)
