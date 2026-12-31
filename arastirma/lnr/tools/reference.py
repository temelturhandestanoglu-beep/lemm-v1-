"""Read-only LNR-R1 capture validator. External reference stays in the evaluator."""

import hashlib
import json
from pathlib import Path

import numpy as np
from .metrics import _appearance, _check, _detail, _luma, _mean


def _require(condition, label):
    if not condition:
        raise ValueError("LNR-R1: " + label)


def _json(path):
    _require(path.is_file() and not path.is_symlink(), path.name)
    data = json.loads(path.read_text(encoding="utf8"))
    json.dumps(data, allow_nan=False)
    return data


def _telemetry(log, pair, rgb_hash):
    _require(log["pair"] == pair and log["rgb_sha256"] == rgb_hash, "stream identity")
    rows = log["rows"]
    _require(log["session"] and len(rows) == pair["frames"], "session length")
    signature = []
    age = 0
    last = -1
    for i, row in enumerate(rows):
        phase = row["phase"]
        _require(row["id"] == pair["first_id"] + i and row["time_us"] > last, "frame order")
        _require((i == 0) == (phase == "startup"), "start")
        _require(phase in ("startup", "reset", "warmup", "skipped", "steady"), "phase")
        _require(
            row["info_size"] >= 376 and isinstance(row["depth_path"], int),
            "invalid depth_path / frame_calls ABI",
        )
        _require(
            row["optimized"] == 1 and row["aco"] is True and row["fallback"] is False,
            "effective optimization",
        )
        _require(
            (phase == "skipped" and row["frame_calls"] == 0)
            or (phase != "skipped" and row["frame_calls"] > 0),
            "network calls",
        )
        if phase in ("startup", "reset", "skipped"):
            age = 0
            _require(row["history"] is False, "unexpected history")
        if phase == "steady":
            _require(
                row["pass_path"] == 7 and age >= pair["warmup"] and row["history"] is True,
                "active Sade path",
            )
        signature.append(
            (
                row["time_us"],
                phase,
                row["depth_path"],
                row["frame_calls"],
                row["history"],
                row["pass_path"],
            )
        )
        age += int(phase != "skipped")
        last = row["time_us"]
    return signature


def _load(path):
    meta = _json(path / "capture.json")
    _require(
        meta["format"] == "LNR-R1"
        and meta["authorized"] is True
        and meta["provenance"]
        and meta["mask_source"],
        "provenance",
    )
    pair = meta["pair"]
    _require(
        pair["color"] == "linear709-full"
        and pair["fg"] is False
        and pair["stage"] in ("pre_sr", "post_sr")
        and isinstance(pair["hud_included"], bool),
        "processing stage",
    )
    _require(
        pair["scene"]
        and pair["warmup"] >= 1
        and len(pair["model_size"]) == 2
        and min(pair["model_size"]) > 0,
        "scene geometry",
    )
    fixed = dict(
        family="CC_SILVER_AARDWOLD_OPTIMIZED",
        optimized_layers=0,
        reno_passes_mode=1,
        reno_fast_method=4,
        reno_fast_interleaved_passes=2,
        reno_fast_interleaved_preset=2,
        reno_fast_sade=3,
        power=2.0,
        profile="Original",
    )
    settings = pair["settings"]
    for k, v in fixed.items():
        _require(settings[k] == v and not isinstance(settings[k], bool), k)
    for k in "tone person skin exposure sharpness protection boiling filter503 frame_reuse scale other".split():
        _require(settings[k] is not None, k)
    hashes = meta["sha256"]
    _require(hashes["x.npy"] == pair["x_sha256"], "input")
    names = ["x", "r", "repeat", "mv", "valid", "hud", "skin"]
    for name in [k + ".npy" for k in names] + ["r.json", "repeat.json"]:
        file = path / name
        _require(file.is_file() and not file.is_symlink(), name)
        with file.open("rb") as fp:
            _require(hashlib.file_digest(fp, "sha256").hexdigest() == hashes[name], name)
    logs = [_json(path / (k + ".json")) for k in ("r", "repeat")]
    _require(logs[0]["session"] != logs[1]["session"], "not a repeat")
    timeline = _telemetry(logs[0], pair, hashes["r.npy"])
    _require(timeline == _telemetry(logs[1], pair, hashes["repeat.npy"]), "unmatched timeline")
    phases = [t[1] for t in timeline]
    _require("steady" in phases, "no steady frames")
    shape = (pair["frames"], pair["height"], pair["width"])
    _require(min(shape) > 0, "empty")
    arrays = {}
    for name in names:
        a = np.load(path / (name + ".npy"), mmap_mode="r", allow_pickle=False)
        ext = (3,) if name in ("x", "r", "repeat") else (2,) if name == "mv" else ()
        _require(a.shape == shape + ext and a.dtype == np.float32, name + " layout")
        for frame in a:
            if ext == (3,):
                _check(frame, shape[1:] + ext)
            elif ext:
                _require(np.isfinite(frame).all(), "flow")
            else:
                _require(((frame == 0) | (frame == 1)).all(), "binary mask")
        arrays[name] = a
    _require(pair["hud_included"] or not arrays["hud"].any(), "HUD")
    return arrays, phases


