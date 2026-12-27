"""CPU geometry, signed MV, byte pins and metadata-only FG checks."""
import importlib.util
import json
from pathlib import Path
import unittest

import numpy as np


def module(name):
    spec = importlib.util.spec_from_file_location("cadence_test_"+name, Path(__file__).with_name(name+".py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


s, fg = module("scene"), module("capture")


class Native(unittest.TestCase):
    def test_one_second(self):
        self.assertEqual(s.FPS, (24, 30, 45, 48, 60, 90))
        for rate in s.FPS:
            points = list(s.ticks(rate))
            self.assertEqual(len(points), rate)
            self.assertEqual(points[-1]+s.HZ//rate, s.HZ)
            self.assertEqual({s.phase(k) for k in points}, {"pan", "brake", "rest", "reverse", "halt"})
        with self.assertRaises(ValueError):
            s.ticks(120)

    def test_stops_and_flash(self):
        self.assertEqual([s.camera(i) for i in (0, 144, 288, 432, 576)], [0, 288, 432, 432, 48])
        self.assertTrue(all(s.camera(i) == 432 for i in range(288, 433)))
        self.assertTrue(all(s.camera(i) == 48 for i in range(576, 720)))
        self.assertGreater(s.camera(575), s.camera(576))
        atlas = s.texture()
        before, during, last, after = [s.wall(t, s.camera(t), atlas) for t in (335, 336, 383, 384)]
        np.testing.assert_array_equal(before[0], after[0])
        np.testing.assert_array_equal(during[0], last[0])
        np.testing.assert_array_equal((before[0] != during[0]).any(-1), during[2])

    def test_same_position_has_same_rgb_not_same_time_step(self):
        a, b = s.frames(24), s.frames(48)
        for _ in range(3):
            ev, ba, _ = next(a)
            ev2, ba2, _ = next(b)
            np.testing.assert_array_equal(ev[0], ev2[0])
            np.testing.assert_array_equal(ba[0], ba2[0])
            next(b)
        self.assertFalse(np.array_equal(ba[1], ba2[1]))

    def test_true_wrong_and_zero(self):
        pairs = s.frames(30)
        event, bare, _ = next(pairs)
        self.assertEqual(event.strides, (409600, 1280, 4, 1))
        self.assertEqual(event.nbytes, fg.FRAME_BYTES*2)
        self.assertTrue((event[0, ..., 3] == 255).all())
        self.assertFalse(bare[1].any() or event[1].any())
        event, bare, m = next(pairs)
        actual = bare[1].view("<f2")
        self.assertTrue((actual[..., 1] == 0).all())
        self.assertTrue((actual[m["correct"], 0] == 3).all())
        self.assertTrue((actual[m["wrong"], 0] == 9.5).all())
        self.assertTrue((actual[m["zeroed"], 0] == 0).all())
        actor = event[1].view("<f2")[..., 0]
        self.assertLess(actor[m["occluded"] & m["correct"] & m["walker"]].min(), 0)
        self.assertGreater(actor[m["occluded"] & m["correct"] & m["runner"]].max(), 3)

    def test_opening_tracks_world_not_bad_mv(self):
        pairs = s.frames(30)
        _, _, old = next(pairs)
        ev, ba, now = next(pairs)
        # First wall step is exactly +3 in the backward direction, even where supplied MV is erased.
        prev = np.roll(old["occluded"], -3, axis=1)
        valid = s.SAFE & (s.X < 312)
        np.testing.assert_array_equal(now["opened"][valid], (prev & now["visible"])[valid])
        self.assertTrue((now["opened"] & now["zeroed"]).any())
        np.testing.assert_array_equal(ev[:, now["opened"]], ba[:, now["opened"]])

    def test_full_manifest(self):
        pins = json.loads(s.PINS.read_text())
        self.assertEqual(pins, s.manifest())
        for rate in s.FPS:
            row = pins["rates"][str(rate)]
            self.assertNotEqual(row["event"], row["bare"])
            self.assertEqual(row["bytes_each"], rate*819200)
            for name in (*s.SURFACES, *s.MOTIONS, "flash", "bad_event", "fine", "walker", "runner"):
                self.assertGreater(row["opened_intersections"][name], 0, (rate, name))
            self.assertEqual(sum(row["opened_intersections"][x] for x in s.SURFACES),
                             row["pixels"]["opened"])


class CaptureLabels(unittest.TestCase):
    """Only exercise the clock schema and rejection. Never synthesize a generated image."""
    def stamps(self):
        rows = []
        for i in range(60):
            row = dict(kind="source" if i % 2 else "generated", time_ns=(i*10**9)//60,
                       present_id=100+i, sha256="00"*32)
            if row["kind"] == "source":
                row["source_index"] = i//2
            rows.append(row)
        return rows

    def test_labels_drive_assignment(self):
        out = fg.clock(self.stamps(), 0)
        self.assertEqual([len(out[x]) for x in fg.LABELS], [30, 30])
        self.assertEqual(out["generated"][0], 0)
        self.assertEqual(out["source"][0], 10**9//60)

    def test_invalid_and_missing_records(self):
        bad = ((2, "kind", "source"), (2, "kind", "unknown"), (1, "source_index", 7),
               (2, "time_ns", 0), (2, "source_index", 1), (59, "time_ns", 10**9),
               (6, "present_id", 105), (10, "sha256", "bad"))
        for i, key, value in bad:
            rows = self.stamps()
            rows[i][key] = value
            with self.assertRaises(ValueError):
                fg.clock(rows, 0)
        with self.assertRaises(ValueError):
            fg.clock(self.stamps()[:-1], 0)
        rows = self.stamps()
        del rows[2]["kind"]
        with self.assertRaises(ValueError):
            fg.clock(rows, 0)

    def test_native_manifest_cannot_stand_for_capture(self):
        with self.assertRaisesRegex(ValueError, "Unpinned"):
            fg.validate_file(s.PINS, "0"*64)
        with self.assertRaisesRegex(ValueError, "real recording"):
            fg.validate_file(s.PINS, fg.digest(s.PINS))


if __name__ == "__main__":
    unittest.main()
