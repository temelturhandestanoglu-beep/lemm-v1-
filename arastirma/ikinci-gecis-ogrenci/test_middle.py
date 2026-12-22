"""Exercise the middle teacher's layout/packing against the C++ reference."""

from hashlib import sha256

import numpy as np
import torch
import middle


def test_indices():
    # Reference produced by 470134b9, third_party/mochizuki/windows/src/core/
    # nr_graph.cpp. Feed every index in canonical order into ff_a(g,r,k),
    # ff_q0(g,j,r), ff_q2(g,n,j), vit_qkv_weight_byte(which,row,k).
    # For each head h, apply deswizzle_bias to range(h*4096,(h+1)*4096).
    # Digest is the concatenated five little-endian int32 arrays.
    idx = [*middle._ff_offsets(), middle._vit_offsets()]
    n = np.arange(65536, dtype=np.int32)

    def bias(v):
        return middle._attn_bias(v.astype("<f2").tobytes()).numpy().astype("<i4")

    # Two chunks to avoid losing integer precision via the half input.
    idx.append(256 * bias(n // 256) + bias(n % 256))
    data = b"".join(x.astype("<i4").tobytes() for x in idx)
    assert (
        sha256(data).hexdigest()
        == "dfff2645c9e4006cb295b0578ac0d8ebc19aa40bda93de087ac48ab869e24046"
    )


def test_tiles():
    for h, w in ((8, 8), (10, 10), (12, 12), (16, 8)):
        x = torch.arange(h * w * 3).view(h, w, 3)
        for sx, sy in ((0, 0), (-1, -1), (-1, 0), (0, -1)):
            v, layout = middle._tiles(x, sx, sy)
            assert torch.equal(middle._untile(v, layout), x)
            assert torch.count_nonzero(v) == torch.count_nonzero(x)


if __name__ == "__main__":
    test_indices()
    test_tiles()
    print("middle indices and shifted-window round trips OK")
