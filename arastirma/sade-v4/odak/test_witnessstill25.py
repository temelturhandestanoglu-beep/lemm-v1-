"""Check the frozen still-display evidence without running a compute device."""
import json
from pathlib import Path
import sys
import unittest
import numpy as np

D = Path(__file__).resolve().parent
_saved = sys.path[:]
try:
    sys.path.insert(0, str(D))
    import witnessstill25 as w
finally:
    sys.path[:] = _saved


def verify(doc):
    assert doc["driver"] == w.vk.orchard.DEVICE
    assert doc["network_calls"] == 0 and doc["strength"] == 3. and doc["slots"] == 2
    assert doc["gap"] == doc["age"] == doc["change"] == 0 and doc["valid"] and doc["grouped"]
    for k, h in w.PINS.items():
        assert w.sha((D/k).read_bytes()) == doc["sources"][k] == h
    old = w.read("evidence/stills_orchard.json")
    for k, h in doc["sources"].items():
        if k.endswith(".jpg"):
            assert w.read("../koruma/pins.json")[k] == h
        elif k.endswith("/v.comp"):
            assert h == w.SHADERS[k.split("/")[0]]
        else:
            assert w.sha((D/k).read_bytes()) == h
    assert len([k for k in doc["sources"] if k.endswith(".jpg")]) == 9
    kernels = doc["shader"]
    assert kernels["plum"]["clean"] != kernels["witness"]["clean"]
    for name in w.SHADERS:
        assert kernels[name]["clean"] == w.SHADERS[name]
        for k in ("kernel", "spirv"):
            assert kernels[name][k] == w.read("evidence/parity_orchard.json")["results"]["plum"][k]
    groups = doc["groups"]
    assert [(g["style"], g["phase"]) for g in groups] == [(s, p) for s in w.s.STYLES for p in (3, 2, 1)]
    checks = [g["checks"]["witness_vs_cpu"] for g in groups]
    assert [sum(z[k] for z in checks) for k in ("channels", "over", "half", "byte")] == [10077696, 0, 938, 19]
    assert max(z["peak"] for z in checks) == 2.8313078446751128e-05
    for g in groups:
        prior = old["groups"][g["style"]][str(g["phase"])]
        assert g["ids"] == prior["ids"]
        for m, y in (("V3", "V3"), ("cpu_plum", "plum")):
            assert all(g["raw"][m][k] == v for k, v in prior["rows"][y].items())
        z = g["checks"]
        assert len(z["input_sha256"]) == 64 and z["slots_identical"]
        assert len({h for row in z["slots"].values() for h in row}) == 1
        assert set(z["slots"]) == set(w.SHADERS) and all(len(row) == 2 for row in z["slots"].values())
        assert z["witness_vs_plum"] == dict(channels=32*108*108*3, peak=0., half=0, byte=0, over=0)
        assert z["witness_vs_cpu"]["channels"] == 32*108*108*3
        for label in ("raw", "stored"):
            assert g[label]["witness"] == g[label]["plum"]
            for method in w.METHODS:
                row = g[label][method]
                assert row["count"] == 32*108**2
                for metric in ("N1", "N3"):
                    tile = np.array(row["tile_"+metric])
                    assert tile.shape == (32,) and abs(np.mean(tile**2)**.5-row[metric]) < 1.e-10
                    control = np.array(g[label]["V3"]["tile_"+metric])
                    ids = np.asarray(g["ids"])[tile**2 > control**2+1.e-9]
                    assert ids.tolist() == row["worse_N1" if metric == "N1" else "worse_ids"]
    for label in ("raw", "stored"):
        assert w.aggregate(groups, label) == doc["test"][label]
        for row in doc["test"][label].values():
            assert row["tiles"] == 288 and row["count"] == 3359232
    return True


class TestWitnessStill(unittest.TestCase):
    def test_input_contract(self):
        x = np.array([[.1, .3, .4], [.3, .4, .5]])
        p, q = x+.01, x+.03
        rows = w.samples(x, p, q)
        self.assertEqual(rows.shape, (2, 2, 8, 4))
        self.assertTrue(np.isnan(rows[:, :, 3]).all())
        for slot, r in enumerate(rows):
            np.testing.assert_array_equal(r[:, 0, 3], slot)
            np.testing.assert_array_equal(r[:, 1:3, 3], 0)
            np.testing.assert_array_equal(r[:, 4, :3], r[:, 1+slot, :3]-r[:, slot, :3])
            np.testing.assert_array_equal(r[:, 4], r[:, 5])
            np.testing.assert_array_equal(r[:, 6, 3], 1)
            np.testing.assert_array_equal(r[:, 7], 0)

    def test_storage(self):
        y = np.array([0., .5, 1., 127.5/255., 42.5/255.])
        self.assertEqual(w.byte(y).tolist(), [0, 128, 255, 128, 42])
        self.assertEqual(w.compare(y, y)["peak"], 0.)

    def test_record(self):
        doc = json.loads(w.OUT.read_text())
        self.assertTrue(verify(doc))
        doc["groups"][0]["checks"]["slots"]["witness"][1] = "f"*64
        with self.assertRaises(AssertionError):
            verify(doc)


if __name__ == "__main__":
    unittest.main()
