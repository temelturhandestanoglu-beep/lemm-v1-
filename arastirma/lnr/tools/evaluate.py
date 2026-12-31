"""The evaluator alone opens T and the matched twins. Scene is the statistical unit."""

import json
import struct
import gzip

import numpy as np
from tools.common import read, save, digest, safe, sources
from tools.play import replay
from tools.metrics import edge, edge_score, score, visuals

TARGET = "Silver Optimized karşılaştırması bekliyor"
CANDIDATES = ("A1", "A2", "A3", "A4")
POLICIES = ("legacy", "estimated", "wrong", "reset", "noDepth", "noFlow", "noHUD", "auto", "shuffle")


def classic(x):
    p = np.pad(x, ((0, 0), (1, 1), (1, 1), (0, 0)), mode="edge")
    high = x - 0.25 * (p[:, 2:, 1:-1] + p[:, :-2, 1:-1] + p[:, 1:-1, 2:] + p[:, 1:-1, :-2])
    return (1.06 * x + 0.1 * high).clip(0, 1)


def identity(out):
    file = out / "identity.lnm"
    payload = bytes(316 * 4)
    check = 2166136261
    for b in payload:
        check = ((check ^ b) * 16777619) & 0xFFFFFFFF
    with safe(file).open("xb") as f:
        f.write(struct.pack("<4I", 0x314D4E4C, 1, 316, check) + payload)
    return file


def variants(folder, out):
    spec = {
        k: (folder / (k + ".lnm"), m, "full")
        for k, m in (("A1", 0), ("A2", 1), ("A4", 2), ("random", 0))
    }
    spec.update(
        A1legacy=(folder / "A1.lnm", 0, "legacy"),
        A3=(folder / "A2.lnm", 2, "full"),
        A2off=(folder / "A2.lnm", 0, "full"),
        A4off=(folder / "A4.lnm", 0, "full"),
        identity=(identity(out), 0, "full"),
    )
    for key in POLICIES:
        spec[key] = (folder / "A4.lnm", 2, key)
    return spec


def output(out, d, spec, name, twin=False, debug=False):
    x = d["bx" if twin else "x"]
    if name in ("raw", "classic"):
        return x.copy() if name == "raw" else classic(x)
    model, mode, policy = spec[name]
    return replay(out, model, d, mode, policy, twin, debug)


def summary(values):
    vals = {k: v for k, v in values.items() if v is not None}
    if not vals:
        return None
    a = np.array(list(vals.values()))
    s = dict(
        n=len(a),
        mean=float(a.mean()),
        median=float(np.median(a)),
        sd=float(a.std()),
        min=float(a.min()),
        max=float(a.max()),
        worst=max(vals, key=vals.get),
    )
    if len(a) >= 8:
        draws = np.random.default_rng(2027).choice(a, (4000, len(a))).mean(1)
        s["ci"] = np.percentile(draws, [2.5, 97.5]).tolist()
    return s


def choose(rows):
    means = {k: np.mean([v[k]["mae"] for v in rows.values()]) for k in CANDIDATES}
    ok = [k for k in CANDIDATES if all(v[k]["mae"] <= v["raw"]["mae"] + 0.001 for v in rows.values())]
    if not ok:
        return min(means, key=means.get), False
    minimum = min(means[k] for k in ok)
    return next(k for k in ok if means[k] <= minimum + 0.0001), True


def summarize(rows, selected):
    stats = {}
    first = next(iter(rows.values()))
    for name in first:
        stats[name] = {
            k: summary({s: v[name][k] for s, v in rows.items()})
            for k in first[name]
            if k != "R" and not k.endswith(("_n", "_coverage"))
        }
    decisions = {}
    for name in ("raw", "classic", "random"):
        paired = {
            s: v[name]["mae"] - v[selected]["mae"] for s, v in rows.items() if v["raw"]["mae_n"] >= 64
        }
        effect = summary(paired)
        decision = "BELİRSİZ"
        if effect and "ci" in effect:
            if effect["min"] < -0.001 or effect["ci"][1] <= 0.0001:
                decision = "KALDI"
            elif effect["ci"][0] > 0.0001:
                decision = "GEÇTİ"
        decisions[name] = {"delta": paired, "effect": effect, "status": decision}
    return dict(selected=selected, stats=stats, learning=decisions, R=TARGET)


def evalset(out, files, folder, selected=None):
    spec = variants(folder, out)
    names = ["raw", "classic", *spec]
    rows = {}
    for file in files:
        print(file.stem, flush=True)
        with np.load(file) as f:
            d = dict(f)
        rows[file.stem] = {}
        for name in names:
            y = output(out, d, spec, name)
            by = output(out, d, spec, name, True)
            if name == "identity" and (not np.array_equal(y, d["x"]) or not np.array_equal(by, d["bx"])):
                raise ArithmeticError("identity control")
            metrics = score(d, y, by)
            metrics["R"] = TARGET
            rows[file.stem][name] = metrics
        save(out / "partial.json", rows)
    if selected is None:
        selected, eligible = choose(rows)
        save(out / "choice.json", dict(selected=selected, eligible=eligible))
    result = summarize(rows, selected)
    order = sorted(rows, key=lambda s: rows[s][selected]["mae"])
    result["visuals"] = {"best": order[0], "median": order[len(order) // 2], "worst": order[-1]}
    for rank, stem in result["visuals"].items():
        d = dict(np.load(files[0].parent / (stem + ".npz")))
        debug = output(out, d, spec, selected, debug=True)
        visuals(out / rank, d, debug[:, 0])
        np.savez_compressed(out / (rank + "-stages.npz"), x=d["x"], debug=debug)
    e = edge()
    stages = {}
    for name in names:
        if name in ("raw", "classic"):
            stages[name] = {"Y": edge_score(e, output(out, e, spec, name))}
        else:
            v = output(out, e, spec, name, debug=True)
            stages[name] = {
                k: edge_score(e, img)
                for k, img in (
                    ("spatial", (e["x"] + v[:, 1]).clip(0, 1)),
                    ("composite", (e["x"] + v[:, 4]).clip(0, 1)),
                    ("Y", v[:, 0]),
                )
            }
    save(out / "edges.json", stages)
    save(out / "summary.json", result)
    with gzip.GzipFile(str(out / "rows.json.gz"), "xb", mtime=0) as g:
        g.write(json.dumps(rows, allow_nan=False, ensure_ascii=False, separators=(",", ":")).encode())
    return result


def lock(dev, folder):
    choice = read(dev / "choice.json")
    hashes = {p.name: digest(p) for p in sorted(folder.glob("*.lnm"))}
    return dict(
        **choice,
        development=read(dev / "run.json")["id"],
        code=sources(),
        weights=hashes,
        color="linear709",
        version="ortho-1",
    )


def verify_lock(lockfile, folder):
    frozen = read(lockfile)
    actual = {p.name: digest(p) for p in sorted(folder.glob("*.lnm"))}
    if frozen["code"] != sources() or frozen["weights"] != actual:
        raise ValueError("exam lock mismatch")
    return frozen
