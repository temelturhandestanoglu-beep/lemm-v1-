"""Paired CPU material and lighting challenge for the ten-input Sade display interface."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import sys

sys.dont_write_bytecode = True
for k in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "NUMEXPR_NUM_THREADS"):
    os.environ[k] = "1"
import numpy as np
import blind
import gradmodel
import invariantmodel
import recoverymodel
import surface_metrics as metrics

D = Path(__file__).resolve().parent
ROOT = D.parent
q = blind.q
L = q.L
CONTROLS = ("V3", "shield", "track", "settle", "combined")
BASE = D / "evidence/surface_controls.json"
SCENES = ("leaves", "near", "far", "light", "shadow")
GUIDES = ("true", "late", "missing")
MATERIAL = ("leaves", "near", "far")
WARM = 4
TAIL = 6
H, W = 52, 25
Y, X = np.indices((H, W))
V = Y % 13 - 6
CORE = (abs(V) <= 2) & (abs(X - 12) <= 8)
CENTRE = (V == 0) & (X == 12)
EPS = 1.e-10


def sources():
    files = ["surface.py", "surface_metrics.py", "SURFACE.md", "gradmodel.py", "fitmodel.py",
             "invariantmodel.py", "invarianttrain.py", "echomodel.py", "residualmodel.py",
             "recoverymodel.py", "evidence/weights.json", "evidence/gradweights.json",
             "evidence/residualweights.json", "evidence/invariantweights.json"]
    return {**blind.sources(), **{"odak/"+name: blind.sha(D/name) for name in files}}


def hue(r, b):
    return np.array([r, -(L[0]*r+L[2]*b)/L[1], b])


def texture(u, v, kind):
    a = np.sin((5*u+3*v)*np.pi/6.)
    b = np.cos(2*np.pi*u/5.) * np.cos(2*np.pi*v/3.)
    return np.where(kind, b, a)[..., None] * hue(1.5, 1.25)


def draw(scene, hz):
    # Four material samples on one chart. Coordinates of all layers are analytic.
    n, rest = hz//5, 4*hz//15
    pos = np.r_[np.full(WARM, -4.), np.linspace(-4., 19., n+1)[1:],
                np.full(rest, 19.), np.linspace(19., -4., n+1)[1:], np.full(TAIL, -4.)]
    t = np.arange(len(pos))
    pair = Y//26
    kind = (Y//13)%2
    a = np.array([[33., 26., 24.], [94., 81., 92.]])[pair]
    b = a + np.stack((hue(3., -4.), hue(-6., 5.)))[pair]
    wall = a + texture(X, V, kind)
    u = X[None] - pos[:, None, None]
    fg = b + texture(u, V, 1-kind)
    np.testing.assert_allclose(fg@L, np.broadcast_to(wall@L, u.shape), rtol=0., atol=EPS)
    assert np.abs(fg-wall).max() < 10. and np.abs(fg-wall).max(-1).min() > 1.
    band = (u >= -3.5) & (u < 3.5)
    mask = band.copy()
    if scene == "leaves":
        # The centre row is stationary. Moving leaves and their reflection pass on opposite sides.
        mask &= (V != 0) & (((u-.25*abs(V))/3.5)**2+((abs(V)-2.)/2.4)**2 < 1.)
        fg = np.where((V < 0)[..., None], [25., 124., 43.], [62., 127., 145.])
    elif scene == "far":
        fg = np.array([[194., 47., 86.], [12., 166., 211.]])[pair]
        assert np.abs(fg-wall).max(-1).min() > 100.
    elif scene == "light":
        fg = wall*1.65
    elif scene == "shadow":
        mask &= u >= .5  # shorter, with the same leading edge on the outward pass
        fg = wall*.53
    else:
        assert scene == "near"
    images = np.where(mask[..., None], fg, wall)/255.
    surface = mask if scene in MATERIAL else np.zeros_like(mask)
    real = (np.r_[0., -np.diff(pos)][:, None, None])*surface
    real[real == 0.] = 0.  # canonical +0 for guide digests
    late = np.roll(real, 1, axis=0)
    rim = np.zeros_like(mask)
    for axis in (1, 2):
        for d in (-1, 1):
            rim |= np.roll(mask, d, axis=axis) != mask
    missing = np.where(rim, 0., real)
    vectors = dict(true=real, late=late, missing=missing)
    if scene in MATERIAL:
        assert (late[:, CORE] != real[:, CORE]).any() and (missing[:, CORE] != real[:, CORE]).any()
    else:
        assert not any(x.any() for x in vectors.values())
    assert not mask[:WARM].any() and not mask[-TAIL-1:].any()
    assert np.array_equal(mask[:, CENTRE].any(0), np.full(4, scene != "leaves"))
    assert images.min() > 0. and images.max() < 1.
    fwd = (t >= WARM) & (t < WARM+n)
    stop = (t >= WARM+n) & (t < WARM+n+rest)
    rev = (t >= WARM+n+rest) & (t < WARM+2*n+rest)
    first = np.flatnonzero(mask[:, CORE].any(-1))[0]
    assert fwd[first] and not np.diff(images[stop], axis=0).any()
    stages = dict(all=t >= WARM, first=t == first, forward=fwd, moving=fwd | rev,
                  stopped=stop, reverse=rev)
    return wall/255., images, surface, vectors, metrics.layout(mask, band, CORE, CENTRE, stages)


def warp(raw, dx):
    if not np.any(dx):
        return raw
    x = np.clip(X+dx, 0., W-1.)
    lo = np.floor(x).astype(int)
    a = (x-lo)[..., None]
    return raw[Y, lo]*(1.-a) + raw[Y, np.minimum(lo+1, W-1)]*a


def step(x, slot, op, dx, history, first, second):
    old = ([first-x, second-first] if history is None else [warp(v, dx) for v in history])
    other = old[1-slot]
    p = np.clip(x+other, 0., 1.) if slot else first
    b = q.model(p, op) if slot else np.clip(p+other, 0., 1.)
    saved = list(old)
    saved[slot] = b-p if slot else p-x
    t = (x, p, b, None, slot, other, old[slot], np.ones_like(dx), np.zeros_like(dx),
         np.stack((dx, np.zeros_like(dx)), axis=-1))
    for v in t:
        if isinstance(v, np.ndarray):
            v.flags.writeable = False
    return t, saved


def digest(t):
    h = hashlib.sha256()
    for a in t:
        if isinstance(a, np.ndarray):
            h.update(np.ascontiguousarray(a))
        else:
            h.update(repr(a).encode())
    return h.digest()


def display(t, modules, labels, verify):
    x, p, b, unused = t[:4]
    assert unused is None and all(not v.flags.writeable for v in t if isinstance(v, np.ndarray))
    key = digest(t)
    out = dict(shield=blind.axis.batch(t)["shield"], track=gradmodel.batch(t)["track"],
               settle=recoverymodel.batch(t)["settle"], combined=invariantmodel.batch(t)["combined"])
    for mod in modules:
        extra = mod.batch(t)
        assert isinstance(extra, dict) and extra and not (extra.keys() & (out.keys() | {"V3"}))
        assert digest(t) == key
        if verify:
            test = mod.batch((*t[:3], np.broadcast_to([.046, -.012, .021], x.shape), *t[4:]))
            assert list(test) == list(extra)
            for k in extra:
                np.testing.assert_array_equal(extra[k], test[k])
            assert digest(t) == key
        out.update(extra)
    assert key == digest(t)
    if not labels:
        labels.extend(["V3", *out])
    assert ["V3", *out] == labels and tuple(labels[:5]) == CONTROLS
    # V3 is evaluated last. Neither its output nor the reference enters the history.
    rgb = np.stack((b+q.boost(x, p, b), *out.values()), axis=2)
    assert rgb.shape == (H, W, len(labels), 3) and np.isfinite(rgb).all()
    assert rgb.min() >= -EPS and rgb.max() <= 1.+EPS
    return rgb, key


def background(wall, op, modules, names):
    first = q.model(wall, op)
    second = q.model(first, op)
    state = None
    slots = []
    for slot in (0, 1, 0, 1):
        t, state = step(wall, slot, op, np.zeros((H, W)), state, first, second)
        if len(slots) < 2:
            slots.append(display(t, modules, names, True))
        else:
            assert digest(t) == slots[slot][1]
    return slots


def replay(geometry, op, phase, guide, modules, names, blank):
    wall, images, surface, vectors, layout = geometry
    state = None
    stream, inputs, errors = [], hashlib.sha256(), []
    check = None
    for i, (x, dx) in enumerate(zip(images, vectors[guide], strict=True)):
        first = q.model(x, op)
        second = q.model(first, op)
        slot = (phase+i)%2
        t, state = step(x, slot, op, dx, state, first, second)
        if guide == "true" and not surface.any():
            # directional.step uses the original chart shape for its guide arrays only.
            ref, check = blind.d.step(x, op, slot, 0., check)
            assert all(np.array_equal(ref[j], t[j]) for j in (0, 1, 2, 5, 6))
            assert np.array_equal(check, state)
        rgb, key = display(t, modules, names, i in (WARM+2, WARM+3))
        static, blank_key = blank[slot]
        inputs.update(key+blank_key)
        if i < WARM or i == len(images)-1:
            assert key == blank_key
            np.testing.assert_array_equal(rgb, static)
        target = q.model(second, op)
        stream.append(np.concatenate((rgb, static, target[:, :, None]), 2))
        # Truth labels are diagnostics, kept out of the model input.
        if i >= WARM:
            prev_x = np.clip(np.floor(X+dx+.5).astype(int), 0, W-1)
            same = surface[i-1][Y, prev_x] == surface[i]
            exact = (first-x, second-first)
            fresh = state[slot]
            fields = (fresh-exact[slot], t[6]-exact[slot], t[5]-exact[1-slot])
            errors.append(np.stack((same[CORE], (dx != vectors["true"][i])[CORE],
                                    *(255.*abs(z[CORE]).mean(-1) for z in fields)), axis=-1))
    z = np.stack(stream)
    m = len(names)
    truth = metrics.truth(np.concatenate(errors))
    record = dict(inputs=inputs.hexdigest(), frames=len(images), truth=truth,
                  controls=digest((z[..., :5, :], z[..., m:m+5, :], z[..., -1, :])).hex())
    return record, (z[..., :m, :], z[..., m:2*m, :], z[..., -1:, :], layout)


def main():
    if not __debug__:
        raise RuntimeError("Run without -O")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--candidate", nargs="+", type=Path, action="extend", default=[])
    parser.add_argument("--dependency", nargs="+", type=Path, action="extend", default=[])
    parser.add_argument("--out", type=Path)
    args = parser.parse_args()
    out = args.out or BASE
    if args.candidate and (not BASE.exists() or out.resolve() == BASE):
        parser.error("Run controls first and provide a separate --out for candidates")
    files = {str(p): blind.sha(p.resolve()) for p in args.candidate+args.dependency}
    pins = sources()
    ramp = np.stack((X, X+1., X-2.), axis=2)
    for dx in (-3., 2.125):
        expected = np.clip(X+dx, 0., W-1.)
        np.testing.assert_array_equal(warp(ramp, np.full_like(X, dx, dtype=float))[..., 0], expected)
    reference = json.loads(BASE.read_text()) if args.candidate else None
    if reference is not None:
        assert reference["sha256"] == pins and reference["names"] == list(CONTROLS)
    modules = [blind.d.load(p.resolve(), "surface_model_"+str(i)) for i, p in enumerate(args.candidate)]
    names, cases, groups = [], {}, {}
    for hz in blind.RATES:
        blank = {}
        for scene in SCENES:
            geometry = draw(scene, hz)
            for op in q.MODELS:
                if op not in blank:
                    blank[op] = background(geometry[0], op, modules, names)
                for phase in (0, 1):
                    for guide in GUIDES:
                        case = f"{scene}/{hz}/{op}/{phase}/{guide}"
                        if scene not in MATERIAL and guide != "true":
                            # Duplicate guides in a stationary lighting test are aliases, not trials.
                            assert np.array_equal(geometry[3][guide], geometry[3]["true"])
                            cases[case] = dict(alias=case.rsplit("/", 1)[0]+"/true")
                            continue
                        meta, values = replay(geometry, op, phase, guide, modules, names, blank[op])
                        if reference is not None:
                            assert all(reference["cases"][case][k] == v for k, v in meta.items()), case
                        idx = len(cases)
                        meta["summary"] = metrics.score(values, idx, groups, scene, guide)
                        cases[case] = meta
                        del values
            print("Hz", hz, scene, "complete", flush=True)
    assert len(cases) == 240 and sum("alias" not in c for c in cases.values()) == 176
    results = metrics.finish(groups)
    if reference is not None:
        assert list(reference["cases"]) == list(cases)
        metrics.verify(reference["groups"], results)
    assert pins == sources() and files == {k: blind.sha(Path(k).resolve()) for k in files}
    doc = dict(names=names, sha256=pins, modules=files, numpy=np.__version__, shape=[W,H],
               frames=sum(c.get("frames", 0) for c in cases.values()), cases=cases, groups=results)
    out.write_text(json.dumps(doc, allow_nan=False, separators=(",", ":"))+"\n")
    print(len(cases), "cases including aliases,", doc["frames"], "distinct frames", names)


if __name__ == "__main__":
    main()
