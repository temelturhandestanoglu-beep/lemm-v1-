"""Public tests are independent of training images, private NPZ and NR weights."""

from pathlib import Path
import numpy as np
import pytest
from .capture import reference, alternate
from .metrics_roi import packed, region, readable, parity, trail, merge, db
from .scenes import TRAIN, VALID, TEST, scene, warp
from .score import base, load_models, predict
from .tahmin import tahmin


def test_private_train_split():
    assert set(TRAIN) == set(range(8))
    assert VALID == (11, 12) and not set(TRAIN + VALID) & set(TEST)
    c = scene(2, 64)
    assert not c["age"][:3].any()
    assert np.all((c["age"] == 1) == (c["fast"] | c["exposed"]))
    assert c["age"].max() == 6
    for t in range(1, len(c["x"])):
        revealed = c["exposed"][t]
        assert not c["fg"][t, revealed].any()
        assert (warp(c["fg"][t - 1, ..., None], c, t, t - 1)[..., 0][revealed]).all()


def test_one_call_own_history_b_and_clipping():
    c = scene(3, 64)
    c["x"][1] = 0.99
    calls = []

    def net(x, h, s):
        y = np.clip(x + 0.05 * (1 if s % 2 == 0 else -1), 0, 1)
        calls.append((x, h, s, y))
        return y

    m, other = alternate(net, c)
    assert len(calls) == len(c["x"])
    assert (calls[1][0] == 1).any()
    for t, (a, h, s, y) in enumerate(calls):
        assert s == t
        if t < 2:
            assert h is None
        else:
            np.testing.assert_array_equal(h, warp(calls[t - 2][-1], c, t, t - 2))
        x = c["x"][t]
        np.testing.assert_array_equal(a, x if t % 2 == 0 else (x + other[t]).clip(0, 1))
        np.testing.assert_array_equal(m[t], y - a)
        if t:
            np.testing.assert_array_equal(other[t], warp(m[t - 1], c, t, t - 1))
        else:
            assert not other[t].any()


def test_disjoint_seed_histories_and_pass_order():
    c = scene(0, 64)
    calls = []

    def net(x, h, s):
        calls.append((s, h))
        return ((x + 0.00002 * s) * 0.91).clip(0, 1)

    streams = []
    for offset in (0, 1009, 2027):
        calls.clear()
        a, b = reference(net, c, offset)
        assert len(calls) == 2 * len(c["x"])
        for t in range(len(a)):
            for j, arr in enumerate((a, b)):
                s, h = calls[2 * t + j]
                assert s == t + offset
                if t == 0:
                    assert h is None
                else:
                    np.testing.assert_array_equal(h, warp(arr[t - 1], c, t, t - 1))
        streams.append({r[0] for r in calls})
    assert len(set.union(*streams)) == 3 * len(c["x"])


def test_cross_is_signed_and_pooled():
    m = np.ones((1, 2, 2, 3), "f")
    mask = np.ones(m.shape[:3], bool)
    a = region(m, -m, None, mask)
    b = region(3 * m, m, None, mask)
    assert readable(a)["cross"] == -1 and db(-1) is None
    assert readable(merge([a, b]))["cross"] == 1
    assert readable(b)["detail_cross"] == 0 and readable(b)["chroma_cross"] == 0
    assert readable(packed(m, 3 * m, mask))["cross"] == 3
    # Equal offsets on both references leave 9 - 1 after symmetric perturbation.
    assert readable(packed(2 * m, 4 * m, mask))["cross"] == 8


def test_parity_amplitude_and_matched_trail():
    c = scene(3, 64)
    z = np.ones_like(c["x"])
    z[1::2] *= -1
    assert readable(parity(c, z, 4 * z))["cross"] == 4
    assert readable(parity(c, abs(z), abs(z)))["cross"] == 0
    assert readable(trail(c, [z, 2 * z], [z, 2 * z]))["cross"] == 0
    assert readable(trail(c, [z, z], [0 * z, 0 * z]))["cross"] == 1


@pytest.mark.parametrize("shape", [(3,), (0, 3), (11, 3), (5, 4, 3)])
def test_numpy_inference(shape):
    rng = np.random.default_rng(17)
    x = rng.random(shape, dtype="f")
    m = (rng.random(shape, dtype="f") - 0.5) * 0.3
    for key, j in (("A", 1), ("B", 2)):
        y = tahmin(x, m, j)
        assert y.shape == x.shape and y.dtype == np.float32
        assert np.isfinite(y).all() and (abs(y) <= 1).all()
        np.testing.assert_array_equal(y, tahmin(x, m, key))
        if x.size:
            np.testing.assert_allclose(
                y.reshape(-1, 3),
                tahmin(x.reshape(-1, 3), m.reshape(-1, 3), key),
                atol=2.0e-7,
            )


