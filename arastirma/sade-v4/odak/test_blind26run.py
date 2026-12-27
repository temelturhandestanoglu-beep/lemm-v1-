"""Synthetic address markers and mock log rows. Never prepare or execute an actual run."""
from pathlib import Path
import runpy
from types import SimpleNamespace
import tempfile
import unittest

import numpy as np

D = Path(__file__).resolve().parent
R = SimpleNamespace(**runpy.run_path(str(D/"blind26run.py")))
B = R.B


class Blind26Run(unittest.TestCase):
    def test_pairing(self):
        xyz = {k: B.coordinates(k) for k in B.CASES}
        for label, pairs in R.TWINS.items():
            self.assertEqual(len(pairs), 4)
            self.assertEqual(set(sum(pairs, ())), set(B.CASES))
            for first, second in pairs:
                delta = (7, 5, 0) if label == "translation" else (0, 0, 0)
                np.testing.assert_array_equal(xyz[first]+delta, xyz[second])
        self.assertEqual(len({pair for rows in R.TWINS.values() for pair in rows}), 12)

    def test_templates(self):
        doc = R.scene()
        self.assertEqual(doc["fixture"], "blind26")
        self.assertEqual(doc["sha256"]["host"], R.B.P._sha(B.harness().encode()))
        self.assertEqual(R.sources()["blind26.py"], doc["sha256"]["generator"])
        self.assertIs(R.capture.__globals__["inspect"], R.inspect)
        self.assertIs(R.files.__globals__["P"], B)
        self.assertIs(R.verify_capture.__globals__["files"], R.files)
        self.assertNotEqual(R.R.P.CASES, B.CASES)
        self.assertEqual(R.R.files.__globals__["P"].CASES, R.R.P.CASES)
        with self.assertRaises(ValueError):
            R.names_only(("V3", "unknown"))

    def test_trace(self):
        names = ("reference", "test")
        scene = R.scene()
        lines = ["mock device"]
        with tempfile.TemporaryDirectory(prefix="blind26-layout-") as tmp:
            tmp = Path(tmp)
            path = tmp/"test.bin"
            with path.open("wb") as f:
                for i, case in enumerate(B.CASES):
                    n = scene["cases"][case]["n"]
                    for j, name in enumerate(names):
                        tag = case.replace("/", " ")+" "+name
                        lines += ["RROW "+tag+f" {3*n}"+" 0"*19, "AAGE "+tag+" 0"*6,
                                  "AROW "+tag+f" 0 0 {n}"+" 0"*17]
                        for pair in (0, 1):
                            for age in range(6):
                                f.write(bytes((i, j*2+pair, age))*n)
            lines.append("ADONE 384 frames 8 scenes 0 locked")
            log = "\n".join(lines)
            (tmp/"test.txt").write_text(log)
            record = R.files(tmp, "test", dict(device="mock device", methods=[dict(name=k) for k in names]))
            self.assertEqual(list(record["cases"]), list(B.CASES))
            for i, (case, b) in enumerate(B.blocks(path, names)):
                self.assertEqual(b.shape, (2, 2, 6, 8486, 3))
                self.assertTrue((b[..., 0] == i).all())
                self.assertTrue((b[..., 1] == np.arange(4).reshape(2, 2, 1, 1)).all())
                self.assertTrue((b[..., 2] == np.arange(6)[:, None]).all())
                self.assertEqual(record["cases"][case]["reference"], B.P._sha(b[0]))
            for bad in (log.replace("8 scenes", "6 scenes"), log.replace("8486", "8485", 1),
                        log.replace(" 0 ", " nan ", 1), log.replace("test", "ref", 1)):
                with self.assertRaises(ValueError):
                    R.validate_log(bad, "mock device", names, scene)
            with path.open("ab") as f:
                f.write(b"\x00")
            with self.assertRaises(ValueError):
                list(B.blocks(path, names))


if __name__ == "__main__":
    unittest.main()
