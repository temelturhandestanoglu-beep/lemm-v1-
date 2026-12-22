"""Immutable 2-seed RGB scores. NPZs are private. Only scalar summaries leave this run."""

from pathlib import Path
import json, time
import numpy as np
import torch
from scipy.ndimage import uniform_filter, maximum_filter, minimum_filter
from .gate_run import arguments, inputs
from .input_gate import K, WIDTHS, clip, combine
from .scenes import WARM, PAIRED
from .metrics_roi import db, dot
from student import load
from gain import adaptive, scale
from baselines import extrapolate

HERE = Path(__file__).resolve().parent
GAIN = load(HERE.parent / "large/gain.json")
BASE = ("one", "double", "extrap", "scalar", "gain57", "raw")
OFFSETS = (0, 1009, 2027)


def refs(args, name):
    if name.startswith("S"):
        for off in OFFSETS:
            p = (args.root / "ref_v2" if off else args.root) / f"{name}_{off}.npz"
            with np.load(p, allow_pickle=False) as z:
                yield clip(z["a"].astype("f")), clip(z["b"].astype("f"))
    else:
        s, i = name.split("_")
        with np.load(args.local / s / (i + ".npz"), allow_pickle=False) as z:
            assert list(z["seeds"]) == list(OFFSETS) and bool(z["mask_on"])
            for u, v in [("p1", "p2"), ("first1", "r1"), ("first2", "r2")]:
                yield z[u], z[v]


def runs(args, name, f, p):
    x = f.x
    yield "one", p, None
    yield "double", scale(x, p, 1), None
    yield "extrap", np.stack([extrapolate(a, b) for a, b in zip(x, p)]), None
    yield "scalar", scale(x, p, K), None
    yield "gain57", np.stack([adaptive(a, b, GAIN) for a, b in zip(x, p)]), None
    if not name.startswith("S"):
        s, i = name.split("_")
        with np.load(args.local / s / (i + ".npz")) as z:
            yield "old_t", clip(x + z["m"] + z["other"]), None
    for h in [0, 1]:
        suffix = "_H" if h else ""
        with np.load(
            args.root / "gates" / f"{name}_h{h}.npz", allow_pickle=False
        ) as cache:
            for w in (-1, *WIDTHS):
                m = cache[str(w)]
                for typed in range(1 if w < 0 else 2):
                    tag = "raw" if w < 0 else ("type" if typed else "input") + str(w)
                    screen, other, b = combine(f, m, w, typed)
                    yield tag + suffix, screen, (m, other, b)
                    del screen, other, b


def acc(d, key, value, count):
    if count:
        z = d.setdefault(key, [0.0, 0])
        z[0] += float(value)
        z[1] += int(count)


def cross(d, key, e, mask=None):
    a, b = e
    if mask is not None:
        a, b = a[mask], b[mask]
    acc(d, key, dot(a, b), a.size)


def colour(d, s, e, mask=None):
    a, b = e if mask is None else (v[mask] for v in e)
    # R-G and B-G. Signed bias is reported separately per channel.
    cross(d, "chroma" + s, tuple(v[..., ::2] - v[..., 1:2] for v in (a, b)))
    for j, k in enumerate("RGB"):
        v = (a[..., j] + b[..., j]) * 0.5
        acc(d, "bias" + k + s, v.sum(dtype="f8"), v.size)


def seam(d, e, q, band):
    for ax in (0, 1):
        crossing = np.diff(q, axis=ax)
        if not crossing.any():
            continue
        cross(d, "seam", tuple(np.diff(a, axis=ax) for a in e), crossing)
    if band.any():
        cross(
            d,
            "spot",
            tuple(uniform_filter(v, (7, 7, 1), mode="nearest") for v in e),
            band,
        )


