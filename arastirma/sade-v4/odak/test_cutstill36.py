"""Cut 36. Yapay tamsayı dizileri ve kaydın bağımsız çapraz denetimleri."""
import json
import unittest
from unittest.mock import patch

import numpy as np

import cutstill36 as C


class Still(unittest.TestCase):
    def setUp(self):
        self.v = np.zeros((32, 6, 7, 3), np.uint8)
        self.a = self.v.copy()
        self.scene = dict(rgb=self.v[0], last=self.v[0, ..., 0])
        for k in ("unchanged5", "near3", "near5", "moving"):
            self.scene[k] = np.zeros((6, 7), bool)

    def test_jump_reverse_and_common_light(self):
        self.v[1, 0, 0] = 255
        self.v[1, 0, 1, 1] = 1
        self.a[1, 0, 0] = [0, 255, 0]
        self.a[1, 0, 1] = [0, 10, 0]
        self.a[1, 0, 2] = [0, 1, 0]
        self.a[1, 0, 3] = [2, 2, 2]
        r, event = C.diagnose(self.a, self.v, self.scene)
        self.assertEqual(r["jumps"], 2)
        self.assertEqual(r["unique"], 1)
        self.assertEqual(r["V3_rgb_stable"], 0)
        self.assertEqual(r["reversed_opponent"], 1)
        self.assertEqual(r["exact_RGB_return"], 1)
        self.assertEqual(r["by_destination"]["even"]["added"], 1)
        self.assertEqual(r["jump_worst"]["opponent_sq"]["pixel"]["value"], 2*255**2)
        self.assertEqual(r["last_added"], 98)
        self.assertTrue(event[:2, 0, 0].all())

    def test_two_cycle(self):
        self.a[::2, 5, 6, 2] = 1
        self.a[1, 5, 6, 2] = 8
        r, _ = C.diagnose(self.a, self.v, self.scene)
        z = r["tail"]
        self.assertEqual(z["from_j"], 98)
        self.assertEqual(z["phase"], 31)
        self.assertEqual(z["residual"], 128)
        self.assertEqual(z["cross"], -32)
        self.assertEqual(z["total"], 29+98)
        self.assertEqual(z["final_active"], 1)
        self.assertEqual(r["tail_at_hits"], 1)
        z, _ = C.diagnose(self.v, self.v, self.scene)
        self.assertIsNone(z["last_added"])
        self.assertIsNone(z["jump_worst"])
        self.assertEqual(z["tail"]["from_j"], 96)

    def test_direct_window(self):
        rng = np.random.default_rng(36)
        a, b = rng.integers(0, 250000, size=(2, 7, 8, 6), dtype=np.int32)
        for rel in (False, True):
            field = a-b if rel else a
            z = C.peak(a, b, rel)["patch"]
            score, j, y, x = max((int(field[t, u:u+5, v:v+5].sum()), -t, -u, -v)
                                 for t in range(7) for u in range(4) for v in range(2))
            self.assertEqual((z["value"], z["j"], z["y"], z["x"]), (score, 97-j, 7-y, 7-x))

    def test_tamper(self):
        a = {k: self.a for k in C.U.B.ARMS}
        rec = dict(new_colour={}, effect={}, pairs={})
        for k in C.S.MAIN:
            rec["new_colour"][k] = dict(common=dict(frames=[None]*97+[[42, 0]]*31,
                                                       periods=dict(still=dict(stable=42*31, added=0))))
            rec["effect"][k] = dict(common=dict(frames=[None]*97+[[0]*12]*31,
                                                 periods=dict(still=dict(step_sq=0))))
        for k, v in C.S.PAIRS:
            rec["pairs"][k+"-"+v] = dict(periods=dict(stop=dict(squared=0), still=dict(step_sq=0)))
        C.check_scores(rec, a, a)
        with patch.dict(rec["pairs"]["b-a"]["periods"]["stop"], squared=1), self.assertRaises(ValueError):
            C.check_scores(rec, a, a)
        with patch.dict(rec["new_colour"]["a"]["common"]["periods"]["still"], added=1), self.assertRaises(ValueError):
            C.check_scores(rec, a, a)
        with patch.dict(a, repeat_a=self.v+1), self.assertRaises(ValueError):
            C.check_scores(rec, a, a)

    def test_bound_evidence(self):
        report = json.loads(C.OUT.read_bytes())
        score = C.R.load(C.D/"evidence/cut34_score.json", C.SCORE)
        for k, v in report["sources"].items():
            self.assertEqual(v, C.U.digest(C.D/k))
        self.assertEqual(report["raw"], score["files"])
        for net, rows in report["records"].items():
            for m, record in rows.items():
                z = record["common"]
                self.assertEqual(z["jumps"], sum(i*n for i, n in enumerate(z["histogram"])))
                self.assertEqual(z["jumps"], sum(z["profile"]["added"]))
                self.assertEqual(z["tail"]["total"], sum(z["profile"]["rgb_sq"]))
                for k, arm in record["arms"].items():
                    periods = score["records"][net][m]["new_colour"][k]["common"]["periods"]
                    self.assertEqual(periods["still"]["added"], arm["added"])
                    self.assertEqual(arm["added"], z["jumps"])
                    self.assertEqual(arm["rgb_sha256"], record["arms"]["a"]["rgb_sha256"])
                self.assertTrue(all(not any(x.values()) for x in record["pairs"].values()))


if __name__ == "__main__":
    unittest.main()
