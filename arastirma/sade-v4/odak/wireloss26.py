"""Paired, post-hoc analysis of frozen Phaseveil RGB8 traces only."""
import argparse
import json
from pathlib import Path

import numpy as np
import phaseveilscore as S

P, R, require = S.P, S.R, S.require
SCORE = S.D/"evidence/phaseveil25_score.json"
PIN = "b4a2f8bbc2b08e92f81fc7adf534f1de0c48e7097ee2ac823e27c545952004a3"
OUT = S.D/"evidence/wireloss26.json"
TESTED = ("relay", "witness")
NAMES = ("V3", "bridge", *TESTED)
COMPARISONS = (("bridge", "V3"), ("relay", "V3"), ("witness", "V3"),
               ("relay", "bridge"), ("witness", "bridge"), ("witness", "relay"))


def footprints():
    """Offsets in the intersection of all 16x16 workgroup layouts, plus offline squares."""
    box = {(i, j) for i in range(-9, 10) for j in range(-9, 10)}
    square = lambda r: {p for p in box if max(map(abs, p)) <= r}
    plus = lambda r: {p for p in square(r) if 0 in p}
    diamond = lambda r: {p for p in box if sum(map(abs, p)) <= r}
    masks = dict(cross1=plus(1), diamond2=diamond(2), diamond4=diamond(4),
                 cross9=plus(9), shared=plus(9) | square(4))
    masks.update({f"square{r}": square(r) for r in range(1, 10)})
    return masks


def rgb(surface, event):
    tile = P.background(surface)[0]
    layers, centers = P.layers(event), P.centers(event)
    return np.stack([P._planes(tile, layers, centers, t, True)[0][:, :, :3]
                     for t in range(P.LENGTH)])


def selections(frames, xyz):
    """Observed aperture per age, never use the unoccluded control as event geometry."""
    x, y, t = xyz.T
    require(x.min() >= 9 and x.max() < frames.shape[2]-9 and
            y.min() >= 9 and y.max() < frames.shape[1]-9, "incomplete 19x19")
    age = t + np.arange(6)[:, None]
    center = frames[age, y, x].astype(np.int16)
    require((center == center[:1]).all(), "center not stable")
    fields = footprints()
    small = fields["shared"]
    patches = {}
    masks = {"all": np.ones(age.shape, bool), "slot0": age % 2 == 0, "slot1": age % 2 == 1}
    # Include both ends of the first movement in the indistinguishability test.
    samples = {}
    for r in range(10):
        view = np.zeros(age.shape, np.uint8) if r == 0 else patches[f"square{r-1}"].copy()
        for dx, dy in sorted(fields[f"square{max(1,r)}"]):
            if max(abs(dx), abs(dy)) != r:
                continue
            point = frames[age, y+dy, x+dx]
            d = np.abs(point-center).max(-1).astype(np.uint8)
            np.maximum(view, d, out=view)
            if (dx, dy) in small:
                samples[dx, dy] = point[:2]
                for name in ("cross1", "diamond2", "diamond4", "cross9", "shared"):
                    if (dx, dy) in fields[name]:
                        a = patches.setdefault(name, np.zeros_like(view))
                        np.maximum(a, d, out=a)
        patches[f"square{r}"] = view
    for name in fields:
        masks[name] = patches[name] == 0
    masks["square4_tol1"] = patches["square4"] <= 1
    require(not np.any(masks["shared"] & ~masks["square4"]), "not nested")
    return masks, samples


def split(delta):
    """Harm and gain before cancellation, in integer units."""
    return dict(n=delta.size, worse=int((delta > 0).sum()), better=int((delta < 0).sum()),
                harm=int(np.maximum(delta, 0).sum()), gain=int(np.maximum(-delta, 0).sum()),
                net=int(delta.sum()))


def contrast(a, b, subset):
    return {key: split(a[key][:, subset] - b[key][:, subset])
            for key in ("movement", "absolute", "chroma")}


