"""Optional Silver plan audit. Run pytest on this file beside outer.py and
middle.py. Set SILVER_PLAN_HEADER to the .hpp path for a detached checkout.
No NR weights, inference or game images required.
"""

import os
import re
from pathlib import Path

import pytest


def test_silver_plan(monkeypatch):
    name = "nr_native_plan_data_cc_silver_aardwold.hpp"
    rel = Path("third_party/mochizuki/windows/src/core") / name
    path = os.getenv("SILVER_PLAN_HEADER")
    if not path:
        candidates = (p / rel for p in Path(__file__).resolve().parents)
        path = next((p for p in candidates if p.is_file()), None)
        if not path:
            pytest.skip(f"{name} absent from this checkout")

    import outer
    from middle import SilverMiddle as core

    # Use the real stage constructor and inspect widths instead of loading weights.
    monkeypatch.setattr(outer, "_Block", lambda weights, block, width, *args: width)
    net = outer.SilverOuter(None)
    records = re.findall(
        r'\{\s*"([^"]+)"\s*,\s*Kind::(\w+),\s*-?\d+,\s*(?:true|false),'
        r'\s*(-?\d+),\s*(-?\d+)\s*\}',
        Path(path).read_text(encoding="utf-8"),
    )
    assert len(records) == 152
    layers, widths, shifts, ups, downs = {}, {}, {}, {}, []
    for row, kind, sx, sy in records:
        fields = row.split()
        b, i = map(int, fields[:2])
        op = fields[17]
        ops = layers.setdefault(b, [])
        assert i == len(ops), (b, i)
        ops.append(op)
        if op.startswith("CCTinlayoutFused"):
            widths[b] = 32 if kind in {"Pre", "Post"} else int(fields[9])
            shifts[b] = int(sx), int(sy)
        elif op == "CCSplitSwin16HQKVAttn":
            assert i == 2
            shifts[b] = int(sx), int(sy)
        if kind in {"Pre", "Down"}:
            downs.append(b)
        if kind in {"SwinUp", "Post", "DecoderUp"}:
            # in1 is a block id. The HPP skip field indexes rows.
            ups[b] = int(fields[16])

    last, decoder = core.before[-1], core.after[0] - 1
    assert list(layers) == list(range(71))
    assert ups == {**net.ups, decoder: last}
    assert tuple(downs) == net.downs
    assert widths == net.blocks
    assert len(shifts) == 62
    assert shifts == {**{b: net.shift(b) for b in net.blocks}, **core.shifts}
    assert set(core.shifts) == set(core.before + core.after)
    for b in core.before + core.after:
        ops = ["Ffwd", "FfwdProj", "QKVAttn"]
        ops += ["ProjPool", "FinalHead"] if b == last else ["Proj"]
        assert layers[b] == ["CCSplitSwin16H" + op for op in ops]
    assert layers[decoder] == ["CCDecInputUpsample"]
    for b in range(last + 1, decoder):
        ops = ("FfnExpand", "FfnContract", "QKV", "Attention", "Projection")
        assert layers[b] == ["CCVit1D" + op for op in ops]
