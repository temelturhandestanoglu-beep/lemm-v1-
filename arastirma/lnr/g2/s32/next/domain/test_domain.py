from pathlib import Path
import unittest
import numpy as np
import torch
from . import fit


class DomainTests(unittest.TestCase):
    def test_repeatable_coverage(self):
        a=fit.synth(391000)
        self.assertEqual(a.shape,(32,32,3))
        self.assertTrue(np.array_equal(a,fit.synth(391000)))
        b=np.stack([fit.synth(i+391000) for i in range(32)])
        self.assertTrue(np.isfinite(b).all())
        self.assertEqual(float(b.min()),0.)
        self.assertEqual(float(b.max()),1.)
        self.assertGreater(float(np.ptp(b,axis=-1).max()),.75)

    def test_frozen_experts(self):
        for child,(name,pin) in fit.PARENTS.items():
            path=fit.r.HERE/"models"/(name+".lnr")
            self.assertEqual(fit.sha(path),pin)
            m=fit.r.load(path)
            before=fit.legacy.frozen(m)
            with torch.no_grad():
                m.measure.meter.bias.add_(1.)
                self.assertEqual(fit.legacy.frozen(m),before)
                m.direct.a.bias.add_(1.)
                self.assertNotEqual(fit.legacy.frozen(m),before)