def partition(xyz, samples, offsets):
    """Group by start time and exact two-frame RGB8 tuple, never hash-only equality."""
    buf = np.stack([samples[p] for p in sorted(offsets)], axis=-1)
    columns = buf.transpose(1, 0, 2, 3).reshape(len(xyz), -1)
    codes = np.column_stack((xyz[:, 2].astype(np.uint8), columns))
    rows = np.ascontiguousarray(codes).view(np.dtype((np.void, codes.shape[1]))).ravel()
    return np.unique(rows, return_inverse=True)[1].reshape(-1)


def ambiguity(ids, diff, xyz):
    """Minimum regret against an oracle for choosing one whole first step per class."""
    require(ids.shape == diff.shape == (len(xyz),), "class size")
    harm = np.zeros(ids.max()+1, np.int64)
    gain = np.zeros_like(harm)
    np.add.at(harm, ids, np.maximum(diff, 0))
    np.add.at(gain, ids, np.maximum(-diff, 0))
    mixed = (harm > 0) & (gain > 0)
    sample = None
    if mixed.any():
        i = np.argmax(np.minimum(harm, gain))
        sample = []
        for pick in (np.argmax, np.argmin):
            group = np.flatnonzero(ids == i)
            j = group[pick(diff[group])]
            sample.append(dict(xyt=xyz[j].tolist(), net=int(diff[j])))
    return dict(classes=len(harm), mixed=int(mixed.sum()), mixed_centers=int(mixed[ids].sum()),
                min_regret=int(np.minimum(harm, gain).sum()),
                gain_forfeit_if_no_harm=int(gain[mixed].sum()), sample=sample)


def interpolation(residual, delta, active):
    """Offline splice at each AGE, then recompute both endpoints of every transition."""
    chosen = np.where(active[..., None], delta, 0)
    e = residual + chosen
    return dict(movement=(np.diff(e, axis=0)**2).sum(2),
                absolute=abs(e).sum(2), chroma=(S.opponent(e)**2).sum(2))


def patch(geo, movement):
    centers, blocks = geo["box"][5]
    sums = movement[:, blocks].sum(2)
    require(len(centers) > 0, "no complete same-start 5x5 patch")
    xyz = geo["xyz"]
    starts = xyz[centers, 2]
    peak = int(sums.max())
    t = starts[(sums == peak).any(0)].min()
    i, j = np.unravel_index(((sums == peak) & (starts == t)).argmax(), sums.shape)
    return dict(**S.location(xyz, centers[j], int(i)+2), delta=peak)


