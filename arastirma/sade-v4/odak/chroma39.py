"""3,00 CPU tanısı. Aynı gerçek RGB kayması, iki ayrı binary16 kuralı ve hareket sınırı."""
from hashlib import sha256
from functools import lru_cache
import json
from pathlib import Path
import runpy

import numpy as np

D = Path(__file__).resolve().parent
PINS = {
    "orchardmodel.py": "4735c2d770ff1f9e76e56cca601aa239cfcd665320ac1b50c2148b1f7ce971d9",
    "orchardplan.py": "24a9a7acc8ead78b2d793e0455a71c306b7e2132602cd3da2b616bba41696393",
    "rgbprojection.py": "f11b8e2f9873ad43be8a37d021937b4bbd49c5af12bd292e295f513daae150cc",
    "evidence/brakeprobe33.json": "e9b8e54312d6f2f482b5b81e27acca2a3aa9f8fec6ea0a2118e99c68b659b4e9",
}
GRID = 4096


def check(ok, why):
    if not ok:
        raise ValueError(why)


def opp(x):
    return x[..., (0, 2)]-x[..., 1:2]


def norm(x):
    return (x*x).sum(-1)


@lru_cache(maxsize=1)
def coefficients():
    path = D/"orchardplan.py"
    check(sha256(path.read_bytes()).hexdigest() == PINS[path.name], "fork coefficients")
    w = runpy.run_path(str(path))["W"]["fork"]
    return np.array(w[16:22]), np.array(w[22:28])


def response(a, b):
    """Pre-box colour, in codes. Only its channel differences have physical meaning."""
    def spline(x, w):
        out = w[0]*x
        for t, gain in zip((-24, -6, 0, 6, 24), np.diff(w), strict=True):
            out = out+gain*(np.maximum(x-t, 0)-max(-t, 0))
        return out
    first, total = coefficients()
    return a+b+spline(a, first)-spline(2*a+b, total)


def invert(slot, known, lower, upper, opponent):
    """Given a *hypothetical* opponent target, find the complete common interval.

    The free variable is the other contribution in each channel. Bounds must
    already enforce legal P and Q and consistency of the measured contribution.
    """
    check(slot in (0, 1) and np.all(lower <= upper), "slot or interval")
    evaluate = (lambda z: response(known, z)) if slot == 0 else (lambda z: response(z, known))
    offsets = np.array([opponent[0], 0., opponent[1]])
    lo = (evaluate(lower)-offsets).max()
    hi = (evaluate(upper)-offsets).min()
    if lo > hi:
        return None
    # The midpoint is a feasibility witness, not a decision about the actual grey term.
    target = offsets+(lo+hi)*.5
    for _ in range(48):
        z = (lower+upper)*.5
        left = evaluate(z) < target
        lower, upper = np.where(left, z, lower), np.where(left, upper, z)
    return (lo, hi), (lower+upper)*.5


def chroma(x):
    # 3 times the squared norm after removal of the RGB mean.
    a = opp(x)
    return norm(a)+(a[..., 0]-a[..., 1])**2


def store(y, truncate):
    # 0..255 -> half -> 0..255 integer, RGB ties to even.
    x = np.clip(y/255., 0., 1.)
    h = x.astype(np.float16)
    if truncate:
        h = np.where(h > x, np.nextafter(h, np.float16(-np.inf)), h)
    return np.rint(h.astype(float)*255.).astype(np.int32)


def cells():
    # Safe for both truncation and nearest-even. Exclude discretionary upper midpoint ties.
    a = np.arange(0x3c01, dtype=np.uint16).view(np.float16).astype(float)*255.
    codes = np.rint(a)
    j = np.searchsorted(codes, np.arange(256))
    lo = a[j]
    hi = np.r_[(a[j[1:]-1]+a[j[1:]])*.5, np.inf]
    return lo, hi


LOW, HIGH = cells()


def limits(q):
    cap = np.minimum(14., np.minimum(q, 255.-q))
    return q-np.minimum(cap, np.maximum(q-.6, 0.)), q+np.minimum(cap, np.maximum(254.4-q, 0.))


