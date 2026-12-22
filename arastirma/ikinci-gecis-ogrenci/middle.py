"""CPU reference for the Small FP8 and original Silver Aardwold bottlenecks.

Uses the published NRMODEL1 coefficients. Float32 dot products and reductions,
approximate half rounding at boundaries, E4M3 activations. Not GPU bit parity.
See third_party/mochizuki/windows/src/core/nr_graph.cpp, nr_native_plan.cpp
and the rdna4/{ffwd3_t,gemm1x1,attn,vit_attn,decoder_upsample}.comp shaders.
"""

import math

import numpy as np
import torch
from torch.nn import functional as F


def _tensor(data, dtype=torch.float8_e4m3fn):
    return torch.frombuffer(bytearray(data), dtype=dtype).float()


def _q(x):
    return x.clamp(-448, 448).half().to(torch.float8_e4m3fn).float()


def _act(x):
    t = x.clamp(-4, 4)
    return x * ((0.447265625 - 0.055908203125 * t.abs()) * t + 0.89453125)


def _parts(n, bits):
    """Scatter the index bits to the positions from nr_graph.cpp."""
    i = np.arange(n, dtype=np.int32)
    return sum(((i >> j) & 1) << b for j, b in enumerate(bits))


def _ff_offsets():
    # ff_a, ff_q0, ff_q2. The latter two matrices are grouped, not a single
    # 512x512 matrix, despite unpack_splitswin.py's historical packing notes.
    a = (
        _parts(8, [11, 12, 13])[:, None, None]
        + _parts(64, [3, 6, 7, 8, 9, 10])[None, :, None]
        + _parts(512, [0, 4, 5, 1, 2, 14, 15, 16, 17])[None, None, :]
    )
    g = (np.arange(8, dtype=np.int32) * 16384)[:, None, None]
    q0 = (
        262144
        + g
        + _parts(256, [6, 3, 9, 7, 8, 10, 11, 12])[None, :, None]
        + _parts(64, [1, 0, 4, 5, 2, 13])[None, None, :]
    )
    q2 = (
        393216
        + g
        + _parts(64, [6, 7, 8, 3, 9, 10])[None, :, None]
        + _parts(256, [0, 1, 2, 4, 5, 11, 12, 13])[None, None, :]
    )
    return a.reshape(512, 512), q0, q2


def _vit_offsets():
    # vit_qkv_weight_byte. First 128 bytes contain temperatures, then tiles
    # alternating Q,K,V (three planes, each 1024 rows and 1024 columns).
    n = np.arange(1024, dtype=np.int32)
    rows = _parts(1024, [6, 7, 8, 3, 9]) + 3072 * (n >> 5)
    cols = _parts(1024, [0, 4, 5, 1, 2]) + 3072 * 32 * (n >> 5)
    return (
        128
        + np.arange(3, dtype=np.int32)[:, None, None] * 1024
        + rows[None, :, None]
        + cols[None, None, :]
    ).reshape(3072, 1024)