def measure(raw, xyz, groups, masks, samples, saved, surface):
    geo = S.geometry(xyz)
    f = {name: S.fields(raw[name]) for name in NAMES}
    require(all(S.totals(a) == saved["scores"][k]["all"] for k, a in f.items()), "archived totals")
    b = raw["bridge"].astype(np.int32)
    residual = b[0]-b[1]
    ref = f["bridge"]
    slot = masks["slot1"]
    require(all(np.array_equal(raw[k][1], b[1]) for k in TESTED), "different paired control")
    require(np.array_equal(raw["relay"][0][slot], raw["witness"][0][slot]), "slot1 output mismatch")
    require(len(geo["box"][5][0]) == saved["patches"], "patch count")
    full = masks["all"][0]
    sets = dict(all=full, start0=~slot[0], start1=slot[0])
    if surface == "strand":
        sets.update({k: groups[k] for k in ("base", "wire", "strip", "crossing")})
        require(np.array_equal(masks["square4_tol1"], masks["square4"]), "strand tolerance")
    detail = {}
    for name, base in COMPARISONS:
        d = f[name]["movement"]-f[base]["movement"]
        tab = saved["contrasts"][base+"/"+name]
        require(S.partitions(d) == tab["movement"], "archived signs")
        hit = patch(geo, d)
        require(all(tab["worst_step"]["patch"][k] == v for k, v in hit.items()), "archived patch")
        row = {k: contrast(f[name], f[base], v) for k, v in sets.items()}
        row.update(first=split(d[0]), later=split(d[1:]), paths=split(d.sum(0)), patch=hit)
        detail[name+"-"+base] = row
    origins = {name: {k: f[name]["movement"][:, m].sum(1).tolist() for k, m in sets.items()}
               for name in NAMES}
    aperture = {k: dict(ages=v.sum(1).tolist()) for k, v in masks.items()}
    changes = {}
    for name in TESTED:
        delta = raw[name][0].astype(np.int32)-b[0]
        changed = np.any(delta != 0, axis=-1)
        require(not (changed & ~masks["cross1"]).any(), "change outside axial flat center")
        movement = f[name]["movement"]-ref["movement"]
        interaction = -2*(delta[:-1]*delta[1:]).sum(2)
        check = interaction.copy()
        for k, m in masks.items():
            a = interpolation(residual, delta, m)
            d = a["movement"]-ref["movement"]
            if k in ("slot0", "slot1"):
                check += d
            if k in ("all", "cross1"):
                require(all(np.array_equal(v, f[name][key]) for key, v in a.items()), "splice identity")
            u = changed & m
            stat = dict(changed=int(u.sum()), centers=int(u.any(0).sum()), **split(d),
                        absolute=int((a["absolute"]-ref["absolute"]).sum()),
                        chroma=int((a["chroma"]-ref["chroma"]).sum()),
                        patch=patch(geo, d))
            if surface == "strand":
                stat["start_cohort"] = split(movement[:, m[0]])
            aperture[k][name] = stat
        require(np.array_equal(check, movement), "slot decomposition")
        changes[name] = dict(age=changed.sum(1).tolist(), interaction=split(interaction),
                             first_by_start=[split(movement[0, sets["start"+str(k)]]) for k in (0, 1)])
    collisions = {}
    if surface == "strand":
        for k in ("cross1", "square2", "square4", "shared"):
            ids = partition(xyz, samples, footprints()[k])
            collisions[k] = {n: ambiguity(ids, f[n]["movement"][0]-ref["movement"][0], xyz)
                             for n in TESTED}
    return dict(n=len(xyz), patches=saved["patches"], movement=origins, comparisons=detail,
                slot=changes, apertures=aperture, collisions=collisions)


def collect(directory):
    R.verify(SCORE, PIN)
    record = R.read(SCORE)
    require(record["sources"] == S.sources() and record["strength"] == 3., "original sources")
    require(tuple(record["files"]) == R.NETS, "networks")
    before = {k: R.digest(S.D/k) for k in ("wireloss26.py", "test_wireloss26.py",
                                          "transport25.py", "relay25.py", "reach25.py")}
    scene = R.read(P.RECORD)
    names = record["names"]
    for method in record["methods"]:
        if method["name"] in (*TESTED, "bridge"):
            R.verify(directory/"methods"/method["name"]/"v.comp", method["source_sha256"])
    traces = {}
    for net, files in record["files"].items():
        R.verify(directory/(net+".bin"), files["trace"])
        traces[net] = P.blocks(directory/(net+".bin"), names)
    cases = {}
    for case, *blocks in zip(P.CASES, *traces.values(), strict=True):
        xyz, groups = S.alignment(case, scene["cases"][case])
        surface, event = P.parts(case)
        masks, samples = selections(rgb(surface, event), xyz)
        for net, (label, block) in zip(traces, blocks, strict=True):
            tag = net+"/"+case
            raw = dict(zip(names, block, strict=True))
            saved = record["records"][tag]
            require(label == case and {k: S.digest(v) for k, v in raw.items()} ==
                    saved["sha"] == record["files"][net]["cases"][case], "raw SHA")
            cases[tag] = measure(raw, xyz, groups, masks, samples, saved, surface)
    for k, pin in before.items():
        R.verify(S.D/k, pin)
    return dict(score_sha256=PIN, sources=before, traces={k: v["trace"] for k, v in record["files"].items()},
                strength=3., footprint_sizes={k: len(v) for k, v in footprints().items()}, cases=cases)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("directory", type=Path)
    p.add_argument("--write", action="store_true", help="write the new evidence file once")
    args = p.parse_args()
    out = collect(args.directory)
    data = json.dumps(out, separators=(",", ":"), allow_nan=False)+"\n"
    if args.write:
        with OUT.open("x") as f:
            f.write(data)
    else:
        require(OUT.read_text() == data, "wireloss26 mismatch")
    print(len(out["cases"]), R.digest(OUT))


if __name__ == "__main__":
    main()
