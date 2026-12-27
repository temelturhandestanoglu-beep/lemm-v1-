"""Score one archived 3x10 input set against independent RGBA8 runs. No rendering."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import re
import sys

import numpy as np
import scenes

HERE = Path(__file__).resolve().parent
MANIFEST = HERE / "evidence" / "inputs40.json"
PIN = "89ba7b784f85d19ee5c64d389c353a12b7dcad392ea117a4e5cbce878ea68d16"
TIMES = tuple(range(3, 10))


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def inputs(group, path):
    require(group in scenes.SETS, "unknown group")
    require(scenes.sha(MANIFEST) == PIN, "input record changed")
    item = scenes.read(MANIFEST)["series"][group]
    require(scenes.sha(path) == item["sha256"], "unexpected NPZ for " + group)
    karma = scenes.REF / "karma.json"
    require(scenes.sha(karma) == scenes.PINS["karma.json"], "archived hashes changed")
    with np.load(path, allow_pickle=False) as z:
        require(sorted(z.files) == ["ad", "mv", "x"], "NPZ fields")
        x, mv = z["x"], z["mv"]
        pairs = scenes.validate(group, z["ad"], x, mv, scenes.read(karma))
    require(pairs == item["scenes"], "RGB or motion differs from input record")
    require(not mv[:, 0].any() and np.isfinite(mv).all(), "reset or nonfinite motion")
    return x, mv, item


def method_paths(pairs):
    methods = {}
    files = set()
    for name, path in pairs:
        require(re.fullmatch(r"[A-Za-z][A-Za-z0-9_.-]*", name), "method name")
        require(name.casefold() not in {n.casefold() for n in methods}, "duplicate method")
        p = Path(path)
        require(p.is_file() and not p.is_symlink(), "regular RGBA file required")
        stat = p.stat()
        identity = stat.st_dev, stat.st_ino
        require(identity not in files, "repeated RGBA file")
        files.add(identity)
        methods[name] = p
    require("V3" in methods and len(methods) >= 2, "need V3 and at least one comparison")
    return methods


def rgba(path):
    shape = scenes.SHAPE + (4,)
    require(path.stat().st_size == int(np.prod(shape)), "wrong RGBA length")
    raw = np.memmap(path, mode="r", dtype="u1", shape=shape)
    require(all((frame[..., 3] == 255).all() for scene in raw for frame in scene), "alpha != 255")
    return raw[..., :3], sha256(raw).hexdigest()


class Warp:
    """Bilinear sampling at (x+dx,y+dy). Border clamping is only for safe indexing."""
    def __init__(self, mv):
        h, w, dim = mv.shape
        require(dim == 2 and np.isfinite(mv).all(), "invalid MV")
        x = np.arange(w, dtype=np.float64)[None, :] + mv[..., 0]
        y = np.arange(h, dtype=np.float64)[:, None] + mv[..., 1]
        self.valid = (x >= 0) & (y >= 0) & (x <= w - 1) & (y <= h - 1)
        x = np.clip(x, 0, w - 1)
        y = np.clip(y, 0, h - 1)
        self.x, self.y = x.astype(np.int32), y.astype(np.int32)
        self.xx, self.yy = np.minimum(self.x + 1, w - 1), np.minimum(self.y + 1, h - 1)
        self.fx, self.fy = (x - self.x)[..., None], (y - self.y)[..., None]

    def sample(self, image):
        # Convert before subtracting or interpolating any unsigned value.
        a = np.asarray(image, dtype=np.float64)
        top = a[self.y, self.x] * (1 - self.fx) + a[self.y, self.xx] * self.fx
        bottom = a[self.yy, self.x] * (1 - self.fx) + a[self.yy, self.xx] * self.fx
        return top * (1 - self.fy) + bottom * self.fy


def opponent(a):
    return a[..., ::2] - a[..., 1:2]


def norm2(a):
    return np.einsum("...i,...i->...", a, a, dtype=np.float64)


def peak(field, mask, t):
    if not mask.any():
        return None
    y, x = np.unravel_index(np.where(mask, field, -np.inf).argmax(), field.shape)
    return {"t": t, "x": int(x), "y": int(y), "value": float(field[y, x])}


def jumps(row, label, signal, baseline, valid):
    size = np.abs(signal).max(-1)
    v3 = np.abs(baseline).max(-1)
    stable = valid & (v3 == 0)
    row[label + "_v3_stable"] = int(stable.sum())
    row[label + "_new"] = int((stable & (size > 1)).sum())
    row[label + "_added"] = int((valid & (size > 1) & (v3 <= 1)).sum())
    row[label + "_removed"] = int((valid & (size <= 1) & (v3 > 1)).sum())


def texture(row, x, y, v):
    for axis in (0, 1):
        gx, gy, gv = (np.diff(a, axis=axis) for a in (x, y, v))
        source, out, control = (norm2(a) for a in (gx, gy, gv))
        lost = (source > 0) & (out == 0)
        reversed_y = (gx * gy).sum(-1) < 0
        reversed_v = (gx * gv).sum(-1) < 0
        counts = dict(edges=source.size, source_edges=int((source > 0).sum()),
                      source_gradient_sq=float(source.sum()), output_gradient_sq=float(out.sum()),
                      weaker_than_v3=int((out < control).sum()), stronger_than_v3=int((out > control).sum()),
                      lost=int(lost.sum()), added_lost=int((lost & (control > 0)).sum()),
                      reversed=int(reversed_y.sum()), added_reversed=int((reversed_y & ~reversed_v).sum()))
        for k, val in counts.items():
            row[k] = row.get(k, 0) + val


def lab_proxy(row, y, prediction, valid):
    import cv2
    # Restrict to full 3x3 support so no padding or invalid motion enters the blur.
    good = cv2.erode(valid.astype("u1"), np.ones((3, 3), "u1"),
                     borderType=cv2.BORDER_CONSTANT, borderValue=0).astype(bool)

    def lab(image):
        rgb = cv2.blur(np.clip(image, 0, 255).astype("f4"), (3, 3))
        return cv2.cvtColor(rgb / np.float32(255), cv2.COLOR_RGB2LAB)

    d = np.linalg.norm(lab(y) - lab(prediction), axis=-1)[good]
    row.update(lab_n=int(d.size), lab_ge23=int((d >= 2.3).sum()),
               lab_excess=float(np.maximum(d - 1, 0).sum(dtype=np.float64)))


def frame(x, previous, motion, y, before, v, vb, t, mask_hash):
    warp = Warp(motion)
    valid = warp.valid
    dx = x - warp.sample(previous)
    # Only input and motion define the spatial strata. No output-dependent filter.
    quiet = valid & (np.abs(dx).sum(-1) <= 30)
    change = valid & ~quiet
    for m in (valid, quiet):
        mask_hash.update(m)
    n = int(valid.sum())
    row = dict(pixels=valid.size, valid=n, outside=valid.size - n, quiet=int(quiet.sum()),
               changed=int(change.sum()))
    peaks = {}
    # Use signed arithmetic for all RGB codes. The residual is linear before any clipping.
    x, y, v, previous, before, vb = (a.astype("i4") for a in (x, y, v, previous, before, vb))
    effect = y - x
    old = warp.sample(before - previous)
    delta = effect - old
    base = v - x - warp.sample(vb - previous)
    lab_proxy(row, y, x + old, valid)
    row.update(effect_sq=float(norm2(effect).sum()), input_motion_tv=float(np.abs(dx[valid]).sum()),
               rgb_motion_tv=float(np.abs((delta + dx)[valid]).sum()),
               screen_tv=float(np.abs(y - before).sum()), input_screen_tv=float(np.abs(x - previous).sum()),
               unwarped_tv=float(np.abs(effect - (before - previous)).sum()))
    for label, a, b in (("rgb", delta, base), ("colour", opponent(delta), opponent(base))):
        size, control = norm2(a), norm2(b)
        diff = size - control
        row[label + "_tv"] = float(np.abs(a[valid]).sum())
        row[label + "_sq"] = float(size[valid].sum())
        row[label + "_loss"] = float(np.maximum(diff[valid], 0).sum())
        row[label + "_gain"] = float(np.maximum(-diff[valid], 0).sum())
        for name, mask in (("quiet", quiet), ("changed", change)):
            row[name + "_" + label + "_sq"] = float(size[mask].sum())
        peaks[label + "_sq"] = peak(size, valid, t)
        peaks[label + "_loss"] = peak(diff, valid & (diff > 0), t)
        jumps(row, label, a, b, valid)
        inp = dx if label == "rgb" else opponent(dx)
        jumps(row, "output_" + label, a + inp, b + inp, valid)
        transform = (lambda z: z) if label == "rgb" else opponent
        jumps(row, "screen_" + label, transform(y - before), transform(v - vb), np.ones_like(valid))
    texture(row, x, y, v)
    return row, peaks


def means(r):
    def div(k, d, root=False):
        if not d:
            return None
        a = r[k] / d
        return a ** .5 if root else a
    n, p = r["valid"], r["pixels"]
    result = dict(input_screen_tv=div("input_screen_tv", 3*p), screen_tv=div("screen_tv", 3*p),
                  input_motion_tv=div("input_motion_tv", 3*n), rgb_motion_tv=div("rgb_motion_tv", 3*n),
                  unwarped_tv=div("unwarped_tv", 3*p), effect_rms=div("effect_sq", 3*p, True),
                  source_gradient_rms=div("source_gradient_sq", 3*r["edges"], True),
                  output_gradient_rms=div("output_gradient_sq", 3*r["edges"], True),
                  lab_fraction=div("lab_ge23", r["lab_n"]), lab_excess=div("lab_excess", r["lab_n"]))
    for label, channels in (("rgb", 3), ("colour", 2)):
        result[label + "_tv"] = div(label + "_tv", channels*n)
        for prefix, count in (("", n), ("quiet_", r["quiet"]), ("changed_", r["changed"])):
            k = prefix + label
            result[k + "_rms"] = div(k + "_sq", channels*count, True)
    return result


def summarize(frames):
    sums = {key: sum(f["sums"][key] for f in frames) for key in frames[0]["sums"]}
    peaks = {}
    for key in frames[0]["peaks"]:
        hits = (dict(p, scene=f["scene"]) for f in frames if (p := f["peaks"][key]) is not None)
        peaks[key] = max(hits, key=lambda p: p["value"], default=None)
    worst = {}
    for key in ("rgb_rms", "colour_rms", "rgb_tv", "colour_tv"):
        worst[key] = max((dict(t=f["t"], scene=f["scene"], value=f["means"][key])
                          for f in frames if f["means"][key] is not None),
                         key=lambda p: p["value"], default=None)
    return dict(sums=sums, means=means(sums), worst_frame=worst, peaks=peaks)


def measure(x, mv, y, control):
    result = {}
    rows = []
    for i, name in enumerate(scenes.NAMES):
        h = sha256()
        frames = []
        for t in TIMES:
            row, peaks = frame(x[i, t], x[i, t-1], mv[i, t], y[i, t], y[i, t-1],
                               control[i, t], control[i, t-1], t, h)
            frames.append(dict(scene=name, t=t, sums=row, means=means(row), peaks=peaks))
        result[name] = dict(**summarize(frames), mask_sha256=h.hexdigest(), frames=frames)
        rows.extend(frames)
    return dict(all=summarize(rows), scenes=result)


def score(group, path, methods):
    import cv2
    cv2.setNumThreads(1)
    paths = method_paths(methods)
    x, mv, source = inputs(group, path)
    control, control_hash = rgba(paths["V3"])
    result = {}
    for name in ["V3", *(k for k in paths if k != "V3")]:
        y, digest = (control, control_hash) if name == "V3" else rgba(paths[name])
        data = measure(x, mv, y, control)
        del y
        require(scenes.sha(paths[name]) == digest, "RGBA changed during measurement")
        result[name] = dict(sha256=digest, **data)
        for scene in scenes.NAMES:
            current = data["scenes"][scene]
            ref = result["V3"]["scenes"][scene]
            require(current["mask_sha256"] == ref["mask_sha256"], "changed input masks")
            for k in ("rgb", "colour"):
                r, v = current["sums"], ref["sums"]
                require(np.isclose(r[k+"_sq"] - v[k+"_sq"], r[k+"_loss"] - r[k+"_gain"],
                                   atol=1e-5, rtol=1e-12), "local loss/gain mismatch")
    require(scenes.sha(paths["V3"]) == control_hash, "V3 changed during measurement")
    return dict(group=group, inputs=source, manifest_sha256=PIN, frames=list(TIMES),
                scorer_sha256=scenes.sha(Path(__file__)), numpy=np.__version__, opencv=cv2.__version__,
                methods=result)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("group", choices=scenes.SETS)
    parser.add_argument("input", type=Path)
    parser.add_argument("--method", nargs=2, action="append", metavar=("NAME", "RGBA"), required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    data = score(args.group, args.input, args.method)
    text = json.dumps(data, ensure_ascii=False, sort_keys=True, allow_nan=False, indent=2) + "\n"
    with args.out.open("x", encoding="utf-8") as f:
        f.write(text)


if __name__ == "__main__":
    main()
