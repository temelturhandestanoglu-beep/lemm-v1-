"""Tiny deterministic CPU fixtures, no network or Vulkan calls."""
import importlib.util
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import numpy as np

spec = importlib.util.spec_from_file_location("stripe_test_module", Path(__file__).with_name("stripe.py"))
s = importlib.util.module_from_spec(spec)
spec.loader.exec_module(s)


def sample(n=4, flat=False):
    y, x = np.indices((320, 320))
    wall = s.wall(x, y).astype(np.uint8)
    if flat:
        wall[:] = 128
    bare = np.stack([wall] * n)
    event = bare.copy()
    for t in range(n):
        event[t, 21:300, 32+8*t:56+8*t] = (240, 190, 100)
    return event, bare


def save(path, rgb):
    a = np.full((*rgb.shape[:3], 4), 255, np.uint8)
    a[..., :3] = rgb
    a.tofile(path)


class Geometry(unittest.TestCase):
    def test_all_durations(self):
        for n in range(4, 29):
            for a in range(min(6, n-1)):
                t, y, x, front, keep = s.geometry(n, a)
                self.assertEqual(len(t), n-1-a)
                self.assertEqual(y.size, 269)
                self.assertTrue((x < 32+8*(t-a)).all())
                self.assertTrue(((32+8*(t-a-1) <= x) & (x < 56+8*(t-a-1))).all())
                self.assertTrue((32+8*t-x == front-(55+8*t)).all())
                self.assertEqual(int(keep.sum()), 8*min(n-1-a, a+1))
                for k in range(n):
                    self.assertFalse(((32+8*k <= front[keep]) & (front[keep] < 56+8*k)).any())

    def test_truncated_and_exact_zero(self):
        p = sample()
        r = s.analyse(p, p)
        self.assertEqual([a["age"] for a in r["ages"]], [0, 1, 2])
        self.assertEqual([a["n"] for a in r["ages"]], [6456, 4304, 2152])
        self.assertEqual(r["summary"]["steps"], 6456)
        self.assertEqual(r["summary"]["matched"], 8608)
        self.assertEqual(r["summary"]["mae"], 0)
        self.assertTrue(all(hit is None for hit in r["peaks"].values()))
        for role in ("rgb", "colour"):
            d = r["texture"][role]
            self.assertGreater(d["edge_rms_source"], 0)
            self.assertEqual(d["edge_rms_bare"], d["edge_rms_source"])
            self.assertEqual(d["edge_rms_event"], d["edge_rms_source"])

    def test_steps_projection_and_control(self):
        ref = sample()
        p = sample()
        p[0][1, 50, 35, 0] += 3
        p[0][2, 50, 35, 0] -= 2
        p[0][3, 50, 84, 1] += 6
        r = s.analyse(p, ref)
        self.assertEqual([a["absolute"] for a in r["ages"]], [3, 2, 0])
        self.assertGreater(r["ages"][0]["trail"], 0)
        self.assertGreater(r["ages"][1]["reverse"], 0)
        self.assertEqual([a["matched"]["front"] for a in r["ages"]], [6, 0, 0])
        self.assertEqual([a["matched"]["behind"] for a in r["ages"]], [0, 2, 0])
        self.assertEqual([a["movement"] for a in r["steps"]], [25, 4])
        self.assertEqual(r["summary"]["new_colour"], 2)
        self.assertEqual(r["steps"][0]["cross"], 2)
        self.assertEqual(r["steps"][0]["away"], 2)
        self.assertEqual(r["steps"][0]["toward"], 3)
        self.assertEqual(r["peaks"]["movement_loss"],
                         dict(value=25, x=35, y=50, age=1, frame=2))
        self.assertEqual(r["steps"][0]["control_colour"]["new"], 0)
        self.assertEqual(r["steps"][0]["paired_colour"]["new"], 1)

    def test_halo_and_gradient(self):
        v3 = sample(flat=True)
        pair = sample(flat=True)
        pair[0][1, 60, 36] += 1
        pair[0][2, 60, 36] += 2
        r = s.analyse(pair, v3)
        self.assertEqual([a["new_halo"] for a in r["ages"]], [0, 1, 0])
        self.assertEqual(r["peaks"]["new_halo"], dict(value=20000, x=36, y=60, frame=2, age=1))
        self.assertEqual(r["texture"]["rgb"]["added_new"], 8)
        self.assertEqual(r["texture"]["colour"]["added_new"], 0)
        self.assertEqual(r["summary"]["new_colour"], 0)
        self.assertEqual(r["peaks"]["absolute_loss5"]["value"], 6)

    def test_large_signed_steps_and_stability(self):
        p = sample(flat=True)
        v3 = sample(flat=True)
        for arr, i in ((p[0], 0), (p[1], 1)):
            arr[1+i, 52, 32] = (255, 0, 255)
            arr[2-i, 52, 32] = (0, 255, 0)
        v3[0][2, 52, 32, 1] += 1
        r = s.analyse(p, v3)
        self.assertEqual(r["steps"][0]["movement"], 3 * 510**2)
        self.assertEqual(r["steps"][0]["scene_colour"]["over1"], 1)
        self.assertEqual(r["steps"][0]["scene_colour"]["new"], 0)
        self.assertEqual(r["steps"][0]["paired_colour"]["new"], 0)
        self.assertEqual(r["peaks"]["new_control_colour"]["value"], 510)
        self.assertEqual(r["peaks"]["new_halo"], None)  # left edge of same-reveal cohort

    def test_late_age_and_equal_double(self):
        p = sample(n=7)
        p[0][6, 294, 39, 2] += 5
        r = s.analyse(p, p)
        self.assertEqual(r["peaks"]["absolute"], dict(value=5, x=39, y=294, frame=6, age=5))
        self.assertIsNone(r["peaks"]["absolute_loss"])
        self.assertEqual(r["summary"]["new_colour"], 0)


class Files(unittest.TestCase):
    def test_cli_and_bad_files(self):
        with tempfile.TemporaryDirectory() as d:
            a, b, c = [Path(d)/p for p in ("a.bin", "b.bin", "out.json")]
            ev, bare = sample()
            save(a, ev)
            save(b, bare)
            args = ["stripe.py", "--model", "silver", "--pair", "V3", str(a), str(b), "--out", str(c)]
            with patch("sys.argv", args), patch("sys.stdout", io.StringIO()):
                s.main()
            row = json.loads(c.read_text())
            self.assertEqual(row["frames"], 4)
            self.assertEqual(row["methods"]["V3"]["summary"]["movement"], 0)
            with self.assertRaises(ValueError):
                s.run("small", [("V3", a, a)])
            with self.assertRaises(ValueError):
                s.run("small", [("other", a, b)])
            with b.open("r+b") as f:
                f.seek(3)
                f.write(b"\x00")
            with self.assertRaisesRegex(ValueError, "Alpha"):
                s.read_rgba(b)
            b.write_bytes(b"incomplete")
            with self.assertRaisesRegex(ValueError, "Expected"):
                s.read_rgba(b)

    def test_consistent_number_of_frames(self):
        with self.assertRaises(ValueError):
            s.analyse(sample(5), sample(4))


if __name__ == "__main__":
    unittest.main()
