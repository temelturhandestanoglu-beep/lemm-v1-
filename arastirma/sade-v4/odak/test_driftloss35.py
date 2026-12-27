"""Küçük dizilerde bağımsız eşitlikler ve kaydın çapraz kontrolleri."""
import copy
import json
import unittest

import numpy as np
import driftloss35 as D


class DriftLoss(unittest.TestCase):
    def test_signed_temporal(self):
        a = np.full((2, 6, 1, 3), 255, np.uint8)
        a[0, 0] = 0
        a[1, 1] = 0
        s = D.residual(a)
        self.assertEqual(D.energy(np.diff(s, axis=0))[0, 0], 3*510**2)
        with self.assertRaises(ValueError):
            D.residual(a[:, :-1])

    def test_chromaticity(self):
        const = np.tile([-2, 1, 1], (12, 1))
        z = D.colour(const)
        self.assertEqual((z["gray3"], z["colour3"], z["coherent_n"]), (0, 216, 864))
        flat = D.colour(np.array([[5, 5, 5], [-5, -5, -5]]))
        self.assertEqual((flat["coherent_n"], flat["colour3"], flat["gray3"]), (0, 0, 450))
        rng = np.random.default_rng(531)
        x = rng.integers(-510, 511, size=(99, 3), dtype=np.int32)
        r = D.colour(x)
        self.assertAlmostEqual(r["colour3"]/3, np.linalg.norm(x - x.mean(1, keepdims=True))**2)
        self.assertAlmostEqual(r["coherent_n"]/len(x), len(x)*np.linalg.norm(x.mean(0))**2)

    def test_opening_vs_clock(self):
        t = np.array([4, 7, 8, 9])
        g = dict(would_edit=t == 8, moving_unedited=t < 8, dark=t < 7, grain=t == 7, line=t >= 8)
        guides, windows = D.split(t, 8, g)
        self.assertEqual(guides["stopped"].tolist(), [False, False, False, True])
        self.assertEqual(windows["entry"].sum(), 3)
        self.assertEqual(windows["entry"].argmax(0)[:3].tolist(), [4, 1, 0])
        self.assertTrue(windows["after"][:, -1].all())
        g["would_edit"] |= t == 7
        with self.assertRaises(ValueError):
            D.split(t, 8, g)

    def test_shift_and_control(self):
        a = {"V3": np.array([[3, 0, 0], [99, 0, 0]]), "pinion": np.array([[0, 2, 0], [0, 0, 0]])}
        b = {"V3": np.array([[-2, 0, 0], [0, 0, 0]]), "pinion": np.array([[1, 1, 1], [0, 0, 0]])}
        hit = np.array([True, False])
        r = D.shift(a, b, hit)
        self.assertEqual(r["pinion"]["delta"], -1)
        self.assertEqual(r["V3"]["cross"], -30)
        self.assertEqual(r["delta"], 4)

    def test_same_centres_and_steps(self):
        a = np.array([[2, 1, -3], [-1, -2, 5]])
        b = np.array([[1, 1, 2], [1, -1, -1]])
        r = D.common([a, b], np.ones(3, bool))
        self.assertEqual(r["steps"]["loss"], [3, 2])
        self.assertEqual(r["centres"]["loss"], [3, 3])
        self.assertEqual(r["steps"]["better"], 1)
        self.assertEqual(r["centres"]["better"], 0)

    def test_integer_minimum(self):
        from itertools import product
        for k in (2, 3, 5):
            for gap in range(-5, 6):
                z = np.zeros((6, 1, 3), np.int32)
                z[k, 0, 0] = gap
                ref = np.zeros((5, 1), np.int64)
                bound = D.endpoint(z, ref, k)
                # Aynı yönde 0..|gap| arasına kırpma maliyeti artıramaz.
                brute = min(sum((a-b)**2 for a, b in zip((0,)+x, x+(abs(gap),)))
                            for x in product(range(abs(gap)+1), repeat=k-1))
                self.assertEqual(bound["minimum"], brute)
                self.assertEqual(bound["forced"], int(gap != 0))

    def test_evidence(self):
        report = json.loads(D.OUT.read_bytes())
        rows = report["records"]
        D.verify(rows)
        for label, pin in report["sources"].items():
            self.assertEqual(pin, D.digest(D.D/label))
        for label, pin in report["sha256"].items():
            self.assertEqual(pin, D.digest(D.D/"evidence"/("drift31_"+label+".json")))
        old = json.loads((D.D/"evidence/drift31_score.json").read_bytes())
        for tag, row in rows.items():
            for name in D.SHOW:
                self.assertEqual(row["all"]["ages"][name], old["records"][tag]["scores"][name]["all"]["movement"])
            self.assertEqual(row["line_pair_differences"], 0)
        bad = copy.deepcopy(rows)
        bad["alt/exact/early"]["clock"]["entry"]["line"][0]["pinion"] += 1
        with self.assertRaises(ValueError):
            D.verify(bad)


if __name__ == "__main__":
    unittest.main()
