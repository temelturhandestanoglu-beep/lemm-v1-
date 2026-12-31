"""External black-box tests of LNR1 input, history, native model and player."""

from pathlib import Path
import struct
import subprocess
import tempfile
import unittest
import uuid

import numpy as np

from tools.bench import HEADER, MAGIC
from tools.common import ROOT, WORK, safe
from tools.play import binary, convert, execute, frames, guides, replay, stream

MODEL = ROOT / "model/A4.lnm"


def scene(f=4, h=9, w=13):
    x = np.random.default_rng(846).uniform(0.1, 0.6, (1, h, w, 3)).astype("f")
    return dict(
        x=x + np.arange(f, dtype="f")[:, None, None, None] * 0.005,
        mv=np.zeros((f, h, w, 2), "f"),
        depth=np.full((f, h, w), 0.25, "f"),
        hud=np.zeros((f, h, w), "f"),
        cut=(np.arange(f) == 0).astype("f"),
    )


class Player(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(dir=WORK)
        self.addCleanup(self.tmp.cleanup)
        self.path = Path(self.tmp.name)
        self.assertTrue(binary().is_file())

    def test_no_silent_broadcast(self):
        for key in ("mv", "depth", "hud"):
            d = scene()
            d[key] = d[key][:, :1, :1]
            with self.subTest(key=key), self.assertRaises(ValueError):
                list(frames(d))

    def test_invalid_metadata(self):
        d = scene()
        with self.assertRaises(ValueError):
            list(frames(d, "typo"))
        d["cut"][1] = np.nan
        with self.assertRaises(ValueError):
            list(frames(d))

    def file(self):
        return self.path / uuid.uuid4().hex

    def weights(self, x):
        body = np.asarray(x, "<f4").tobytes()
        checksum = 2166136261
        for b in body:
            checksum = ((checksum ^ b) * 16777619) & 0xFFFFFFFF
        model = self.file()
        model.write_bytes(struct.pack("<4I", 0x314D4E4C, 1, len(x), checksum) + body)
        return model

    @staticmethod
    def header(item, index, value):
        head, data = item
        fields = list(HEADER.unpack(head))
        fields[index] = value
        return HEADER.pack(*fields), data

    def run_items(self, items, model=MODEL, debug=1):
        src, dst = self.file(), self.file()
        stream(src, items)
        stats = execute(model, src, dst, 2, debug)
        self.assertEqual(stats["device"], "CPU")
        return stats["frames"], np.fromfile(dst, "<f4") if debug != 2 else None

    def test_identity_and_weight_dependence(self):
        d = scene()
        zero = np.zeros(316, dtype="f")
        np.testing.assert_array_equal(replay(self.path, self.weights(zero), d, 2), d["x"])
        zero[-4] = 0.03125  # first output bias, no feature weights
        y = replay(self.path, self.weights(zero), d, 0)
        np.testing.assert_array_equal(y, d["x"] + np.array([0.03125, 0, 0], "f"))
        trained = replay(self.path, MODEL, d, 2)
        self.assertGreater(np.max(np.abs(trained - y)), 0.001)
        self.assertGreater(np.max(np.abs(trained - d["x"])), 0.001)

    def test_signals_sdr_and_hud(self):
        d = scene(9, 19, 18)
        x = d["x"]
        x.fill(0.2)
        x[1].fill(0)
        x[2].fill(1)
        x[3, 9, 9] = 1
        x[4, :, 9] = 1
        x[5] = (np.indices(x.shape[1:3]).sum(0) % 2)[..., None]
        x[6, 6:12, 6] = 1
        x[6, 11, 6:10] = 1
        x[7, :, 9:] = 0.8
        x[8, :, :, 0] += np.arange(18, dtype="f")[None, :] * 0.0001
        d["hud"][:, :, 6:10] = 1
        y = replay(self.path, MODEL, d, 2)
        self.assertTrue(np.all((y >= 0) & (y <= 1)))
        np.testing.assert_array_equal(y[:, :, 6:10], x[:, :, 6:10])
        manual = replay(self.path, MODEL, d, 2, policy="noHUD")
        self.assertGreater(np.abs(manual[:, :, 6:10] - y[:, :, 6:10]).max(), 0.0001)
        auto = replay(self.path, MODEL, d, 2, policy="auto")
        np.testing.assert_array_equal(auto[6, 6:12, 6], x[6, 6:12, 6])

    def test_no_target_no_future_no_external_state(self):
        d = scene()
        y = replay(self.path, MODEL, d, 2, debug=True)
        trap = np.zeros_like(d["x"])
        d.update(t=trap, r=trap, bt=trap, age=trap, valid=trap, old=trap)
        np.testing.assert_array_equal(y, replay(self.path, MODEL, d, 2, debug=True))
        d["x"][2:] = 0.75
        d["mv"][2:] = -9
        z = replay(self.path, MODEL, d, 2, debug=True)
        np.testing.assert_array_equal(y[:2], z[:2])
        self.assertFalse(np.array_equal(y[2:, 0], z[2:, 0]))
        np.testing.assert_array_equal(y[:, 0], replay(self.path, MODEL, scene(), 2))

    def test_known_translation_and_subpixel(self):
        for dx, dy in ((-1.0, 0.0), (0.5, 0.5), (0.0, -1.0)):
            d = scene(2)
            d["mv"][1] = dx, dy
            debug = replay(self.path, MODEL, d, 1, debug=True)
            old, aligned = debug[0, 4], debug[1, 2]
            iy, ix = np.indices(old.shape[:2])
            valid = (ix + dx >= 0) & (ix + dx <= ix.max()) & (iy + dy >= 0) & (iy + dy <= iy.max())
            np.testing.assert_array_equal(valid, debug[1, 3, ..., 0])
            expected = (
                (old[:-1, :-1] + old[:-1, 1:] + old[1:, :-1] + old[1:, 1:]) * 0.25
                if dx == 0.5
                else old[(iy + dy)[valid].astype(int), (ix + dx)[valid].astype(int)]
            )
            np.testing.assert_allclose(aligned[valid], expected.reshape(-1, 3), atol=2e-7)
            np.testing.assert_array_equal(aligned[~valid], 0)

    def test_guide_expansion_scale_direction_and_jitter(self):
        mv = np.array([[[1, -1], [2, -2]]], "f")
        z = np.array([[0.25, 0.75]], "f")
        flow, normal = guides(mv, z, 3, 4, scale=(2, -3), jitter=(0.25, -0.5))
        expected = np.array([[2.25, 2.5]] * 2 + [[4.25, 5.5]] * 2)
        np.testing.assert_array_equal(flow, np.repeat(expected[None], 3, axis=0))
        _, reversed_z = guides(None, 1 - z, 3, 4, inverted=True)
        np.testing.assert_array_equal(normal, reversed_z)
        np.testing.assert_array_equal(normal[1], [0.25, 0.25, 0.75, 0.75])
        self.assertEqual(guides(None, None, 3, 4), (None, None))

    def test_guide_dropout_and_occlusion(self):
        d = scene(2)
        d["x"][1] = d["x"][0]
        d["depth"][1, :4] = 0.75
        observed = replay(self.path, MODEL, d, 2, debug=True)
        np.testing.assert_array_equal(observed[1, 3, :4], 0)
        np.testing.assert_array_equal(observed[1, 3, 4:], 1)
        np.testing.assert_array_equal(observed[1, 1, :4], observed[1, 4, :4])
        self.assertGreater(np.abs(observed[1, 4, :4]).max(), 0.001)
        for policy, trust in [("legacy", 0.5), ("noDepth", 1), ("estimated", 1), ("noFlow", 0.5)]:
            y = replay(self.path, MODEL, d, 2, policy=policy, debug=True)
            np.testing.assert_array_equal(y[1, 3, 4:], trust)
        items = list(frames(d))
        items[1] = self.header(items[1], 9, 2.0)
        _, raw = self.run_items(items)
        np.testing.assert_array_equal(raw.reshape(2, 5, 9, 13, 3)[1, 3], 0)

    def test_duplicate_is_read_only(self):
        items = list(frames(scene(3)))
        expected = self.run_items(items)[1].reshape(3, -1)
        stats, result = self.run_items(items[:2] + items[1:])
        self.assertEqual([r["duplicate"] for r in stats], [0, 0, 1, 0])
        self.assertEqual(stats[2]["model_ms"], 0)
        np.testing.assert_array_equal(result.reshape(4, -1), expected[[0, 1, 1, 2]])
        bad = items[1][1].copy()
        bad[0, 0, 0] = 0.9
        with self.assertRaisesRegex(RuntimeError, "conflicting duplicate.*2 completed"):
            self.run_items(items[:2] + [(items[1][0], bad)])

    def test_reset_skip_pause_resize_scene_and_session(self):
        items = list(frames(scene(2)))
        fresh = self.run_items(items[1:])[1]
        for field, value in ((3, 12), (4, 7), (5, 15), (8, 0.75), (8, 0.0)):
            rows, raw = self.run_items([items[0], self.header(items[1], field, value)])
            self.assertEqual(rows[1]["reset"], 1)
            np.testing.assert_array_equal(raw[-fresh.size :], fresh)
        for h, w in ((1, 1), (2, 7), (8, 8), (1, 4096), (4096, 1)):
            second = list(frames(scene(2, h, w)))[1]
            third = self.header(self.header(items[1], 3, 2), 8, 0.04)
            rows, raw = self.run_items([items[0], second, third])
            self.assertEqual([r["reset"] for r in rows], [1, 1, 1])
            np.testing.assert_array_equal(raw[-fresh.size :], fresh)

    def test_transfer(self):
        for bits, dtype in ((8, "uint8"), (10, "uint16")):
            codes = np.array([0, 1, (1 << bits) - 1], dtype)
            linear = convert(codes, "srgb" + str(bits))
            np.testing.assert_allclose(linear, [0, 1 / ((2**bits - 1) * 12.92), 1], rtol=1e-6)
        for val, fmt in (
            (np.array([1024], "uint16"), "srgb10"),
            (np.array([0.5], "f"), "PQ"),
            (np.array([0.5], "f"), "scRGB"),
            (np.array([np.inf], "f"), "linear709"),
        ):
            with self.assertRaises(ValueError):
                convert(val, fmt)

    def test_invalid_frame_size_and_pixels(self):
        item = next(frames(scene()))
        for field, value in (
            (0, MAGIC + 1),
            (1, 0),
            (2, 4097),
            (5, 16),
            (6, 1),
            (8, np.nan),
            (9, 0.0),
            (10, 1.0),
            (1, 0xFFFFFFFF),
        ):
            with self.subTest(field=field), self.assertRaises(RuntimeError):
                self.run_items([self.header(item, field, value)])
        too_big = self.header(self.header(item, 1, 4096), 2, 2161)
        with self.assertRaisesRegex(RuntimeError, "bad dimensions"):
            self.run_items([too_big])
        for channel, value in ((0, np.nan), (1, 1.01), (3, 32769), (4, np.inf), (5, -0.1), (6, 2.0)):
            a = item[1].copy()
            a[0, 0, channel] = value
            with self.assertRaisesRegex(RuntimeError, "invalid pixel.*0 completed"):
                self.run_items([(item[0], a)])
        for broken in ([], [(item[0][:10], np.array([]))], [(item[0], item[1][:-1])]):
            with self.assertRaisesRegex(RuntimeError, "0 completed"):
                self.run_items(broken)

    def test_missing_corrupt_incompatible_models(self):
        items = list(frames(scene(1)))
        raw = MODEL.read_bytes()
        bad = [
            self.file(),
            self.weights([0.0] * 315),
            self.weights([0.0] * 315 + [2.0]),
            self.weights([np.nan] + [0.0] * 315),
            self.weights([17.0] + [0.0] * 315),
        ]
        for payload in (raw[:-4], raw + b"extra", raw[:-1] + bytes([raw[-1] ^ 1]), b"junk" + raw[4:]):
            path = self.file()
            path.write_bytes(payload)
            bad.append(path)
        for model in bad:
            with self.assertRaisesRegex(RuntimeError, "0 completed"):
                self.run_items(items, model)
        with self.assertRaisesRegex(RuntimeError, "missing input"):
            execute(MODEL, self.file(), self.file(), 0)

    def test_output_scope_and_no_overwrite(self):
        src, dst = self.file(), self.file()
        stream(src, frames(scene(1)))
        dst.write_bytes(b"original")
        with self.assertRaises(RuntimeError):
            execute(MODEL, src, dst, 0)
        self.assertEqual(dst.read_bytes(), b"original")
        with self.assertRaises(ValueError):
            safe(ROOT / "unexpected.raw")
        # The child working directory is narrower than our test sandbox.
        work = self.file()
        work.mkdir()
        outside = self.file()
        p = subprocess.run([binary(), MODEL, src, outside, "0", "0"], cwd=work, capture_output=True)
        self.assertNotEqual(p.returncode, 0)
        self.assertFalse(outside.exists())
