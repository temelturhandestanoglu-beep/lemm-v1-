"""Synthetic packing tests, plus optional CPU-only checks of the prepared reader."""
import importlib.util
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

import numpy as np

spec = importlib.util.spec_from_file_location("mochi_scene_host", Path(__file__).with_name("scene_host.py"))
h = importlib.util.module_from_spec(spec)
spec.loader.exec_module(h)
BASE = h.LAB / "large/build"
PREP = h.LAB / "scenehost41"


def sample():
    x = np.arange(2*3*2*4*3, dtype=np.uint8).reshape(2, 3, 2, 4, 3)
    mv = np.zeros((*x.shape[:-1], 2), "<f2")
    mv[0, 1:] = [-8.0, 0.5]
    mv[1, 1:] = [0.25, -3.0]
    return x, mv


class Packing(unittest.TestCase):
    def test_plane_stride_and_byte_order(self):
        x, mv = sample()
        raw = h.pack(x, mv)
        self.assertEqual(raw.shape, (2, 3, 2, 2, 4, 4))
        self.assertEqual(raw.strides, (192, 64, 32, 16, 4, 1))
        self.assertEqual(raw.tobytes()[:4], b"\x00\x01\x02\xff")
        self.assertEqual(raw.tobytes()[96:100], b"\x00\xc8\x00\x38")
        self.assertEqual(raw.tobytes()[288:292], b"\x00\x34\x00\xc2")
        self.assertEqual(raw[:, :, 1].tobytes(), mv.tobytes())

    def test_no_reordering(self):
        x, mv = sample()
        mv[1, 0, 0, 1] = [-0.0, 0.0]
        x = x[..., ::-1, :]
        mv = mv[..., ::-1, :]
        raw = h.pack(x, mv)
        self.assertTrue(raw.flags.c_contiguous)
        self.assertTrue((raw[:, :, 0, ..., 3] == 255).all())
        self.assertEqual(raw[:, :, 0, ..., :3].tobytes(), x.tobytes())
        self.assertEqual(raw[:, :, 1].tobytes(), mv.tobytes())

    def test_wrong_type_or_shape(self):
        x, mv = sample()
        for pixels, flow in ((x.astype("f4"), mv), (x[..., :2], mv), (x, mv[..., 0]),
                             (x, mv.astype(">f2")), (x, mv.astype("f4")), (x, mv[:, :2])):
            with self.assertRaises(ValueError):
                h.pack(pixels, flow)

    def test_reset_or_not_finite(self):
        for frame, value in ((0, 0.25), (1, np.nan), (1, np.inf)):
            x, mv = sample()
            mv[1, frame, 1, 0, 1] = value
            with self.assertRaises(ValueError):
                h.pack(x, mv)

    def test_unrecognized_source(self):
        with self.assertRaisesRegex(ValueError, "Unexpected CPU source"):
            h.derive("unexpected", {})

    def test_manifest_pin(self):
        with self.assertRaisesRegex(ValueError, "Changed input"):
            h.checked(Path(__file__), h.MANIFEST)

    def test_old_host_protected(self):
        self.assertEqual(PREP, h.OUT)
        for d in ("scenehost", "scenehost/test"):
            with self.assertRaisesRegex(ValueError, "Preserve the 3-only build"):
                h.build(BASE, h.LAB / "scenes", h.LAB / d)

    def test_strength_plan(self):
        self.assertEqual(h.FIXED, tuple(x / 4 for x in range(4, 13)))
        self.assertEqual(len(h.TRANSITION), 10)
        pairs = set(zip(h.TRANSITION[2:-2], h.TRANSITION[3:-1]))
        self.assertEqual(pairs, {(a, b) for a in (1, 2, 3) for b in (1, 2, 3) if a != b})


