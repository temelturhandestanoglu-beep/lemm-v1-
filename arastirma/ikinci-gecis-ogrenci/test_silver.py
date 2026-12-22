"""Sanity checks for the pre-test freeze. Uses only generated inputs."""

import hashlib
from pathlib import Path
import numpy as np
import pytest

from apply import KEYS, infer
from gain import glsl
from score import candidates, evaluate, silver_arms
from shader import shader
from student import load
from train_large import check_row, SILVER_SHA
from weights import SHA

ROOT = Path(__file__).parent / "large"


def test_frozen_files():
    protocol = load(ROOT / "protocol.json")
    assert protocol["teacher_sha"] == SILVER_SHA != SHA
    for filename, digest in protocol["artifacts_sha256"].items():
        assert hashlib.sha256((ROOT / filename).read_bytes()).hexdigest() == digest
    assert len(protocol["artifacts_sha256"]) == 9
    assert load(ROOT / "model.json") == load(ROOT / "m15x16.json")
    assert shader(load(ROOT / "model.json")) == (ROOT / "student.comp").read_text()
    assert glsl(load(ROOT / "gain.json")) == (ROOT / "gain.comp").read_text()
    assert glsl(load(ROOT / "fit.json")["scalar"]) == (ROOT / "scalar.comp").read_text()
    d = protocol["triplets_sha256"]
    assert set(d) == {"train", "valid"}
    assert len(d["train"]) == 40 and len(d["valid"]) == 4
    assert {k.rsplit("_", 1)[0] for k in d["train"]} == {
        "coffee",
        "brick",
        "camera",
        "grass",
        "gravel",
        "motorcycle_left",
        "immunohistochemistry",
        "page",
        "disks",
    }
    assert {k.rsplit("_", 1)[0] for k in d["valid"]} == {"chelsea", "coins"}


def test_wrong_teacher_or_pixels_rejected(tmp_path):
    src = np.ones((1, 4, 4, 3), dtype="f")
    path = tmp_path / "coffee_0.npz"
    for sha, im, key in [
        (SHA, src, "coffee_0"),
        (SILVER_SHA, src * 0, "coffee_0"),
        (SILVER_SHA, src, "other"),
    ]:
        np.savez(path, src=im, p1=src, p2=src, teacher_sha=sha, key=key)
        with pytest.raises(ValueError):
            check_row(path, "coffee_0", src)


def test_silver_predictors_read_no_reference(tmp_path):
    rng = np.random.default_rng(77)
    a, b = [rng.random((2, 13, 22, 3), dtype="f") for _ in range(2)]
    src = tmp_path / "in.npz"
    arms = candidates(ROOT)
    outputs = []
    for i in [0, 1]:
        path = tmp_path / f"out{i}.npz"
        np.savez(src, src=a, p1=b, p2=np.full_like(a, i))
        infer(src, path, silver=True)
        with np.load(path, allow_pickle=False) as f:
            outputs.append(dict(f))
    all_out = tmp_path / "all.npz"
    infer(src, all_out, silver=True, all_models=True)
    with np.load(all_out, allow_pickle=False) as f:
        assert set(f.files) == set(arms)
        for key in KEYS:
            np.testing.assert_array_equal(outputs[0][key], f[key])
    for key in KEYS:
        np.testing.assert_array_equal(outputs[0][key], outputs[1][key])
        np.testing.assert_array_equal(outputs[0][key][0], arms[key](a[0], b[0]))
        np.testing.assert_array_equal(arms[key](a[0], a[0]), a[0])
        if key != "double_delta":
            assert not np.array_equal(outputs[0][key][0], candidates()[key](a[0], b[0]))
    for key in ("student", "adaptive", "scalar", "m15x16", "m15x32"):
        np.testing.assert_array_equal(
            silver_arms()["small_" + key](a[0], b[0]), candidates()[key](a[0], b[0])
        )


def test_block_tone_accounting():
    x = np.zeros((1, 16, 32, 3), dtype="f")
    y = x + 0.5
    pred = y.copy()
    pred[:, :, :16] += 0.1
    pred[:, :, 16:] -= 0.1
    _, q = evaluate(x, pred, y, arms={"one": lambda a, b: b})
    r = q["one"]
    assert r["psnr_db"] == pytest.approx(20)
    assert r["mse_frame_mean"] < 1e-9
    assert r["mse_16_mean"] == pytest.approx(r["mse"])
    pred[:, :, ::2] += 0.02
    pred[:, :, 1::2] -= 0.02
    _, q = evaluate(x, pred, y, arms={"one": lambda a, b: b})
    assert q["one"]["mse_16_mean"] < q["one"]["mse"]


def test_summary_matches_per_case_results():
    from summarize_large import combine

    report = combine(ROOT)
    assert report == load(ROOT / "summary.json")
    for panel, n in (
        ("stills320", 8),
        ("screens_subset320", 4),
        ("extra320", 4),
        ("extra640", 4),
    ):
        for row in report[panel].values():
            assert row["case_count"] == n
            assert 0 <= row["frame_mean_share"] <= row["tile16_mean_share"] <= 1
            assert row["pooled_psnr_db"] <= row["mean_image_psnr_db"] + 1e-9
