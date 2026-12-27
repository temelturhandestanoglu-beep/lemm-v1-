"""Paired RGB8 reopening diagnostics for the stock 320x320 trained.cpp stripe."""
import argparse
from hashlib import sha256
import json
from pathlib import Path

import numpy as np

SIZE, WIDTH, TOP, STOP = 320, 8, 26, 295
STRIPE = np.array([240, 190, 100], np.int32)
LUMA = np.array([2126, 7152, 722], np.int32)
HOST = Path(__file__).resolve().parents[1] / "real/trained.cpp"
PIN = "3cdfa7193eca8f9b3d53e8d2593db829965fd4103b32a634732e2cf54a8a07c4"


def require(ok, msg):
    if not ok:
        raise ValueError(msg)


def read_rgba(path):
    path = Path(path).resolve()
    frames, rem = divmod(path.stat().st_size, SIZE * SIZE * 4)
    require(not rem and 4 <= frames <= 28, f"Expected 4..28 320x320 RGBA8 frames: {path}")
    raw = np.memmap(path, mode="r", dtype=np.uint8, shape=(frames, SIZE, SIZE, 4))
    require((raw[..., 3] == 255).all(), f"Alpha mismatch: {path}")
    return raw[..., :3], {"path": str(path), "sha256": sha256(raw).hexdigest()}


def geometry(n, age):
    """Each row enumerates one reveal cohort, each column one distance behind the edge."""
    require(4 <= n <= 28 and 0 <= age <= min(5, n-2), "No exposure at this age")
    t = np.arange(age+1, n, dtype=np.int32)[:, None, None]
    y = np.arange(TOP, STOP, dtype=np.int32)[None, :, None]
    x = 32 + WIDTH * (t-age-1) + np.arange(WIDTH, dtype=np.int32)[None, None, :]
    distance = 32 + WIDTH*t - x
    front = 55 + WIDTH*t + distance
    # The control must stay outside even at the last frame. The last legal x is 319.
    keep = front >= 56 + WIDTH*(n-1)
    require(front.max() < SIZE and keep.any(), "Empty or out-of-frame control")
    return t, y, x, front, keep


def wall(x, y):
    x, y = np.broadcast_arrays(x, y)
    return 32 + np.stack([x % 32, y % 32, (x ^ y) % 32], axis=-1)


def rgb(pair, t, y, x):
    return tuple(v[t, y, x].astype(np.int32) for v in pair)


def opponent(x):
    return x[..., ::2] - x[..., 1:2]


def energy(d):
    return (d*d).sum(-1, dtype=np.int32)


def total(x):
    return int(x.sum(dtype=np.int64))


def peak(field, age, inset=0):
    value = int(field.max())
    if value <= 0:
        return None
    k, y, x = map(int, np.unravel_index(field.argmax(), field.shape))
    return {"value": value, "x": 32+WIDTH*k+x+inset, "y": TOP+y+inset,
            "frame": 1+k+age, "age": age}


def save_peak(report, key, field, age, inset=0):
    hit = peak(field, age, inset)
    old = report.setdefault(key, None)
    if hit and (old is None or hit["value"] > old["value"]):
        report[key] = hit


def box(a, width):
    return np.lib.stride_tricks.sliding_window_view(a, (width, width), axis=(1, 2))


def halo(event, bare):
    around = box(bare @ LUMA, 3)
    y = event[:, 1:-1, 1:-1] @ LUMA
    return np.maximum(0, np.maximum(y-around.max((-1, -2)), around.min((-1, -2))-y))


def residual(e, direction):
    """Project signed RGB onto the unit vector from this wall code to the stripe."""
    signed = (e*direction).sum(-1) / np.sqrt(energy(direction))
    return dict(n=signed.size, absolute=total(abs(e)), squared=total(energy(e)),
                chroma=total(energy(opponent(e))), area2=total(abs(e).max(-1) > 2),
                trail=float(np.maximum(signed, 0).sum()), reverse=float(np.maximum(-signed, 0).sum()))


def regret(values, old):
    d = values-old
    return dict(higher=total(d > 0), lower=total(d < 0),
                loss=total(np.maximum(d, 0)), gain=total(np.maximum(-d, 0)))


