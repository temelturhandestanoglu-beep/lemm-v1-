from pathlib import Path
import sys
import unittest
import numpy as np
import torch
sys.path.insert(0,str(Path(__file__).resolve().parents[2]))
from temporal import frame_study as f


class Fake(torch.nn.Module):
    """A deliberately nonlocal predictor whose only nonlocal term is a scalar."""
    def weight(self,x):
        return x.mean((1,2,3))[:,None]

    def layers(self,x,gate=None):
        if gate is None:
            gate=self.weight(x)
        return (.3*gate[:,:,None,None].expand_as(x),)


class CropStudy(unittest.TestCase):
    def test_identical(self):
        x,y=next(f.cases())[1],next(f.cases())[1]
        np.testing.assert_array_equal(x,y)
        self.assertEqual(f.crop(x,f.PAD).shape,(78,78,3))
        with self.assertRaises(ValueError):
            f.crop(x,200)

    def test_frame_effect(self):
        it=f.cases()
        dark,light=next(it)[1],next(it)[1]
        self.assertFalse(np.array_equal(dark,light))
        np.testing.assert_array_equal(f.crop(dark,f.PAD),f.crop(light,f.PAD))
        for mode in ("fp32","srgb8"):
            a,(u,v)=f.inspect(Fake(),dark,mode)
            b,(j,k)=f.inspect(Fake(),light,mode)
            self.assertGreater(float(np.abs(u-j).max()),.01)
            np.testing.assert_array_equal(v,k)
            self.assertFalse(f.summarize({"dark":a,"light":b},"independent")["pass"])
            self.assertTrue(f.summarize({"dark":a,"light":b},"shared")["pass"])

    def test_thresholds(self):
        x=np.zeros((16,16,3))
        self.assertFalse(f.delta(x,x+2.e-5)["pass"])
        self.assertTrue(f.delta(x,x+9.e-6)["pass"])
        y=x.copy()
        y[1,7,0]=5.1e-5
        self.assertFalse(f.delta(x,y)["pass"])
        with self.assertRaises(ValueError):
            f.delta(x,x*np.nan)
        with self.assertRaises(ValueError):
            f.delta(x,x[:-1])
