"""Postprocess a frozen Phaseveil capture. Read-only, no executable or model invocation."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import runpy
from types import SimpleNamespace

import numpy as np

D = Path(__file__).resolve().parent
R = SimpleNamespace(**runpy.run_path(str(D/"phaseveilrun.py")))
P, require = R.P, R.require
WORST = {"absolute": "worst", "movement": "worst_step", "chroma": "worst_chroma"}
DELTA = ("absolute", "squared", "movement", "chroma", "away", "toward", "cross", "tv", "common3")


def sources():
    return {k: R.digest(D/k) for k in ("phaseveilscore.py", "test_phaseveilscore.py", "phaseveilrun.py",
            "phaseveil.py", "evidence/phaseveil_scene.json", "centerstats.py", "stillpair.py",
            "gladesurface.py", "wallcontrast.py", "../denge/reversal.inc", "../isik/after.cpp")}


def digest(v):
    return sha256(np.ascontiguousarray(v)).hexdigest()


def opponent(d):
    return d[..., (0, 2)]-d[..., 1:2]


def fields(pair):
    """Integer equivalents of stillpair.fields and gladesurface.errors."""
    require(pair.dtype == np.uint8 and pair.ndim == 4 and pair.shape[:2] == (2, 6)
            and pair.shape[-1] == 3 and pair.shape[2] > 0, "expected RGB8 pair [2,6,n,3]")
    e = pair[0].astype(np.int32)-pair[1]
    u, v = e[:-1], e[1:]
    step = v-u
    cross = np.where(u*v < 0, np.minimum(abs(u), abs(v)), 0)
    gain = abs(v)-abs(u)
    return dict(absolute=abs(e).sum(2), squared=(e*e).sum(2), peak=abs(e).max(2),
                chroma=(opponent(e)**2).sum(2), movement=(step*step).sum(2), common3=step.sum(2)**2,
                away=(np.maximum(gain, 0)+cross).sum(2), toward=(np.maximum(-gain, 0)+cross).sum(2),
                cross=cross.sum(2), tv=abs(step).sum(2))


def totals(f, mask=slice(None)):
    return {k: v[:, mask].sum(1).tolist() for k, v in f.items() if k != "peak"}


def means(s, n):
    return dict(mae=sum(s["absolute"])/(18*n), first=s["absolute"][0]/(3*n),
                first3=sum(s["absolute"][:3])/(9*n), last3=sum(s["absolute"][3:])/(9*n),
                rms=(sum(s["squared"])/(18*n))**.5, chroma=(sum(s["chroma"])/(12*n))**.5,
                temporal=(sum(s["movement"])/(15*n))**.5, away=sum(s["away"])/(15*n),
                ages=[x/(3*n) for x in s["absolute"]])


def trajectory(e):
    """Channel counts and lengths from reversal.inc. Zeros do not reset the last sign."""
    def reborn(limit):
        active = abs(e) > limit
        return int((np.logical_or.accumulate(active, axis=0)[:-1] & ~active[:-1] & active[1:]).any(0).sum())

    step = np.diff(e, axis=0)
    growth = np.diff(abs(e), axis=0)
    cross = np.where(e[1:]*e[:-1] < 0, np.minimum(abs(e[1:]), abs(e[:-1])), 0)
    away = np.maximum(growth, 0)+cross
    back = abs(step).sum(0)-abs(e[-1]-e[0])
    require((back >= 0).all() and not (back % 2).any(), "trajectory length")
    return dict(paths=e[0].size, first=int(abs(e[0]).sum()), last=int(abs(e[-1]).sum()),
                fade=int(np.maximum(-growth, 0).sum()), grow=int(np.maximum(growth, 0).sum()),
                cross=int(cross.sum()), away=int(away.sum()), tv=int(abs(step).sum()), back=int(back.sum()//2),
                monotone=int((~away.any(0)).sum()), turns=int(((step.max(0) > 0) & (step.min(0) < 0)).sum()),
                flips=int(((e.max(0) > 0) & (e.min(0) < 0)).sum()), reborn=reborn(0),
                late=int(((e[0] == 0) & e.any(0)).sum()), reborn2=reborn(2),
                away_age=away.sum((1, 2)).tolist())


def score(pair, f):
    e = pair[0].astype(np.int32)-pair[1]
    t, s = trajectory(e), totals(f)
    require(t["away_age"] == s["away"] and t["fade"]+t["cross"] == sum(s["toward"])
            and t["tv"] == sum(s["tv"]) and t["first"]-t["last"] == t["fade"]-t["grow"]
            and t["tv"] == t["fade"]+t["grow"]+2*t["cross"], "trajectory identity")
    peak = f["peak"].ravel()
    k = (99*len(peak)-1)//100
    return dict(all=s, peak=int(peak.max()), p99=int(np.partition(peak, k)[k]),
                area2=int((peak > 2).sum()), reversal=t, signed_sha256=digest(e.astype("<i2")))


def check_rows(lines, rec, pixels):
    """Only full-frame differences and the quiet strip are not available in cropped traces."""
    n = rec["n"]
    for name, r in rec["scores"].items():
        a, ages, rr = (lines[name, k] for k in ("AROW", "AAGE", "RROW"))
        h, t = rec["means"][name], r["reversal"]
        p = n*3
        expected = [p, t["first"]/p, t["last"]/p,
                    *(t[k]/(5*p) for k in ("fade", "grow", "cross", "away", "tv", "back")),
                    *(t[k]/p for k in ("monotone", "turns", "flips", "reborn", "late", "reborn2")),
                    *(v/p for v in t["away_age"])]
        scene, control = pixels[name].astype(np.int32)-pixels["V3"]
        dt = np.diff(pixels[name][1].astype(np.int32), axis=0)
        quiet_n = 11*(P.H-2*P.MARGIN)*(P.W-P.MARGIN-330)*3
        require(len(a) == 20 and 0 <= a[13] <= 255 and all(
                int(a[k]) == a[k] and np.count_nonzero(v) <= a[k] <= P.W*P.H*3*P.LENGTH
                for k, v in enumerate((scene, control))), "full-frame counts")
        expected_a = [a[0], a[1], n, h["first"], h["first3"], h["mae"], h["last3"], h["rms"],
                      r["peak"], r["p99"], r["area2"]/(6*n), h["temporal"], (dt*dt).mean()**.5,
                      a[13], quiet_n, h["chroma"], abs(scene).mean(), abs(control).mean(),
                      abs(scene-control).mean(), max(h["ages"])]
        for row, values, label in ((a, expected_a, "AROW"), (ages, h["ages"], "AAGE"), (rr, expected, "RROW")):
            for i, (x, y) in enumerate(zip(row, values, strict=True)):
                require(abs(x-y) < 1.e-10, f"{name} {label}[{i}] mismatch {x} vs {y}")


def geometry(xyz):
    """Each pixel has exactly one reveal time. Do not fill missing neighbors."""
    require(xyz.ndim == 2 and xyz.shape[1] == 3 and xyz.dtype.kind == "i" and len(xyz), "coordinates")
    x, y, t = xyz.T
    require(x.min() >= 2 and y.min() >= 2 and x.max() < P.W-2 and y.max() < P.H-2
            and t.min() >= 1 and t.max() <= 6 and (np.diff(y.astype(np.int64)*P.W+x) > 0).all(),
            "invalid, repeated or reordered address")
    lookup = np.full((P.H, P.W), -1, np.int32)
    lookup[y, x] = np.arange(len(x))

    def gather(offsets):
        j = np.stack([lookup[y+v, x+u] for v, u in offsets], 1)
        rows = np.flatnonzero(((j >= 0) & (t[j] == t[:, None])).all(1))
        return rows, j[rows]

    box = {}
    for r in (1, 2):
        offsets = range(-r, r+1)
        centers, indexes = gather([(v, u) for v in offsets for u in offsets])
        order = np.argsort(t[centers], kind="stable")
        box[2*r+1] = (centers[order], indexes[order])
    edges = {}
    for label, offset in (("x", (0, 1)), ("y", (1, 0))):
        i, j = gather([offset])
        edges[label] = i, j[:, 0]
    return dict(box=box, edges=edges, xyz=xyz)


def edge_values(pair, i, j):
    scene, reference = pair[:, :, j].astype(np.int32)-pair[:, :, i]
    v = (scene*scene).sum(-1)
    u = (reference*reference).sum(-1)
    p = (scene*reference).sum(-1)
    return dict(scene=v, reference=u, dot=p, error=v+u-2*p, detail=u > 0, weaker=v < u,
                stronger=v > u, lost=(v == 0) & (u > 0), reversed=p < 0, new=(u == 0) & (v > 0))


def location(xyz, i, age):
    x, y, t = map(int, xyz[i])
    return dict(x=x, y=y, frame=t+age-1, age=age)


def peak(values, xyz, indices, hit):
    if not hit.any():
        return None
    u, j = np.unravel_index(np.where(hit, values, -1).argmax(), values.shape)
    return dict(**location(xyz, indices[j], int(u)+7-len(values)), peak=int(values[u, j]))


def spatial(geo, pixels):
    xyz = geo["xyz"]
    stats = {}
    for axis, (i, j) in geo["edges"].items():
        group = {}
        for name, pair in pixels.items():
            f = edge_values(pair, i, j)
            if name == "V3":
                old = f
            novel = f["new"] & ~old["new"]
            flat = (old["scene"] == 0) & f["new"]
            group[name] = dict(**{k: v.sum(1).tolist() for k, v in f.items()},
                added=novel.sum(1).tolist(), stable_new=flat.sum(1).tolist(),
                worst_added=peak(f["scene"], xyz, i, novel))
        stats[axis] = dict(pairs=len(i), stats=group)
    i, patch = geo["box"][3]
    halo = {}
    for name, pair in pixels.items():
        # Rec.709 on stored codes, fixed point, no conversion to linear light.
        event, wall = pair.astype(np.int32) @ np.array([2126, 7152, 722], dtype=np.int32)
        local = wall[:, patch]
        d = np.maximum(0, np.maximum(event[:, i]-local.max(-1), local.min(-1)-event[:, i]))
        if name == "V3":
            stable = d <= 10000
        excess = (d > 10000) & stable
        halo[name] = dict(over1=(d > 10000).sum(1).tolist(), stable=stable.sum(1).tolist(),
                          added=excess.sum(1).tolist(), worst_added=peak(d, xyz, i, excess))
    return dict(edges=stats, halo=dict(patches=len(i), unit=10000, stats=halo))


def jumps(xyz, pixels):
    out = {}
    idx = np.arange(len(xyz))
    for name, pair in pixels.items():
        e, wall = pair.astype(np.int32)
        raw = {"scene": e, "control": wall, "paired": e-wall}
        signals = {}
        for label, arr in raw.items():
            d = np.diff(arr, axis=0)
            signals[label] = dict(step=abs(d).max(2), colour=abs(opponent(d)).max(2))
        if name == "V3":
            ref = signals
            quiet = abs(e-wall).max(2) <= 2
        added = quiet & (abs(e-wall).max(2) > 2)
        report = out[name] = dict(new_area=added.sum(1).tolist(), stable_area=quiet.sum(1).tolist(),
                                  worst_area=peak(abs(e-wall).max(2), xyz, idx, added))
        for label, fields_ in signals.items():
            row = report[label] = {}
            for metric, a in fields_.items():
                stable = ref[label][metric] == 0
                new = stable & (a > 1)
                row[metric] = dict(stable=stable.sum(1).tolist(), new=new.sum(1).tolist(),
                                   worst=peak(a, xyz, idx, new))
    return out


def partitions(diff):
    pos = np.maximum(diff, 0)
    neg = np.maximum(-diff, 0)
    return dict(n=[diff.shape[1]]*len(diff), positive=pos.sum(1).tolist(), negative=neg.sum(1).tolist(),
                worse=(diff > 0).sum(1).tolist(), better=(diff < 0).sum(1).tolist(),
                total=int(diff.sum()), paths_worse=int((diff.sum(0) > 0).sum()),
                paths_better=int((diff.sum(0) < 0).sum()))


def _pool(geo, fields_, key):
    """Same-frame patch sums, chronological frame sums. A step belongs to its second frame."""
    centers, patch = geo["box"][5]
    xyz = geo["xyz"]
    out = {}
    for name, f in fields_.items():
        a = f[key]
        offset = 6-len(a)
        frames = xyz[None, :, 2]+np.arange(offset, 6)[:, None]
        n = np.bincount(frames.ravel(), minlength=P.LENGTH)
        by_time = np.bincount(frames.ravel(), a.ravel(), minlength=P.LENGTH).astype(np.int64)
        require(int(by_time.sum()) == int(a.sum()), "frame sum")
        out[name] = dict(pixel=a, patch=a[:, patch].sum(2), frame=by_time)
    return SimpleNamespace(centers=centers, xyz=xyz, n=n, data=out, offset=offset)


def extremes(pool, method, reference=None):
    rec = {}
    for size in ("pixel", "patch", "frame"):
        new = pool.data[method][size]
        d = new if reference is None else new-pool.data[reference][size]
        if not d.size:
            rec[size] = None
            continue
        if size == "frame":
            # Exact rational comparison, earliest chronological tie.
            candidates = np.flatnonzero(pool.n)
            winner = int(candidates[0])
            for k in candidates[1:]:
                if int(d[k])*int(pool.n[winner]) > int(d[winner])*int(pool.n[k]):
                    winner = int(k)
            hit = dict(frame=winner, count=int(pool.n[winner]), mean=float(d[winner]/pool.n[winner]))
            index = winner
        else:
            u, j = np.unravel_index(d.argmax(), d.shape)
            if size == "patch":
                # Match gladesurface.worst ordering: start, age, row, column.
                starts = pool.xyz[pool.centers, 2]
                best = starts[(d == d.max()).any(0)].min()
                u, j = np.unravel_index(np.where(starts == best, d, np.iinfo(np.int64).min).argmax(), d.shape)
            index = u, j
            idx = pool.centers[j] if size == "patch" else j
            hit = location(pool.xyz, idx, int(u)+1+pool.offset)
        rec[size] = dict(**hit, delta=int(d[index]),
                         scores={k: int(v[size][index]) for k, v in pool.data.items()})
    return rec


def _witnesses(pixels, geo, hit_tables):
    xyz = geo["xyz"]
    indices = {(int(x), int(y)): j for j, (x, y, _) in enumerate(xyz)}
    points = set()
    for table in hit_tables:
        for key in WORST.values():
            for size in ("pixel", "patch"):
                hit = table[key][size]
                if hit is not None:
                    points.add((hit["x"], hit["y"]))
    spots = {}
    for x, y in sorted(points):
        j = indices[x, y]
        spots[f"{x}/{y}"] = dict(start=int(xyz[j, 2]),
            signed={k: (v[0, :, j].astype(np.int32)-v[1, :, j]).tolist() for k, v in pixels.items()})
    return spots


def analyse(xyz, pixels, masks=None):
    require(next(iter(pixels), None) == "V3", "reference must be first")
    geo = geometry(xyz)
    n = len(xyz)
    fs = {k: fields(v) for k, v in pixels.items()}
    require(all(v.shape[2] == n for v in pixels.values()), "address count")
    scores = {k: score(pixels[k], f) for k, f in fs.items()}
    averages = {k: means(r["all"], n) for k, r in scores.items()}
    pooled = {k: _pool(geo, fs, k) for k in WORST}
    peaks, contrasts = {}, {}
    for i, name in enumerate(pixels):
        peaks[name] = {tag: extremes(pooled[k], name) for k, tag in WORST.items()}
        rgb = abs(pixels[name][0].astype(np.int32)-pixels[name][1])
        u, j, k = np.unravel_index(rgb.argmax(), rgb.shape)
        peaks[name]["channel"] = dict(**location(xyz, j, int(u)+1),
                                      channel="RGB"[k], peak=int(rgb[u, j, k]))
        for base in list(pixels)[:i]:
            pair = contrasts[base+"/"+name] = {}
            for key in DELTA:
                u, v = fs[base][key], fs[name][key]
                part = pair[key] = partitions(v-u)
                require(part["total"] == sum(scores[name]["all"][key])-sum(scores[base]["all"][key])
                        == sum(part["positive"])-sum(part["negative"]), "contrast identity")
            for key, tag in WORST.items():
                pair[tag] = extremes(pooled[key], name, base)
    subsets = {}
    for k, m in (masks or {}).items():
        require(m.shape == (n,) and m.dtype == bool and m.any(), f"mask {k}")
        subsets[k] = dict(n=int(m.sum()), sums={name: totals(f, m) for name, f in fs.items()})
    local, steps = spatial(geo, pixels), jumps(xyz, pixels)
    regressions = {}
    for name in pixels:
        diff = [k for k in ("mae", "temporal", "chroma", "first", "first3", "last3", "away", "rms")
                if averages[name][k] > averages["V3"][k]]
        r = steps[name]
        counts = {stream+"_"+k: sum(row["new"]) for stream in ("scene", "control", "paired")
                  for k, row in r[stream].items()}
        counts["area"] = sum(r["new_area"])
        counts["edges"] = sum(sum(z["stats"][name]["added"]) for z in local["edges"].values())
        counts["halo"] = sum(local["halo"]["stats"][name]["added"])
        higher = [k for k in ("peak", "p99", "area2") if scores[name][k] > scores["V3"][k]]
        worse_ages = [i+1 for i, (x, y) in enumerate(zip(scores[name]["all"]["absolute"],
                         scores["V3"]["all"]["absolute"], strict=True)) if x > y]
        regressions[name] = dict(higher=diff+higher, worse_ages=worse_ages, new=counts)
    return dict(n=n, sha={k: digest(v) for k, v in pixels.items()}, scores=scores, means=averages,
                groups=subsets, peaks=peaks, contrasts=contrasts, patches=len(geo["box"][5][0]),
                spots=_witnesses(pixels, geo, [*peaks.values(), *contrasts.values()]), jumps=steps,
                regressions=regressions, **local)


def alignment(case, entry):
    xyz = P.coordinates(case)
    masks = P.groups(case)
    require(entry["n"] == len(xyz) and entry["address_sha256"] == digest(xyz), "address SHA")
    require(entry["starts"] == np.bincount(xyz[:, 2])[1:].tolist(), "reveal times")
    require(entry["layers_sha256"] == digest(P.layers(P.parts(case)[1])), "layer SHA")
    require(entry["masks_sha256"] == digest(np.stack(list(masks.values())))
            and entry["groups"] == {k: int(v.sum()) for k, v in masks.items()}, "mask SHA or counts")
    return xyz, masks


def collect(directory, prepared_pin, record_pin):
    """Tie every value to the signed-off capture; never invoke a binary."""
    path = Path(directory).resolve()
    before = sources()
    require(R.verify_capture(path, prepared_pin) == record_pin, "capture pin")
    capture = R.read(path/"record.json")
    scene = R.read(P.RECORD)
    names = R.names_only(m["name"] for m in capture["methods"])
    require(tuple(scene["order"]) == P.CASES and tuple(capture["files"]) == R.NETS, "capture order")
    masks = {case: alignment(case, scene["cases"][case]) for case in P.CASES}
    doc = dict(sources=before, names=list(names), strength=3., frames=scene["frames_per_method"]*len(names)*2,
               prepared_sha256=prepared_pin, record_sha256=record_pin, manifest_sha256=capture["manifest_sha256"],
               host=capture["host"], methods=capture["methods"], files=capture["files"], records={})
    for net in R.NETS:
        log = (path/(net+".txt")).read_text()
        R.validate_log(log, capture["device"], names, scene)
        rows = {}
        for line in log.splitlines():
            if line.startswith(P.TAGS):
                tag, s, e, method, *fields_ = line.split()
                rows.setdefault(s+"/"+e, {})[method, tag] = list(map(float, fields_))
        for case, (tag, block) in zip(P.CASES, P.blocks(path/(net+".bin"), names), strict=True):
            require(case == tag, "unexpected trace order")
            xy, groups = masks[case]
            pixels = dict(zip(names, block, strict=True))
            rec = analyse(xy, pixels, groups)
            require(rec["sha"] == capture["files"][net]["cases"][case] and rec["patches"] > 0, "block SHA or patch")
            check_rows(rows[case], rec, pixels)
            rec["host_rows"] = {k: {tag: rows[case][k, tag] for tag in ("AROW", "AAGE", "RROW")} for k in names}
            doc["records"][net+"/"+case] = rec
    require(before == sources() and R.verify_capture(path, prepared_pin) == record_pin, "changed during scoring")
    return doc


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("directory", type=Path)
    p.add_argument("prepared_sha256")
    p.add_argument("record_sha256")
    dest = p.add_mutually_exclusive_group(required=True)
    dest.add_argument("--out", type=Path)
    dest.add_argument("--verify", type=Path)
    args = p.parse_args()
    doc = collect(args.directory, args.prepared_sha256, args.record_sha256)
    data = json.dumps(doc, allow_nan=False, separators=(",", ":"))+"\n"
    if args.out:
        with args.out.open("x") as f:
            f.write(data)
    else:
        require(args.verify.read_text() == data, "score replay mismatch")
    print(len(doc["records"]), doc["frames"], sha256(data.encode()).hexdigest())


if __name__ == "__main__":
    main()
