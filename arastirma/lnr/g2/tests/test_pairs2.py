"""Synthetic scene tables and spies only. No held-out data, model, or renderer."""
import unittest
from unittest.mock import patch

import numpy as np

import evaluate2
import measure2


def synthetic():
    shape = (3, 8, 8)
    ids = np.ones(shape, dtype="i")
    zeros = np.zeros(shape+(2,), dtype="f")
    x = np.full(shape+(3,), .25, "f")
    mask = np.zeros(shape, bool)
    return dict(x=x, x0=x+.05, t=x+.01, t0=x+.06, cut=np.arange(3)==0,
                id=ids, uv=zeros, mv=zeros, mv0=zeros+.5, material=ids,
                valid=~mask, depth=ids*.2, depth0=ids*.6, mixed=mask,
                occluded=mask, changed=mask, hud=mask)


def table(deltas):
    d = synthetic()
    r = measure2.score(d, d["t"], d["t0"])
    return {f"family{i}-0":dict(candidate=dict(r, mae=.01), other=dict(r, mae=.01+x))
            for i,x in enumerate(deltas)}


def result(rows, key="mae", repeat=0.):
    return evaluate2.compare(rows, "candidate", repeat)["other"][key]


class Paired(unittest.TestCase):
    def test_sign_noise_and_worst(self):
        rows = table([.005]*8)
        r = result(rows)
        self.assertEqual(r["n"], 8)
        np.testing.assert_allclose(r["ci"], [.005,.005])
        self.assertTrue(r["improved"] and r["no_regression"])
        self.assertFalse(result(rows, repeat=.006)["improved"])
        self.assertFalse(result(table([.00009]*8))["improved"])
        self.assertTrue(result(table([-.0009]*8))["no_regression"])
        self.assertFalse(result(table([-.0011]*8))["no_regression"])
        harm = result(table([.02]*7+[-.002]))
        self.assertGreater(harm["ci"][0], .0001)
        self.assertEqual(harm["worst"], "family7-0")
        self.assertFalse(harm["no_regression"])

    def test_family_variants_not_independent(self):
        rows = table([.001, .002, .003, .004, .005, .006, .007])
        first = result(rows)
        for i in range(1,15):
            rows["family0-"+str(i)] = rows["family0-0"]
        repeated = result(rows)
        self.assertFalse(repeated["sufficient"])
        self.assertFalse(repeated["improved"])
        if first["ci"] is not None and repeated["ci"] is not None:
            np.testing.assert_allclose(first["ci"], repeated["ci"])
        rows["family7-0"] = rows["family1-0"]
        self.assertTrue(result(rows)["sufficient"])

    def test_minimum_support_both_arms(self):
        for arm in ("other", "candidate"):
            rows = table([.02]*8)
            v = rows["family2-0"][arm]
            for key in ("mae", "mat1_mae", "static_mae", "mat1_flicker"):
                r = result(rows,key)
                self.assertTrue(r["sufficient"], key)
            v.update(mae_n=63, mat1_n=63, static_n=63, mat1_flicker_n=63)
            for key in ("mae", "mat1_mae", "static_mae", "mat1_flicker"):
                r = result(rows,key)
                self.assertEqual(r["n"], 7, key)
                self.assertFalse(r["sufficient"], key)

    def test_clipping_n_is_channels_minimum_is_pixels(self):
        rows = table([.02]*8)
        v = rows["family2-0"]["candidate"]
        v["clip_n"] = 3*64
        self.assertTrue(result(rows, "clip")["sufficient"])
        v["clip_n"] = 3*63
        self.assertFalse(result(rows, "clip")["sufficient"])

    def test_empty_mask_not_perfect(self):
        rows = table([.02]*8)
        for row in rows.values():
            for m in row.values():
                m.update(mae=None, mae_n=0, mae_coverage=0.)
        r = result(rows)
        self.assertEqual(r["n"],0)
        self.assertIsNone(r["ci"])
        summary = evaluate2.metrics(rows)
        self.assertIsNone(summary["candidate"]["mae"])
        self.assertIsNone(summary["candidate"]["worst"])

    def test_twins_use_own_guide_without_targets(self):
        d = synthetic()
        seen = []

        def replay(inputs, fn, *args):
            self.assertEqual(set(inputs), {"x","mv","depth","cut"})
            suffix = "" if len(seen)%2 == 0 else "0"
            for key in ("x", "mv", "depth"):
                np.testing.assert_array_equal(inputs[key], d[key+suffix])
            seen.append(suffix)
            return fn(inputs["x"])

        with patch.object(evaluate2.fit2,"npz",return_value=d), \
             patch.object(evaluate2.temporal2,"run",side_effect=replay):
            rows = evaluate2.series(None, {"S":lambda x:x}, "S", {"mock":True})
        self.assertGreaterEqual(len(seen), 2)
        self.assertEqual(rows["S"]["mae"], rows["T-learned-true"]["mae"])

    def test_bootstrap_resamples_whole_families(self):
        rows = table([.01]*7+[.09])
        # Two variants of opposite sign have zero family mean. Draw the
        # eight means, not independent pixels or a list of nine scenes.
        rows["family7-1"] = table([-.09])["family0-0"]
        rows["family7-1"]["candidate"]["mae"] = .1
        rows["family7-1"]["other"]["mae"] = .01
        seed, count, level = evaluate2.CONFIG["bootstrap"]
        rng = np.random.default_rng(seed)
        samples = np.array([.01]*7+[0.])[rng.integers(0,8,(count,8))].mean(1)
        target = np.quantile(samples, [(1-level)/2., (1+level)/2.])
        r = result(rows)
        self.assertTrue(r["sufficient"])
        np.testing.assert_allclose(r["ci"], target, atol=1e-15)
