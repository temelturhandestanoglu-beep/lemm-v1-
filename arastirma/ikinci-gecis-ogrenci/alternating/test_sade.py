"""Data-free tests of the clock, teacher boundary, surface support and decision."""

from types import SimpleNamespace
import numpy as np
import pytest
from .sade_run import stream, clean_odd, motion_train, step_train, backward
from .sade_eval import geometric_age, add_ranges
from .input_gate import Motion
from .sade_age import histories, stats, read, validation, L


def test_disjoint_and_cohort():
    with pytest.raises(ValueError):
        motion_train(20)
    with pytest.raises(ValueError):
        step_train(27, 3)
    c = motion_train(4)
    t, y, x = histories(c)
    assert t.shape[1] == 12 and np.all((t[:, 0] >= 3) & (t[:, 0] <= 9))
    assert c["exposed"][t[:, 0], y[:, 0], x[:, 0]].all()
    assert not c["fg"][t, y, x].any()
    colors = c["x"][t, y, x]
    assert np.all(colors == colors[:, :1])
    f = Motion(c["x"], local=c)
    field = backward(f, 3)
    b = c["path"][2, 0] - c["path"][3, 0]
    assert (field[~c["fg"][3]] == b).all()


def test_control_opposite_phases():
    a, b = [step_train(3, t) for t in [3, 4]]
    np.testing.assert_array_equal(a["x"][3:], b["x"][4:])
    np.testing.assert_array_equal(a["exposed"][3], b["exposed"][4])
    for q in (a, b):
        f = Motion(q["x"], local=q)
        age = geometric_age(f, q["fg"])
        assert (age == 1).sum() == (age == 6).sum() > 0
        assert (backward(f, 4) == 0).all()
        assert histories(q)[0].shape[1] == 12


def test_teacher_wrap_has_no_screen_feedback():
    c = step_train(0, 3)
    f = Motion(c["x"][:5], local=c)
    calls = []

    def net(x, h, seed):
        y = x + 0.001
        calls.append((x, h, seed, y))
        return y

    class Mock:
        def __init__(self):
            self.t = 0
            self.y = [None, None]

        def kare(self, x, mv, ag):
            for j in ([1, 2] if not self.t else [1 + self.t % 2]):
                self.y[j - 1] = ag(x, j) - x
            self.t += 1
            return x * 0

    y, a, b = map(np.stack, zip(*stream(SimpleNamespace(Sade=Mock), net, f)))
    assert [x[2] for x in calls] == [0, 0, 1, 1, 2, 2]
    assert calls[0][1] is calls[1][1] is None
    for j, k in [(2, 1), (3, 0), (4, 2), (5, 3)]:
        np.testing.assert_array_equal(calls[j][1], calls[k][3])
    assert not y.any() and abs(a - 0.001).max() < 1e-6 and abs(b - 0.001).max() < 1e-6
    calls.clear()
    z = clean_odd(net, c)
    assert np.all(z[2::2] == 0)
    assert [x[2] for x in calls[:8]] == [0, 0, 1, 1, 2, 2, 3, 3]
    np.testing.assert_array_equal(calls[3][0], calls[2][3])


def fixture_data():
    d = {}
    d["is_a"] = (np.indices((4, L)).sum(0) % 2) == 0
    d["x"] = np.full((4, L, 3), 100.0)
    d["A"] = np.ones_like(d["x"])
    d["B"] = np.ones_like(d["x"]) * 2
    d["clean"] = d["B"]
    for i in ["A", "B"]:
        d[i + "1"] = d[i].copy()
        d[i + "2"] = d[i].copy()
    d["pre"] = d["x"] + d["A"] + d["B"]
    return d


def test_count_target_and_fresh_support():
    d = fixture_data()
    q = np.arange(1, L + 1)[None, :, None]
    d["A1"] *= q
    d["A2"] *= q
    d["A"] *= np.ceil(q / 2)
    a = stats(d, "A_fresh")
    assert (a[:, 6] == 0).all()
    assert read(a[-1], True)["gain"] == 2.0
    assert read(a[-1], True)["cross"] == 36.0
    assert read(a[-1], True)["rms_ratio"] == 2.0
    np.testing.assert_allclose(stats(d, "A_all"), a + stats(d, "A_held"))
    np.testing.assert_allclose(
        stats(d, "B_all"), stats(d, "B_fresh") + stats(d, "B_held")
    )


def test_no_freeze_for_flat_or_inconsistent_response():
    data = {k: fixture_data() for k in range(8)}
    z = validation(data)
    assert not z["freeze"] and "gains" not in z
    assert z["wins_vs_both"]["held"] == 0
    for k, d in data.items():
        for m in ["A1", "A2", "B1", "B2"]:
            d[m] *= 2 if k < 4 else 0.5
    assert not validation(data)["freeze"]


def test_regular_age_only_response_generalises():
    data = {k: fixture_data() for k in range(8)}
    for d in data.values():
        for m in ["A1", "A2", "B1", "B2"]:
            d[m] *= np.where(np.arange(L) % 2, 0.5, 1.5)[None, :, None]
    z = validation(data)
    assert z["freeze"] and len(z["gains"]) == 2 and len(z["gains"][0]) == L
    assert z["pooled"]["age"]["screen"] == 0.0


def test_occlusion_support_and_signed_pool():
    x = np.zeros((10, 5, 5, 3), "f")
    m = np.zeros((10, 5, 5, 2), "f")
    fg = np.zeros_like(m[..., 0], bool)
    fg[:3, :, 1:3] = True
    fg[6:, :, 2] = True
    age = geometric_age(Motion(x, m), fg)
    np.testing.assert_array_equal(age[:, 2, 1], [0, 0, 0, 1, 2, 3, 4, 5, 6, 0])
    assert not age[6:, :, 2].any()
    d = {"age1": [1.0, 3], "age4": [-8.0, 6], "age6": [2.0, 3]}
    add_ranges(d)
    assert d["age1_6"] == [-5.0, 12] and d["age4_6"] == [-6.0, 9]