@unittest.skipUnless((PREP / "trained").is_file(), "Prepared 41 fixture reader absent")
class Strengths(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.host = PREP / "trained"
        cls.meta = h.s.read(PREP / "scene_host.json")
        h.checked(cls.host, cls.meta["host"]["trained"])

    def check_cli(self, strength=None, mode="--check-strength", preset=None, error=None):
        env = dict(os.environ)
        for key, value in (("SADE_STRENGTH", strength), ("NR_IL_PRESET", preset)):
            if value is None:
                env.pop(key, None)
            else:
                env[key] = value
        run = subprocess.run([self.host, mode], env=env, capture_output=True, text=True)
        self.assertNotIn("Vulkan", run.stdout)
        if error:
            self.assertEqual(run.returncode, 1)
            self.assertIn(error, run.stderr)
            self.assertFalse(run.stdout)
        else:
            self.assertEqual(run.returncode, 0, run.stderr)
        return run.stdout.splitlines()

    def test_fixed(self):
        self.assertEqual(self.meta["strengths"], list(h.FIXED))
        self.assertEqual(self.meta["default"], 3)
        self.assertEqual(self.check_cli(), ["Sade slot=3 strength=3"])
        for level in h.FIXED:
            self.assertEqual(self.check_cli(f"{level:g}", preset="2"),
                             [f"Sade slot=3 strength={level:g}"])

    def test_wrong_strength(self):
        for value in ("", "nan", "inf", "1x", "-1", "0", "3.25", "1.4", "2.125",
                      "1e0", "1,25", "1.00", " 3", "2 "):
            self.check_cli(value, error="Unsupported SADE_STRENGTH")
        self.check_cli("2", preset="1", error="NR_IL_PRESET")

    def test_transition_separate(self):
        lines = self.check_cli(mode="--check-transition")
        self.assertEqual(self.meta["transition"], list(h.TRANSITION))
        self.assertEqual(lines, ["Sade slot=3 mode=transition"] +
                         [f"mode=transition frame={i} power={v}" for i, v in enumerate(h.TRANSITION*3)])
        self.check_cli("2", mode="--check-transition", error="Unset SADE_STRENGTH")

    def test_input_pins(self):
        self.assertEqual(self.meta["resets"], [0, 10, 20])
        for group, pin in h.RAW.items():
            self.assertEqual(pin, self.meta["inputs"][group]["sha256"])
            h.checked(PREP / (group+".raw"), pin)


@unittest.skipUnless((BASE / "trained.cpp").is_file(), "CPU host source not prepared")
class Host(unittest.TestCase):
    def test_derived_contract(self):
        host = h.derive((BASE / "trained.cpp").read_text(),
                        {"S0": {"sha256": "01"*32}, "S1": {"sha256": "23"*32}})
        for part in ('s.fast_strength=power.at(0);', 'config.width=sceneW; config.height=sceneH;',
                     'f.motion_scale_x=1.f/sceneW; f.motion_scale_y=1.f/sceneH;',
                     'e.motion_scale_y=nm.use?1.f:f.motion_scale_y;', 'raw.open(path',
                     'f.reset=t%10==0;', 'stage.sade_active()==3', 'calls==(f.reset?2u:1u)',
                     'totalCalls==33', 'histories>historyStart', 'rt.network_note().empty()',
                     'driverID != VK_DRIVER_ID_MESA_LLVMPIPE', 'checkWave(gpu);', 'p[3]==255',
                     'VK_FORMAT_R16G16_SFLOAT', 'VK_FORMAT_R8G8B8A8_UNORM', 'row),rowBytes);'):
            self.assertIn(part, host)
        self.assertEqual(host.count('c.imageExtent={sceneW,sceneH,1};'), 2)
        self.assertNotIn("stripe=", host)
        self.assertNotIn("t%28", host)
        self.assertLess(host.index("input.checkInput();"), host.index("gpu.open(false)"))
        self.assertLess(host.index("const Strength power(transition);"), host.index("gpu.open(false)"))
        self.assertEqual(host.count("stage.set(s);"), 1)
        self.assertLess(host.index("if(power.transition)"), host.index("stage.set(s);"))
        self.assertEqual([t for t in range(30) if t % 10 == 0], [0, 10, 20])

    @unittest.skipUnless((PREP / "trained").is_file(), "Prepared fixture reader absent")
    def test_wrong_raw_length_and_sha(self):
        host = PREP / "trained"
        h.checked(host, h.s.read(PREP / "scene_host.json")["host"]["trained"])
        with tempfile.TemporaryDirectory(dir=PREP) as tmp:
            path = Path(tmp) / "wrong.raw"
            for n, message in ((7, "Wrong scene file size"), (58982400, "Unexpected scene SHA-256")):
                with path.open("wb") as f:
                    f.truncate(n)
                p = subprocess.run([host, "--check-input", path], capture_output=True, text=True)
                self.assertEqual(p.returncode, 1)
                self.assertIn(message, p.stderr)
                self.assertNotIn("Vulkan", p.stdout)


if __name__ == "__main__":
    unittest.main()
