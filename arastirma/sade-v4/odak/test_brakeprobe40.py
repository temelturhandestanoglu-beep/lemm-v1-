"""Keel38'in şerit çözümü, işaretli farkı ve kayıt eşliği."""
import unittest

import numpy as np

import brakeprobe40 as q


class Trace(unittest.TestCase):
    def test_wire(self):
        rgb = np.arange(60, dtype=np.uint8).reshape(2, 5, 2, 3)
        values = np.linspace(-1., 1., 2*5*2*135, dtype="<f4").reshape(2, 5, 2, 135)
        values[..., 0] = 123.25
        words = values.reshape(2, 5, 2, 45, 3, 1).view(np.uint8).swapaxes(-1, -2)
        stripe = words.reshape(2, 5, 360, 3)
        pair = np.arange(72, dtype=np.uint8).reshape(2, 6, 2, 3)
        trace = np.concatenate([rgb, stripe], axis=2)
        args = [pair, [0, 1], [(1, 7), (2, 7)]]
        v, z = q.unpack(pair.tobytes()+trace.tobytes(), *args)
        np.testing.assert_array_equal(v, rgb)
        np.testing.assert_array_equal(z, values)
        with self.assertRaisesRegex(ValueError, "38a"):
            q.unpack((pair+1).tobytes()+trace.tobytes(), *args)
        trace[0, 0, 2, 0] ^= 1
        with self.assertRaisesRegex(ValueError, "iz alanı"):
            q.unpack(pair.tobytes()+trace.tobytes(), *args)

    def test_uint8(self):
        a = np.array([[[255, 0, 2], [0, 255, 3]], [[4, 5, 6], [4, 5, 6]]], np.uint8)
        r = q.transition(a)
        self.assertEqual(r["scene"], [-510, -254])
        self.assertEqual(r["clean"], [0, 0])
        self.assertEqual(r["energy"], 2*255**2+1)
        self.assertEqual(q.rgb8([.5, 1.25, -1.]), [128, 255, 0])

    def test_timeline(self):
        self.assertEqual([q.screen(68, i) for i in q.TIMES], [62, 56, 51, 50, 50])
        self.assertEqual(len(q.SCALAR)+3*len(q.VECTOR), 3*q.ITEMS)

    @unittest.skipUnless(q.OUT.exists(), "kayıt bekleniyor")
    def test_epochs(self):
        doc = q.R.read(q.OUT)
        for net in q.NETS:
            rows = doc["records"][net]
            values = [r["frames"][2]["event"] for r in rows]
            self.assertEqual(sum(z["v4_valid"] for z in values), 7)
            for r, v in zip(rows, values, strict=True):
                opening, later = [r["frames"][i]["event"] for i in (1, 3)]
                self.assertEqual(v["own_at"], opening["stored"])
                self.assertEqual(later["own_at"], v["stored"])
                self.assertEqual(v["fresh"], r["frames"][2]["control"]["fresh"])
                self.assertEqual(v["g_first"], r["frames"][2]["control"]["g_first"])
                self.assertLess(v["prior_delta_codes"]["stored_vs_previous_fresh"], .00049)
                self.assertEqual((v["trust"], v["v4_gap"], v["g_new"]), (1., 0., 1.))
                if v["v4_valid"]:
                    self.assertEqual((v["wall"], v["goT"], v["corrected"]), (1, 0, 0))
            cohort = [r for r, v in zip(rows, values) if v["v4_valid"]]
            expected = [[50, 0], [179, 7], [9, 1]] if net == "base" else [[63, 0], [73, 6], [28, 4]]
            for m, (total, jumps) in zip(("V3", "keel38", "before_4"), expected):
                steps = [r["steps34"][m] for r in cohort]
                self.assertEqual(sum(z["energy"] for z in steps), total)
                self.assertEqual(sum(max(map(abs, z["scene"])) > 1 for z in steps), jumps)

    @unittest.skipUnless(q.OUT.exists(), "kayıt bekleniyor")
    def test_evidence(self):
        doc = q.R.read(q.OUT)
        for source, pin in doc["sources"].items():
            q.R.verify(q.D/source, pin)
        self.assertEqual(doc["frames"], 112)
        self.assertEqual(len(doc["screens"]), 36)
        for net in q.NETS:
            cov = doc["coverage"][net]
            self.assertEqual(cov["equal_bytes"], 16890*36)
            rows = doc["records"][net]
            self.assertEqual(len({(r["x"], r["y"]) for r in rows}), 9)
            self.assertEqual((rows[0]["x"], rows[0]["y"]), (68, 107))
            for r in rows:
                self.assertEqual([z["frame"] for z in r["frames"]], list(q.TIMES))
                for i, z in enumerate(r["frames"]):
                    self.assertEqual(z["screen_x"], q.screen(r["x"], z["frame"]))
                    for k in q.SIDES:
                        v = z[k]
                        self.assertEqual(v["slot"], i % 2)
                        self.assertEqual(v["rgb8"], q.rgb8(v["output"]))
                        self.assertEqual(v["g_into"] is None, v["slot"] == 0)
                        self.assertEqual(v["age"], v["g_here"])
                        self.assertEqual(v["t"] is not None, bool(v["wall"]))
                for m in ("V3", "spar", "keel38"):
                    key = "rgb8" if m == "keel38" else m
                    a = [[z[k][key] for z in r["frames"][1:3]] for k in q.SIDES]
                    self.assertEqual(q.transition(a), r["steps34"][m])
                if r["reason"].startswith(net):
                    self.assertEqual(r["steps34"]["V3"]["scene"], [0, 0])
                    for m in ("spar", "keel38"):
                        self.assertGreater(max(map(abs, r["steps34"][m]["scene"])), 1)


if __name__ == "__main__":
    unittest.main()
