"""No compilation or rendering. Synthetic logs and marker arrays only."""
from hashlib import sha256
import json
from pathlib import Path
import runpy
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import numpy as np

L = SimpleNamespace(**runpy.run_path(str(Path(__file__).with_name("lanternrun27.py"))))
B = L.B
NAMES = (*L.R.CONTROLS, "test")


def lines(spec, names):
    out = ["mock device"]
    for case in B.CASES:
        n = spec["cases"][case]["n"]
        for name in names:
            p = case.replace("/", " ")+" "+name
            out += ["RROW "+p+f" {3*n}"+" 0"*8+" 1"+" 0"*10, "AAGE "+p+" 0"*6,
                    "AROW "+p+f" 0 0 {n}"+" 0"*11+" 792870"+" 0"*5]
    out.append(f"ADONE {160*len(names)} frames 4 scenes 0 locked")
    return "\n".join(out)


class Runner(unittest.TestCase):
    def test_isolation(self):
        spec = L.scene()
        self.assertEqual(spec["size"], [400, 224])
        self.assertEqual(L.QUIET, 19*214*65*3)
        self.assertEqual(L.sources()["lantern27.py"], spec["sha256"]["generator"])
        self.assertEqual(L.S.P.LENGTH, 12)
        self.assertIs(L.prepare.__globals__["P"], B)
        self.assertIs(L.prepare.__globals__["copy"], L.copy)
        self.assertIs(L.inspect.__globals__["staged"], B.staged)
        self.assertIs(L.inspect.__globals__["checked_manifest"], L.checked_manifest)
        self.assertIs(L.capture.__globals__["inspect"], L.inspect)
        self.assertIs(L.files.__globals__["P"], B)
        self.assertIs(L.verify_capture.__globals__["files"], L.files)
        self.assertIs(L._collect.__globals__["analyse"], L.analyse)
        self.assertIn("ACHECK 4 paired cohorts and metrics passed", L.prepare.__code__.co_consts)
        self.assertEqual(L.S.geometry.__globals__["P"].W, 384)
        self.assertIs(L.analyse.__globals__["_pool"].__globals__["P"], B)
        self.assertEqual(sha256(B.fixture().encode()).hexdigest(), spec["sha256"]["fixture"])

    def test_control_order(self):
        self.assertEqual(L.names_only(iter(NAMES)), NAMES)
        for bad in (NAMES[::-1], NAMES[:-1], NAMES+("test",), NAMES+("new",),
                    NAMES[:-1]+("../bad",), NAMES[:-1]+("test_clean",)):
            with self.assertRaises(ValueError):
                L.names_only(bad)
        rows = list(L.CONTROLS.values())+[dict(name="test")]
        L.validate_methods(rows)
        for key in ("source_sha256", "spv_sha256"):
            with self.assertRaises(ValueError):
                L.validate_methods([*rows[:-2], dict(rows[-2], **{key: None}), rows[-1]])

    def test_raw_order_and_log(self):
        spec = L.scene()
        log = lines(spec, NAMES)
        L.validate_log(log, "mock device", NAMES, spec)
        for bad in (log.replace("4 scenes", "6 scenes"), log.replace("800 frames", "799 frames"),
                    log.replace("792870", "333102", 1), log.replace("9101", "7272", 1),
                    log.replace(" V3 ", " test ", 1), log.replace(" 0 ", " nan ", 1),
                    log.replace("RROW ", "AROW ", 1), log.replace(" 0 0 9101", " 1 0 9101", 1)):
            with self.assertRaises(ValueError):
                L.validate_log(bad, "mock device", NAMES, spec)
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            path = folder/"test.bin"
            with path.open("wb") as stream:
                for i, case in enumerate(B.CASES):
                    for j in range(len(NAMES)):
                        for pair in range(2):
                            for age in range(6):
                                stream.write(bytes((i, j*2+pair, age))*spec["cases"][case]["n"])
            (folder/"test.txt").write_text(log)
            rec = L.files(folder, "test", dict(device="mock device", methods=[dict(name=k) for k in NAMES]))
            for i, (case, b) in enumerate(B.blocks(path, NAMES)):
                self.assertEqual(case, B.CASES[i])
                self.assertEqual(b.shape, (len(NAMES), 2, 6, (9101, 7272)[i%2], 3))
                self.assertTrue((b[..., 0] == i).all())
                self.assertTrue((b[..., 1] == np.arange(2*len(NAMES)).reshape(-1, 2, 1, 1)).all())
                self.assertTrue((b[..., 2] == np.arange(6)[:, None]).all())
                self.assertEqual(rec["cases"][case]["test"], sha256(b[-1]).hexdigest())
            with path.open("ab") as f:
                f.write(b"\0")
            with self.assertRaises(ValueError):
                list(B.blocks(path, NAMES))

    def test_late_starts(self):
        xyz = np.array([(x+386, y+212, 14) for y in range(5) for x in range(5)], np.int32)
        a = np.zeros((2, 6, len(xyz), 3), np.uint8)
        b = a.copy()
        b[0, -1, 12] = [1, 2, 255]
        rec = L.analyse(xyz, {"V3": a, "test": b})
        self.assertEqual(rec["patches"], 1)
        self.assertEqual(rec["contrasts"]["V3/test"]["worst_step"]["frame"]["frame"], 19)
        self.assertEqual(rec["peaks"]["test"]["channel"]["frame"], 19)
        for bad in (xyz[::-1], xyz+[0, 0, 1], xyz+[0, 8, 0], xyz+[12, 0, 0]):
            with self.assertRaises(ValueError):
                L.geometry(bad)
        with self.assertRaises(ValueError):
            L.S.geometry(xyz)
        self.assertEqual(L.T.small_steps({"V3": a, "test": b}, rec["jumps"])["test"]["step_any"],
                         [0, 0, 0, 0, 1])
        spec = L.scene()["cases"][B.CASES[0]]
        for k in ("address_sha256", "layers_sha256", "masks_sha256"):
            with self.assertRaises(ValueError):
                L.alignment(B.CASES[0], dict(spec, **{k: ""}))

    def test_signed_row(self):
        xyz = np.array([(x+6, y+6, 14) for y in range(5) for x in range(5)], np.int32)
        a = np.full((2, 6, len(xyz), 3), 100, np.uint8)
        b = a.copy()
        b[0, :, 0, 0] = [104, 100, 100, 97, 100, 102]
        pixels = {"V3": a, "probe": b}
        rec = L.analyse(xyz, pixels)
        p, d = 75, 375
        ar = [3, 0, 25, 4/p, 4/(3*p), 9/450, 5/(3*p), (29/450)**.5, 4, 3, 2/150, (38/d)**.5,
              0, 0, 792870, (29/300)**.5, 9/450, 0, 9/450, 4/p]
        rr = [p, 4/p, 2/p, 7/d, 5/d, 0, 5/d, 12/d, 5/d, 74/p, 1/p, 1/p, 1/p, 0, 1/p, 0, 0, 3/p, 0, 2/p]
        rec["scores"].pop("V3")
        rows = {("probe", "AAGE"): [4/p, 0, 0, 3/p, 0, 2/p],
                ("probe", "RROW"): rr, ("probe", "AROW"): ar}
        L.check_rows(rows, rec, pixels)
        for tag, j in (("AROW", 14), ("RROW", 3), ("AAGE", 4), ("AROW", 16)):
            bad = {k: v.copy() for k, v in rows.items()}
            bad["probe", tag][j] += 1.e-5
            with self.assertRaises(ValueError):
                L.check_rows(bad, rec, pixels)

    def test_lighting(self):
        fixture = L.scene()
        data = {case: np.zeros((1, 2, 6, spec["n"], 3), np.uint8)
                for case, spec in fixture["cases"].items()}
        for left, right in L.TWINS["lighting"]:
            np.testing.assert_array_equal(B.coordinates(left), B.coordinates(right))
            data[left][0, 0, 2, 0, 0] = data[left][0, 1, 2, 0, 1] = 255
            data[right][0, 0, 2, 0, 1] = data[right][0, 1, 2, 0, 0] = 255
        rows = L.twin_rows(data, ["test"], fixture)["lighting"]
        self.assertEqual([row["n"] for row in rows], [9101, 7272])
        for row in rows:
            s = row["scores"]["test"]["residual"]
            self.assertEqual((s["peak"], s["opponent_peak"]), (510, 1020))
            self.assertEqual(sum(s["moving"]), 4*510**2)
        fixture["cases"][left]["address_sha256"] = ""
        with self.assertRaises(ValueError):
            L.twin_rows(data, ["test"], fixture)

    def test_zero_replay(self):
        # Synthetic zero arrays. Stub only the signed capture boundary, never launch a binary.
        spec = L.scene()
        rows = [L.CONTROLS[k] for k in NAMES[:-1]]+[dict(name="test")]
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)
            cfg = dict(device="mock device", methods=rows, host="mock", manifest_sha256="mock")
            files = {}
            for net in L.NETS:
                (path/(net+".txt")).write_text(lines(spec, NAMES))
                (path/(net+".bin")).write_bytes(bytes(len(NAMES)*spec["bytes_per_method"]))
                files[net] = L.files(path, net, cfg)
            (path/"record.json").write_text(json.dumps(dict(cfg, files=files)))
            with patch.object(L._runner, "verify_capture", return_value="rec"), \
                    patch.dict(L.collect.__globals__, verify_capture=lambda p, h: "rec"):
                doc = L.collect(path, "pre", "rec")
            self.assertEqual((len(doc["records"]), doc["frames"]), (8, 1600))
            for key, r in doc["records"].items():
                self.assertEqual(r["patches"], 4836 if key.endswith("30") else 2010)
                self.assertEqual(r["detail"]["x"]["line"]["stats"]["test"]["added"], [0]*6)
                self.assertEqual(r["regressions"]["test"]["higher"], [])
            doc["records"]["base/flare/fps30"]["means"]["test"]["mae"] = 1
            with self.assertRaises(ValueError):
                L.verify(doc, "pre", "rec")


if __name__ == "__main__":
    unittest.main()
