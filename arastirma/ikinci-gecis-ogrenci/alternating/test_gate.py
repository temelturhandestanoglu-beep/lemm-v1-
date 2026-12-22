"""Tests do not read a benchmark, checkpoint or local capture."""

import numpy as np
import pytest
from .input_gate import gate, combine, Motion, captures, K
from .shared_inputs import history, reference
from .gate_score import cross, seam, measure, regions
from .gate_reveal import labels


def toy(n=7):
    x = np.full((n, 10, 16, 3), 0.25, "f")
    f = Motion(x, np.zeros(x.shape[:-1] + (2,), "f"))
    f.events[1, :, 3] = True
    return f


@pytest.mark.parametrize("width", [0, 4, 8])
def test_core_ramp_and_bounds(width):
    mask = np.zeros((4, 22), bool)
    mask[:, 10] = True
    g = gate(mask, width)
    assert not g[:, 10].any()
    assert (g[:, 10 + max(width, 1) :] == 1).all()
    assert (np.diff(g[:, 10:]) >= 0).all()
    if width:
        assert (g[:, 10 + width // 2] == 0.5).all()
    assert (gate(mask & False, width) == 1).all()
    assert (gate(mask | True, width) == 0).all()


def test_seed_reset_and_real_measurements():
    f = toy()
    calls = []

    def nr(x, h, seed):
        calls.append((x, h, seed))
        return x + 0.1

    out = captures(nr, f, f.x[0] + 0.1, f.x[0] + 0.2, False, widths=())
    assert [c[-1] for c in calls] == [1, 1, 2, 2, 3, 3]
    np.testing.assert_allclose(calls[0][1], 0.45)
    np.testing.assert_allclose(calls[1][1], 0.35)
    for t in range(2, len(calls)):
        np.testing.assert_allclose(calls[t][1], calls[t - 2][0] + 0.1)
    np.testing.assert_allclose(out[-1], 0.1, atol=1e-6)
    calls.clear()
    reference(nr, f.x, f.field, 1009)
    assert [s for a, b, s in calls] == np.repeat(1009 + np.arange(len(f.x)), 2).tolist()
    assert calls[0][1] is calls[1][1] is None


@pytest.mark.parametrize("substitute", [False, True])
def test_input_and_history_are_independent(substitute):
    f = toy(3)
    f.events[2, 1, 2] = True
    called = []

    def nr(x, h, seed):
        called.append((x, h, seed))
        return x + 0.03

    prev = f.x[0] + 0.1
    last = f.x[0] + 0.2
    ms = captures(nr, f, prev, last, substitute, widths=(0,))
    assert len(called) == 3
    raw, hard, even = called
    assert raw[0][0, 3, 0] == pytest.approx(0.35)
    assert hard[0][0, 3, 0] == pytest.approx(0.25)
    assert hard[0][0, 8, 0] == pytest.approx(0.35)
    assert hard[1][0, 3, 0] == pytest.approx(0.25 if substitute else 0.45)
    assert even[1][1, 2, 0] == pytest.approx(0.25 if substitute else 0.35)
    assert np.array_equal(ms[-1][2], ms[0][2])


def test_type_lives_until_next_healthy_b():
    f = toy()
    m = np.full_like(f.x, 0.08)
    m[1] = 0.02
    m[3] = 0.05
    m[4] = 0.07
    y, missing, weight = combine(f, m, 0, True)
    assert not weight[::2].any()
    assert weight[1, 0, 3, 0] == 0 and weight[1, 0, 2, 0] == 1
    # Event B slot is now A. Next slot measures A anew. Never carry A as B.
    np.testing.assert_allclose(missing[1, 0, 3], K * 0.02, rtol=1e-6)
    np.testing.assert_allclose(missing[2, 0, 3], K * 0.08, rtol=1e-6)
    np.testing.assert_allclose(missing[3, 0, 3], 0.08)
    np.testing.assert_allclose(missing[4, 0, 3], 0.05)
    np.testing.assert_allclose(y[1, 0, 3], 0.25 + (1 + K) * 0.02)
    np.testing.assert_allclose(missing[2, 0, 2], 0.02)
    _, plain, _ = combine(f, m, 0, False)
    np.testing.assert_allclose(plain[1, 0, 3], 0.08)
    np.testing.assert_allclose(plain[2, 0, 3], 0.02)
    # No future feedback.
    m[4:] = 0.43
    np.testing.assert_array_equal(combine(f, m, 0, True)[0][:4], y[:4])


def test_shift_and_bilinear_premultiplication():
    f = toy()
    m = np.full_like(f.x, 0.04)
    m[1, :, 3] = 0.12
    f.field[2, ..., 0] = 0.5
    _, missing, _ = combine(f, m, 0, True)
    np.testing.assert_allclose(missing[2, 0, 3], 0.5 * (0.04 + K * 0.04), atol=1e-6)
    f.field[2, ..., 0] = 2
    assert not f.move(m[1], 2)[:, -2:].any()


def test_cross_signed_seam_and_history():
    d = {}
    e = np.zeros((4, 6, 3), "f")
    e[:, :3] = 2
    cross(d, "n", (e, -e))
    assert d["n"] == [-144.0, 72]
    seam(d, (e, e), e[..., 0] > 0, np.ones((4, 6), bool))
    assert d["seam"] == [48.0, 12]
    m = np.full((4, 6, 2), 0.3, "f")
    np.testing.assert_allclose(history(e * 0 + 0.4, m), 0.4, atol=2e-6)


def test_reveal_and_parity():
    f = toy()
    fg = np.zeros_like(f.events)
    fg[2, :, 2:4] = True
    age = labels(f, fg)
    assert np.array_equal(age[3:6, 0, 3], [1, 2, 3])
    assert not age[:3].any()
    # Synthetic +/-2 code error gives a squared flicker proxy of 4.
    y = f.x + np.where(np.arange(len(f.x)) % 2, -2, 2)[:, None, None, None] / 255.0
    ref = [(f.x, f.x)] * 3
    reg = (np.zeros_like(f.events), f.events, f.events)
    d, frames = measure(f, y, None, ref, reg)
    for k in ("screen", "flick", "flick_stable"):
        assert d[k][0] / d[k][1] == pytest.approx(4)
    assert len(frames) == len(f.x) - 3
