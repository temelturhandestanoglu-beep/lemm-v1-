"""Inference-only blocked outer stage. Install before loading a new teacher."""

import torch, outer
from . import fastfp
from torch.nn.functional import pad

_TILEBASE = 64
_ORIG = outer._Block.__call__


def _modify(t, mode):
    if not t.is_contiguous():
        return fastfp.run(t, mode)
    fastfp._apply(t.data_ptr(), t.data_ptr(), t.numel(), mode, torch.get_num_threads())
    return t


def _chunk(self, x):
    c = self.c
    a = _modify(fastfp.q(x) @ self.expand, 3)
    if self.heads > 1:
        g = a.reshape(-1, self.heads, 128).transpose(0, 1)
        a = _modify(torch.bmm(g, self.mid).transpose(0, 1).reshape(-1, 64, c), 0)
    y = x * self.rs + a @ self.contract
    yq = fastfp.q(y) if self.heads == 1 else _modify(y, 0)
    q, k, v = (
        (yq @ self.qkv)
        .reshape(-1, 64, self.heads, 3, 32)
        .permute(3, 0, 2, 1, 4)
        .unbind(0)
    )

    def unit(t):
        return t * (t.square().sum(-1, keepdim=True).clamp_min_(0.000062).rsqrt_())

    q = _modify(unit(q).mul_(self.scale), 0)
    k = _modify(unit(k), 0)
    logits = q @ k.transpose(-1, -2)
    prob = _modify(logits.add_(self.bias), 2)
    prob.div_(prob.sum(-1, keepdim=True).clamp_min_(2**-14))
    ctx = (_modify(prob, 0) @ fastfp.q(v)).transpose(1, 2).reshape(-1, 64, c)
    return (y if self.heads == 1 else yq) * self.ars + _modify(ctx, 0) @ self.op


def _blocked(self, x, dy, dx):
    if (
        self.quant is not fastfp.q
        or x.device.type != "cpu"
        or x.requires_grad
        or x.dtype != torch.float
    ):
        return _ORIG(self, x, dy, dx)
    h, w, c = x.shape
    ph, pw = (-h - dy) % 8, (-w - dx) % 8
    if dx or dy or pw or ph:
        x = pad(x, (0, 0, dx, pw, dy, ph))
    hp, wp = x.shape[:2]
    x = outer._tile(x)
    chunk = max(8, _TILEBASE // self.heads) * torch.get_num_threads()
    if len(x) <= chunk:
        y = _chunk(self, x)
    else:
        y = torch.empty_like(x)
        for i in range(0, len(x), chunk):
            y[i : i + chunk].copy_(_chunk(self, x[i : i + chunk]))
    return outer._untile(y, hp, wp)[dy : dy + h, dx : dx + w]


def install(tiles=64):
    global _TILEBASE
    _TILEBASE = tiles
    fastfp.install()
    outer._Block.__call__ = _blocked
