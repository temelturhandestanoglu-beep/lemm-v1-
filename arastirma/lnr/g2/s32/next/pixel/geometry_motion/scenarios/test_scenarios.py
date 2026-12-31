import unittest
import numpy as np
from scenarios import studio,review


class Studio(unittest.TestCase):
    def test_cameras(self):
        for i in range(8):
            x,y=studio.grid()
            for t in (0,3,8,12):
                u,v=studio.world(x,y,i,t)
                xx,yy=studio.raster(u,v,i,t)
                np.testing.assert_allclose(xx,x,atol=1e-7)
                np.testing.assert_allclose(yy,y,atol=1e-7)
                u,v=studio.local(x,y,i,t)
                xx,yy=studio.position(u,v,i,t)
                np.testing.assert_allclose(xx,x,atol=1e-7)
                np.testing.assert_allclose(yy,y,atol=1e-7)

    def test_observability(self):
        out=review.hidden()
        self.assertEqual(out['identical'],8)
        self.assertAlmostEqual(out['mean_l1_floor'],.02595460694,places=8)
        for kind in studio.CONTROLS:
            q=studio.control(kind,60)
            for a in ('x','d','v'):
                self.assertTrue(np.array_equal(*q[a][:,q['centre']]))
            if kind in ('lamp','hidden'):
                self.assertFalse(np.array_equal(*q['t'][:,q['centre']]))
            else:
                self.assertTrue(np.array_equal(*q['t'][:,q['centre']]))
            self.assertEqual(np.array_equal(*q['x']),kind=='hidden')

    def test_true_twins(self):
        for i,name in enumerate(studio.FAMILIES):
            q=studio.scene(i)
            self.assertTrue((q['d']>0).all() and (q['d0']>0).all())
            self.assertFalse(np.isfinite(q['v'][0]).any())
            self.assertTrue((q['d'][q['object']]<q['d0'][q['object']]).all())
            self.assertTrue(np.array_equal(q['v'][~q['object']],q['v0'][~q['object']],equal_nan=True))
            self.assertTrue((q['age']==2).sum()>64,name)
            self.assertTrue((q['age']>=7).sum()>64,name)
            self.assertTrue(np.all(q['age'][q['object']]==0))
            self.assertGreater(np.abs(q['v'][1:]-q['v0'][1:]).max(),.1)
            self.assertTrue((q['v0'][-1]==0).all())

    def test_negative_controls(self):
        from scenarios import sweep
        q=studio.scene(1)
        d,v,p,z=sweep.inputs(q)
        for key in sweep.NEGATIVE:
            a,b,c,e=sweep.corrupt(q,key)
            if key.startswith('V'):
                self.assertFalse(np.array_equal(v,b,equal_nan=True))
                self.assertTrue(np.array_equal(d,a))
            else:
                self.assertFalse(np.array_equal(d,a))
                self.assertTrue(np.array_equal(v,b,equal_nan=True))
        self.assertTrue(np.isnan(sweep.corrupt(q,'V_lag')[1][:2]).all())
        self.assertTrue((sweep.corrupt(q,'V_camera')[1][1:]==0).all())

    def test_backward_vector(self):
        x,y=studio.grid()
        q=studio.scene(0)
        t=4
        wx,wy=studio.world(x,y,0,t)
        u,v=studio.local(wx,wy,0,t)
        a,b=studio.position(u,v,0,t-1)
        qx,qy=studio.raster(a,b,0,t-1)
        mask=q['object'][t]
        np.testing.assert_allclose(q['v'][t][mask],np.stack((qx-x,qy-y),-1)[mask],atol=2e-5)
        np.testing.assert_allclose(q['z'][t][mask],studio.camera(0,t-1)[3]-studio.body(0,t-1)[3]
                                   -studio.profile(u,v,0)[1][mask],atol=2e-5)


if __name__=='__main__':
    unittest.main()