def edges(event, bare):
    v, u = energy(event), energy(bare)
    return dict(lost=(v == 0) & (u > 0), weaker=v < u,
                reversed=(event*bare).sum(-1) < 0, new=(v > 0) & (u == 0))


def add(row, **sums):
    for name, value in sums.items():
        row[name] = row.get(name, 0) + value


def detail(table, pair, ref, background):
    """Only adjacent endpoints with the same reveal time enter gradients."""
    for label, transform in (("rgb", lambda x: x), ("colour", opponent)):
        event, bare, v3, old, source = map(transform, (*pair, *ref, background))
        row = table.setdefault(label, {})
        add(row, samples=event.size, **{k: total(energy(v)) for k, v in
            (("event", event), ("bare", bare), ("source", source))})
        for axis in (1, 2):
            e, b, v, c, s = (np.diff(d, axis=axis) for d in (event, bare, v3, old, source))
            add(row, pairs=e.size // e.shape[-1], components=e.size,
                edge_event=total(energy(e)), edge_bare=total(energy(b)), edge_source=total(energy(s)))
            compared = edges(v, c)
            for key, hits in edges(e, b).items():
                add(row, **{key: total(hits), "added_"+key: total(hits & ~compared[key])})
            add(row, bare_lost_vs_v3=total((energy(b) == 0) & (energy(c) > 0)),
                bare_reversed_vs_v3=total((b*c).sum(-1) < 0))


def transition(pair, prev, ref, before, age, peaks):
    """All differences are signed. V3 stability is defined separately for each signal."""
    m, b = pair[0]-prev[0], pair[1]-prev[1]
    vm, vb = ref[0]-before[0], ref[1]-before[1]
    u, v = prev[0]-prev[1], pair[0]-pair[1]
    step = m-b
    growth = abs(v)-abs(u)
    cross = np.where(u*v < 0, np.minimum(abs(u), abs(v)), 0)
    movement, old = energy(step), energy(vm-vb)
    row = dict(to_age=age, n=movement.size, movement=total(movement),
               away=total(np.maximum(growth, 0)+cross), toward=total(np.maximum(-growth, 0)+cross),
               tv=total(abs(step)), cross=total(cross), vs_v3=regret(movement, old))
    require(row["away"] + row["toward"] == row["tv"], "Reversal identity")
    save_peak(peaks, "movement", movement, age)
    save_peak(peaks, "movement_loss", movement-old, age)
    save_peak(peaks, "movement_loss5", box(movement-old, 5).sum((-1, -2)), age, 2)
    for name, d, vd in (("scene", m, vm), ("control", b, vb), ("paired", step, vm-vb)):
        for kind, a, va in (("rgb", d, vd), ("colour", opponent(d), opponent(vd))):
            signal = name+"_"+kind
            size, stable = abs(a).max(-1), abs(va).max(-1) == 0
            hit = (size > 1) & stable
            row[signal] = dict(stable=total(stable), new=total(hit), over1=total(size > 1))
            save_peak(peaks, "new_"+signal, np.where(hit, size, 0), age)
    return row


def matched(pair, t, y, front, keep, e):
    idx = np.broadcast_to(keep, e.shape[:-1])
    # Gather only the strictly eligible subset at mirrored distance.
    it, iy, ix = np.broadcast_arrays(t, y, front)
    u, v = rgb(pair, it[idx], iy[idx], ix[idx])
    a, b = e[idx], u-v
    return dict(n=len(a), behind=total(abs(a)), front=total(abs(b)),
                behind_squared=total(energy(a)), front_squared=total(energy(b)))


def ratio(a, b):
    return round(float(a/b), 8)


def rms(s, n):
    return round(float(np.sqrt(s/n)), 8)


