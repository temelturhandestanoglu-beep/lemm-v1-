"""Frozen arm checks. No private data needed."""

import hashlib
from pathlib import Path
import numpy as np
import pytest
from gain import glsl
from shader import shader
from score import candidates, evaluate
from student import load, predict

DIR = Path(__file__).parent


def test_frozen_sources():
    assert load(DIR / "fit.json")["chosen"] == "m6x12"
    assert (
        hashlib.sha256((DIR / "model.json").read_bytes()).hexdigest()
        == "9587911be67a0b887e4c21d2de8fe042b90e58f391462531b81a37dfaa546ccc"
    )
    assert (
        hashlib.sha256((DIR / "gain.json").read_bytes()).hexdigest()
        == "88cd9304d3d3e196b1d16e7ba5814a70cb4addac768e303337d66ed77fc113ab"
    )
    assert shader(load()) == (DIR / "student.comp").read_text()
    assert glsl(load(DIR / "gain.json")) == (DIR / "gain.comp").read_text()
    assert glsl(load(DIR / "fit.json")["scalar"]) == (DIR / "scalar.comp").read_text()


@pytest.mark.parametrize("shape", [(1, 1, 3), (1, 23, 3), (19, 1, 3), (15, 23, 3)])
def test_identity_and_range(shape):
    r = np.random.default_rng(217)
    a, b = r.random(shape, dtype="f"), r.random(shape, dtype="f")
    for key, fn in candidates().items():
        y = fn(a, b)
        assert y.shape == shape and np.isfinite(y).all()
        assert -1e-6 <= y.min() <= y.max() <= 1 + 1e-6
        if key not in ("edit2", "extrap2"):
            np.testing.assert_array_equal(fn(a, a), a)
            _ = fn(b, a)
            np.testing.assert_array_equal(fn(a, b), y)


def test_no_target_leakage():
    r = np.random.default_rng(48)
    a, b = r.random((2, 13, 21, 3), dtype="f"), r.random((2, 13, 21, 3), dtype="f")
    one, _ = evaluate(a, b, np.zeros_like(a))
    two, _ = evaluate(a, b, np.ones_like(a))
    for k in one:
        np.testing.assert_array_equal(one[k], two[k])


def test_no_spatial_or_state_dependency():
    a = np.zeros((29, 37, 3), "f")
    b = a.copy()
    b[0, 0] = 0.1
    for name in ("student", "scalar", "adaptive"):
        fn = candidates()[name]
        y = fn(a, b)
        np.testing.assert_array_equal(y[1:], a[1:])
        np.testing.assert_array_equal(y[:, 1:], a[:, 1:])
        assert y[0, 0].min() > 0


def test_reject_bad_inputs():
    a = np.zeros((12, 23, 3), "f")
    for bad in (a[:-1], a.astype("f8"), a + 2, a + np.nan, a + np.inf):
        with pytest.raises(ValueError):
            predict(a, bad, load())


def test_blind_import(tmp_path):
    from apply import infer, KEYS

    inputs = tmp_path / "in.npz"
    output = tmp_path / "pred.npz"
    r = np.random.default_rng(92)
    a = r.random((2, 7, 23, 3), dtype="f")
    b = r.random(a.shape, dtype="f")
    np.savez(inputs, src=a, p1=b)
    infer(inputs, output)
    with np.load(output, allow_pickle=False) as bundle:
        assert set(bundle.files) == set(KEYS)
        for k in KEYS:
            assert bundle[k].shape == a.shape
            np.testing.assert_array_equal(bundle[k][0], candidates()[k](a[0], b[0]))
    with pytest.raises(FileExistsError):
        infer(inputs, output)
