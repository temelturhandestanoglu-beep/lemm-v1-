"""A frozen 1.00 endpoint test on synthetic tone fields and old surrogate observations."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import sys
import numpy as np

from one_shader import HERE, VARIANTS, check, sha
STUDY = HERE.parents[1]
ODAK = STUDY / "odak"
PHASE_PIN = "84f9a3a0712bb1f89bbe8dc559bd2bd29beb31e0cae40a94e41d3ebbcbe73d38"
COORD_PIN = "c2075172b5d92e5c47134d390178b032185c7845334fa9670d59642014068564"
BLOCK = (12, 2, 12, 216, 384, 3)
NETS = ("base", "alt")


def extra_gain(name, e, f):
    if name == "chime":
        return np.zeros_like(f)
    check(name in ("swell", "lilt"), "unknown model")
    summed = name == "swell"
    def dot(a, b):
        z = a*b
        return z.sum(-1, keepdims=True) if summed else z
    num = np.maximum(0, 2*dot(f, e-f))
    den = dot(e, e) + dot(f, f) + np.float32((3 if summed else 1)/255**2)
    return num/den


def one(name, x, into, raw):
    x, into, raw = (np.asarray(a, np.float32) for a in (x, into, raw))
    check(x.shape == into.shape == raw.shape and x.shape[-1] == 3, "RGB fields")
    e, f = into-x, raw-into
    # Arithmetic order matches the emitted standard display branch.
    extra = f * extra_gain(name, e, f)
    return np.clip((raw-e)+extra, 0, 1)


def half(x):
    return np.asarray(x, "<f2").astype("f4")


def codes(x):
    return np.rint(255*half(np.clip(x, 0, 1))).astype("i4")


def errors(y, ref):
    d = y-ref
    chroma = d[:, ::2]-d[:, 1:2]
    return dict(n=len(y), absolute=int(np.abs(d).sum()), sq=int((d*d).sum()),
                colour_sq=int((chroma*chroma).sum()), peak=int(np.abs(d).max(initial=0)),
                pixels=int(np.any(d != 0, axis=1).sum()))


def small_tone():
    rng = np.random.default_rng(40)
    x = half(rng.integers(16, 240, (16384, 3))/255)
    d = rng.uniform(-2, 2, size=x.shape).astype("f4")/255
    target = codes(x+d)
    channel = np.eye(3, dtype="f4")[rng.integers(0, 3, len(x))]/255
    table = {}
    for label, e, slope in (("clean", 0*d, 0), ("offset", d, 0), ("contract", d, -.25),
                            ("expand", d, .25), ("stale", 2*d, 0)):
        i = half(x+e)
        j = half(i+channel)
        def calc(name, z):
            return codes(one(name, x, z, half(z+d+slope*(z-x))))
        result = table[label] = {}
        for name in VARIANTS:
            y = calc(name, i)
            delta = calc(name, j)-y
            result[name] = dict(**errors(y, target), energy=int(((y-codes(x))**2).sum()),
                                step_over1=int((np.abs(delta).max(-1)>1).sum()),
                                step_peak=int(np.abs(delta).max()))
    return table


def seam():
    # J's level-6 3x3 footprint. The only supported column is cell 2.
    p = np.arange(32, 64)
    first = np.floor(((p//16)*16-8.5)/64-.5).astype(int)
    local = np.floor((p+.5)/64-.5).astype(int)
    check(np.all(local == 0), "centre is outside the intended zero pair")
    active = np.all(first[:, None]+np.arange(3) != 2, axis=1)
    x = np.full((len(p), 3), .25, "f4")
    r = half(x + np.array([12, 25, -5], "f4")/255)
    # For zero support and no still/fit weight, the old empty-region estimate is .6*f.
    curves = {"j_reduced": codes(x+np.where(active[:, None], 1., .6)*(r-x))}
    curves.update({k: codes(one(k, x, x, r)) for k in VARIANTS})
    return {k: dict(at47=a[15].tolist(), at48=a[16].tolist(),
                    seam=int(np.abs(a[16]-a[15]).max())) for k, a in curves.items()}


def previous():
    result = {}
    for net in NETS:
        files = {k: STUDY/"evidence"/f"{k}-{net}.txt" for k in ("one", "confirm", "jk")}
        rows = {k: [line.split() for line in path.read_text().splitlines()] for k, path in files.items()}
        switch = [v for v in rows["one"] if v[0] == "SWITCH"]
        edges = [v for v in rows["confirm"] if v[0] == "GUARD" and v[2] in ("0", "1")]
        check(len(switch) == 6 and len(edges) == 16, "historic coverage")
        probe = {}
        for mark in ("J", "K"):
            a = [list(map(int, v[4:])) for v in rows["jk"] if v[0] == "PROBE"
                 and v[2] == "0" and v[3] == mark]
            check(len(a) == 36 and all(len(row) == 36 for row in a), "J/K coverage")
            probe[mark] = [sum(v[i] for v in a) for i in (12, 21)]
        result[net] = dict(extra_call_frames=sum(int(v[7]) for v in switch),
                           extra_resets=sum(int(v[10])-int(v[9]) for v in switch),
                           edge_worse=sum(int(v[9]) for v in edges),
                           seam_worse=sum(int(v[10]) for v in edges), bad_channels=probe,
                           files={k: sha(path) for k, path in files.items()})
    return result


def links(x, y, start):
    idx = np.full((216, 384), -1, dtype="i4")
    idx[y, x] = np.arange(len(x))
    both = []
    for dx, dy in ((1, 0), (0, 1)):
        b = idx[y+dy, x+dx]
        a = np.flatnonzero((b >= 0) & (start[b] == start))
        both.append(np.column_stack((a, b[a], ((x if dx else y)[a]+1) % 16 == 0)))
    return np.vstack(both).T


def sample_case(z, xyz, pins):
    x, y, first = xyz.T
    data = {}
    for name, i in (("X", 1), ("I", 7), ("R", 9)):
        a = (z[i].astype("<u2") + (z[i+1].astype("<u2") << 8)).view("<f2")
        check(sha256(a).hexdigest() == pins[name] and np.isfinite(a).all(), "changed half field")
        # Control is a stationary surface. All five recorded first-pass responses must agree.
        clean = a[1, 6, y, x]
        for t in (2, 4, 8, 10):
            check(np.array_equal(a[1, t, y, x], clean), "stationary measurement changed")
        data[name] = (a[0, first, y, x], a[1, first, y, x], a[0, first+1, y, x], clean)
        del a
    check(sha256(z[-1]).hexdigest() == pins["flags"], "changed flags")
    check(all(np.array_equal(a, data["X"][3]) for a in data["X"]), "source mismatch")
    check(np.array_equal(data["I"][3], data["X"][3]), "first pass source")
    for t in (first, first+1):
        flags = z[-1, 0, t, y, x, 0]
        check(np.all((flags & 128) != 0) and np.all((flags >> 5 & 1) == (t % 2)), "slot")
    target = codes(data["R"][3])
    a, b, seam16 = links(x, y, first)
    result = {}
    for name in VARIANTS:
        event, control, second = [codes(one(name, *(data[k][j] for k in ("X", "I", "R"))))
                                  for j in range(3)]
        err = event-target
        step = second-event
        row = result[name] = dict(first=errors(event, target), second=errors(second, target),
                                  bare=errors(control, target), paired=errors(event, control),
                                  step=errors(second, event), step_over1=int((np.abs(step).max(-1)>1).sum()))
        for slot in (0, 1):
            mask = first % 2 == slot
            row["slot"+str(slot)] = errors(event[mask], target[mask])
        for label, side in (("seam16", 1), ("interior", 0)):
            take = seam16 == side
            row[label] = errors(err[a[take]], err[b[take]])
    return result


def capture(path):
    evidence = ODAK / "evidence/phaseobs.json"
    check(sha(evidence) == PHASE_PIN and sha(ODAK/"gladesurface.py") == COORD_PIN, "archive pins")
    prior = json.loads(evidence.read_text())
    sys.path.insert(0, str(ODAK))
    from gladesurface import CASES, coordinates, SIZES
    result = {}
    for net in NETS:
        file = path / (net+".bin")
        check(sha(file) == prior["capture"]["files"][net]["trace"], "trace SHA")
        length = int(np.prod(BLOCK))
        check(file.stat().st_size == len(CASES)*length, "trace length")
        for idx, case in enumerate(CASES):
            xyz = coordinates(case)
            check(len(xyz) == SIZES[case], "group size")
            z = np.memmap(file, "u1", mode="r", shape=BLOCK, offset=idx*length)
            result[net+"/"+case] = sample_case(z, xyz, prior["fields"][net][case])
            del z
    return result


def run(phase):
    return dict(previous=previous(), tone=small_tone(), seam=seam(), phase=capture(phase),
                code=sha(Path(__file__)), shader=sha(HERE/"one_shader.py"),
                archive=PHASE_PIN, coordinates=COORD_PIN)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("phase", type=Path)
    parser.add_argument("--write", action="store_true")
    args = parser.parse_args()
    out = run(args.phase)
    dest = HERE/"one.json"
    if args.write:
        with dest.open("x") as f:
            json.dump(out, f, indent=1, sort_keys=True)
            f.write("\n")
    else:
        check(json.loads(dest.read_text()) == out, "unexpected result")
    print("Verified", len(out["phase"]), "conditions")
