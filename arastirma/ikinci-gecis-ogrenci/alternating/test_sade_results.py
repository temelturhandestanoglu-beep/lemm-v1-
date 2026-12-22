"""Audit scalar records without model weights, image inputs or a second inference."""

from pathlib import Path
import json
import math
import pytest

BASE = Path(__file__).parent


def load(k):
    return json.loads((BASE / (k + ".json")).read_text())


@pytest.mark.parametrize("tag", ["motion", "step"])
def test_same_points_and_pooled_ratios(tag):
    a = load("age_" + tag)
    scenes = load("age_" + tag + "_scenes")
    decision = load("age_decision")
    assert set(scenes) == set(str(k) for k in range(8))
    assert decision["train"] == list(range(8))
    count = sum(decision[tag + "_counts"].values())
    for i in range(12):
        for role in a:
            items = [row[role][i] for row in scenes.values()]
            pooled = a[role]["ages"][i]
            n = sum(r["pixels"] for r in items)
            assert pooled["pixels"] == n
            assert pooled["cross"] == pytest.approx(
                sum(r["cross"] * r["pixels"] for r in items) / n, abs=1.1e-7
            )
        for p in ["A", "B"]:
            row = [a[p + "_" + s]["ages"][i] for s in ("fresh", "held", "all")]
            assert row[0]["pixels"] + row[1]["pixels"] == row[2]["pixels"] == count
            if tag == "step":
                assert 2 * row[0]["pixels"] == count
        assert a["B_fresh"]["ages"][i]["pixels"] == a["clean_B"]["ages"][i]["pixels"]


def test_decision_thresholds():
    d = load("age_decision")["validation"]
    assert not d["freeze"] and "gains" not in d
    assert len(d["folds"]) == 8
    for metric in ("fresh", "held", "screen", "chroma", "flick"):
        n = sum(
            row["age"][metric] < min(row["constant"][metric], row["identity"][metric])
            for row in d["folds"].values()
        )
        assert n == d["wins_vs_both"][metric]
    assert d["checks"]["both_roles"] == (
        min(d["wins_vs_both"][k] for k in ("fresh", "held")) >= 6
    )


@pytest.mark.parametrize(
    "group,n", [("shared", 8), ("local", 10), ("s0", 4), ("test_27", 1)]
)
def test_sade_support_and_summary(group, n):
    z = load("sade_summary")
    assert z["reference_offsets"] == [0, 1009, 2027]
    g = z[group]
    clips = load("sade_clips")
    assert len(g["clips"]) == n and g["frames"] == 7 * n
    assert set(g["methods"]) == {"sade", "raw", "type4", "gain57", "extrap"}
    for method, vals in g["methods"].items():
        assert all(math.isfinite(v) for v in vals.values() if v is not None)
        for metric in [
            "screen",
            "new",
            "age1",
            "age4_6",
            "age1_6",
            "seam",
            "spot",
            "flick_recent",
        ]:
            count = sum(clips[s]["samples"].get(metric, 0) for s in g["clips"])
            assert count == g["samples"][metric] > 0
            total = sum(
                clips[s]["samples"].get(metric, 0)
                * clips[s]["methods"][method].get(metric, 0)
                for s in g["clips"]
            )
            assert total / count == pytest.approx(vals[metric], abs=1.1e-7)
        for start in [1, 4]:
            keys = ["age" + str(i) for i in range(start, 7)]
            total = sum(g["samples"][k] * vals[k] for k in keys)
            assert total / g["samples"][f"age{start}_6"] == pytest.approx(
                vals[f"age{start}_6"], abs=1.1e-7
            )


def test_frozen_controls_and_geometry_match_prior_experiment():
    s = load("sade_summary")
    prev = load("gate_summary")
    reveal = load("gate_reveal")
    for group in ["shared", "local"]:
        for k in ["type4", "raw", "extrap", "gain57"]:
            m = s[group]["methods"][k]
            for field in [
                "screen",
                "new",
                "seam",
                "spot",
                "chroma_new",
                "flick_recent",
                "frame_dB",
            ]:
                assert m[field] == pytest.approx(
                    prev[group]["methods"][k][field], abs=1e-6
                )
            if group == "shared":
                for age in ["age1", "age2", "age3"]:
                    assert m[age] == pytest.approx(reveal["methods"][k][age], abs=1e-6)
            else:
                assert m["trail"] == pytest.approx(
                    prev[group]["methods"][k]["trail"], abs=1e-6
                )
    assert s["test_27"]["methods"]["type4"]["chroma_new"] == pytest.approx(
        811.28, abs=0.01
    )
