"""Synthetic triplets only. No benchmark images needed."""

import json
import math
import numpy as np
import pytest
import suite


def save(folder, name, target):
    np.savez(
        folder / (name + ".npz"),
        src=np.zeros_like(target),
        p1=np.zeros_like(target),
        p2=target,
    )


@pytest.fixture
def zeros(tmp_path):
    for name in suite.SOURCES:
        save(tmp_path, name, np.zeros((1, 1, 3), "f"))
    return tmp_path


def test_pooled_rgb(zeros, monkeypatch):
    x = np.zeros((2, 1, 1, 3), "f")
    x[0, 0, 0] = [2, 2, 2]
    x[1, 0, 0] = [0, 4, 4]
    save(zeros, "waw", x / 255)
    monkeypatch.setattr(suite, "candidates", lambda: {"new": lambda a, b: b})
    r = suite.evaluate(zeros, 2)
    json.dumps(r, allow_nan=False)
    assert r["sources"]["waw"]["new"]["fraction_gt"] == 0.5
    assert r["sources"]["chess"]["new"]["exact"]
    assert r["sources"]["chess"]["new"]["psnr_db"] is None
    assert r["triplet_sha256"]["waw"] != r["triplet_sha256"]["chess"]
    p = r["pooled"]["new"]
    assert p["pixels"] == 6 and p["fraction_gt"] == 1 / 6 and not p["exact"]
    assert p["mae"] == pytest.approx(14 / 18)
    assert p["psnr_db"] == pytest.approx(10 * math.log10(255**2 * 18 / 44))


def test_cli(zeros, monkeypatch, capsys):
    argv = ["suite.py", str(zeros)]
    monkeypatch.setattr("sys.argv", argv)
    with pytest.raises(SystemExit):
        suite.main()
    argv.extend(["--threshold", "2"])
    suite.main()
    r = json.loads(capsys.readouterr().out)
    assert set(r["pooled"]) == set(suite.candidates())
    assert set(r["sources"]) == set(suite.SOURCES)


def test_bad_inputs(zeros):
    for t in [np.nan, np.inf, -1, 256]:
        with pytest.raises(ValueError):
            suite.evaluate(zeros, t)
    f = zeros / "witcher3.npz"
    np.savez(zeros / "extra.npz", a=0)
    with pytest.raises(ValueError):
        suite.evaluate(zeros, 2)
    (zeros / "extra.npz").unlink()
    f.unlink()
    with pytest.raises(ValueError):
        suite.evaluate(zeros, 2)
    x = np.zeros((2, 1, 3), "f")
    for y in [x[None], x[:1], x[:0], x.astype("f8"), x + np.nan, x - 1, x + 2]:
        np.savez(f, src=x, p1=x, p2=y)
        with pytest.raises(ValueError):
            suite.evaluate(zeros, 2)


def test_bad_prediction(zeros, monkeypatch):
    for pred in [lambda a, b: b[None], lambda a, b: b + np.nan]:
        monkeypatch.setattr(suite, "candidates", lambda: {"bad": pred})
        with pytest.raises(ValueError):
            suite.evaluate(zeros, 2)
