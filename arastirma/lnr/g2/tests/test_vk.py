"""Set G2_VULKAN_EXE to opt into executed device checks."""
import json
import os
from pathlib import Path
import subprocess
import unittest

import numpy as np

ROOT = Path(__file__).resolve().parents[1]


@unittest.skipUnless(os.getenv("G2_VULKAN_EXE"), "Requires built G2 Vulkan player")
class VulkanTests(unittest.TestCase):
    def setUp(self):
        self.exe = Path(os.environ["G2_VULKAN_EXE"]).resolve()
        self.model = ROOT/"models/pilot.g2"
        self.frames = np.random.default_rng(391).random((5, 133, 9, 3), dtype="<f4")

    def call(self, data, *flags, model=None, fail=False):
        p = subprocess.run([self.exe, model or self.model, "9", "133", *flags],
                           input=data, capture_output=True, timeout=120)
        if fail:
            self.assertNotEqual(p.returncode, 0)
            return
        self.assertEqual(p.returncode, 0, p.stderr[-512:])
        result = json.loads(p.stderr)
        self.assertEqual(len(result["frames"]), len(self.frames))
        self.assertEqual(result["live_alloc_bytes"], 0)
        return p.stdout

    def test_stripes(self):
        data = self.frames.tobytes()
        a = self.call(data, "layers")
        for stripe in [1, 17, 128]:
            b = self.call(data, "layers", f"stripe={stripe}")
            self.assertTrue(a == b)
        y = self.call(data)
        tail = np.frombuffer(a, "<f4").reshape(5, -1)[:, -9*133*3:]
        np.testing.assert_array_equal(np.frombuffer(y, "<f4").reshape(5, -1), tail)
        self.assertEqual(self.call(data, "bench"), b"")

    def test_invalid(self):
        self.call(b"", fail=True)
        self.call(b"1", fail=True)
        self.call(b"", "layers", "bench", fail=True)
        self.call(b"", "stripe=0", fail=True)
        self.call(self.frames.tobytes(), model=ROOT/"runtime/cpu.cpp", fail=True)
        for invalid in (np.nan, np.inf, -1., 1.1):
            self.frames[0, 0, 0, 0] = invalid
            self.call(self.frames.tobytes(), fail=True)


def checkpoint_check(study, model):
    """Connect the original best PyTorch state to the file used by both C++ players."""
    import torch
    import spatial
    from vk_check import digest, probes

    torch.set_num_threads(1)
    best = study/"best.g2"
    saved = study/"last.pt"
    logs = json.loads((study/"result.json").read_bytes())
    if logs["checkpoint"] != digest(saved) or logs["best"] != digest(best):
        raise ValueError("Training record mismatch")
    state = torch.load(saved, map_location="cpu", weights_only=True)
    net = spatial.Net(state["best_state"]["first.bias"].numel())
    net.load_state_dict(state["best_state"])
    net.eval()
    file = model.read_bytes()
    if (spatial.encode(net) != file or best.read_bytes() != file or
            state["best_at"] != logs["chosen"]):
        raise ValueError("Model differs from the selected checkpoint")
    exported = spatial.decode(file)
    maximum = 0.
    with torch.no_grad():
        for x in probes():
            a = net.layers(spatial.tensor(x))
            b = exported.layers(spatial.tensor(x))
            for u, v in zip(a, b, strict=True):
                maximum = max(maximum, float(torch.max(torch.abs(u-v))))
                if not torch.equal(u, v):
                    raise ValueError("Serialization changed a feature tensor")
    return dict(model=digest(model), checkpoint=digest(saved), chosen=logs["chosen"],
                seed=logs["seed"], maximum=maximum, identical=True)


@unittest.skipUnless(os.getenv("G2_STUDY"), "Requires original G2 training states")
class CheckpointTests(unittest.TestCase):
    def test_best(self):
        for c in [8, 16, 32]:
            with self.subTest(channels=c):
                result = checkpoint_check(Path(os.environ["G2_STUDY"])/f"s{c}-391",
                                          ROOT/f"models/s{c}.g2")
                self.assertTrue(result["identical"])