def compare(path: Path, y):
    """Invoke y({'x': linear RGB, 'cut': resets}) only after validating both logs."""
    try:
        d, phases = _load(Path(path))
    except (OSError, KeyError, TypeError, IndexError, AttributeError) as e:
        raise ValueError(f"LNR-R1: incomplete capture ({e})") from e
    x = d["x"]
    cut = np.array(
        [
            p in ("startup", "reset", "skipped") or phases[i - 1] == "skipped"
            for i, p in enumerate(phases)
        ],
        dtype="f",
    )
    out = y(dict(x=x, cut=cut)) if callable(y) else y
    _require(out.shape == x.shape, "output shape")
    row = dict(frames=len(x), valid_pixels=0)
    for p in ("startup", "warmup", "reset", "skipped", "steady"):
        row[p] = phases.count(p)

    # Limit temporary feature maps to a single full-resolution frame.
    parts = []
    for i, phase in enumerate(phases):
        _check(out[i], x.shape[1:])
        if phase != "steady":
            continue
        k = slice(i, i + 1)
        active = (d["valid"][k] == 1) & (d["hud"][k] == 0)
        row["valid_pixels"] += int(active.sum())
        moving = (d["mv"][k] ** 2).sum(-1) > 0.05**2
        groups = dict(static=active & ~moving, moving=active & moving)
        ref = d["r"][k]
        target_lum = _luma(ref)
        base = _detail(_luma(x[k]))
        part = {}
        for name, stream in (("r", out[k]), ("repeat", d["repeat"][k])):
            lum = _luma(stream)
            _appearance(part, name, x[k], stream, ref, groups, _detail(lum), base)
            skin = active & (d["skin"][k] == 1)
            black = active & (target_lum < 0.05)
            part[name + "_skin_n"] = int(skin.sum())
            part[name + "_black_n"] = int(black.sum())
            part[name + "_skin"] = _mean(
                np.abs((stream[skin] - lum[skin, None]) - (ref[skin] - target_lum[skin, None]))
            )
            part[name + "_black"] = _mean(np.abs(lum[black] - target_lum[black]))
        parts.append(part)
    _require(row["valid_pixels"], "no valid reference pixels")
    _combine(row, parts, int(np.prod(x.shape[:-1])))
    return row


def _combine(row, parts, pixels):
    # Sum sufficient statistics before forming ratios. Averaging per-frame
    # cosines/gains would bias the result toward frames with weak effects.
    for k in parts[0]:
        if k.endswith(("_n", "_target_norm2")):
            row[k] = sum(a[k] for a in parts)
    for k in parts[0]:
        if k in row or k.endswith(("_gain", "_energy", "_cos", "_orthogonal")):
            continue
        if k.endswith("_coverage"):
            row[k] = row[k.removesuffix("_coverage") + "_n"] / pixels
            continue
        denominator = "_".join(k.split("_")[:2])
        if k.endswith(("_shadow", "_protect")):
            denominator += "_" + k.split("_")[-1]
        n = denominator + "_n"
        row[k] = sum(a[k] * a[n] for a in parts if a[n]) / row[n] if row[n] else None
    for p in ("r_static", "r_moving", "repeat_static", "repeat_moving"):
        norm = p + "_target_norm2"
        v = row[norm]
        u, w = [sum(a[norm] * a[p + k] for a in parts if a[norm]) for k in ("_energy", "_gain")]
        row[p + "_gain"] = w / v if v else None
        row[p + "_energy"] = u / v if v else None
        row[p + "_cos"] = w / (u * v) ** 0.5 if u * v else None
        n = row[p + "_effect_n"]
        row[p + "_orthogonal"] = (max(u - w * w / v, 0) / (3 * n)) ** 0.5 if n else None