def choose(x, q, y, protect=True):
    """One point at a time. No other display, frame, motion field or reference is an input."""
    check(x.shape == q.shape == y.shape and x.ndim == 2 and x.shape[1] == 3, "RGB")
    a, b = limits(q)
    # The original shader's FP32 endpoint can be several ulps outside the exact box.
    check(np.all((y >= a-1e-4) & (y <= b+1e-4)), "input outside the display box")
    left = np.maximum(-.5, (a-y).max(-1))
    right = np.minimum(.5, (b-y).min(-1))
    target = np.floor(opp(y)+.5).astype(np.int32)
    wanted = np.column_stack([target[:, 0], np.zeros(len(x), int), target[:, 1]])
    # a common real shift preserves continuous chroma; choose the closest on a fine grid
    best = np.full(len(x), np.inf)
    delta = np.zeros(len(x))
    original = [(store(x, rt), store(q, rt), store(y, rt)) for rt in (False, True)]
    matched = np.logical_and.reduce([(opp(k) == target).all(-1) for _, _, k in original])
    identity = (x == q).all(-1) & (q == y).all(-1)
    for j in (-1, 0, 1, 2):
        code = wanted+(np.floor(y[:, 1:2]).astype(np.int32)+j)
        ok = ((code >= 0) & (code <= 255)).all(-1) & ~matched & ~identity
        bounded = np.clip(code, 0, 255)
        lo = np.maximum(left, (LOW[bounded]-y).max(-1))
        # upper endpoints of half cells are open, the original box is closed
        hi = np.minimum(np.floor(right*GRID), np.ceil((HIGH[bounded]-y).min(-1)*GRID)-1)
        lo = np.ceil(lo*GRID)
        if protect:
            for xx, qq, base in original:
                ok &= ((norm(code-xx) >= norm(base-xx)) & (norm(code-qq) >= norm(base-qq))
                       & (chroma(code) >= chroma(base)) & (opp(code)*opp(base) >= 0).all(-1))
        for sign in (-1, 1):
            l, h = np.maximum(1, -hi if sign < 0 else lo), (-lo if sign < 0 else hi)
            if protect:
                for f in (x, q):
                    l = np.maximum(l, np.ceil(-2*sign*(y-f).mean(-1)*GRID))
            take = ok & (l <= h) & (l < best)
            delta[take] = sign*l[take]/GRID
            best[take] = l[take]
    out = y+delta[:, None]
    moved = delta != 0
    check(np.all((out[moved] >= a[moved]) & (out[moved] <= b[moved])), "RGB box")
    check(np.allclose(opp(out), opp(y), atol=2e-13, rtol=0), "continuous chroma")
    for rt in (False, True):
        check(np.array_equal(opp(store(out[moved], rt)), target[moved]), "opponent code")
    if protect:
        for p in (x, q):
            check(np.all(norm(out-p) >= norm(y-p)-1e-9), "raw strength")
    return out, matched | moved


def robust(before, after, radius):
    """Worst movement-energy increase with an unchanged bare method and |bare step| <= radius."""
    return norm(after)-norm(before)+2*radius*np.abs(after-before).sum(-1)


def pair_limit(before, after, radius=None):
    """Independent transitions only. Requires the exact two endpoint code pairs."""
    keep = (abs(opp(before)).max(-1) > 1) & (abs(opp(after)).max(-1) <= 1)
    if radius is None:
        return keep & (norm(before) == norm(after))
    return keep & (robust(before, after, radius) <= 0)


