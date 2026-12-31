"""No target file, private model or game required."""
import tempfile
from pathlib import Path
import unittest
import json

import numpy as np

from temporal2 import run, fit, diagnose


def spatial(x):
    return .9*x


def clip():
    x = np.random.default_rng(703).uniform(.2, .7, (8, 7, 11, 3)).astype("f")
    return dict(x=x, mv=np.zeros(x.shape[:-1]+(2,), "f"),
                depth=np.full(x.shape[:-1], .4, "f"), cut=np.arange(len(x)) == 0)


GATE = dict(version="G2T-1", weights=[0.]*7)


class Temporal(unittest.TestCase):
    def test_quantitative_recurrence(self):
        d = clip()
        x = d["x"]
        np.testing.assert_array_equal(run(d, spatial, "off", None), spatial(x))
        np.testing.assert_array_equal(run(d, spatial, "learned", GATE, "reset"), spatial(x))
        for mode, w in (("learned", .25), ("simple", .3)):
            out = diagnose(d, spatial, mode, GATE)
            target = spatial(x)-x
            for i in range(1, len(x)):
                target[i] += w*(target[i-1]-target[i])
            np.testing.assert_allclose(out["y"], x+target, atol=2e-7)
            self.assertLessEqual(float(np.max(out["weight"])), .5)
            np.testing.assert_allclose(out["spatial"]+out["history"], target, atol=2e-7)

    def test_rejection_preserves_current_effect(self):
        d = clip()
        d["mv"][1, :, 1:] = 999
        d["mv"][1, :, 0] = np.nan
        d["depth"][3] = np.nan
        d["depth"][5] = .9
        d["cut"][6] = True
        for mode in ("geometry","learned"):
            r = diagnose(d, spatial, mode, GATE)
            for i in (0,1,3,4,5,6):
                np.testing.assert_array_equal(r["y"][i], spatial(d["x"][i]))
                self.assertFalse(r["weight"][i].any())

    def test_presence_not_zero_and_depth_conventions(self):
        d = clip()
        d["x"][1:] = d["x"][0]
        for guide, expect in (("none", .15),("zero", .30),("noDepth", .30)):
            result = diagnose(d, spatial, "geometry", GATE, guide)
            np.testing.assert_allclose(result["weight"][1:], expect, atol=3e-6)
        d = clip()
        d["mv"][1:, :, 2:, 0] = -1
        np.testing.assert_allclose(run(d, spatial, "learned", GATE, "inverted"),
                                   run(d, spatial, "learned", GATE), atol=2e-7)
        bare = dict(x=d["x"], cut=d["cut"])
        np.testing.assert_array_equal(run(bare, spatial, "geometry", GATE),
                                      run(d, spatial, "geometry", GATE, "none"))

    def test_inputs_only_and_causality(self):
        d = clip()
        ref = run(d, spatial, "learned", GATE)
        d["t"] = d["old"] = d["valid"] = np.nan
        np.testing.assert_array_equal(run(d, spatial, "learned", GATE), ref)
        d["x"][4:] = 0
        d["mv"][4:] = 1
        np.testing.assert_array_equal(run(d, spatial, "learned", GATE)[:4], ref[:4])
        for g in ("none","true","estimate","wrong","lag","half","invalidDepth","reset"):
            self.assertTrue(np.isfinite(run(d, spatial, "learned", GATE, g)).all())
        with self.assertRaises(ValueError):
            run(d, spatial, "learned", dict(version="G2T-1", weights=[np.nan]*7))
        with self.assertRaises(ValueError):
            run(d, spatial, "unknown", GATE)
        with self.assertRaises(ValueError):
            run(d, spatial, "learned", GATE, "unknown")

    def test_fit_synthetic(self):
        shape = (5, 24, 24)
        rng = np.random.default_rng(721)
        x = rng.uniform(.3,.65, shape+(3,)).astype("f")
        data = dict(x=x, t=x-.05, valid=np.ones(shape, bool), cut=np.arange(5)==0,
                    hud=np.zeros(shape,bool), depth=np.full(shape,.5,"f"),
                    id=np.ones(shape, "i"), mixed=np.zeros(shape,bool),
                    occluded=np.zeros(shape,bool), mv=np.zeros(shape+(2,),"f"),
                    uv=np.zeros(shape+(2,),"f"))
        work = Path(__file__).resolve().parents[1]/".work"
        if Path(__file__).resolve().parent.name == "metrics2":
            work = Path(__file__).resolve().parent
        with tempfile.TemporaryDirectory(dir=work) as tmp:
            path = Path(tmp)/"mock_train.npz"
            np.savez(path, **data)
            r = fit([path], spatial)
            self.assertEqual(len(r["curve"]), 80)
            self.assertNotEqual(r["initial"], r["weights"])
            self.assertEqual(r["params"], 7)
            json.dumps(r,allow_nan=False)

    def test_one_factor_guide_perturbations(self):
        d = clip()
        d["mv"][1:, ..., 0] = 1
        for key in ("opposite", "double", "outside", "nanFlow"):
            r = diagnose(d, spatial, "learned", GATE, key)
            if key == "opposite":
                self.assertFalse(r["weight"][1:, :, 0].any())
                self.assertTrue(r["weight"][1:, :, -1].all())
            if key == "double":
                self.assertFalse(r["weight"][1:, :, -2:].any())
            if key in ("outside", "nanFlow"):
                np.testing.assert_array_equal(r["y"], spatial(d["x"]))

    def test_stress_fixed_reversal_and_reset(self):
        from temporal2 import _stability
        r = _stability(spatial, GATE)
        for key in ("off","simple","geometry","learned"):
            self.assertEqual(r[key]["frames"], 192)
            self.assertLess(r[key]["static_drift"], 1e-6)
            self.assertLess(r[key]["stop_end"], 1e-6)
            self.assertEqual(r[key]["reset_error"], 0.)

    def test_training_excludes_unobservable_targets(self):
        from temporal2 import _training_masks
        d = clip()
        shape = d["x"].shape[:-1]
        d.update(uv=np.zeros(shape+(2,), "f"), valid=np.ones(shape,bool),
                 hud=np.zeros(shape,bool), occluded=np.zeros(shape,bool),
                 mixed=np.zeros(shape,bool), id=np.ones(shape,"i"),
                 ambiguous=np.zeros(shape,bool))
        d["ambiguous"][2,4,5] = True
        d["mv"][3,4,6,0] = -.5
        bg,valid = _training_masks(d)
        self.assertFalse(bg[2,4,5])
        self.assertTrue(bg[3,4,5])
        self.assertFalse(valid[2:4,4,5].any())
        self.assertFalse(valid[3,4,6])
        self.assertTrue(valid[4,4,5])
