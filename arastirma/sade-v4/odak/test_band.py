import unittest
import numpy as np
import bandbasis,bandmodel
from summary import D,read,sha

class Band(unittest.TestCase):
    def test_zero(self):
        ramp=np.broadcast_to(np.arange(256)[:,None]/255.,(256,3))
        for slot in (0,1):
            for z in bandmodel.pic(ramp,ramp,ramp,slot=slot).values():
                np.testing.assert_array_equal(z,ramp)

    def test_bounds_and_locality(self):
        rng=np.random.default_rng(32904)
        x,p,q=rng.uniform(size=(3,28,34,3))
        for mode in (0,1):
            outs=bandmodel.pic(x,p,q,slot=mode)
            cropped=bandmodel.pic(x[::2,::2],p[::2,::2],q[::2,::2],slot=mode)
            for n,z in outs.items():
                np.testing.assert_array_equal(z[::2,::2],cropped[n])
                self.assertTrue(np.isfinite(z).all() and z.min()>=0. and z.max()<=1.)
                self.assertLessEqual(abs(z-q).max()*255.,14.+1.e-10)
            for w,_ in bandbasis.anchors(x,q-x,q-2*p+x).values():
                self.assertTrue(w.min()>=0. and w.max()<=1.)
    def test_independent(self):
        x,p,q,past=np.random.default_rng(259).uniform(size=(4,8,14,3))
        for slot in (0,1):
            a=bandmodel.batch((x,p,q,None,slot,None,past,1.,.25,None))
            b=bandmodel.batch((x,p,q,np.nan,slot,np.nan,past,1.,.25,None))
            for n,z in a.items():np.testing.assert_array_equal(z,b[n])
    def test_limits(self):
        doc=read('bandfit')
        self.assertEqual(doc['requirements'],[7.46,14.03,1.94])
        self.assertEqual(len(doc['trials']),5)
        for path,h in doc['inputs'].items():self.assertEqual(sha(D/path),h)
        for mode in doc['trials'].values():
            for case,x in [('design',7.46),('buffer',7.4),('dual',7.36)]:
                row=mode[case][-1]
                self.assertTrue(row['passed'])
                for k in ('raw','final'):
                    self.assertLessEqual(row[k][0],x)
                    self.assertGreaterEqual(row[k][1],14.03)
                    self.assertGreaterEqual(row[k][2],1.94)
    def test_integral(self):
        from bandphase import integral,jumps
        rng=np.random.default_rng(9326)
        a,b=rng.integers(0,2041,(2,99,7,3))/8.
        p,m=integral(a,b)
        # All thresholds lie on multiples of 1/8. Midpoints enumerate every interval.
        q=a.copy()
        b[:40,0]=a[:40,0]
        for y in (q,b):
            p,m=integral(a,y)
            r=np.stack([jumps(np.floor(a+t),np.floor(y+t))for t in (np.arange(8)+.5)/8.])
            np.testing.assert_array_equal(p,((r[:,:,:1]==0)&(r>1.)).mean(0))
            np.testing.assert_array_equal(m,(r[:,:,0]==0).mean(0))
    def test_corruption(self):
        from bandphase import verify
        doc=read('bandphase')
        verify(doc)
        doc['masked'][2]+=1
        with self.assertRaises(AssertionError):verify(doc)
    def test_numerical_failure_is_preserved(self):
        r=read('parity_band')
        self.assertEqual(r['limit_rgb8'],.0001)
        for n in bandmodel.plans:
            self.assertEqual(r['results'][n]['clean'],read('cost-band')[n]['source'])
            for k in ('slots','measured','independent_raw','disabled','dark_motion'):
                over=sum(z['over_limit']for z in r['results'][n][k])
                self.assertEqual(over,3 if n=='ellipse' and k!='dark_motion' else 0)
