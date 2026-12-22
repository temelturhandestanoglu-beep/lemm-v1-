"""Recheck the published scalar records without accessing test imagery or weights."""

from pathlib import Path
import json
import math
import pytest
from .color_verdict import verdict

BASE = Path(__file__).parent


def record(name):
    return json.loads((BASE / (name + ".json")).read_text())


def test_locked_decision():
    train = record("color_training")
    test = record("color_summary")
    result = record("color_verdict")
    audit = result.pop("audit")
    assert result == verdict(train, test)
    assert len(train["methods"]) == 14 and len(train["checks"]) == 8
    assert train["max_replay_drift"] <= 2e-6
    assert all(not v["pass_training"] for v in train["checks"].values())
    assert len(result["exam"]) == 8
    assert result["selected"] == "c_scale" and not result["accept"]
    assert audit["inputs_checked"] == 231 and audit["slots_checked"] == 420
    assert audit["max_abs_A_B_screen"] == [0, 0, 0]
    assert set(audit["clips"]) == set(record("color_clips")) | {
        "paired_20",
        "paired_21",
        "paired_24",
    }
    assert all(z["max_abs_A_B_screen"] == [0, 0, 0] for z in audit["clips"].values())


@pytest.mark.parametrize(
    "group,n", [("local", 10), ("shared", 8), ("test_27", 1), ("S1_satranc", 1)]
)
def test_pooled_scores(group, n):
    g = record("color_summary")[group]
    clips = record("color_clips")
    assert len(g["clips"]) == n and g["frames"] == 7 * n
    for key, count in g["samples"].items():
        assert count == sum(clips[s]["samples"].get(key, 0) for s in g["clips"]) > 0
        for method, metrics in g["methods"].items():
            score = (
                sum(
                    clips[s]["samples"].get(key, 0)
                    * clips[s]["methods"][method].get(key, 0)
                    for s in g["clips"]
                )
                / count
            )
            assert math.isfinite(score)
            assert score == pytest.approx(metrics[key], rel=1e-11, abs=1e-10)
    for kind, v in g["gates"].items():
        assert v["pixels"] == g["samples"]["screen" if kind == "all" else kind]
        assert 0 <= v["light_mean"] + v["reveal_mean"] <= 1.000001


def test_controls_and_support():
    clips = record("color_clips")
    previous = record("sade_clips")
    assert len(clips) == 18 and set(clips) == set(previous)
    assert {s for s, v in clips.items() if "trail" in v["samples"]} == {
        "test_20",
        "test_21",
        "test_24",
    }
    for name, d in clips.items():
        for method in ("sade", "raw"):
            for key, v in previous[name]["methods"][method].items():
                if v is not None:
                    assert d["methods"][method][key] == pytest.approx(v, abs=1e-6)
        if not name.startswith("test_"):
            assert "fast" not in d["gates"]
            continue
        n = d["samples"]
        assert n["new"] == n["exposed"] + n.get("fast", 0)
        for method, row in d["methods"].items():
            for suffix in ("", "chroma_"):
                full = row[suffix + "new"] * n["new"]
                parts = row[suffix + "exposed"] * n["exposed"] + row.get(
                    suffix + "fast", 0
                ) * n.get("fast", 0)
                assert full == pytest.approx(parts, rel=1e-6)
