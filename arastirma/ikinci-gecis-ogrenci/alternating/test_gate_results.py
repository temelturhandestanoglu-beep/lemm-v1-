"""Audit the published scalar records without running or importing the teacher."""

from pathlib import Path
import json, math
import pytest

HERE = Path(__file__).resolve().parent


def load(name):
    return json.loads((HERE / (name + ".json")).read_text())


@pytest.mark.parametrize("group,size", [("local", 10), ("shared", 8)])
def test_rebuild_full_table(group, size):
    overview = load("gate_summary")
    summary = overview[group]
    frames = load("frames_" + group)
    results = load("gate_" + group)
    assert frames["first"] == 3 and len(results) == size
    assert summary["frames"] == size * 7 and overview["offsets"] == [0, 1009, 2027]
    assert set(results) == set(frames["results"]) == set(summary["clips"])
    keys = ("one", "double", "scalar", "gain57", "extrap", "raw")
    for j, k in enumerate(["frame_dB", "screen"]):
        for m in keys:
            all_scores = []
            for name, row in frames["results"].items():
                assert set(row) == set(keys)
                seq = [frame[j] for frame in row[m]]
                assert len(seq) == 7 and all(map(math.isfinite, seq))
                assert sum(seq) / 7 == pytest.approx(results[name][m][k], abs=1.1e-7)
                all_scores.extend(seq)
            assert sum(all_scores) / len(all_scores) == pytest.approx(
                summary["methods"][m][k], abs=1.1e-7
            )
        wins = [
            name
            for name, r in results.items()
            if all(
                (r["raw"][k] - r[m][k]) * (1 if j == 0 else -1) > 0 for m in keys[:-1]
            )
        ]
        assert wins == summary["raw_beats_all"][k]
    for tag in ["raw", "input0", "type0", "input4", "type4", "input8", "type8"]:
        for suffix in ("", "_H"):
            row = summary["methods"][tag + suffix]
            samples = row["samples"]
            assert (
                samples["A"] + samples["B"] + samples.get("mix", 0) == samples["screen"]
            )
            assert row["cross_dB"] == pytest.approx(
                10 * math.log10(65025 / row["screen"]), abs=1e-5
            )
            if tag.startswith("type"):
                paired = summary["methods"]["input" + tag[4:] + suffix]
                for field in (
                    "measure",
                    "A",
                    "B",
                    "carried",
                    "net_seam",
                    "net_spot",
                    "measure_new",
                    "in_err_new",
                ):
                    assert row[field] == paired[field]
                assert row["in_err_new"] == 0
    assert not any("486" in key for key in summary["methods"])
    assert (
        load("gate_follow")[group]["samples"]["edge_cross_over25"]
        == summary["methods"]["raw"]["samples"]["seam"]
    )


def test_ground_truth_and_published_sources():
    summary = load("gate_summary")
    assert summary["published"]["all10"]["raw"] == pytest.approx(42.07862857)
    assert summary["published"]["first6"]["raw"] == pytest.approx(41.64795238)
    assert len(summary["first6"]["clips"]) == 6
    assert summary["local"]["methods"]["raw"]["samples"]["trail"] == 57337
    geom = load("gate_reveal")
    assert set(geom["clips_total_detected"]) == set(summary["shared"]["clips"])
    assert (
        sum(v for v, n in geom["clips_total_detected"].values())
        == geom["age123_counts"][0]
    )
    assert all(0 <= n <= v for v, n in geom["clips_total_detected"].values())
    assert summary["local"]["methods"]["old_t"]["screen"] == pytest.approx(
        33.90, abs=0.01
    )
