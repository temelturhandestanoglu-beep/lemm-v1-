"""G2 synthetic measurement controls. No scene generation or model imports."""
import json
import unittest

import numpy as np

from measure2 import ages, score, patch_score, reference_inventory


def case(f=14, h=8, w=16, at=9, shift=0.):
    """The wall's first reveal is at one-based frame 10, with an earlier occluder."""
    t = np.full((f, h, w, 3), .2, dtype="f")
    ident = np.ones(t.shape[:3], "u1")
    ident[:at] = 7
    d = dict(x=t.copy(), t=t.copy(), t0=t.copy(), x0=t.copy(), id=ident,
             material=np.ones_like(ident), depth=np.full_like(ident, .7, dtype="f"),
             cut=np.arange(f) == 0, flash=np.zeros(f, bool), event=np.zeros(f, bool))
    for key in ("hud", "changed", "mixed", "occluded"):
        d[key] = np.zeros_like(ident, bool)
    d["valid"] = np.ones_like(ident, bool)
    d["valid"][0] = False
    d["old"] = np.zeros_like(t)
    d["mv"] = np.zeros(t.shape[:3]+(2,), dtype="f")
    d["mv"][1:, ..., 0] = -shift
    d["uv"] = np.zeros_like(d["mv"])
    d["uv"][..., 0] = np.arange(w)-shift*np.arange(f)[:, None, None]
    d["uv"][..., 1] = np.arange(h)[:, None]
    return labels(d)


def labels(d):
    obj = d["id"] == 7
    d["x"][:] = d["x0"]
    d["x"][obj] = [.8, .2, .2]
    d["t"][:] = d["x"]
    d["depth"][:] = np.where(obj, .3, .7)
    d["occluded"][1:] = obj[:-1] & ~obj[1:]
    d["old"][:] = 0
    d["old"][d["occluded"]] = [.8, .2, .2]
    return d


