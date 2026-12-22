"""CPU approximation of the Small FP8 and Silver Aardwold outer stages.

Weights are the operator's unpacked 2.1.17 bundle. All matrices operate on
channel-last (H,W,C) floats. Alignment and arithmetic approximate the native
pipeline: FP32 accumulation/normalization, optional FP8 operand rounding,
no mixed-precision instruction emulation, external mask, grade or HDR. Input
images are already in network space. For a reset frame supply no history.
"""

from functools import lru_cache

import numpy as np
import torch
from torch.nn.functional import pad


@lru_cache(maxsize=3)
def _noise(h, w, seed=0):
    # image_noise.glsl, per-frame seed, 0 at reset. NumPy transcendental operations can
    # round differently from GPU intrinsics.
    y, x = np.ogrid[:h, :w]

    def pcg(v):
        return ((v >> ((v >> 28) + 4)) ^ v) * 0x108EF2D9

    t = pcg(
        x.astype("u4") * 0x8DA6B343
        ^ y.astype("u4") * 0xD8163841
        ^ ((int(seed) * 0x9E3779B9) & 0xFFFFFFFF)
        ^ 0x243F6A88
    )
    key = (t >> 22) ^ t

    def uniform(a, b):
        v = pcg(key * a + b)
        return (((v >> 30) ^ (v >> 8)) + 1).astype("f4") * (2.0**-24)

    r1 = np.sqrt(-2 * np.log(uniform(0x2C9277B5, 0xAC564B05)))
    r2 = np.sqrt(-2 * np.log(uniform(0xCAA5B80D, 0x21DD796B)))
    a1 = uniform(0xFA6DC5F9, 0x4712A88E) * (2 * np.pi)
    a2 = uniform(0x83232C31, 0x3463E0AC) * (2 * np.pi)
    return torch.from_numpy(
        np.stack([r1 * np.cos(a1), r1 * np.sin(a1), r2 * np.cos(a2)], -1)
    )