def run_bank(n=4096):
    # Existing frozen fork coefficients, gap=0 and no extra common history term.
    model = runpy.run_path(str(D/"orchardmodel.py"))
    B, F = coefficients()
    print("max slopes P, Q", max(abs(a-b) for a in B for b in F), max(abs(1.-b) for b in F))
    def target(x, p, q):
        x0, p0, q0 = (v/255. for v in (x, p, q))
        d = model["centres"](x0, p0, q0)["fork"]
        y = q+255.*model["ops"]["protect"](q0, d)
        a, s = p0-x0, q0-x0
        h = model["signed"](a, B)-model["signed"](a+s, F)
        check(np.allclose(response(p-x, q-p), 255.*(s+h), atol=1e-12, rtol=0), "spline identity")
        intact = np.max(abs(opp(y-x)-255.*opp(s+h)), axis=1) < 1e-9
        return y, intact
    rng = np.random.default_rng(39003)
    x = rng.integers(0, 256, (n, 3)).astype(float)
    p = np.clip(x+rng.integers(-48, 49, x.shape)*.25, 1., 254.)
    q = np.clip(p+rng.integers(-48, 49, x.shape)*.25, 1., 254.)
    y, exact = target(x, p, q)
    raw = store(y, True)
    fixed, valid = choose(x, q, y)
    new = store(fixed, True)
    for key in ("P", "Q"):
        rows, guards = [], []
        for v in np.vstack([-np.eye(3), np.eye(3)]):
            qq = q+v if key == "Q" else q
            z, good = target(x, p+v if key == "P" else p, qq)
            adj, hit = choose(x, qq, z)
            old_step = store(z, True)-raw
            new_step = store(adj, True)-new
            old_jump = abs(opp(old_step)).max(1) > 1
            jump = abs(opp(new_step)).max(1) > 1
            certified = exact & good & valid & hit
            check(not (certified & jump).any(), "certified step")
            rows.append((n, certified.sum(), (old_jump & certified).sum(), old_jump.sum(),
                         (old_jump & ~jump).sum(), (~old_jump & jump).sum(), jump.sum(),
                         norm(old_step).sum(), norm(new_step).sum(),
                         (robust(old_step, new_step, 0) > 0).sum(), (robust(old_step, new_step, 1) > 0).sum()))
            bounds = []
            for step in (new_step, store(adj, True)-raw):
                for radius in (None, 0, 1):
                    selected = pair_limit(old_step, step, radius)
                    diff = norm(old_step)-norm(step)
                    bounds.extend([selected.sum(), diff[selected].sum()])
            guards.append(bounds)
        print(key, np.sum(rows, axis=0).tolist())
        print(key, "two ends, right end only", np.sum(guards, axis=0).reshape(2, 3, 2).tolist())


def trace():
    doc = json.loads((D/"evidence/brakeprobe33.json").read_bytes())
    records = doc["records"]
    # Prior V3 codes are used only for evaluation after each single-point decision.
    for name in ("pinion", "shuttle"):
        stream = [f[side][name] for rec in records for f in rec["frames"][1:]
                  for side in ("event", "control")]
        get = lambda k: np.asarray([d[k] for d in stream])*255.
        x, q, y = get("x"), np.clip(get("o"), 0, 255), get("output")
        saved = np.array([d["rgb8"] for d in stream])
        check(np.array_equal(store(y, True), saved), "reference bytes")
        print(name, "nearest disagreements", int((store(y, False) != saved).sum()))
        base = y.reshape(-1, 4, 2, 3)
        print("first raw step", np.diff(opp(base[0, :2, 0]), axis=0).round(6).tolist())
        change = abs(np.diff(opp(base[:, :, 0]), axis=1)).max(-1)
        ref = np.array([r["counts"]["V3"]["event"][:4] for r in records])
        stable = (np.diff(opp(ref), axis=1) == 0).all(-1)
        print("impossible with common phase", int((stable & (change > 1+4*(.5+255/2048))).sum()))
        for mode in ("base", "phase", "protected"):
            z, ok = choose(x, q, y, protect=mode == "protected")
            if mode == "base":
                z = y
                ok = (opp(saved) == np.floor(opp(y)+.5)).all(1)
            ev, ctl = store(z, True).reshape(-1, 4, 2, 3).transpose(2, 0, 1, 3)
            jump = np.abs(np.diff(opp(ev), axis=1)).max(-1) > 1
            energy = norm(np.diff(ev-ctl, axis=1))
            print(mode, int(ok.sum()), int((z != y).any(1).sum()), int(stable.sum()),
                  int((stable & jump).sum()), energy.sum(0).tolist(), energy[0].tolist())


if __name__ == "__main__":
    for path, h in PINS.items():
        check(sha256((D/path).read_bytes()).hexdigest() == h, path)
    trace()
    run_bank()
