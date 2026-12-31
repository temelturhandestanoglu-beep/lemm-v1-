"""Counterfactual movement controls on a standalone small synthetic patch."""
import unittest

import numpy as np

from motion2 import clip, compose, align, region, N


class Motion(unittest.TestCase):
    def test_exact_reprojection(self):
        a = np.random.default_rng(31).random((N,N,3), dtype=np.float32)
        z = np.ones((N,N), "f")
        for name in ("x1","x3","y1","y3","roll"):
            poses = clip(name)
            d = compose(a, z, poses)
            np.testing.assert_array_equal(align(d["x"],poses),
                                          np.repeat(a[None,20:60,20:60],20,axis=0))
            for k in range(1,len(poses)):
                j,i = np.indices((N,N))
                u,v = (np.stack((i,j),-1)+d["mv"][k]).astype(int).transpose(2,0,1)
                good = (u>=16)&(u<64)&(v>=16)&(v<64)
                np.testing.assert_array_equal(d["x"][k][good],d["x"][k-1,v[good],u[good]])

    def test_known_gain_empty_and_flicker(self):
        x = np.full((3,40,40,3), .2, "f")
        y = x+.05
        target = x+.1
        m = np.ones((40,40),bool)
        a = region(y,x,target,m,1,3)
        self.assertAlmostEqual(a["gain"],.5,places=6)
        self.assertAlmostEqual(a["energy"],.25,places=6)
        self.assertAlmostEqual(a["flicker"],0.,places=7)
        self.assertEqual(a["n"],2*1600)
        self.assertIsNone(region(y,x,x,m,1,3)["gain"])
        y[2] += .08
        self.assertAlmostEqual(region(y,x,target,m,1,3)["flicker"],.04,places=6)

    def test_direction_phase_balance(self):
        for axis, index in (("x",0),("y",1)):
            for speed in (1,3):
                poses = np.array(clip(axis+str(speed)))
                for sl in (slice(4,8),slice(8,12)):
                    self.assertEqual(sorted(poses[sl,index]%4), list(range(4)))
                self.assertTrue((poses[12:] == 0).all())