def parts(d, f, t, meta, pairs, mask, band):
    m, other, b = meta
    y = m[t]
    x = f.x[t]
    r = b[t]
    old = f.move(m[t - 1], t)
    a1, a2 = [p[t] - x for p, u in pairs]
    b1, b2 = [u[t] - p[t] for p, u in pairs]
    em = tuple((y - ((1 - r) * a + r * b_)) * 255 for a, b_ in [(a1, b1), (a2, b2)])
    missing = [r * a + (1 - r) * b_ for a, b_ in [(a1, b1), (a2, b2)]]
    physical = [a1, a2] if t % 2 else [b1, b2]
    for key, es in (
        ("measure", em),
        ("carried", tuple((old - v) * 255 for v in physical)),
        ("supplied", tuple((other[t] - v) * 255 for v in missing)),
    ):
        cross(d, key, es)
        cross(d, key + "_new", es, mask)
        cross(d, key + ("_odd" if t % 2 else "_even"), es, mask)
    for key, which in [
        ("A", r[..., 0] == 0),
        ("B", r[..., 0] == 1),
        ("mix", (r[..., 0] > 0) & (r[..., 0] < 1)),
    ]:
        if not which.any():
            continue
        cross(d, key, em, which)
        cross(d, key + "_new", em, which & mask)
        if t % 2 and key == "A":
            cross(d, "odd_A_new", em, which & mask)
    if t % 2:
        nr = {}
        seam(nr, em, mask, band)
        d2 = tuple(
            (clip(x + r * old) + y - (x + a + r * inc)) * 255
            for a, inc in [(a1, b1), (a2, b2)]
        )
        for key, (val, num) in nr.items():
            acc(d, "measure_" + key, val, num)
        nr.clear()
        seam(nr, d2, mask, band)
        for key, (val, num) in nr.items():
            acc(d, "net_" + key, val, num)
        # Corrupted or intentionally attenuated part of the input relative to
        # the local target. At g=0 the required input is exactly x.
        e = tuple((clip(x + r * old) - clip(x + r * a)) * 255 for a in (a1, a2))
        cross(d, "in_err", e)
        cross(d, "in_err_new", e, mask)


def regions(f):
    age = np.zeros_like(f.events, dtype="u1")
    for t, q in enumerate(f.events):
        if t:
            a = f.move(age[t - 1, ..., None].astype("f"), t)[..., 0]
            age[t] = np.where(q, 1, np.where((a >= 0.5) & (a < 5.5), np.rint(a) + 1, 0))
    if f.local is not None:
        age = f.local["age"]
    band = maximum_filter(f.events, (1, 9, 9)) ^ minimum_filter(f.events, (1, 9, 9))
    target = f.events.copy()
    if f.local is None:
        import cv2
        from .shared_inputs import coords

        cv2.setNumThreads(1)
        for t in range(1, len(target)):
            prev = cv2.remap(
                f.x[t - 1] * 255,
                coords(f.field[t]),
                None,
                cv2.INTER_LINEAR,
                borderMode=cv2.BORDER_CONSTANT,
            )
            target[t] = (np.abs(prev - f.x[t] * 255).mean(-1) > 10) | ~f.inside(t)
    return age, band, target


