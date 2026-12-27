"""Gerçek eşleşmelerin çapraz kontrolü ve küçük yapay olaylar."""
import json
import unittest

import numpy as np

import driftlocal36 as D


class Local(unittest.TestCase):
    def test_geometry(self):
        y, x = np.mgrid[20:23, 25:29]
        xyz = np.stack((x, y, np.ones_like(y)), -1).reshape(-1, 3)
        i, p = D.neighbourhood(xyz)
        self.assertEqual(i.tolist(), [5, 6])
        self.assertEqual(p[0].tolist(), [0, 1, 2, 4, 5, 6, 8, 9, 10])
        xyz[0, 2] = 2
        self.assertEqual(D.neighbourhood(xyz)[0].tolist(), [6])

    def test_thresholds(self):
        a = np.full((2, 6, 9, 3), 90, np.uint8)
        ref, v = a.copy(), a.copy()
        v[0, 1, 4] += 1
        v[0, 2, 4] -= 2
        v[0, 3, 4, 0] += 1
        v[0, 4, 4, 0] += 3
        ref[0, 5, 4, 2] += 1
        f, g = D.identities({"V3": ref, "mast": v}, np.array([4]), np.arange(9)[None])
        self.assertEqual(f["mast"]["halo"][:, 0].tolist(), [False, False, True, False, False, False])
        self.assertEqual(f["mast"]["colour"][:, 4].tolist(), [False, False, False, True, False])
        self.assertEqual(g["mast"][1][2, 0], -20000)

    def test_sign_direction(self):
        pair = np.zeros((2, 6, 1, 3), np.uint8)
        pair[0, 0, 0] = [255, 0, 255]
        pair[1, 0, 0] = [0, 255, 0]
        pair[:, 1] = pair[::-1, 0]
        r = D.trace({"x": pair}, 10, 25, 5, 0, 0, 2)["methods"]["x"]
        self.assertEqual(r["opponent"], [[510, 510], [-510, -510]])
        self.assertEqual(r["energy"], [3*510**2])
        self.assertEqual(D.fields(pair)["movement"][0, 0], r["energy"][0])

    def test_channel_changes(self):
        a = np.zeros((2, 6, 1, 3), np.uint8)
        a[:, 0, 0] = [[9, 2, 0], [1, 2, 4]]
        b = a.copy()
        b[0, 0, 0] = [0, 5, 4]
        m = np.zeros((6, 1), bool)
        m[0] = True
        r = D.channel_stats(a, b, m)
        self.assertEqual(r["rgb"]["sign_flip"], [1, 0, 0])
        self.assertEqual(r["rgb"]["worse"], [0, 1, 0])
        self.assertEqual(r["rgb"]["to_zero"], [0, 0, 1])
        self.assertEqual(r["opponent"]["before"], [8, -4])
        self.assertEqual(r["opponent"]["after"], [-4, -3])

    def test_move_not_count(self):
        a, b = np.array([True, False, True]), np.array([False, True, True])
        self.assertEqual(D.turnover(a, b), dict(added=1, gone=1, kept=1))
        self.assertEqual(D.mass(np.array([2, 0, -3, -1])),
                         dict(worse=1, better=2, spent=2, saved=4, delta=-2))

    def test_record(self):
        doc = json.loads(D.OUT.read_bytes())
        self.assertEqual((doc["input_sha256"], doc["pins"]), (D.INPUT, D.PINS))
        self.assertEqual(len(doc["records"]), 12)
        for key, digest in doc["sources"].items():
            self.assertEqual(D.pin(D.D/key), digest)
        for tag, row in doc["records"].items():
            for m, v in row["compared"].items():
                self.assertEqual(v["signs"]["n"], v["event"])
                self.assertEqual(v["identities"]["colour"], row["mast_identities"]["colour"])
                g = list(v["surfaces"].values())
                for field in ("better", "worse", "saved", "spent", "delta"):
                    self.assertEqual(sum(k["movement"][field] for k in g), v["overall"][field])
                    for k in g:
                        self.assertEqual(sum(a[field] for a in k["by_age"]), k["movement"][field])
                        self.assertEqual(sum(a[field] for a in k["by_opening"].values()), k["movement"][field])
                for key, stats in v["events"].items():
                    self.assertEqual(stats["kept"]+stats["gone"], row["mast"][key])
                    for sign in ("added", "gone"):
                        ids = {tuple(a) for a in stats[sign+"_ids"]}
                        self.assertEqual(len(ids), stats[sign])
                        self.assertEqual(sum(k[key][sign] for k in g), len(ids))
                        self.assertTrue(all((2 if key == "colour" else 1) <= i[0] <= 6 for i in ids))
                self.assertEqual(sum(sum(k["clean"]) for k in g), v["clean"])
                self.assertEqual(sum(sum(k["event"]) for k in g), v["event"])


if __name__ == "__main__":
    unittest.main()
