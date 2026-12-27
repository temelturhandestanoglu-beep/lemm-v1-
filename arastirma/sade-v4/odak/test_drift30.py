"""Only small invented grids and static source checks. Never unfold the blind geometry."""
from contextlib import ExitStack
from copy import deepcopy
import json
import unittest
from unittest.mock import patch

import numpy as np
import drift30 as d


class Recipe(unittest.TestCase):
    def setUp(self):
        guard = ExitStack()
        self.addCleanup(guard.close)
        for key in ("wall", "positions", "coverage", "layers", "check", "coordinates", "groups",
                    "detail_pairs", "_case", "blocks"):
            guard.enter_context(patch.object(d, key, side_effect=AssertionError("no blind inputs")))

    def test_plan(self):
        raw = (json.dumps(d.plan(), indent=2, allow_nan=False)+"\n").encode()
        self.assertEqual(raw, d.PLAN.read_bytes())
        plan = json.loads(raw)
        self.assertEqual(plan["frames_per_method"], len(d.CASES)*2*d.LENGTH)
        self.assertEqual(plan["quiet"], 23*246*113*3)
        self.assertEqual((plan["size"], plan["strength"]), ([448, 256], 3.0))
        for fixture in (d.P, d.L.B, d.L, d.H28):
            self.assertNotEqual((d.W, d.H), (fixture.W, fixture.H))
            self.assertFalse(set(d.CASES) & set(fixture.CASES))
        self.assertEqual(len(d.CASES), 6)
        self.assertEqual(sum(map(len, d.TWINS.values())), 4)
        self.assertNotIn("centers", plan)

    def test_host(self):
        cpu, host = d.harness(cpu=True), d.harness()
        self.assertIn(d.SCENE, cpu)
        self.assertIn(d.SCENE, host)
        self.assertIn("W = 448, H = 256, Length = 24", d.fixture())
        self.assertIn("W=448,H=256,Length=24", cpu)
        self.assertIn("align30(pair[0]);align30(pair[1]);", cpu)
        self.assertNotIn("Gpu gpu", cpu)
        for token in ("frames==288*count", "align30(p); return p;", "ACHECK 6 paired",
                      "argv[id+2],3,front,true", "equalInputs(ref,scene);equalInputs(bare,wall);",
                      "checkWall30(bare,t);", "x=330", 'times[Length]={}', "64*k+2*t+x/256"):
            self.assertIn(token, cpu if token.startswith("64*") else host)
        self.assertLess(64+2*(d.LENGTH-1)+(d.W-1)//256, 256)
        self.assertLessEqual(d.H, 256)

    def test_near_only(self):
        old = np.array([[1, 1, 3, 1, 0, 2, 1, 1, 0, 1, 2, 1]], np.uint8)
        now = np.array([[0, 0, 0, 2, 0, 0, 0, 3, 1, 0, 1, 0]], np.uint8)
        self.assertEqual(np.flatnonzero(d.edge(old, now)).tolist(), [1, 2, 6, 9])
        self.assertFalse(d.edge(old, np.zeros_like(now)).any())
        self.assertFalse(d.edge(old, np.full_like(now, 2)).any())

    def test_guide(self):
        bits = np.array([[1, 2, 3, 0, 0]], np.uint8)
        mask = np.array([[False, False, False, True, False]])
        delta = np.array([[-10, -2], [9, 2]], np.int32)
        for mode, expected in zip(d.SURFACES, ([3, 0], [-7, -2], [0, 0]), strict=True):
            a = d.vectors(mode, bits, delta, 3, mask)
            self.assertEqual(a.dtype, np.dtype("<f2"))
            self.assertEqual(a[0].tolist(), [[-7, -2], [12, 2], [-7, -2], expected, [3, 0]])
        mask[0, 1] = True
        with self.assertRaises(ValueError):
            d.vectors("spill", bits, delta, 3, mask)

    def test_artificial_planes(self):
        # Two toy poses, an arbitrary background and no generated scene coordinates.
        h, w = 3, 20
        y, x = np.indices((h, w), dtype=np.int32)
        z = np.zeros((3, h, w), np.uint8)
        z[0, 1, 7:13] = 1
        z[1:, 1, 12:18] = 1
        def view(_, t):
            return 0 if not t else 3
        def pos(t):
            return np.array([[9 if not t else 19, 0 if not t else 2], [8, 1]], np.int32)
        args = dict(H=h, W=w, camera=view, layers=lambda path: z)
        support = d.bind(d.support, **args)
        toy = d.bind(d.planes, X=x, Y=y, wall=lambda: np.zeros((h, w, 3), np.uint8),
                     positions=pos, support=support, **args)
        ref = toy("exact/early", 1)
        self.assertEqual(np.flatnonzero(support("early", 1)[1]).tolist(), list(range(7, 12)))
        self.assertFalse(support("early", 0).any() or support("early", 2).any())
        for mode in ("spill", "missing"):
            c, mv, depth = toy(mode+"/early", 1)
            np.testing.assert_array_equal(c, ref[0])
            np.testing.assert_array_equal(depth, ref[2])
            self.assertEqual(np.flatnonzero((mv != ref[1]).any(2)[1]).tolist(), list(range(4, 9)))
            for t, event in ((0, True), (1, False), (2, True)):
                for a, b in zip(toy("exact/early", t, event), toy(mode+"/early", t, event), strict=True):
                    np.testing.assert_array_equal(a, b)

    def test_stop_and_addresses(self):
        world = np.arange(d.W)
        for path, last in (("early", 8), ("late", 14)):
            t = [d.camera(path, i) for i in range(d.LENGTH)]
            self.assertEqual(np.diff(t).tolist(), [3]*last+[0]*(23-last))
            for i, view in enumerate(t):
                screen = np.roll(world, -view)
                np.testing.assert_array_equal(screen[d.screen_x(path, world, i)], world)
                np.testing.assert_array_equal(np.roll(screen, view), world)
        with self.assertRaises(ValueError):
            d.camera("early", -1)

    def test_twin_integrity(self):
        data = {}
        for case in d.CASES:
            mode, path = d.parts(case)
            data[case] = dict(n=3, starts=[3], groups={}, detail={}, address_sha256="same",
                              layers_sha256="layers", masks_sha256=path, tracked_screen_x_sha256=path,
                              sentinels_sha256=path, guide_support=[0, 1],
                              frames_sha256=dict(event=case, control=path),
                              plane_sha256=dict(event=dict(rgb_depth=path, motion=mode)))
        d.check_twins(data)
        for keys in (("address_sha256",), ("guide_support",), ("frames_sha256", "control"),
                     ("plane_sha256", "event", "rgb_depth"), ("plane_sha256", "event", "motion")):
            wrong = deepcopy(data)
            group = wrong["missing/early"]
            for k in keys[:-1]:
                group = group[k]
            group[keys[-1]] = "spill"
            with self.subTest(keys=keys), self.assertRaises(ValueError):
                d.check_twins(wrong)


if __name__ == "__main__":
    unittest.main()
