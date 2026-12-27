import unittest
import numpy as np
import phaseobs as a


class Minimum(unittest.TestCase):
    def test_exact(self):
        rng=np.random.default_rng(956)
        x=rng.integers(0,6,(203,2),dtype=np.uint16)
        x[:21]=[22,100]
        z=rng.integers(0,256,(len(x),3))
        d=a.lower(x,z)
        groups=[z[(x==v).all(1)]for v in np.unique(x,axis=0)]
        self.assertEqual(d['conflicts'],sum(np.any(r!=r[0])for r in groups))
        self.assertEqual(d['mae_sum'],sum(np.abs(r-np.median(r,axis=0)).sum()for r in groups))
        self.assertAlmostEqual(d['sse_real'],sum(((r-r.mean(0))**2).sum()for r in groups),places=6)
        self.assertEqual(d['peak'],max(np.ptp(r,axis=0).max()for r in groups))
        self.assertEqual(d['sse_byte'],sum(((r-np.rint(r.mean(0)))**2).sum()for r in groups))

    def test_one(self):
        x=np.array([[45],[11],[11],[11],[65]],np.uint16)
        z=np.tile(np.array([2,3,3,7,120])[:,None],(1,3))
        d=a.lower(x,z)
        self.assertEqual((d['mae_sum'],d['conflicts'],d['affected'],d['singletons']),(12,1,3,2))
        i,j=d['pair']
        self.assertTrue(np.array_equal(x[i],x[j])and not np.array_equal(z[i],z[j]))

    def test_unique(self):
        x=np.arange(20,dtype=np.uint16)[:,None]
        d=a.lower(x,np.tile(x,(1,3)))
        self.assertEqual(d['singletons'],20)
        self.assertIsNone(d['pair'])
        self.assertEqual(d['mae_sum'],0)

    def test_observations(self):
        self.assertTrue(a.verify(a.read('phaseobs')))


if __name__=='__main__':unittest.main()