def summary(ages, steps):
    def sums(rows, key):
        return sum(r[key] for r in rows)

    n, m = sums(ages, "n"), sums(steps, "n")
    controls = [a["matched"] for a in ages]
    k = sums(controls, "n")
    return dict(n=n, steps=m, mae=ratio(sums(ages, "absolute"), 3*n),
                rgb_rms=rms(sums(ages, "squared"), 3*n), chroma_rms=rms(sums(ages, "chroma"), 2*n),
                movement=sums(steps, "movement"), temporal_rms=rms(sums(steps, "movement"), 3*m),
                trail=ratio(sums(ages, "trail"), n), reverse=ratio(sums(ages, "reverse"), n),
                matched=k, behind_mae=ratio(sums(controls, "behind"), 3*k),
                front_mae=ratio(sums(controls, "front"), 3*k),
                new_colour=sum(s["scene_colour"]["new"] for s in steps),
                stable_colour=sum(s["scene_colour"]["stable"] for s in steps),
                new_halo=sums(ages, "new_halo"), halos=sums(ages, "halo"))


def analyse(pair, v3):
    n = len(pair[0])
    require(4 <= n <= 28 and all(a.shape == (n, SIZE, SIZE, 3) and a.dtype == np.uint8
                                 for a in (*pair, *v3)), "Mismatched paired RGB8")
    ages, steps, peaks, texture = [], [], {}, {}
    for a in range(min(6, n-1)):
        t, y, x, front, keep = geometry(n, a)
        scene, ref = rgb(pair, t, y, x), rgb(v3, t, y, x)
        e, ve = scene[0]-scene[1], ref[0]-ref[1]
        bg = wall(x, y)
        row = residual(e, STRIPE-bg)
        distances = abs(e).sum(-1)
        delta = distances-abs(ve).sum(-1)
        h, hv = halo(*scene), halo(*ref)
        row.update(age=a, matched=matched(pair, t, y, front, keep, e),
                   vs_v3=regret(distances, distances-delta),
                   patches=h.size, halo=total(h > 10000), stable_halo=total(hv <= 10000),
                   new_halo=total((h > 10000) & (hv <= 10000)))
        ages.append(row)
        save_peak(peaks, "absolute", distances, a)
        save_peak(peaks, "absolute_loss", delta, a)
        save_peak(peaks, "absolute_loss5", box(delta, 5).sum((-1, -2)), a, 2)
        save_peak(peaks, "new_halo", np.where((h > 10000) & (hv <= 10000), h, 0), a, 1)
        detail(texture, scene, ref, bg)
        if a:
            steps.append(transition(scene, rgb(pair, t-1, y, x), ref, rgb(v3, t-1, y, x), a, peaks))
    for label, row in texture.items():
        for k in ("event", "bare", "source"):
            row["edge_rms_"+k] = rms(row.pop("edge_"+k), row["components"])
            if label == "colour":
                row["rms_"+k] = rms(row[k], row["samples"])
            del row[k]
    return dict(summary=summary(ages, steps), ages=ages, steps=steps, texture=texture, peaks=peaks)


def run(model, specs):
    require(model in ("small", "silver") and specs, "Expected a model and one or more pairs")
    require(sha256(HOST.read_bytes()).hexdigest() == PIN, "Recheck trained.cpp geometry")
    result = {"model": model, "host_sha256": PIN, "script_sha256": sha256(Path(__file__).read_bytes()).hexdigest(),
              "methods": {}}
    v3 = None
    paths = set()
    for key, event, bare in specs:
        require(key and key.lower() not in {k.lower() for k in result["methods"]}, "Empty or duplicate method")
        pair, meta = zip(read_rgba(event), read_rgba(bare))
        for item in meta:
            require(item["path"] not in paths, "Expected distinct event and bare files per method")
            paths.add(item["path"])
        if v3 is None:
            require(key.lower() == "v3", "First pair must be V3")
            v3 = pair
            result["frames"] = len(pair[0])
        result["methods"][key] = dict(files=dict(event=meta[0], bare=meta[1]), **analyse(pair, v3))
    return result


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--model", choices=("small", "silver"), required=True)
    p.add_argument("--pair", nargs=3, metavar=("METHOD", "EVENT", "BARE"), required=True, action="append")
    p.add_argument("--out", type=Path, help="new JSON file, otherwise stdout")
    args = p.parse_args()
    report = run(args.model, args.pair)
    data = json.dumps(report, separators=(",", ":"), allow_nan=False)
    if args.out is None:
        print(data)
    else:
        with args.out.open("x") as f:
            print(data, file=f)
        for method, row in report["methods"].items():
            print(method, json.dumps(row["summary"]))


if __name__ == "__main__":
    main()