def _attn_bias(raw):
    i, j = np.ogrid[:64, :64]
    lane = 4 * (i % 8) + (j % 8) // 2
    elem = j % 2 + 2 * ((i // 8) % 2) + 4 * ((j // 8) % 2)
    offset = (4 * (i // 16) + j // 16) * 256 + lane * 8 + elem
    return _tensor(raw, torch.float16).reshape(16, 4096)[:, offset]


def _exp(x, vit):
    # The engine's exponent is an affine half-bit transformation, not exp().
    a, b, lo, hi, s = (
        (0.08953857421875, 1.708984375, 1.439453125, 1.9775390625, 4)
        if vit
        else (0.044921875, 1.30078125, 1.03125, 1.5693359375, 5)
    )
    y = (x.half().float() * a + b).clamp_(lo, hi).half().view(torch.int16)
    return ((y & 1023) << s).view(torch.float16).float()


def _unit(x):
    return (
        x
        * torch.rsqrt(x.square().sum(-1, keepdim=True).clamp_min_(0.000062))
        .half()
        .float()
    )


def _tiles(x, sx, sy):
    # HWC -> [window,quadrant(2x2),pixel in 4x4 tile,feature]. Outside
    # shifted windows read zero, with no wrap at the opposite image edge.
    h, w, c = x.shape
    px, py = -sx * 4, -sy * 4
    x = F.pad(x, (0, 0, px, (-w - px) % 8, py, (-h - py) % 8))
    ny, nx = x.shape[0] // 8, x.shape[1] // 8
    x = x.view(ny, 2, 4, nx, 2, 4, c).permute(0, 3, 1, 4, 2, 5, 6)
    return x.reshape(-1, 64, c), (ny, nx, h, w, py, px)


def _untile(x, layout):
    ny, nx, h, w, py, px = layout
    x = x.reshape(ny, nx, 2, 2, 4, 4, -1).permute(0, 2, 4, 1, 3, 5, 6)
    return x.reshape(8 * ny, 8 * nx, -1)[py : py + h, px : px + w].contiguous()


class _Split:
    def __init__(self, w, b, offsets, shift):
        def load(i, field):
            return w(f"unpacked-splitswin/block{b}.layer{i}.layer.{field}.bin")

        self.shift = shift
        raw = np.frombuffer(
            w(f"inventory/weights/block{b}.layer0.layer.bin"), dtype="u1"
        )
        self.a, self.q0, self.q2 = [
            _tensor(raw[idx].tobytes()).reshape(idx.shape).transpose(-1, -2)
            for idx in offsets
        ]
        self.ff = _tensor(load(1, "weight")).reshape(512, 512).T
        self.g1 = _tensor(load(1, "skip_weight"), torch.float16)
        self.qkv = _tensor(load(2, "qkv")).reshape(1536, 512).T
        self.bias = _attn_bias(load(2, "attn_pos_bias"))
        self.temp = _tensor(load(2, "tail"), torch.float32).view(16, 1, 1)
        self.proj = _tensor(load(3, "weight")).reshape(512, 512).T
        self.g3 = _tensor(load(3, "skip_weight"), torch.float16)

    def __call__(self, src):
        # Grouped FFN then residual projection.
        r = _q(src @ self.a).reshape(-1, 8, 64).transpose(0, 1)
        h = _q(_act(r @ self.q0))
        f = _q(h @ self.q2).transpose(0, 1).reshape_as(src)
        x = _q((f @ self.ff) + src * self.g1)

        # Local cosine attention, 16 heads split per window. Quantize the
        # normalized probabilities before the value product in this path.
        xw, layout = _tiles(x, *self.shift)
        q, k, v = (
            (xw @ self.qkv)
            .half()
            .float()
            .reshape(-1, 64, 16, 3, 32)
            .permute(3, 0, 2, 1, 4)
        )
        q = _q(_unit(q) * self.temp)
        k = _q(_unit(k))
        p = _exp(q @ k.transpose(-2, -1) + self.bias, vit=False)
        p = _q(p / p.sum(-1, keepdim=True).clamp_min_(2**-14))
        context = _q(p @ _q(v)).transpose(1, 2)
        return (_untile(context, layout) @ self.proj + x * self.g3).half().float()


class _ViT:
    def __init__(self, w, b, offsets):
        def load(i, field="weight", dtype=torch.float8_e4m3fn):
            return _tensor(
                w(f"unpacked-vit/block{b}.layer{i}.layer.{field}.bin"), dtype
            )

        self.expand = load(0).view(4096, 1024).T
        self.contract = load(1).view(1024, 4096).T
        self.g1 = load(1, "skip_weight", torch.float16)
        raw = w(f"inventory/weights/block{b}.layer2.layer.bin")
        self.temp = _tensor(raw[:128], torch.float32).view(32, 1, 1)
        self.qkv = (
            _tensor(np.frombuffer(raw, dtype="u1")[offsets].tobytes())
            .reshape(offsets.shape)
            .T
        )
        self.proj = load(4).view(1024, 1024).T
        self.g4 = load(4, "skip_weight", torch.float16)

    def __call__(self, x):
        x = _q((_q(_act(x @ self.expand)) @ self.contract) + x * self.g1)
        # ViT has global attention and Q/K/V planes rather than interleaved
        # per-head triples. Keep pre-FP8 exponentials for the denominator.
        q, k, v = (
            (x @ self.qkv).half().float().reshape(-1, 3, 32, 32).permute(1, 2, 0, 3)
        )
        q = _q(_unit(q) * (math.sqrt(32) * self.temp))
        k = _q(_unit(k))
        p = _exp(q @ k.transpose(-2, -1), vit=True)
        inv = (
            p.sum(-1, keepdim=True)
            .clamp_min_(6.198883056640625e-05)
            .reciprocal()
            .half()
        )
        context = _q((_q(p) @ _q(v)).half() * inv).transpose(0, 1).reshape_as(x)
        return _q((context @ self.proj) + x * self.g4)


class Middle:
    """CC_SMALL_FP8 encoder bottleneck, accepting and returning H x W x 512."""

    before = (9, 10)
    after = (20, 21)
    shifts = {9: (0, 0), 10: (-1, -1), 20: (-1, 0), 21: (0, -1)}

    def __init__(self, weights):
        last = self.before[-1]
        decoder = self.after[0] - 1
        offs = _ff_offsets()
        self.split = {
            i: _Split(weights, i, offs, self.shifts[i])
            for i in (*self.before, *self.after)
        }
        self.head = (
            _tensor(weights(f"unpacked-splitswin/block{last}.layer4.layer.weight.bin"))
            .view(1024, 512)
            .T
        )
        offs = _vit_offsets()
        self.vit = [_ViT(weights, i, offs) for i in range(last + 1, decoder)]
        self.up = (
            _tensor(
                weights(f"unpacked-splitswin/block{decoder}.layer0.layer.weight.bin")
            )
            .view(512, 1024)
            .T
        )
        self.gain = _tensor(
            weights(f"unpacked-splitswin/block{decoder}.layer0.layer.skip_weight.bin"),
            torch.float16,
        )

    def __call__(self, x):
        h, w, c = x.shape
        if c != 512:
            raise ValueError("Middle expects H x W x 512 features")
        # Downsample levels are padded to whole four-pixel tiles.
        x = F.pad(x, (0, 0, 0, -w % 4, 0, -h % 4))
        H, W, _ = x.shape
        r = x
        for i in self.before:
            r = self.split[i](r)
            if i != self.before[-1]:
                r = _q(r)
        # 2x2 pool from pre-E4M3 activations. The residual branch keeps
        # the full 512-channel grid including the padded edge.
        t = r.reshape(H // 2, 2, W // 2, 2, 512).mean((1, 3))
        t = F.pad(t, (0, 0, 0, (-W // 2) % 4, 0, (-H // 2) % 4))
        th, tw = t.shape[:2]
        z = _q(_q(t.reshape(-1, 512)) @ self.head)
        for layer in self.vit:
            z = layer(z)
        up = (z @ self.up).view(th, tw, 512).half()
        up = up.repeat_interleave(2, 0).repeat_interleave(2, 1)[:H, :W]
        y = _q(up + (_q(r) * self.gain).half())
        for i in self.after:
            y = _q(self.split[i](y))
        return y[:h, :w].contiguous()


class SilverMiddle(Middle):
    """Eight local blocks on either side of an eight-block ViT."""

    before = tuple(range(23, 31))
    after = tuple(range(40, 48))
    shifts = {
        i: ((0, 0), (-1, -1), (-1, 0), (0, -1))[j % 4]
        for seq in (range(23, 31), range(40, 48))
        for j, i in enumerate(seq)
    }
