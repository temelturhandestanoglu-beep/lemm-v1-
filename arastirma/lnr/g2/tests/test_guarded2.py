"""One-factor follow-up to G2T-pilot-391."""
import numpy as np
import unittest

from temporal2 import diagnose
from guarded2 import guard


class Guard(unittest.TestCase):
    def test_depth_conflict_only_one_extra_frame(self):
        shape = (5, 8, 8)
        d = dict(x=np.random.default_rng(4).uniform(.2,.7, shape+(3,)).astype("f"),
                 mv=np.zeros(shape+(2,),"f"), depth=np.full(shape,.7,"f"), cut=np.arange(5)==0)
        d["depth"][0,:,:3] = .32
        d["mv"][2,:,:,0] = -1.
        g = guard(d)
        raw = diagnose(d, lambda x: .9*x, "geometry", None)
        self.assertFalse(raw["weight"][1, :, :3].any())
        gate = diagnose(g, lambda x: .9*x, "learned", dict(version="G2T-1", weights=[0]*7))
        self.assertFalse(gate["weight"][2,:,1:4].any())
        self.assertTrue(gate["weight"][2,:,4:].all())
        self.assertTrue(gate["weight"][3].all())
        self.assertFalse(np.isnan(d["mv"]).any())

    def test_cut_and_missing_depth(self):
        shape = (4, 8, 8)
        d = dict(x=np.zeros(shape+(3,), "f"), mv=np.zeros(shape+(2,), "f"),
                 cut=np.arange(4) == 1)
        np.testing.assert_array_equal(guard(d)["mv"], d["mv"])
        d["depth"] = np.full(shape, .7, "f")
        d["depth"][0] = .1
        np.testing.assert_array_equal(guard(d)["mv"], d["mv"])
