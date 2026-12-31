import unittest
import numpy as np
from scenarios import perspective as p


class Projection(unittest.TestCase):
    def test_z(self):
        for rev in (True,False):
            for parallel,far in ((False,70.),(True,70.),(False,np.inf)):
                m=p.projection(.2,far,rev,parallel)
                clear=float(not rev)
                for z in (.31,6.,8.,24.):
                    q=m@np.array([.1,.2,z,1.])
                    x,y,d=q[:3]/q[3]
                    self.assertAlmostEqual(p.recover(m,(x,y),.5*(d+1),clear),z)
                for d in (clear,np.nan,np.inf,-1.):
                    self.assertIsNone(p.recover(m,(0.,0.),d,clear))
        self.assertIsNone(p.recover(p.projection(.2,np.inf),(0.,0.),1.,None))

    def test_scale(self):
        point,flow=p.resized((3.,7.),(-3.,2.),(32,28),(64,84))
        np.testing.assert_array_equal(point,[6.5,22.])
        np.testing.assert_array_equal(flow,[-6.,6.])
        with self.assertRaises(ValueError):
            p.resized((0.,0.),(0.,0.),(0,8),(8,8))

    def test_perspective_interpolation(self):
        records=p.triangle()
        self.assertLess(max(q['error'] for q in records.values()),1.e-8)
        self.assertGreater(records['dolly']['naive_error'],1.)
        self.assertGreater(np.linalg.norm(records['spin']['flow']),1.)
        for key in ('static','together'):
            np.testing.assert_allclose(records[key]['flow'],0,atol=1.e-8)
        np.testing.assert_allclose(records['actor']['flow'],-np.array(records['camera']['flow']),atol=1.e-8)


if __name__=='__main__':unittest.main()
