"""Prospective stationary-wall reveal test. With no --candidate run only V3 and Shield."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import sys

sys.dont_write_bytecode = True
for key in ("OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "OMP_NUM_THREADS"):
    os.environ[key] = "1"
import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path[:0] = [str(ROOT / "bagimsiz"), str(ROOT / "eksen")]
import directional as d
import axis

q = d.q = d.load(ROOT / "koruma/quiet/quiet.py", "blind_quiet")
SEED = 924176
RATES = (30, 45, 60, 90)
WARM = 4
AGES = 6
EPS = 1.e-10
CODES = ("raw", "fp16_rgb8")
CONTROLS = ("V3", "shield")


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def sources():
    paths = [Path(__file__).resolve(), ROOT / "bagimsiz/directional.py", ROOT / "koruma/quiet/quiet.py",
             ROOT / "eksen/axis.py", ROOT / "omuz/candidates.py", ROOT / "eksen/evidence/fit.json",
             ROOT / "eksen/evidence/joint.json"]
    return {str(p.relative_to(ROOT)): sha(p) for p in paths}


def model_sources(files):
    dependencies = {
        "fitmodel.py": ("evidence/weights.json",),
        "gradmodel.py": ("fitmodel.py", "evidence/weights.json", "evidence/gradweights.json"),
        "mixmodel.py": ("evidence/gradweights.json",),
    }
    out = {}
    for p in files:
        for key in (p.name, *dependencies.get(p.name, ())):
            value = sha(p.parent / key)
            assert key not in out or out[key] == value
            out[key] = value
    return out


def walls():
    y, x = q.R, q.C
    rng = np.random.Generator(np.random.PCG64(SEED))
    grain = rng.integers(-1, 2, size=y.shape)
    dim = 16 + grain + ((x + 2 * y) % 23 < 5) + (x > 47)
    hard = dim + ((3*x + 5*y) % 13 - 6) + 3 * ((x//2 + y//3) % 2)
    stripe = ((x + 2*y) % 11 < 6)[..., None]
    plates = dict(flat=dim[..., None] + [2, 0, -1], texture=hard[..., None] + [3, -2, 1],
                  stripes=dim[..., None] + np.where(stripe, [12, -4, -4], [-4, -4, 12]))
    assert all(0 < a.min() and a.max() < 40 for a in plates.values())
    return {k: v/255. for k, v in plates.items()}


def path(hz):
    # Sample the moving object analytically at pixel sub-centres. No image filtering.
    ticks = 2 * hz // 5
    n = WARM + ticks + 1 + AGES
    hits = np.zeros((n, q.H, q.W, 2), dtype=np.int16)
    offset = (np.arange(8) + .5)/8. - .5
    for t in range(ticks + 1):
        u = t / ticks
        dx = q.C - (-9.125 + 106.25*u)
        dy = q.R - (7.375 + 31.25*u)
        roi = (abs(dx) <= 9.) & (abs(dy) <= 8.)
        x = dx[roi, None, None] + offset
        y = dy[roi, None, None] + offset[:, None]
        inside = (x/8.25)**2 + ((y - .25*x)/4.75)**2 < 1.
        warm = x + 1.25*y < .625
        hits[WARM + t, roi, 0] = (inside & warm).sum((1, 2))
        hits[WARM + t, roi, 1] = (inside & ~warm).sum((1, 2))
    alpha = hits.sum(-1, keepdims=True) / 64.
    pigment = hits @ np.array([[197., 63., 28.], [22., 131., 183.]]) / (255.*64.)
    covered = alpha[..., 0] > 0.
    assert not covered[:WARM+1].any() and not covered[-AGES-1:].any()
    assert np.all((covered[1:] & ~covered[:-1]).sum(0) <= 1)
    assert alpha.max() == 1. and ((alpha > 0.) & (alpha < 1.)).any()
    blocked = np.lib.stride_tricks.sliding_window_view(
        np.pad(covered, ((0, 0), (2, 2), (2, 2))), (5, 5), axis=(1, 2)).any((-2, -1))
    never = ~covered.any(0)
    far = (q.R < 10) & (q.C > 65) & q.CORE
    assert far.any() and not blocked[:, far].any()
    control = never & q.CORE & ~blocked
    control[:WARM] = False
    control[-AGES:] = False
    row, col = np.where(q.CORE & ~never)
    last = n - 1 - np.argmax(covered[::-1, row, col], axis=0)
    time = last + np.arange(1, AGES+1)[:, None]
    assert time.max() < n and not covered[time, row, col].any()
    exposed = ~blocked[time, row, col]
    per_age = exposed.sum(1)
    assert per_age.min() and control.any()
    counts = dict(frames=n, opened=len(row), ages=per_age.tolist(), trail=int(per_age[:3].sum()),
                  steps=int(per_age[1:3].sum()), control=int(control.sum()),
                  never=int((q.CORE & never).sum()), partial=int(((alpha > 0.) & (alpha < 1.)).sum()))
    return alpha, pigment, far, control, (time, row, col), exposed, counts


def display(t, modules, names):
    x, p, r = t[:3]
    assert t[3] is None
    variants = {}
    for mod in modules:
        out = mod.batch(t)
        assert isinstance(out, dict) and out and not (out.keys() & (variants.keys() | set(CONTROLS)))
        fake = np.broadcast_to([.031, -.092, .072], x.shape)
        again = mod.batch((*t[:3], fake, *t[4:]))
        assert list(out) == list(again)
        for name in out:
            assert np.array_equal(out[name], again[name]), name
        variants.update(out)
    labels = [*CONTROLS, *variants]
    if not names:
        names.extend(labels)
    assert names == labels
    shield = axis.batch(t)["shield"]
    result = np.stack([r + q.boost(x, p, r), shield, *variants.values()], axis=-2)
    assert result.shape == (*q.C.shape, len(names), 3)
    assert np.isfinite(result).all() and result.min() >= -EPS and result.max() <= 1. + EPS
    return result


def pair(wall, op, phase, geometry, modules, names):
    alpha, pigment, far, control, indices, exposed, counts = geometry
    states = [None, None]
    prior = [None, None]
    empty = {}
    sequence = []
    for i in range(len(alpha)):
        image = wall*(1. - alpha[i]) + pigment[i]
        frames = []
        for j, rgb in enumerate((wall, image)):
            args, states[j] = d.step(rgb, op, (i + phase) % 2, 0., states[j])
            prior[j] = d.verify_state(args, op, i, phase, prior[j], states[j])
            # Reuse the stationary display only for bit-identical inputs of the same phase.
            # Both histories and their independent checks always run on every frame.
            slot = args[4]
            if slot not in empty:
                empty[slot] = (args, display(args, modules, names))
            baseline, output = empty[slot]
            if not j:
                assert all(np.array_equal(a, b) for a, b in zip(args, baseline))
                frames.append(output)
            else:
                frames.append(display(args, modules, names))
        if i <= WARM or i == len(alpha)-1:
            np.testing.assert_array_equal(frames[0], frames[1])
        np.testing.assert_array_equal(frames[0][far], frames[1][far])
        if i >= 2:
            np.testing.assert_array_equal(frames[0], sequence[i-2][0])
        sequence.append(frames)
    blank, figure = (np.stack(z) for z in zip(*sequence))
    assert np.any(figure[indices][..., 0, :] != blank[indices][..., 0, :])
    out = dict(counts=counts)
    for code in CODES:
        def encode(x):
            if code == "raw":
                return x * 255.
            return np.rint(x.astype(np.float16).astype(float) * 255.)
        error = encode(figure[indices]) - encode(blank[indices])
        quiet = encode(figure[control]) - encode(blank[control])
        drift = np.abs(encode(blank[-1][q.CORE]) - encode(blank[-2][q.CORE]))
        out[code] = metrics(error, exposed, quiet, drift)
    return out


def changes(u, v):
    size = abs(v) - abs(u)
    growth, decay = np.maximum(size, 0.), np.maximum(-size, 0.)
    flip = np.where(u*v < 0., 2.*np.minimum(abs(u), abs(v)), 0.)
    np.testing.assert_allclose(growth + decay + flip, abs(v - u), rtol=0., atol=EPS)
    return growth, decay, flip


def metrics(error, exposed, quiet, drift):
    # Axes after masking are pixel-time, method, RGB.
    early = error[:3][exposed[:3]]
    late = error[3:][exposed[3:]]
    u, v = (e[exposed[1:3]] for e in (error[:2], error[1:3]))
    growth, decay, flip = changes(u, v)
    steps = abs(v-u).max(-1)
    stable = steps[:, :1] < EPS
    large = abs(early).max(-1) > 2. + EPS
    def mae(a):
        return np.mean(abs(a), axis=(0, 2)).tolist()
    row = dict(trail=mae(early), area=large.mean(0).tolist(), peak=abs(early).max((0, 2)).tolist(),
               chroma=mae(early[..., [0, 2]] - early[..., 1:2]), tail=mae(late), control=mae(quiet),
               fluct=mae(v-u), growth=mae(growth), decay=mae(decay), flip=mae(flip),
               static_drift=mae(drift), area_count=large.sum(0).tolist(),
               new_area=(large & ~large[:, :1]).sum(0).tolist(),
               new_step=(stable & (steps > 1. + EPS)).sum(0).tolist(),
               stable_steps=int(stable.sum()))
    for i in range(AGES):
        row[f"age{i+1}"] = mae(error[i][exposed[i]])
    assert row["new_step"][0] == row["new_area"][0] == 0
    return row


def summary(cases):
    sample = next(iter(cases.values()))
    out = dict(n=len(cases))
    for code in CODES:
        group = out[code] = {}
        for k, template in sample[code].items():
            if not isinstance(template, list):
                continue
            values = np.asarray([case[code][k] for case in cases.values()])
            delta = values - values[:, :1]
            worst = delta.max(0)
            row = group[k] = dict(avg=values.mean(0).tolist(), worse=(delta > EPS).sum(0).tolist(),
                                  worst=worst.tolist(), where=[list(cases)[i] for i in delta.argmax(0)])
            if k in ("new_area", "new_step", "area_count"):
                row["total"] = values.sum(0).tolist()
    return out


def verify_control(prior, key, row):
    old = prior["cases"][key]
    assert old["counts"] == row["counts"]
    for code in CODES:
        for k, value in old[code].items():
            r = row[code][k]
            np.testing.assert_allclose(r[:2] if isinstance(r, list) else r, value,
                                       rtol=0., atol=EPS, err_msg=f"{key}/{code}/{k}")


def main():
    if not __debug__:
        raise RuntimeError("Assertions required")
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--candidate", nargs="+", type=Path)
    p.add_argument("--out", type=Path)
    p.add_argument("--controls", type=Path, default=HERE / "evidence/blind-controls.json")
    args = p.parse_args()
    hashes = sources()
    files = [f.resolve() for f in args.candidate or []]
    models = model_sources(files)
    modules = [d.load(f, f"blind_model_{j}") for j, f in enumerate(files)]
    out = args.out or (HERE / "evidence/blind.json" if modules else args.controls)
    if modules:
        assert out.resolve() != args.controls.resolve()
        prior = json.loads(args.controls.read_text())
        assert prior["sha256"] == hashes and prior["names"] == list(CONTROLS)
    g, a, f = changes(np.array([3., -1., 0.]), np.array([-1., -3., 1.]))
    np.testing.assert_array_equal([g, a, f], [[0, 2, 1], [2, 0, 0], [2, 0, 0]])
    paths = {hz: path(hz) for hz in RATES}
    cases, groups, names = {}, {}, []
    for name, wall in walls().items():
        subset = {}
        for op in q.MODELS:
            for phase in (0, 1):
                for hz, geometry in paths.items():
                    key = f"{name}/{op}/{phase}/{hz}"
                    row = pair(wall, op, phase, geometry, modules, names)
                    if modules:
                        verify_control(prior, key, row)
                    subset[key] = row
        assert len(subset) == 16
        cases.update(subset)
        groups[name] = summary(subset)
        print(name, names, flush=True)
        for k in ("trail", "fluct", "growth", "flip"):
            row = groups[name]["fp16_rgb8"][k]
            print(k, np.round(row["avg"], 5), row["worse"], flush=True)
    assert len(cases) == 48 and sources() == hashes
    assert model_sources(files) == models
    result = dict(names=names, seed=SEED, sha256=hashes, candidates=models, cases=cases,
                  groups=groups, overall=summary(cases))
    if modules:
        assert cases.keys() == prior["cases"].keys()
        result["controls_sha256"] = sha(args.controls)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(result, allow_nan=False, separators=(",", ":")) + "\n")
    print(out)


if __name__ == "__main__":
    main()
