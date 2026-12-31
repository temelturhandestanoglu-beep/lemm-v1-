import unittest
import numpy as np
import torch
import wide32 as w


class Wide(unittest.TestCase):
    def test_radius_and_channels(self):
        x=torch.zeros(1,3,41,41)
        x[0,0,20,20]=1
        for r in (2,8):
            k=w.quadrants(r)
            self.assertEqual(tuple(k.shape),(12,1,17,17))
            y=w.features(x,k)
            self.assertTrue(torch.equal(y[:,4:],torch.zeros_like(y[:,4:])))
            self.assertGreater(float(y[0,:,20-r,20-r].abs().max()),0)
            self.assertEqual(float(y[0,:,19-r,20].abs().max()),0)
            self.assertLess(float(w.features(torch.ones_like(x),k).abs().max()),2e-6)

    def test_direction_and_interval(self):
        x=np.ones((1,3,3,3),"f")
        m=np.ones(x.shape[:-1],bool)
        self.assertEqual(w.response(x,x,m)["gain"],1)
        self.assertEqual(w.response(-x,x,m)["gain"],-1)
        self.assertEqual(w.response(x,x,m)["error"],0)
        self.assertEqual(w.interval([.02]*8)["ci"],[.02,.02])
