import os
from pathlib import Path
import itertools
import numpy as np
import pytest
from .sade_renk import SadeRenk, light_signals, correction, LW, RULES, MODES
from .sade_run import external
from .color_train import decide
from .scenes import TRAIN


def test_spectral():
    delta = np.array([[[6.0, 4.0, -3.0]]], dtype="f")
    axis = np.array([[[0.0, 2.0, 4.0]]], dtype="f")
    t = np.zeros((1, 1), "f")
    a, b, c, d = (correction(delta, t, r, axis) for r in RULES)
    np.testing.assert_allclose(a, 0.6 * delta)
    np.testing.assert_allclose(b, 0.6 * (delta @ LW)[..., None])
    np.testing.assert_allclose(c, (a + b) / 2, atol=1e-6)
    np.testing.assert_allclose(d, b + np.zeros_like(delta), atol=1e-6)
    bounded = correction(axis * 10, t, "d", axis)
    np.testing.assert_allclose(
        bounded - (bounded @ LW)[..., None], axis - (axis @ LW)[..., None], atol=2e-6
    )
    for r in RULES:
        assert not correction(delta, t + 1, r, axis).any()


def test_separation():
    old = np.tile(np.arange(48, dtype="f")[None, :, None], (48, 1, 3)) * 2 + 45
    z = np.zeros((48, 48, 2), "f")
    x = old * 1.5
    parts = lambda v: light_signals(x, old, z, v, z[..., 0], [old, old])
    _, light, opened, ratio = parts(z)
    assert np.min(light) > 0.99 and np.max(opened) < 0.01 and np.min(ratio) > 1.0
    _, l, o, _ = parts(z + 4)
    assert not l.any() and o.min() == 1.0
    flat = np.ones_like(x) * 61
    _, l, o, _ = light_signals(flat + 50, flat, z, z, z[..., 0], [old, old])
    assert l.min() > 0.99 and o.max() < 0.01


@pytest.mark.parametrize("r,m", list(itertools.product(RULES, MODES)))
def test_same_stream(r, m):
    if "CLAUDE" not in os.environ:
        pytest.skip("pin external sade.py with CLAUDE")
    mod = external(Path(os.environ["CLAUDE"]))
    a = mod.Sade()
    b = SadeRenk(mod, r + "_" + m)
    rng = np.random.default_rng(44)
    x = rng.uniform(25, 140, (48, 48, 3)).astype("f")
    mv = np.zeros((48, 48, 2), "f")

    def run(s):
        trace = []

        def ag(u, j):
            trace.append((j, u.copy()))
            return u * 0.82 + np.array([10, 12, 15], "f") * j

        return s.kare(x, mv, ag), trace

    for t in range(6):
        if t == 2:
            x = x * 1.5
        if t == 3:
            mv = mv + np.array([-2, 1], "f")
        if t == 4:
            x = np.flip(x, axis=0).copy()
        old, tr1 = run(a)
        new, tr2 = run(b)
        assert len(tr1) == len(tr2) == 1 + (t == 0)
        for (i, u), (j, v) in zip(tr1, tr2):
            assert i == j and np.array_equal(u, v)
        assert all(np.array_equal(v, u) for v, u in zip(a.y, b.y))
        assert np.isfinite(new).all() and new.min() >= 0 and new.max() <= 255
        if t in (0, 1) or (r, m) == ("a", "fill"):
            assert np.array_equal(old, new)


def test_selection():
    assert list(TRAIN) == list(range(8))
    groups = ["raw", "sade"] + [r + "_" + m for r in RULES for m in MODES]
    metrics = ("screen", "chroma", "chroma_new", "flick", "trail", "trail_age1_6")
    values = {k: dict.fromkeys(metrics, 1.0) for k in groups}
    values["a_fill"]["chroma"] = 0.0
    values["b_keep"]["chroma"] = 0.3
    values["b_keep"]["flick"] = 1.00000001
    values["d_scale"]["chroma"] = 0.5
    chosen, v = decide(values)
    assert chosen == "d_scale" and not v["b_keep"]["pass_training"]


def test_strict_gate():
    from .color_verdict import verdict
    import json

    train = json.loads(Path(__file__).with_name("color_training.json").read_text())
    sample = dict(screen=1.0, chroma=1.0, flick=1.0, trail=1.0, trail_age1_6=1.0)
    data = {"reference_offsets": [0, 1009, 2027]}
    for k, n in (("shared", 8), ("local", 10)):
        data[k] = dict(
            clips=list(range(n)),
            frames=n * 7,
            methods={key: sample.copy() for key in ("candidate", "raw", "sade")},
        )
    v = verdict(train, data)
    assert v["exam_pass"] and v["accept"] == v["training_pass"]
    data["shared"]["methods"]["candidate"]["flick"] += 1e-10
    assert not verdict(train, data)["accept"] and not verdict(train, data)["exam_pass"]
