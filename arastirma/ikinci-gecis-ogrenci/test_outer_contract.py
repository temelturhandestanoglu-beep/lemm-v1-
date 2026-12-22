"""Static CPU checks that do not require model weights or Vulkan."""

import math
import unittest

import numpy as np
import torch

from outer import _bias_indices, _noise, _swin_exp, _tile, _untile, _round8


def scalar_noise(x, y, seed=0):
    def u32(v):
        return v & (2**32 - 1)

    def pcg(v):
        v = u32(v)
        return u32(((v >> ((v >> 28) + 4)) ^ v) * 0x108EF2D9)

    def rnd(stream):
        t = pcg(stream)
        return ((t >> 30) ^ (t >> 8)) * 2**-24 + 2**-24

    t = pcg(x * 0x8DA6B343 ^ seed * 0x9E3779B9 ^ y * 0xD8163841 ^ 0x243F6A88)
    h = (t >> 22) ^ t
    a = rnd(h * 0x2C9277B5 + 0xAC564B05)
    b = rnd(h * 0xFA6DC5F9 + 0x4712A88E)
    c = rnd(h * 0xCAA5B80D + 0x21DD796B)
    d = rnd(h * 0x83232C31 + 0x3463E0AC)
    r = math.sqrt(-2 * math.log(a))
    return [
        r * math.cos(2 * math.pi * b),
        r * math.sin(2 * math.pi * b),
        math.sqrt(-2 * math.log(c)) * math.cos(2 * math.pi * d),
    ]


class OuterMath(unittest.TestCase):
    def test_noise(self):
        field = _noise(320, 320)
        for x, y in ((0, 0), (319, 319), (101, 72), (287, 3)):
            np.testing.assert_allclose(
                field[y, x].numpy(), scalar_noise(x, y), atol=2e-6
            )

    def test_tile_layout(self):
        f = torch.arange(16 * 24).reshape(16, 24, 1)
        z = _tile(f)
        self.assertTrue(torch.equal(_untile(z, 16, 24), f))
        for y in range(16):
            for x in range(24):
                window = y // 8 * 3 + x // 8
                offset = ((y % 8) // 4 * 2 + (x % 8) // 4) * 16 + y % 4 * 4 + x % 4
                self.assertEqual(z[window, offset, 0], y * 24 + x)

    def test_bias_lookup(self):
        idx = _bias_indices()
        self.assertEqual(len(set(idx.ravel())), 64 * 64)
        for i in range(64):
            for j in range(64):
                lane = 4 * ((i % 16) % 8) + (j % 16) % 8 // 2
                slot = (j % 2) | (((i % 16) // 8) << 1) | (((j % 16) // 8) << 2)
                self.assertEqual(
                    idx[i, j], (4 * (i // 16) + j // 16) * 256 + lane * 8 + slot
                )

    def test_exponent(self):
        x = torch.arange(-16, 16, 1 / 64)
        v = (x * 0.044921875 + 1.30078125).clamp(1.03125, 1.5693359375).half()
        f = ((v.view(torch.int16) & 0x03FF) << 5).view(torch.float16)
        self.assertTrue(torch.equal(f.float(), _swin_exp(x)))

    def test_fp8(self):
        x = torch.tensor([-700.0, -1.0, 0.0, 2**-9, 0.06, 1.0, 600.0])
        self.assertEqual(
            _round8(x).tolist(), [-448.0, -1.0, 0.0, 2**-9, 0.05859375, 1.0, 448.0]
        )


if __name__ == "__main__":
    unittest.main()


def test_time_seed():
    field = _noise(320, 320, 13)
    for x, y in [(3, 251), (211, 75), (0, 0)]:
        np.testing.assert_allclose(
            field[y, x].numpy(), scalar_noise(x, y, 13), atol=2e-6
        )