def _bias_indices():
    # nr_graph.cpp deswizzle_bias, [query, key] in a window of four 4x4 tiles.
    i, j = np.indices((64, 64))
    lane = 4 * (i % 8) + (j % 8) // 2
    slot = j % 2 + 2 * (i % 16 // 8) + 4 * (j % 16 // 8)
    return (4 * (i // 16) + j // 16) * 256 + lane * 8 + slot


def _tile(x):
    h, w, c = x.shape
    return (
        x.reshape(h // 8, 2, 4, w // 8, 2, 4, c)
        .permute(0, 3, 1, 4, 2, 5, 6)
        .reshape(-1, 64, c)
    )


def _untile(x, h, w):
    return (
        x.reshape(h // 8, w // 8, 2, 2, 4, 4, -1)
        .permute(0, 2, 4, 1, 3, 5, 6)
        .reshape(h, w, -1)
    )


def _round8(x):
    return x.clamp(-448, 448).to(torch.float8_e4m3fn).float()


def _swin_exp(logits):
    # swin_math.glsl's rounded mantissa transform, distinct from softmax.
    m = logits.mul_(46).add_(308).round_().clamp_(32, 583)
    return (m.int() << 5).short().view(torch.float16).float()


class _Block:
    def __init__(self, weights, idx, width, quant, post, down, up):
        self.c, self.heads, self.quant = width, width // 32, quant
        folder = {0: "unpacked-preblock", post: "unpacked-postblock"}.get(
            idx, "unpacked"
        )
        prefix = f"{folder}/block{idx}.layer0.layer."

        def tensor(key, dtype=torch.float16):
            return torch.frombuffer(
                bytearray(weights(prefix + key + ".bin")), dtype=dtype
            ).float()

        def matrix(key, n_in):
            return tensor(key, torch.float8_e4m3fn).reshape(-1, n_in).T.contiguous()

        self.expand = matrix("mlp_expand", width)
        self.contract = matrix("mlp_contract", 128 if self.heads == 1 else width)
        if self.heads > 1:
            self.mid = (
                tensor("mlp_mid", torch.float8_e4m3fn)
                .reshape(self.heads, 32, 128)
                .transpose(1, 2)
            )
        self.qkv = matrix("qkv", width)
        self.op = matrix("attn_out_proj", width)
        self.bias = tensor("attn_pos_bias").reshape(self.heads, 4096)[
            :, _bias_indices()
        ]
        self.scale = tensor("scalars_b", torch.float32)[: self.heads].reshape(-1, 1, 1)
        self.ars = tensor("attn_residual_scale")[:width]
        rs = tensor("residual_scale")
        start = 8 if not rs[:8].any() else 0
        self.rs = rs[start : start + width]
        if idx == 0:
            n, k = np.indices((32, 16))
            loc = (
                (n // 16) * 256
                + 32 * (n % 8)
                + 8 * ((k % 8) // 2)
                + 4 * ((n // 8) % 2)
                + k % 2
                + 2 * (k // 8)
            )
            self.lift = tensor("input_lift")[loc].T.contiguous()
        elif idx == post:
            self.main_gain = tensor("main_gain")
            self.skip_gain = tensor("skip_gain")
            self.rgb = tensor("out_project").reshape(16, 32)[:4].T.contiguous()
        elif idx in down or idx in up:
            self.proj = matrix("resample", width if idx in down else 2 * width)
            if idx in up:
                gn = tensor("upsample_gain")
                self.skip_gain = torch.cat([rs[width:], gn]) if len(gn) < width else gn

    def __call__(self, x, dy, dx):
        # Negative shifts in the native plan start the first window 4 px
        # offscreen. Out-of-bounds tiles are zero-filled, never wrapped.
        h, w, c = x.shape
        ph, pw = (-h - dy) % 8, (-w - dx) % 8
        if dx or dy or pw or ph:
            x = pad(x, (0, 0, dx, pw, dy, ph))
        hp, wp = x.shape[:2]
        x = _tile(x)
        quant = self.quant
        a = quant(x) @ self.expand
        t = a.clamp(-4, 4)
        a = quant(a * (0.89453125 + t * (0.447265625 - 0.055908203125 * t.abs())))
        if self.heads > 1:
            g = a.reshape(-1, self.heads, 128).transpose(0, 1)
            a = quant(torch.bmm(g, self.mid).transpose(0, 1).reshape(-1, 64, c))
        y = x * self.rs + a @ self.contract
        yq = quant(y)
        q, k, v = (
            (yq @ self.qkv)
            .reshape(-1, 64, self.heads, 3, 32)
            .permute(3, 0, 2, 1, 4)
            .unbind(0)
        )

        def unit(t):
            return t * (t.square().sum(-1, keepdim=True).clamp_min_(0.000062).rsqrt_())

        logits = quant(unit(q) * self.scale) @ quant(unit(k)).transpose(-1, -2)
        prob = _swin_exp(logits.add_(self.bias))
        prob.div_(prob.sum(-1, keepdim=True).clamp_min_(2**-14))
        ctx = (quant(prob) @ quant(v)).transpose(1, 2).reshape(-1, 64, c)
        y = (y if self.heads == 1 else yq) * self.ars + quant(ctx) @ self.op
        return _untile(y, hp, wp)[dy : dy + h, dx : dx + w]


class Outer:
    """Outer stages of the Small teacher. Inputs/outputs are HWC, no batch."""

    # Endpoints of each downsample group, and decoder entry -> skip input.
    downs = (0, 2, 4, 6, 8)
    ups = {22: 8, 24: 6, 26: 4, 28: 2, 30: 0}
    post_blend = 0.76708984375

    def shift(self, i):
        if i <= self.downs[-1]:
            return (0, 0) if not i or i % 2 else (-1, -1)
        if i == self.post:
            return (-1, -1)
        return (0, -1) if i % 2 else (-1, 0)

    def __init__(self, weights, fp8=True):
        self.quant = _round8 if fp8 else lambda x: x
        self.blocks = {}
        self.post = max(self.ups)
        self.enc = range(self.downs[-1] + 1)
        self.dec = range(min(self.ups), self.post + 1)
        for i in (*self.enc, *self.dec):
            depth = (
                sum(i > end for end in self.downs)
                if i in self.enc
                else sum(i < begin for begin in self.ups)
            )
            width = 32 << max(depth - 1, 0)
            self.blocks[i] = _Block(
                weights, i, width, self.quant, self.post, self.downs, self.ups
            )

    @torch.inference_mode()
    def down(self, image, history=None, seed=0, *, automatic_mask=False, tone=1.0):
        """Optional history is a previously aligned HWC image, never generated here."""
        image = torch.as_tensor(image, dtype=torch.float32)
        h, w, c = image.shape
        if c != 3 or h % 64 or w % 64 or min(h, w) < 64:
            raise ValueError("expected HWC RGB, positive multiples of 64")
        if history is not None:
            history = torch.as_tensor(history, dtype=torch.float32)
            if history.shape != image.shape:
                raise ValueError("unaligned history")
        f = torch.zeros(h, w, 16)
        f[..., :3] = _noise(h, w, seed)
        f[..., 3] = 1.0
        f[..., 4:7] = (image - 0.5) * 0.125
        f[..., 7:10] = ((history if history is not None else image) - 0.5) * 0.125
        # Preserve archived unmasked experiments by default. The alternating
        # experiment explicitly sets the automatic mask ON for all calls.
        f[..., 11] = tone
        f[..., 12] = 1.0
        f[..., 13:15] = 1.0 if automatic_mask else -1.0
        x = f @ self.blocks[0].lift
        skips = {"base": image, "history": history}
        for i in self.enc:
            b = self.blocks[i]
            sx, sy = self.shift(i)
            x = b(x, -4 * sy, -4 * sx)
            if i in self.downs:
                skips[i] = self.quant(x)
                sh, sw, sc = x.shape
                x = x.reshape(sh // 2, 2, sw // 2, 2, sc).mean((1, 3))
                if i:
                    x = self.quant(x) @ b.proj
            x = self.quant(x)
        return x, skips

    @torch.inference_mode()
    def up(self, x, skips, history=None):
        """Decode with matching skips. By default blend history supplied to down().

        A caller can override the pre-aligned history when the reconstruction
        samples a different motion field from the encoder at depth edges.
        """
        for i in self.dec:
            b = self.blocks[i]
            if i in self.ups:
                x = x * b.main_gain if i == self.post else x @ b.proj
                x = (
                    x.repeat_interleave(2, 0).repeat_interleave(2, 1)
                    + skips[self.ups[i]] * b.skip_gain
                )
                if b.c > 32:
                    x = self.quant(x)
            sx, sy = self.shift(i)
            x = b(x, -4 * sy, -4 * sx)
            if i != self.post:
                x = self.quant(x)
        out = x @ self.blocks[self.post].rgb
        rgb = (skips["base"] + 0.25 * out[..., :3]).clamp_(0, 1)
        if history is None:
            history = skips["history"]
        if history is not None:
            history = torch.as_tensor(history, dtype=torch.float32)
            if history.shape != rgb.shape:
                raise ValueError("unaligned history")
            # nr_runtime.cpp model blend coefficient, history_strength=1.
            rgb = torch.lerp(rgb, history, out[..., 3:].sigmoid() * self.post_blend)
        return rgb


# Constant shifts in nr_native_plan_data_cc_silver_aardwold.hpp, in tile units.
CYCLE = ((0, 0), (-1, -1), (-1, 0), (0, -1))


class SilverOuter(Outer):
    """CC_SILVER_AARDWOLD, original full FP8. Input and output in network space."""

    downs = (0, 4, 8, 14, 22)
    ups = {48: 22, 56: 14, 62: 8, 66: 4, 70: 0}
    post_blend = 0.73974609375

    def shift(self, i):
        if i in (0, 70):
            return (0, 0) if i == 0 else (-1, -1)
        if i in self.enc:
            start = max(k for k in self.downs if k < i) + 1
            return CYCLE[(i - start) % 4]
        start = max(k for k in self.ups if k <= i)
        return CYCLE[(i - start + (2 if start == 56 else 0)) % 4]
