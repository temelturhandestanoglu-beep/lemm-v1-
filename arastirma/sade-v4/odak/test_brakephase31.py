"""Harbor ilk kaydı ve fren ayrışımı için aygıtsız sınamalar."""
import json
import unittest

import numpy as np
import brakephase31 as b


class BrakePhase(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.d = json.loads(b.OUT.read_text())

    def test_first_record(self):
        first = b.h.R.read(b.D/"evidence/harborphase30.json")
        for k, pin in self.d["sources"].items():
            b.h.R.verify(b.D/k, pin)
        self.assertEqual(self.d["tag"], b.CROSS)
        self.assertEqual(tuple(self.d["cases"]), tuple(first["records"]))
        for k, r in self.d["cases"].items():
            ref = first["records"][k]["cross"][b.CROSS]
            for field in ("n", "stable", "jump", "also_clean", "identical", "v3", "shuttle"):
                self.assertEqual(r["all"][field], ref[field])
            for partition in r["groups"].values():
                self.assertEqual(b.add(list(partition.values())), r["all"])
        self.assertEqual(b.total(self.d["cases"]), self.d["total"])

    def test_camera(self):
        # Dondurulmuş C++ işareti. b=-19 için (b+18) % 18, C++'ta -1.
        q = 6
        x, y = b.B.positions(q)[0]
        self.assertEqual(b.B.layers("fps24")[3, y-19, x] & 1, 0)
        for k, row in self.d["cases"].items():
            e = k.rsplit("/", 1)[1]
            frames = row["timeline"]
            self.assertEqual(list(frames), ["3", "4"] if e == "fps24" else ["7", "8"])
            for t, f in frames.items():
                n = int(t)
                self.assertEqual(f["velocity"], np.diff([b.B.camera(e, n+j) for j in (-1,0,1)]).tolist())
                self.assertEqual(sum(f["ages"]), row["groups"]["frames"][t]["stable"])
                self.assertEqual(sum(f["jumps"]), row["groups"]["frames"][t]["jump"])

    def test_signed(self):
        v = np.zeros((5, 2, 2, 3), np.uint8)
        sh = v.copy()
        sh[0, 0, :, 0] = [255, 0]
        sh[0, 1, :, 0] = [0, 255]
        sh[1, 0, :, 0] = [3, 5]
        sh[1, 1, :, 0] = [3, 4]
        sh[2, :, 1, 1] = 2
        sh[3, 0, 1, 2] = 2
        sh[4, 0, 1, 0] = 7
        v[4, 0, 1, 0] = 1
        r = b.counts(b.compare(v, sh))
        self.assertEqual(r["jump"], 4)
        self.assertEqual(r["stable"], 4)
        for k in ("both_big", "neither_big", "clean_alone", "residual_alone"):
            self.assertEqual(r["jump_"+k], 1)
        self.assertEqual(r["jump_twice_cross"], -2*255*510+2)
        self.assertEqual(r["jump_rem_none"], 1)
        self.assertEqual(r["jump_scene_ss"], 255**2+4+8+4)

    def test_swaps(self):
        u = self.d["total"]
        self.assertEqual((u["all"]["stable"], u["all"]["jump"]), (11540, 1837))
        for r in (u, self.d["shade24"], *self.d["cases"].values()):
            for p in r["swap_middle"].values():
                self.assertEqual(p["old"]-p["gone"]+p["added"], p["remaining"])
                self.assertEqual(p["old"]-p["floor_gone"]+p["floor_added"], p["floor_remaining"])
                self.assertLessEqual(p["floor_gone"]+p["floor_added"], p["touched"])
            self.assertEqual(sum(p["stable"] for p in r["swap_middle"].values()), r["all"]["stable"])
        self.assertEqual(sum(p["floor_remaining"] for p in u["swap_middle"].values()), 1153)
        self.assertEqual(sum(p["remaining"] for p in u["swap_middle"].values()), 4196)

    def test_twins(self):
        rows = self.d["matched"]
        for item in rows.values():
            for r in item:
                p = r["both_stable"]
                self.assertLessEqual(r["each_substep_stable"]["n"], p["n"])
                self.assertLessEqual(p["n"], min(r[k+"_stable"]["n"] for k in ("fast", "slow")))
                self.assertEqual(p["slow"], p["slow_only"]+p["both"])
                self.assertEqual(p["fast"], p["fast_only"]+p["both"])
        self.assertEqual(sum(rows[n+"/shade"][0]["both_stable"]["n"] for n in b.h.R.NETS), 73)

    def test_observed(self):
        for name, row in self.d["cases"].items():
            for pt in row["examples"]:
                v, sh = (np.array(pt[k])[None] for k in ("v3", "shuttle"))
                self.assertTrue(b.compare(v, sh)["jump"][0])
                e = name.rsplit("/", 1)[1]
                self.assertEqual([b.B.screen_x(e, pt["x"], pt["first_frame"]+j) for j in (0, 1)], pt["screen"])
        pulse = self.d["shade24"]["groups"]["previous_light"]["changed"]
        self.assertEqual((pulse["jump"], pulse["jump_v3_clean_fixed"]), (1509, 0))
        self.assertEqual((pulse["jump_event_r_entered_zero"], pulse["jump_event_b_entered_zero"]), (1109, 133))
        self.assertEqual(self.d["shade24"]["next_constant"]["event"]["dip"], 456)


if __name__ == "__main__":
    unittest.main()