class SurfaceTests(unittest.TestCase):
    def test_legacy_misses_late_reveal(self):
        d = case()
        y = d["t"].copy()
        y[11] += .07
        r = score(d, y, d["t0"])
        self.assertEqual(r["sequence_jump23"], 0.)
        self.assertAlmostEqual(r["surface_jump23"], .07, places=6)
        self.assertEqual(r["surface_jump23_n"], 8*16)
        self.assertAlmostEqual(r["surface_jump23_coverage"], 1/14)
        self.assertAlmostEqual(r["surface_jump23_rgb"], .07, places=6)
        self.assertAlmostEqual(r["surface_jump23_chroma"], 0., places=6)
        y[2] += .11
        r = score(d, y, d["t0"])
        self.assertAlmostEqual(r["sequence_jump23"], .11, places=6)
        self.assertAlmostEqual(r["surface_jump23"], .07, places=6)
        d["t"][11] += .07
        self.assertAlmostEqual(score(d, y, d["t0"])["surface_jump23"], 0., places=6)
        y[11, ..., 0] += .15
        r = score(d, y, d["t0"])
        self.assertAlmostEqual(r["surface_jump23"], .15*.2126, places=6)
        self.assertAlmostEqual(r["surface_jump23_rgb"], .05, places=6)
        self.assertGreater(r["surface_jump23_chroma"], .04)

    def test_camera_and_uv(self):
        d = case(shift=1.)
        d["occluded"][9, :, 7:] = False
        age = ages(d)
        self.assertTrue(np.all(age[11, :, 3:9] == 3))
        self.assertTrue(np.all(age[11, :, :3] == 0))
        self.assertTrue(np.all(age[11, :, 9:] == 0))
        d["uv"][10, :, 5, 0] += 1
        self.assertTrue(np.all(ages(d)[11, :, 6] == 0))
        d["depth"][10, :, 6] = .35
        self.assertTrue(np.all(ages(d)[11, :, 7] == 0))

    def test_two_surfaces_reocclusion(self):
        d = case(f=17)
        d["id"][7:, :, :8] = 2
        d["id"][11:13, :, :8] = 7
        age = ages(labels(d))
        np.testing.assert_array_equal(age[:, 0, 0], [0]*7+[1,2,3,4,0,0,1,2,3,4])
        np.testing.assert_array_equal(age[:, 0, 9], [0]*9+list(range(1,9)))
        y = d["t"].copy()
        y[9, :, :8] += .01
        y[11, :, 8:] += .02
        y[15, :, :8] += .03
        r = score(d, y, d["t0"])
        self.assertAlmostEqual(r["surface_jump23"], .02, places=6)
        self.assertEqual(r["surface_jump23_n"], 3*64)

    def test_subpixel_bilinear_not_interpolated_age(self):
        d = case(shift=.5)
        d["mixed"][10, :, 4] = True
        age = ages(d)
        self.assertEqual(age.dtype.kind, "i")
        self.assertTrue(np.all(age[10, :, 4] == 0))
        self.assertTrue(np.all(age[11, :, 8:] == 3))
        y = d["t"].copy()
        y[10] += np.arange(16, dtype="f")[None, :, None]*.01
        y[11] += (np.arange(16, dtype="f")[None, :, None]-.5)*.01
        self.assertAlmostEqual(score(d, y, d["t0"])["surface_jump23"], 0., places=6)

    def test_reset_cut_missing_and_empty(self):
        for key in ("cut", "reset", "valid", "mixed", "hud"):
            d = case()
            if key == "reset":
                d[key] = np.zeros(14, bool)
            d[key][10] = key != "valid"
            r = score(d, d["t"], d["t0"])
            self.assertIsNone(r["surface_jump23"], key)
            self.assertEqual(r["surface_jump23_n"], 0)
        d = case(f=2, at=1)
        d["occluded"][:] = True
        d["cut"][1] = True
        self.assertFalse(ages(d).any())
        d["hud"][:] = True
        r = score(d, d["t"], d["t0"])
        self.assertIsNone(r["mae"])
        self.assertIsNone(r["sequence_jump23"])
        self.assertIsNone(r["ghost1"])
        json.dumps(r, allow_nan=False)

    def test_trail_sign_age_censor_and_changed(self):
        d = case(f=18)
        y = d["t"].copy()
        y[9, ..., 0] += .025
        y[10, ..., 0] -= .015
        y[-1, ..., 0] += .1
        r = score(d, y, d["t0"])
        self.assertAlmostEqual(r["ghost1"], .025, places=6)
        self.assertAlmostEqual(r["reverse2"], .015, places=6)
        self.assertAlmostEqual(r["ghost7p_p95"], .1, places=6)
        self.assertEqual(r["reverse1"], 0.)
        self.assertEqual(r["ghost2"], 0.)
        self.assertEqual(r["decay_censored"], 1)
        d["changed"][9] = True
        self.assertIsNone(score(d, y, d["t0"])["ghost1"])
        d["changed"][9] = False
        d["t0"][9] += .02
        self.assertIsNone(score(d, y, d["t0"])["ghost1"])

    def test_gain_color_hud_material(self):
        d = case()
        d["t"] += .05
        d["hud"][:, :, :2] = True
        d["material"][:, :, 8:] = 4
        y = .5*(d["t"]+d["x"])
        r = score(d, y, d["x0"])
        self.assertAlmostEqual(r["static_gain"], .5, places=5)
        self.assertAlmostEqual(r["static_energy"], .25, places=5)
        self.assertIsNone(r["moving_gain"])
        self.assertAlmostEqual(r["mat4_mae"], .025, places=6)
        self.assertIsNone(r["mat3_mae"])
        self.assertAlmostEqual(r["hud_mae"], .025, places=6)
        self.assertEqual(r["hud_masked_mae"], 0.)
        self.assertGreater(r["hud_ring_n"], 0)
        self.assertEqual(r["clip"], 0.)
        r = score(d, np.ones_like(y), d["x0"])
        self.assertEqual(r["clip"], 1.)
        self.assertEqual(r["clip_n"], 3*14*8*14)

    def test_identical_patch(self):
        r = patch_score(lambda d: d["x"])
        self.assertEqual(r["guide_only_max"], 0.)
        self.assertEqual(r["paired_static_gain"], 0.)
        self.assertEqual(r["paired_moving_gain"], 0.)
        self.assertEqual(r["paired_stop_gain"], 0.)

    def test_tiny_sdr_and_reference_inventory(self):
        d = case(f=1, h=2, w=1, at=0)
        bad = d["t"].copy()
        bad[0] = 1.01
        with self.assertRaises(ValueError):
            score(d, bad, d["t0"])
        r = score(d, d["t"], d["t0"])
        self.assertEqual(r["mae"], 0.)
        self.assertIsNone(r["phase33_gain"])
        missing = reference_inventory()
        self.assertEqual(missing["status"], "ÖLÇÜLMEDİ")
        self.assertIn("repeat.json", missing["missing_files"])

    def test_invalid_reveal_metadata_and_restart_labels(self):
        for key in ("depth", "uv", "mv"):
            d = case()
            d[key][9] = np.nan
            self.assertFalse(ages(d).any(), key)
        d = case()
        d["cut"][4] = True
        d["reset"] = np.arange(14) == 7
        r = score(d, d["t"], d["t0"])
        self.assertEqual(r["start_n"], 128)
        self.assertEqual(r["reset_n"], 128)
        self.assertEqual(r["cut_n"], 128)

    def test_jump_excludes_fractional_support_with_wrong_age(self):
        # The color warp samples age-2 and untracked surface points of the
        # same material. A nearest-neighbor age match alone admits both.
        d = case(shift=.5)
        d["mixed"][10, :, 5] = True
        y = d["t"].copy()
        y[10, :, 5] += .13
        r = score(d, y, d["t0"])
        self.assertGreater(r["surface_jump23_n"], 0)
        self.assertAlmostEqual(r["surface_jump23"], 0., places=6)
        self.assertGreater(r["flicker"], 0.)
