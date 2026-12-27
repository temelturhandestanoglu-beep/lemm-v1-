"""Sadece CPU girdileri, adres doğrulaması ve değişmez kaynaklar."""
from pathlib import Path
import tempfile
import unittest
import numpy as np
import harbor28fix as f


class Reference(unittest.TestCase):
    def test_only_first_slot_row(self):
        self.assertEqual((-1) % 18, 17)
        self.assertEqual(int(np.fmod(-1, 18)), -1)
        for event in f.B.EVENTS:
            original = f.O.layers(event)
            fixed = f.B.layers(event)
            for t in range(f.B.LENGTH):
                (x, y), _ = f.O.positions(f.O.tick(event, t))
                expected = original[t].copy()
                expected[y-19, x-22:x+23] &= 254
                np.testing.assert_array_equal(fixed[t], expected)
                self.assertEqual(np.count_nonzero(fixed[t] != original[t]), 45)
        self.assertEqual(len(f.O.coordinates("beam/fps24")), 16930)
        self.assertEqual(len(f.B.coordinates("beam/fps24")), 16890)

    def test_pinned_configuration(self):
        pins = f.sources()
        self.assertEqual(f.O.harness(), f.B.harness())
        self.assertEqual(f.O.harness(cpu=True), f.B.harness(cpu=True))
        self.assertEqual(f.O.fixture(), f.B.fixture())
        self.assertEqual(pins["evidence/harbor28_plan.json"], f.PLAN_PIN)
        self.assertEqual(pins["evidence/harbor28_methods.json"], f.METHOD_PIN)
        self.assertEqual(f.R.read(f.METHODS)[-1]["name"], "shuttle")
        with self.assertRaises(ValueError):
            f.checked_manifest(f.METHODS, "0"*64)
        with self.assertRaises(ValueError):
            f.save_manifest([])

    def test_full_cpu(self):
        spec = f.check()
        spec.update(manifest_sha256=f.METHOD_PIN, plan_sha256=f.PLAN_PIN)
        self.assertIs(f.check_input(spec, f.METHOD_PIN), spec)
        self.assertEqual(spec["centers"], 2*(16890+14463))
        expected = (("9d76619587b5ef58f2c8415365c1b55d5ad944605b04c924b7831bb9658ea254", 16890, 8667),
                    ("386f4fd49d18b32b3d6c0ffd6ec5cb4050fe3db051a98d9eefba9d9b2b365db7", 14463, 3054))
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)/"address.bin"
            path.write_bytes(bytes(spec["bytes_per_method"]))
            runtime = f._runtime(tmp, spec)
            self.assertIs(runtime.collect.__globals__["alignment"], f.alignment)
            self.assertIs(runtime.files.__globals__["P"].blocks, f.B.blocks)
            self.assertIs(runtime.inspect.__globals__["checked_manifest"], f.checked_manifest)
            self.assertIs(runtime.build.__globals__["P"].harness, f.O.harness)
            for i, (case, b) in enumerate(f.B.blocks(path, ["stub"])):
                row = spec["cases"][case]
                xyz, groups = f.alignment(case, row)
                digest, count, windows = expected[i%2]
                self.assertEqual(row["address_sha256"], digest)
                self.assertEqual(len(xyz), count)
                self.assertEqual(b.shape, (1, 2, 6, count, 3))
                self.assertTrue(all(mask.any() for mask in groups.values()))
                geo = f.H.geometry(xyz)
                self.assertEqual(len(geo["box"][5][0]), windows)
                edges = {axis: dict(pairs=len(v[0])) for axis, v in geo["edges"].items()}
                detail = f.detail(case, {"V3": b[0]}, dict(edges=edges), spec)
                self.assertGreater(detail["x"]["line"]["pairs"], 0)
        spec["sha256"]["python_reference"] = "0"*64
        with self.assertRaises(ValueError):
            f.check_input(spec, f.METHOD_PIN)


if __name__ == "__main__":
    unittest.main()
