from pathlib import Path
import unittest
import torch
import radiance
from . import fit


class ChromaTests(unittest.TestCase):
    def test_mask_and_luminance(self):
        draw=torch.rand((2,24,7),generator=torch.Generator().manual_seed(2027))
        draw[...,6]=(draw[...,6]>.5).float()
        q=fit.rotate(draw)
        self.assertEqual(q.shape,(2,9,24,3))
        self.assertTrue(torch.equal(q[:,0],draw[...,:3]))
        self.assertTrue(torch.equal(q[:,1],draw[...,3:6]))
        self.assertTrue(0<=q.min() and q.max()<=1)
        w=q.new_tensor(radiance.REC)
        l=(q*w).sum(-1)
        self.assertLessEqual(float(abs(l[:,2:]-l[:,:1]).max()),1e-6)
        self.assertEqual(float((abs(q[:,2:]-q[:,:1])*(1-draw[:,None,:,6:])).max()),0.)

    def test_parent_pin_and_fixed_experts(self):
        self.assertEqual(fit.sha(fit.PARENT),fit.PIN)
        m=radiance.load(fit.PARENT)
        initial=fit.frozen(m)
        with torch.no_grad():
            m.measure.meter.bias.add_(.01)
            self.assertEqual(fit.frozen(m),initial)
            m.direct.a.bias.add_(.01)
            self.assertNotEqual(fit.frozen(m),initial)