def test_bad_input_rejected():
    x = np.zeros((4, 3), "f")
    for arg in (True, 0, 3, "P1", None):
        with pytest.raises(ValueError):
            tahmin(x, x, arg)
    for a, b in (
        (x + 2, x),
        (x, x - 2),
        (x, np.full_like(x, np.nan)),
        (x.reshape(2, 6), x),
        (x.astype("u1"), x),
    ):
        with pytest.raises(ValueError):
            tahmin(a, b, 1)


def test_no_reference_or_future_leakage():
    c = scene(0, 64)
    c["m"], c["other"] = alternate(lambda x, h, s: (x * 0.94 + 0.02).clip(0, 1), c)
    k, models = load_models()
    roi = c["age"] > 0
    c["p1"] = c["x"].copy()
    results = {n: p for n, p, d in predict(c, roi, models) if n in models}
    # The method never reads the reference, not even on odd B frames.
    c["p1"] = np.zeros_like(c["p1"])
    for n, p, d in predict(c, roi, models):
        if n in results:
            np.testing.assert_array_equal(p, results[n])
            np.testing.assert_array_equal(p[~roi], base(c)[~roi])
        if n == k:
            for t in range(3, len(p)):
                a = roi[t]
                np.testing.assert_array_equal(
                    d[t, a], tahmin(c["x"][t, a], c["m"][t, a], 1 + t % 2)
                )


def test_phase_flip_same_source_residual():
    from .phase_probe import reversed_run, measure

    c = scene(6, 64)
    net = lambda x, h, s: np.minimum(x + 0.001, 1)
    a, b = alternate(net, c)
    u, v = reversed_run(net, c)
    # A reset with no earlier contribution starts from the current source.
    np.testing.assert_array_equal(a[0], u[0])
    np.testing.assert_array_equal(b[0], v[0])
    q = measure(dict(c, m=a, other=b), dict(c, m=u, other=v))
    assert all(
        np.isfinite(z["total"]) and z["total"] >= 0
        for arm in q.values()
        for z in arm.values()
    )


def test_signed_cross_matches_direct_formula():
    rng = np.random.default_rng(27)
    x, r1, r2 = rng.random((3, 4, 12, 9, 3), dtype="f")
    mask = rng.random(x.shape[:-1]) < 0.4
    e1, e2 = (x - r1) * 255, (x - r2) * 255
    d = readable(region(e1, e2, None, mask))
    expected = np.mean(((x.astype("f8") - r1) * (x.astype("f8") - r2))[mask]) * 255**2
    assert d["cross"] == pytest.approx(expected, rel=1e-6)
    assert d["A_cross"] == pytest.approx(
        (e1[::2][mask[::2]] * e2[::2][mask[::2]]).mean(), rel=1e-6
    )
    assert d["B_cross"] == pytest.approx(
        (e1[1::2][mask[1::2]] * e2[1::2][mask[1::2]]).mean(), rel=1e-6
    )


def test_no_technical_dependency_beyond_numpy():
    import ast

    body = ast.parse((Path(__file__).parent / "tahmin.py").read_text())
    libraries = [
        ast.unparse(a)
        for a in ast.walk(body)
        if isinstance(a, (ast.Import, ast.ImportFrom))
    ]
    assert libraries == ["import numpy as np"]


def test_oracle_decomposition_two_independent_targets():
    from .decompose import parts

    sh = (4, 3, 5, 3)
    x = np.full(sh, 0.25, dtype="f")
    c = {"x": x, "m": np.full_like(x, 0.125), "other": np.zeros_like(x)}
    for i in ("1", "2"):
        c["first" + i] = x + 0.125
        c["r" + i] = x + 0.1875
    a, ea = parts(c, 2, np.ones((3, 5), bool))
    b, eb = parts(c, 3, np.ones((3, 5), bool))
    assert a["measured"] == a["with_exact_missing"] == 0
    assert b["with_exact_missing"] == b["measured"] > 0
    np.testing.assert_allclose(ea["missing"], ea["complement"])
    np.testing.assert_allclose(eb["missing"] - eb["complement"], 0.0625)
