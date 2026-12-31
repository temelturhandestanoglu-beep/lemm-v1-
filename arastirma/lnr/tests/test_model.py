import tempfile
import unittest
from pathlib import Path

import torch

from data.scenes import generate
from model.fit import fit, objective, sample, load_data
from model.net import Net, features
from tools.common import read, WORK


class Training(unittest.TestCase):
    def test_resume(self):
        cfg = dict(read("configs/pilot.json"), steps=7, check=3)
        with tempfile.TemporaryDirectory(dir=WORK) as tmp:
            p = Path(tmp)
            for k in ("train", "dev"):
                generate(p, k, True)
            full = fit(p, p / "ref", cfg)
            fit(p, p / "half", cfg, stop=2)
            final = fit(p, p / "restore", cfg, resume=p / "half/last.pt")
            self.assertNotEqual(final["initial"], final["best"])
            self.assertEqual(full["best"], final["best"])
            self.assertEqual(full["last"], final["last"])
            with self.assertRaises(ValueError):
                fit(p, p / "changed", dict(cfg, seed=1), resume=p / "half/last.pt")

    def test_consistent_guidance_control(self):
        # Same clean guidance must yield the same update in the A4 control.
        import unittest.mock

        with tempfile.TemporaryDirectory(dir=WORK) as tmp:
            root = Path(tmp)
            generate(root, "train", True)
            d = sample(load_data(root / "train"), 1, 32, 3, True)
            net = Net()
            with unittest.mock.patch("random.randrange", return_value=0):
                self.assertEqual(objective(net, d, "A2", "full")[1], objective(net, d, "A4", "full")[1])

    def test_shape(self):
        self.assertEqual(features(torch.ones(2, 3, 7, 11)).shape, (2, 9, 7, 11))