def measure(f, screen, meta, ref, reg):
    _, r0 = ref[0]
    pairs = ref[1:]
    age, band, target = reg
    result = {}
    frame = []

    def residual(t):
        return tuple((screen[t] - u[t]) * 255 for p, u in pairs)

    prev = residual(WARM - 1)
    prev2 = tuple(f.move(v, WARM - 1) for v in residual(WARM - 2))
    for t in range(WARM, len(f.x)):
        d = result
        q = f.events[t]
        e = residual(t)
        diff = (screen[t] - r0[t]) * 255
        psnr = db(dot(diff, diff) / diff.size)
        frame.append([psnr, dot(*e) / diff.size])
        acc(d, "frame_dB", psnr, 1)
        cross(d, "screen", e)
        cross(d, "new", e, q)
        cross(d, "remap_new", e, target[t])
        cross(d, "recent", e, age[t] > 0)
        cross(d, "stable", e, ~q)
        cross(d, "odd" if t % 2 else "even", e, q)
        colour(d, "", e)
        colour(d, "_new", e, q)
        if f.local is not None:
            for k in ("fast", "exposed"):
                cross(d, k, e, f.local[k][t])
        if t % 2:
            seam(d, e, q, band[t])
            # Same stable mask in every arm. Check leakage 1-4 and 5-8 pixels outside.
            outer = maximum_filter(q, 17) & ~q
            cross(d, "outside_1_4", e, band[t] & ~q)
            cross(d, "outside_5_8", e, outer & ~band[t])
            if t + 1 < len(f.x):
                nxt = f.move(q[..., None].astype("f"), t + 1)[..., 0] > 0.999
                follow = nxt & ~f.events[t + 1]
                cross(d, "next_even", residual(t + 1), follow)
        # The second temporal difference / 4 has unit gain on a pure +/- flicker.
        wp = tuple(f.move(v, t) for v in prev)
        flick = tuple(
            (a - 2 * b + f.move(c, t)) * 0.25 for a, b, c in zip(e, wp, prev2)
        )
        cross(d, "flick", flick)
        cross(d, "flick_recent", flick, age[t] > 0)
        outside = ~q & (
            f.move((~f.events[t - 1])[..., None].astype("f"), t)[..., 0] > 0.999
        )
        cross(d, "flick_stable", flick, outside)
        prev, prev2 = e, wp
        if meta is not None:
            parts(d, f, t, meta, pairs, q, band[t])
    return result, frame


def process(args, name, f):
    start = time.time()
    ref = list(refs(args, name))
    reg = regions(f)
    replay = name.startswith("paired_")
    pair = not name.startswith("S") and int(name.split("_")[1]) in PAIRED
    if pair:
        i = name.split("_")[1]
        with np.load(args.local / "test" / (i + ".npz")) as z:
            reveal = z["exposed"]
    data = {
        "stats": {},
        "frames": {},
        "new_share": [float(q.mean()) for q in f.events[WARM:]],
    }
    data["remap_share"] = [float(q.mean()) for q in reg[2][WARM:]]
    gap = (ref[1][1][WARM:] - ref[2][1][WARM:]) * 255
    data["seed_mse"] = dot(gap, gap) / gap.size
    for tag, y, meta in runs(args, name, f, ref[0][0]):
        assert np.isfinite(y).all() and 0 <= y.min() <= y.max() <= 1
        if pair:
            file = args.root / "stats" / f"pair_{i}_{tag}.npy"
            p = np.stack([(y[reveal] - r[reveal]) * 255 for a, r in ref[1:]])
            if replay:
                stats = {}
                cross(stats, "trail", np.load(file) - p)
                data["stats"][tag] = stats
                continue
            np.save(file, p)
        d, frame = measure(f, y, meta, ref, reg)
        data["stats"][tag] = d
        data["frames"][tag] = frame
    dest = args.root / "stats" / (name + ".json")
    dest.with_suffix(".tmp").write_text(json.dumps(data, allow_nan=False))
    dest.with_suffix(".tmp").replace(dest)
    print(name, round(time.time() - start, 1), flush=True)


def main():
    torch.set_num_threads(1)
    p = arguments()
    p.add_argument("--ready", action="store_true", help="only score complete inputs")
    args = p.parse_args()
    (args.root / "stats").mkdir(exist_ok=True)
    for name, f, _ in inputs(args):
        if args.ready:
            if (args.root / "stats" / (name + ".json")).exists():
                continue
            need = [args.root / "gates" / f"{name}_h{h}.npz" for h in (0, 1)]
            if name.startswith("S"):
                need.extend(
                    args.root / "ref_v2" / f"{name}_{off}.npz" for off in OFFSETS[1:]
                )
            if not all(
                p.exists() and time.time() - p.stat().st_mtime > 2 for p in need
            ):
                continue
        process(args, name, f)


if __name__ == "__main__":
    main()
