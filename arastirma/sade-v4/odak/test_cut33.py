"""Cut33 static schedule, invented signatures and tiny coordinate grids only."""
from copy import deepcopy
from io import BytesIO
import unittest
from unittest.mock import patch

import numpy as np
import cut33 as c


class Plan(unittest.TestCase):
    def setUp(self):
        guard = patch.object(c, "planes", side_effect=AssertionError("no full scene"))
        guard.start()
        self.addCleanup(guard.stop)

    def test_call_budget(self):
        recipe = c.recipe()
        self.assertEqual((recipe["frames"], recipe["calls"]), (768, 773))
        self.assertEqual(c.calls(0), ((0, True), (1, True)))
        self.assertEqual(c.calls(c.PREFIX), ((0, False),))
        for j in range(1, c.POST):
            self.assertEqual(c.calls(c.PREFIX+j), c.calls(j))
            self.assertEqual(c.calls(j), ((j % 2, False),))
        with self.assertRaises(ValueError):
            c.calls(c.LENGTH)

    def test_period(self):
        self.assertEqual((c.PREFIX, c.PERIOD, c.CYCLES, c.TAIL), (32, 16, 6, 32))
        for arm in c.ARMS:
            for j in range(c.POST):
                i = c.offset(arm)+j
                key = c.key(arm, i)
                self.assertEqual(key, c.key("cold", j))
                self.assertEqual(key, (0, j % c.PERIOD if j < c.TRAVEL else 0))
            with self.assertRaises(ValueError):
                c.key(arm, c.offset(arm)+c.POST)
        for style in range(3):
            self.assertEqual(c.pose(style, 0), c.pose(style, 15))
        self.assertNotEqual(c.pose(0, 0), c.pose(1, 15))

    def test_signatures(self):
        def token(arm, i):
            style, phase = c.key(arm, i)
            return tuple(np.array([x], np.uint8) for x in (style, phase, 0))
        raw = b"".join(a.tobytes() for k in c.ARMS for i in range(c.offset(k)+c.POST) for a in token(k, i))
        with patch.object(c, "planes", side_effect=token):
            result = c.verify_inputs(BytesIO(raw))
            for malformed in (raw+b"x", raw[:-1], bytes([3])+raw[1:]):
                with self.assertRaises(ValueError):
                    c.verify_inputs(BytesIO(malformed))
        for arm, j in (("repeat_a", 3), ("join", 31), ("join", 30), ("b", 32), ("cold", 127)):
            bad = deepcopy(result)
            bad[arm][j] = ("x", "y", "z")
            with self.assertRaises(ValueError):
                c.check_matches(bad)

    def test_tiny_grid(self):
        y, x = np.indices((3, 5), np.int32)
        x += 58
        y += 51
        color, mv, depth = c.raster(0, 1, x, y)
        self.assertEqual(color.shape, (3, 5, 4))
        self.assertTrue(np.all(color[..., 3] == 255))
        self.assertTrue(np.all(mv[0:2] == 0))
        self.assertEqual(mv.dtype.str, "<f2")
        self.assertEqual(depth.dtype.str, "<f4")
        _, mv, depth = c.raster(0, 1, x, y+5)
        self.assertTrue(np.all(mv == [-18, -3]))
        self.assertTrue(np.all(depth == .375))

    def test_host(self):
        self.assertIn("W = 224, H = 128, Length = 160", c.fixture())
        host = c.harness()
        cpu = c.harness(cpu=True)
        for text in (host, cpu):
            self.assertIn(c.SCENE, text)
        self.assertNotIn("Gpu&", cpu)
        self.assertIn("std::vector<Choice>(count,{V3,3.f}),0,count", host)
        self.assertIn("states.empty()", host)
        self.assertNotIn("int main(", host)
        with self.assertRaises(ValueError):
            c.instrument("unknown")


if __name__ == "__main__":
    unittest.main()
