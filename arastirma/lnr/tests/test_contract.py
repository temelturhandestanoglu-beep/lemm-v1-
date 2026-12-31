import unittest
from tempfile import TemporaryDirectory
from pathlib import Path
import json
import numpy as np
from tools.common import WORK
from tools.contract import unpack
from tools.bench import HEADER


class Contract(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory(dir=WORK)
        self.addCleanup(tmp.cleanup)
        self.p = Path(tmp.name)
        x = np.zeros((3, 6, 3), "uint16")
        x[1:, 2:5] = 1023
        np.savez(self.p / "one.npz", x=x, mv=np.ones((1, 2, 2), "f"), depth=np.zeros((1, 2), "f"))
        self.frame = dict(
            file="one.npz",
            id=9,
            present=91,
            time_s=1.0,
            dt_s=0.016,
            scene=12,
            reset="start",
            allocation=[6, 3],
            rect=[2, 1, 3, 2],
            pitch=36,
            network=[3, 2],
            format="srgb10",
            primaries="709",
            range="full",
            white_nits=80,
            pre_exposure=1,
            alpha="none",
            valid=dict(mv=True, depth=True, exposure=False, hud=False),
            exposure=None,
            motion="current_to_previous",
            scale=[2, -1],
            jitter_delta=[0.25, 0],
            motion_size=[2, 1],
            depth_size=[2, 1],
            depth_type="linear_reversed",
        )

    def load(self):
        p = self.p / "frames.json"
        p.write_text(json.dumps(dict(version="LNR-D1", session="test", frames=[self.frame])))
        return next(unpack(p))

    def test_conversion(self):
        h, a = self.load()
        self.assertEqual(HEADER.unpack(h)[1:6], (3, 2, 9, 12, 7))
        np.testing.assert_array_equal(a, np.broadcast_to([1, 1, 1, 2.25, -1, 1, 0], (2, 3, 7)))

    def test_bad(self):
        for k, v in dict(
            rect=[-1, 1, 3, 2],
            pitch=72,
            format="PQ",
            alpha="premultiplied",
            network=[1, 1],
            motion="forward",
            white_nits=0,
            range="limited",
            file="../unknown.npz",
        ).items():
            initial = self.frame[k]
            self.frame[k] = v
            with self.subTest(k=k), self.assertRaises(ValueError):
                self.load()
            self.frame[k] = initial
