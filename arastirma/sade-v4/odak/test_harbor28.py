"""Static and tiny synthetic checks only. Do not create Harbor28 masks or images."""
from contextlib import ExitStack
from hashlib import sha256
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import numpy as np
import harbor28run as h

B = h.B
NAMES = (*h.CONTROL, "test")


def toy():
    xy = np.array([(x+42, y+17, 22) for y in range(7) for x in range(7)], "<i4")
    z = np.zeros((2, 6, len(xy), 3), np.uint8)
    return xy, z


def mock_log(n):
    lines = ["mock"]
    for case in B.CASES:
        for name in NAMES:
            tag = case.replace("/", " ")+" "+name
            lines += ["RROW "+tag+f" {n*3}"+" 0"*8+" 1"+" 0"*10,
                      "AAGE "+tag+" 0"*6, "AROW "+tag+f" 0 0 {n}"+" 0"*11+" 1807110"+" 0"*5]
    return "\n".join([*lines, "ADONE 2464 frames 4 scenes 0 locked"])


class Static(unittest.TestCase):
    def setUp(self):
        self.guard = ExitStack()
        self.addCleanup(self.guard.close)
        for module, key in ((B, "layers"), (B, "planes"), (B, "check"), (h.R, "invoke")):
            self.guard.enter_context(patch.object(module, key, side_effect=AssertionError("no raw execution")))

    def test_plan(self):
        pins = h.sources()
        self.assertEqual(pins["evidence/harbor28_plan.json"], h.R.digest(h.PLAN))
        self.assertEqual(B.P.LENGTH, 12)
        self.assertEqual(B.L.LENGTH, 20)
        self.assertEqual((B.W, B.H, B.LENGTH, B.AGES), (432, 240, 28, 6))
        self.assertEqual(h.QUIET, 27*230*97*3)
        host, cpu = B.harness(), B.harness(cpu=True)
        for phrase in ("frames==224*count", "align28(p); return p;", "checkWall28(bare,t)",
                       "equalInputs(ref,scene);equalInputs(bare,wall);", "ACHECK 4 paired"):
            self.assertIn(phrase, host)
        self.assertIn("align28(pair[0]);align28(pair[1]);", cpu)
        self.assertNotIn("Gpu gpu", cpu)
        self.assertIn("W = 432, H = 240, Length = 28", B.fixture())
        self.assertEqual(sha256(cpu.encode()).hexdigest(), h.plan()["cpu"])

    def test_freeze_first(self):
        rows = h.fixed()
        self.assertEqual(h.names_only(NAMES), NAMES)
        for bad in (NAMES[:-1], NAMES + ("extra",), NAMES[::-1], (*NAMES[:-1], "V3")):
            with self.assertRaises(ValueError):
                h.names_only(bad)
        with self.assertRaises(ValueError):
            h.validate_methods([dict(rows[0], source_sha256="altered"), *rows[1:], dict(name="test")])
        with self.assertRaises(ValueError):
            h.prepare(h.D, h.PLAN, "0"*64, h.D)
        self.assertFalse(B.check.called)
        self.assertFalse(h.R.invoke.called)

    def test_camera_mapping(self):
        # Address labels, no scene pixels. Positive camera offset moves the screen left.
        world = np.arange(B.W)
        for event in B.EVENTS:
            view = np.array([B.camera(event, t) for t in range(B.LENGTH)])
            self.assertTrue(all((np.sign(np.diff(view)) == k).any() for k in (-1, 0, 1)))
            for t, step in enumerate(view):
                screen = np.roll(world, -step)
                np.testing.assert_array_equal(screen[B.screen_x(event, world, t)], world)
                np.testing.assert_array_equal(np.roll(screen, step), world)
                if t:
                    self.assertEqual(B.screen_x(event, 100, t)+step-view[t-1],
                                     B.screen_x(event, 100, t-1))
        self.assertEqual([B.camera("fps24", i) for i in range(14)],
                         [B.camera("fps48", i) for i in range(0, 28, 2)])

    def test_late_and_edge_metrics(self):
        xyz, a = toy()
        b = a.copy()
        b[0, 5, 24] = (1, 0, 2)
        rec = h.analyse(xyz, {"V3": a, "test": b})
        hit = rec["contrasts"]["V3/test"]
        self.assertEqual(rec["patches"], 9)
        self.assertEqual(hit["worst_step"]["patch"]["frame"], 27)
        self.assertEqual(hit["worst"]["pixel"]["age"], 6)
        self.assertEqual(rec["jumps"]["test"]["scene"]["colour"]["new"], [0, 0, 0, 0, 1])
        b[0, 5, 24, 2] = 1
        pixels = {"V3": a, "test": b}
        old = h.analyse(xyz, pixels)
        self.assertEqual(old["jumps"]["test"]["scene"]["colour"]["new"], [0]*5)
        self.assertEqual(h.L.T.small_steps(pixels, old["jumps"])["test"]["colour_any"], [0, 0, 0, 0, 1])
        for wrong in (xyz[::-1], xyz+[0, 0, 1], xyz+[0, 230, 0]):
            with self.assertRaises(ValueError):
                h.geometry(wrong)

    def test_rows(self):
        xyz, pair = toy()
        spec = dict(order=list(B.CASES), frames_per_method=224, cases={k: {"n": 49} for k in B.CASES})
        text = mock_log(len(xyz))
        h.validate_log(text, "mock", NAMES, spec)
        for wrong in ("1807110", "2464 frames", "4 scenes", " 49 ", "AAGE ", " V3 "):
            with self.assertRaises(ValueError):
                h.validate_log(text.replace(wrong, " 0 ", 1), "mock", NAMES, spec)
        rows = {}
        for line in text.splitlines()[1:4]:
            label, _, _, name, *values = line.split()
            rows[name, label] = list(map(float, values))
        data = {"V3": pair}
        rec = h.analyse(xyz, data)
        h.check_rows(rows, rec, data)
        rows["V3", "AAGE"][3] = 1.e-9
        with self.assertRaises(ValueError):
            h.check_rows(rows, rec, data)

    def test_toy_pairing(self):
        xyz, a = toy()
        spec = {"cases": {}}
        blocks = {}
        for case in B.CASES:
            spec["cases"][case] = dict(n=49, address_sha256=h.S.digest(xyz), masks_sha256="x",
                                        layers_sha256="y", groups={"all": 49}, starts=[49],
                                        frames_sha256=dict(event=case, control=case))
            blocks[case] = a[None].copy()
        blocks["beam/fps24"][0, :, 0, 0, 1] = 2
        rows = h.twin_rows(blocks, ["V3"], spec)["lighting"]
        self.assertEqual(len(rows), 2)
        self.assertEqual(rows[0]["scores"]["V3"]["event"]["peak"], 2)
        self.assertEqual(rows[0]["scores"]["V3"]["residual"]["peak"], 0)
        spec["cases"]["shade/fps24"]["starts"] = [0, 49]
        with self.assertRaises(ValueError):
            h.twin_rows(blocks, ["V3"], spec)

    def test_runtime_bindings(self):
        with tempfile.TemporaryDirectory() as d:
            folder = Path(d)
            rt = h._runtime(folder, {})
            self.assertIs(rt.build.__globals__["P"].harness, B.harness)
            self.assertIs(rt.inspect.__globals__["checked_manifest"], h.checked_manifest)
            self.assertIs(rt.capture.__globals__["files"], rt.files)
            self.assertIs(rt.collect.__globals__["analyse"], h.analyse)
            self.assertIs(rt.collect.__globals__["alignment"], h.alignment)
            self.assertIs(rt.collect.__globals__["check_rows"], h.check_rows)
            self.assertEqual(rt.collect.__globals__["P"].RECORD, folder/"input.json")
            self.assertEqual(rt.build.__globals__["P"].LENGTH, 28)
            self.assertIs(rt.verify_capture.__globals__["inspect"], rt.inspect)
            self.assertIs(h.analyse.__globals__["_pool"].__globals__["P"], B)


if __name__ == "__main__":
    unittest.main()
