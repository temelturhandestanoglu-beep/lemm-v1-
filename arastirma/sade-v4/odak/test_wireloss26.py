"""Independent small witnesses for the post-hoc Phaseveil arithmetic."""
import unittest
import numpy as np
import wireloss26 as w


class WireLoss(unittest.TestCase):
    def test_common_memory(self):
        # Enumerate the populated addresses of read_group() and outer_place().
        shared = {(x, y) for y in range(16) for x in range(-9, 25)}
        for i in range(352):
            if i < 160:
                shared.add((i % 16, i//16 + (-9 if i < 80 else 15)))
            else:
                y, x = divmod(i-160, 24)
                shared.add((x-4, y + (-4 if y < 4 else 12)))
        self.assertEqual(len(shared), 896)
        common = set.intersection(*({(u-x, v-y) for u, v in shared}
                                    for x in range(16) for y in range(16)))
        self.assertEqual(common, w.footprints()["shared"])
        self.assertEqual(len(common), 101)

    def test_aperture_is_current_and_axis_sensitive(self):
        a = np.zeros((8, 21, 21, 3), np.uint8)
        a[1, 11, 11, 1] = 1
        a[3, 10, 19, 2] = 40
        a[4, 11, 18, 0] = 50
        a[5, 10, 11, 0] = 255
        m, _ = w.selections(a, np.array([[10, 10, 1]]))
        self.assertEqual(m["cross1"][:, 0].tolist(), [1, 1, 1, 1, 0, 1])
        self.assertEqual(m["shared"][:, 0].tolist(), [0, 1, 0, 1, 0, 1])
        self.assertEqual(m["square4_tol1"][:, 0].tolist(), [1, 1, 1, 1, 0, 1])
        self.assertEqual(m["square9"][:, 0].tolist(), [0, 1, 0, 0, 0, 1])
        self.assertEqual(m["slot1"][:, 0].tolist(), [1, 0, 1, 0, 1, 0])
        with self.assertRaises(ValueError):
            w.selections(a, np.array([[8, 10, 1]]))

    def test_switched_edges_and_interaction(self):
        # Both candidate endpoints agree. Their separate effects do not add.
        z = np.zeros((6, 1, 3), np.int32)
        u = z.copy()
        u[:2, :, 0] = 3
        m = np.arange(6)[:, None] % 2 == 0
        first, second, both = [w.interpolation(z, u, flag)["movement"] for flag in (m, ~m, m|~m)]
        self.assertEqual(first[:, 0].tolist(), [9, 0, 0, 0, 0])
        self.assertEqual(second[:, 0].tolist(), [9, 9, 0, 0, 0])
        self.assertEqual(both[:, 0].tolist(), [0, 9, 0, 0, 0])
        np.testing.assert_array_equal(first+second-2*(u[:-1]*u[1:]).sum(2), both)

    def test_collision_and_regret(self):
        a = np.zeros((2, 6, 3), np.uint8)
        a[1, 2:4, 1] = 1
        xyz = np.column_stack((np.arange(6), np.zeros(6), [1, 1, 1, 1, 3, 1])).astype(int)
        ids = w.partition(xyz, {(0, 0): a}, {(0, 0)})
        diff = np.array([8, -2, -7, 1, -9, 0])
        r = w.ambiguity(ids, diff, xyz)
        self.assertEqual((r["classes"], r["mixed"], r["mixed_centers"]), (3, 2, 5))
        self.assertEqual(r["min_regret"], 3)
        self.assertEqual(r["gain_forfeit_if_no_harm"], 9)
        self.assertEqual(w.split(diff), dict(n=6, worse=2, better=3, harm=9, gain=18, net=-9))

    def test_archived_witness(self):
        w.R.verify(w.SCORE, w.PIN)
        d = w.R.read(w.OUT)
        self.assertEqual(d["score_sha256"], w.PIN)
        for name, pin in d["sources"].items():
            w.R.verify(w.S.D/name, pin)
        self.assertEqual(len(d["cases"]), 12)
        r = d["cases"]["base/strand/brake"]
        self.assertEqual(r["comparisons"]["witness-V3"]["patch"],
                         dict(x=134, y=119, frame=6, age=2, delta=10045))
        sample = r["collisions"]["square4"]["witness"]["sample"]
        self.assertEqual([s["net"] for s in sample], [882, -2])
        frames = w.rgb("strand", "brake")
        patches = [frames[t:t+2, y-4:y+5, x-4:x+5] for x, y, t in (s["xyt"] for s in sample)]
        np.testing.assert_array_equal(*patches)
        for case, row in d["cases"].items():
            if "/strand/" in case:
                self.assertEqual(row["apertures"]["shared"]["ages"], [0]*6)
            for n in w.TESTED:
                a = row["apertures"]
                self.assertEqual(a["all"][n]["net"], a["slot0"][n]["net"]+a["slot1"][n]["net"]
                                 +row["slot"][n]["interaction"]["net"])
                self.assertEqual(a["cross1"][n]["changed"], a["all"][n]["changed"])


if __name__ == "__main__":
    unittest.main()
