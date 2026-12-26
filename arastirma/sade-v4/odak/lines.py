"""Replay Eksen line and neighbourhood tests for a display-only CPU batch."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import sys
from types import SimpleNamespace

sys.dont_write_bytecode = True
for key in ("OMP_NUM_THREADS", "MKL_NUM_THREADS", "OPENBLAS_NUM_THREADS"):
    os.environ[key] = "1"
import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
BASE = ROOT / "eksen"
sys.path[:0] = [str(BASE), str(ROOT / "omuz")]
import axis
import filament
import oblique

EPS = 1.e-10
CODES = ("raw", "fp16_rgb8")
REFS = ("hue", "empty")
SUITES = ("filament", "transverse", "oblique")


def provenance(candidate):
    files = [Path(__file__).resolve(), ROOT / "bagimsiz/directional.py", ROOT / "koruma/quiet/quiet.py",
             ROOT / "omuz/candidates.py", ROOT / "omuz/filament.py", ROOT / "omuz/transverse.py",
             BASE / "axis.py", BASE / "oblique.py", BASE / "terrain.py", BASE / "toneprobe.py"]
    files.extend(BASE / "evidence" / (k + ".json") for k in (*SUITES, "terrain", "joint", "fit"))
    paths = {str(p.relative_to(ROOT)): p for p in files}
    paths["candidate"] = candidate
    return {key: hashlib.sha256(path.read_bytes()).hexdigest() for key, path in paths.items()}


def reference(suite):
    return json.loads((BASE / "evidence" / (suite + ".json")).read_text())


def verify(values, record, expected, label):
    """Compare each original metric for both controls before any pooling."""
    indices = [record["names"].index(k) for k in ("V3", "shield")]
    for key, old in expected.items():
        got = values[key]
        if isinstance(old, list):
            got, old = got[:2], [old[i] for i in indices]
        np.testing.assert_allclose(got, old, atol=EPS, rtol=0., err_msg=f"{label}/{key}")


def severity(peak):
    """One row per comparison. Columns start with V3 and Shield."""
    stable = peak[:, :1] < EPS
    event = stable & (peak > 1. + EPS)
    shield = event[:, 1:2]
    count = event.sum(axis=0)
    magnitude = np.where(event, peak, 0.)
    mean = magnitude.sum(axis=0) / np.maximum(count, 1)
    return dict(n=len(peak), stable=int(stable.sum()), new_over1=count.tolist(),
                new_over2=(stable & (peak > 2. + EPS)).sum(axis=0).tolist(),
                new_peak=magnitude.max(axis=0).tolist(),
                new_mean=[float(x) if n else None for n, x in zip(count, mean)],
                introduced_vs_shield=(event & ~shield).sum(axis=0).tolist(),
                removed_vs_shield=(~event & shield).sum(axis=0).tolist())


def measured(z):
    # Keep the exact per-case scores. Save individual magnitudes only until aggregation.
    opponent = z[..., [0, 2]] - z[..., 1:2]
    peak = np.abs(np.diff(opponent, axis=0)).max(axis=-1)
    return filament.measures(z), peak.transpose(0, 2, 1).reshape(-1, z.shape[1])


def summary(rows):
    scores = [{c: {r: row[c][r][0] for r in REFS} for c in CODES} for row in rows]
    result = filament.summary(scores)
    for ref in REFS:
        levels = {code: np.concatenate([row[code][ref][1] for row in rows]) for code in CODES}
        for code, peak in levels.items():
            extra = severity(peak)
            assert extra["new_over1"] == result[code][ref]["new_over1"]
            result[code][ref].update(extra)
        # Hold the rounded mask fixed. Raw V3 can move even when rounded V3 is still.
        raw, rounded = levels["raw"], levels["fp16_rgb8"]
        event = (rounded[:, :1] < EPS) & (rounded > 1. + EPS)
        result["fp16_rgb8"][ref].update(
            raw_stable_at_new=(event & (raw[:, :1] < EPS)).sum(axis=0).tolist(),
            raw_over1_at_new=(event & (raw > 1. + EPS)).sum(axis=0).tolist(),
            raw_peak_at_new=np.where(event, raw, 0.).max(axis=0).tolist())
    return result


def lines(d):
    # Private instances let us retain individual steps without changing the original tests.
    f = filament.load(ROOT / "omuz/filament.py")
    h = filament.load(ROOT / "omuz/transverse.py")
    h.f = f
    f.check()
    assert np.all(h.LUMA[:, 0] == h.LUMA[:, 1]) and h.WHEN.min() >= 0 and h.WHEN.max() < h.T
    assert np.ptp(oblique.RGB @ np.array([2126, 7152, 722])) == 0
    f.measures = measured
    groups, regions = {}, {}
    pooled = {mode: [] for mode in f.MODE}
    for suite in SUITES:
        record = reference(suite)
        assert not record["smoke"] and record["ages"] == f.AGES.tolist()
        rows = {}
        for op in d.q.MODELS:
            for phase in (0, 1):
                if suite == "filament":
                    cases = f.cases(f.run(d, op, phase), op, phase)
                elif suite == "transverse":
                    cases = h.run(d, op, phase)
                else:
                    cases = oblique.run(d, f, op, phase)
                assert not rows.keys() & cases.keys()
                rows.update(cases)
        assert rows.keys() == record["cases"].keys()
        for key, row in rows.items():
            for code in CODES:
                for ref in REFS:
                    expected = record["cases"][key][code][ref]
                    verify(row[code][ref][0], record, expected, f"{suite}/{key}/{code}/{ref}")
        for mode in f.MODE:
            for region in ("inside", "edge"):
                tag = f"{mode}/{region}"
                subset = [row for k, row in rows.items() if k.startswith(tag + "/")]
                regions[f"{suite}/{tag}"] = summary(subset)
                pooled[mode].extend(subset)
        print(suite, len(rows), "V3/Shield cases verified", flush=True)
    for mode, rows in pooled.items():
        result = groups[mode] = summary(rows)
        assert result["n"] == 192
        for code in CODES:
            for ref, n in zip(REFS, (18432, 36864)):
                stats = result[code][ref]
                assert stats["n"] == n and stats["new_over1"][0] == 0
                print(mode, code, ref, "worse", stats["step_worse"], "new", stats["new_over1"],
                      "peak", np.round(stats["new_peak"], 4), flush=True)
    assert [groups["normal"]["fp16_rgb8"][r]["new_over1"][1] for r in REFS] == [196, 260]
    assert [groups["normal"]["fp16_rgb8"][r]["raw_over1_at_new"][1] for r in REFS] == [178, 248]
    return groups, regions


def neighbourhoods(d):
    record = reference("terrain")
    probe = filament.load(BASE / "terrain.py")
    probe.names = d.NAMES
    probe.axis = SimpleNamespace(batch=d.batch)
    models = [dict(probe.fields(d.q, op)) for op in d.q.MODELS]
    groups = {}
    assert all(m.keys() == record["groups"].keys() for m in models)
    for k in models[0]:
        z = np.stack([m[k] for m in models], axis=1)
        assert np.isfinite(z).all() and 0. <= z.min() <= z.max() <= 1.
        group = groups[k] = {}
        for code, x in zip(CODES, (255. * z, np.rint(z.astype(np.float16).astype(float) * 255.))):
            group[code] = {}
            for ref, diff in (("hue", x[1] - x[2]), ("empty", x[1:] - x[0])):
                row = group[code][ref] = probe.stats(diff)
                verify(row, record, record["groups"][k][code][ref], f"terrain/{k}/{code}/{ref}")
                peak = np.abs(diff[..., [0, 2]] - diff[..., 1:2]).max(axis=-1)
                extra = severity(peak.reshape(-1, len(d.NAMES)))
                for key in ("n", "stable", "new_over1"):
                    assert row[key] == extra[key]
                row.update(extra)
                rgb = np.abs(diff).max(axis=-1).reshape(-1, len(d.NAMES))
                row["rgb_changed"] = (rgb > EPS).sum(axis=0).tolist()
                assert row["n"] == (7008 if ref == "hue" else 14016)
    print("terrain 32/2 fp16_rgb8 empty", groups["32/2"]["fp16_rgb8"]["empty"]["new_over1"])
    return groups


def main():
    if not __debug__:
        raise RuntimeError("Assertions required")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--candidate", type=Path, default=HERE / "model.py")
    parser.add_argument("--out", type=Path, default=HERE / "evidence/lines.json")
    args = parser.parse_args()
    candidate = args.candidate.resolve()
    hashes = provenance(candidate)
    d = filament.load(ROOT / "bagimsiz/directional.py")
    d.q = d.load(ROOT / "koruma/quiet/quiet.py", "lines_quiet")
    model = d.load(candidate, "lines_candidate")

    def batch(t):
        # directional.evaluate also runs this with a dummy display to test independence.
        out = model.batch(t)
        assert isinstance(out, dict) and out and not ({"V3", "shield"} & out.keys())
        return {"shield": axis.batch(t)["shield"], **out}

    d.batch = batch
    groups, regions = lines(d)
    static = neighbourhoods(d)
    assert hashes == provenance(candidate), "Input changed during replay"
    result = dict(names=d.NAMES, groups=groups, regions=regions, terrain=static, sha256=hashes)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(result, allow_nan=False, separators=(",", ":")) + "\n")
    print(d.NAMES, args.out)


if __name__ == "__main__":
    main()
