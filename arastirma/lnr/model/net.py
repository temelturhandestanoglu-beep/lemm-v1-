"""Linear Rec.709, BCHW. The spatial trunk has no time or target inputs."""

import struct

import numpy as np
import torch
from torch import nn
from torch.nn import functional as F

from tools.common import digest, save

SHAPES = {
    "first.weight": [12, 9, 1, 1],
    "first.bias": [12],
    "mix.weight": [12, 12, 1, 1],
    "mix.bias": [12],
    "out.weight": [3, 12, 1, 1],
    "out.bias": [3],
    "blend": [1],
}


def features(x):
    h, w = x.shape[-2:]
    p = F.pad(x, (1, 1, 1, 1), "replicate")
    high = x - 0.25 * (p[..., 2:, 1:-1] + p[..., :-2, 1:-1] + p[..., 1:-1, 2:] + p[..., 1:-1, :-2])
    low = F.avg_pool2d(F.pad(x, (0, -w % 4, 0, -h % 4), "replicate"), 4)
    return torch.cat([x, high, F.interpolate(low, scale_factor=4)[..., :h, :w]], 1)


class Net(nn.Module):
    def __init__(self):
        super().__init__()
        self.first = nn.Conv2d(9, 12, 1)
        self.mix = nn.Conv2d(12, 12, 1)
        self.out = nn.Conv2d(12, 3, 1)
        nn.init.uniform_(self.out.weight, -0.04, 0.04)
        nn.init.zeros_(self.out.bias)
        self.logit = nn.Parameter(torch.empty(1).uniform_(-1.2, -0.8))

    def forward(self, x):
        return self.out(F.relu(self.mix(F.relu(self.first(features(x))))))

    def frame(self, x, mv, z, hud, prev, mode, has_mv=True, has_z=True, exposure_ratio=1.0):
        delta = self(x)
        aligned = torch.zeros_like(delta)
        conf = torch.zeros_like(hud)
        if prev is not None and mode:
            h, w = x.shape[-2:]
            gy, gx = torch.meshgrid(torch.arange(h), torch.arange(w), indexing="ij")
            j, i = gx + mv[:, 0], gy + mv[:, 1]
            grid = torch.stack([(j + 0.5) * 2 / w - 1, (i + 0.5) * 2 / h - 1], -1)
            aligned, color, depth = F.grid_sample(
                prev, grid, padding_mode="border", align_corners=False
            ).split([3, 3, 1], 1)
            conf = ((j >= 0) & (j <= w - 1) & (i >= 0) & (i <= h - 1)).float()[:, None]
            aligned = aligned * conf
            if mode == 2:
                conf = conf * (1 - 10 * (color - x).abs().amax(1, keepdim=True)).clamp(0, 1)
                if has_z:
                    conf = conf * ((depth - z).abs() <= 0.03)
                conf = conf * (1 if has_mv else 0.5) * max(0.0, 1 - 4 * abs(exposure_ratio - 1))
            conf = conf * (hud < 0.5)
        blend = (delta + (aligned - delta) * conf * self.logit.sigmoid()) * (hud < 0.5)
        y = x + blend
        return y, torch.cat([blend, x, z], 1), (y.clamp(0, 1), delta, aligned, conf.expand_as(x), blend)


def checksum(buf):
    a = 2166136261
    for b in buf:
        a = ((a ^ b) * 16777619) & 0xFFFFFFFF
    return a


def export(net, path):
    state = {**net.state_dict(), "blend": net.logit.detach().sigmoid()}
    payload = b""
    for k, shape in SHAPES.items():
        assert list(state[k].shape) == shape
        a = state[k].cpu().numpy()
        if not np.isfinite(a).all():
            raise ValueError("nonfinite weight")
        payload += a.astype("<f4").tobytes()
    assert len(payload) == 316 * 4
    with path.open("xb") as f:
        f.write(struct.pack("<4I", 0x314D4E4C, 1, 316, checksum(payload)) + payload)
    save(
        path.with_suffix(".json"),
        dict(
            version=1,
            tensors=list(SHAPES.items()),
            layout="OIHW",
            precision="little endian f32",
            sha256=digest(path),
            input="linear Rec709 full RGB [0,1]",
            output="clamp(X+blend,0,1)",
            features="RGB, high, block4",
            normalization="identity",
            blend=float(state["blend"].item()),
            cpu_history_bytes_per_pixel=28,
        ),
    )
    return digest(path)
