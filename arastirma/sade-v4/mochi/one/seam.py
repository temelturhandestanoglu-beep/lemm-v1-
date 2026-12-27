"""Check recorded 1.00 stripe runs. Never launch a driver or a graph."""
import argparse
from hashlib import sha256
import importlib.util
import json
from pathlib import Path
import re

import numpy as np

HERE = Path(__file__).resolve().parent
MOCHI = HERE.parent
REAL = MOCHI / "evidence/real"
LAB = Path("/workspace/scratch/mochi40")
FIRST = {"small": "062a0dcc2753975350ec1fa54303f6cd6583fd213a8a310c223668ebcfd4fbb4",
         "silver": "f01343a7c952e2d9d3302d1491f829549e02ca494d523e35925a952fd743fa4e"}
WAVE = "8bc2690533e56afa4b74ac38e1c00f341a8cab7e1bc65d267444f4eed8c734c0"
BUILD = "95728a63f0d000e0d999667146b848e165b1d9500e35902d92ad1da9d2b25b61"


def helper(path):
    spec = importlib.util.spec_from_file_location("seam_"+path.stem, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


b = helper(MOCHI/"build.py")
w = helper(MOCHI/"wavecheck.py")
one = helper(HERE/"one_shader.py")


def check(ok, msg):
    if not ok:
        raise ValueError(msg)


def digest(path):
    check(path.is_file() and not path.is_symlink(), f"Missing or linked file: {path}")
    return b.sha(path)


def load(path, pin=None):
    if pin is not None:
        check(digest(path) == pin, f"Unexpected SHA: {path}")
    return json.loads(path.read_bytes())


def source(t):
    y, x = np.ogrid[:320, :320]
    stripe = (x >= 32+8*t) & (x < 56+8*t) & (y >= 21) & (y < 300)
    rg = np.broadcast_arrays(x % 32, y % 32, (x ^ y) % 32)
    pic = 32+np.stack(rg, -1).astype(np.int32)
    pic[stripe] = [240, 190, 100]
    return pic, stripe


def identity(r, model, method):
    check(r["model"] == model and r["method"] == method and r["scene"] == "stripe"
          and r["frames"] == 8 and type(r["strength"]) is int and r["strength"] == 1,
          "Only the same trained network, stripe and strength 1 are comparable")


def confirm(folder, r, launch, signature):
    hashes = {p: digest(folder/p) for p in ("files.sha256", "status", "launch.json", "run.log",
                                             "record.json", "colour.rgba")}
    check(load(folder/"record.json") == r and r["size"] == [320, 320], "Capture identity")
    check(load(folder/"launch.json") == launch == {k:r[k] for k in launch}, "Launch differs")
    check((folder/"files.sha256").read_text() == signature, "Wrong shader or model path")
    check(hashes["run.log"] == r["log_sha256"] and hashes["colour.rgba"] == r["rgba_sha256"],
          "Unexpected output SHA")
    log = (folder/"run.log").read_text()
    w.validate(log, int((folder/"status").read_text()))
    lines = log.splitlines()
    model = r["model"]
    net, steps = ("CC_SMALL_FP8", 77) if model == "small" else ("CC_SILVER_AARDWOLD", 153)
    check(lines[-1] == "TRAINED_SMOKE_PASS" and
          all(lines.count(k) == 1 for k in ("scene=stripe", "Sade slot=3 strength=1",
              f"[nr] network {net} (caller)", f"model={model.title()} steps={steps} extent=320x320"))
          and f"{steps-1} of {steps-1} layers have a kernel" in log
          and not re.search("fallback|bypassed|device lost|SYNC-HAZARD|Validation (Warning|Error)", log, re.I),
          "Unverified runtime")
    path = folder/"colour.rgba"
    check(path.stat().st_size == 8*320*320*4, "Wrong RGBA8 size")
    rgba = np.memmap(path, dtype=np.uint8, mode="r", shape=(8, 320, 320, 4))
    check((rgba[..., 3] == 255).all() and [sha256(frame).hexdigest() for frame in rgba] == r["frame_sha256"],
          "Changed alpha or frame order")
    rows = r["measurements"]
    check(len(rows) == 8 and rows[-1][3] > 0, "Incomplete history")
    for t, (n, c, d, h, changed, lo, hi) in enumerate(rows):
        check(n == t and c == (2 if not t else 1) and d == c*steps and
              0 <= h-(rows[t-1][3] if t else 0) <= c, "Unexpected calls")
        check(lines.count(f"frame={n} calls={c} dispatches={d} cumulative_history={h} "
                          f"changed={changed} R={lo}..{hi}") == 1, "Counter mismatch")
        rgb = rgba[t, ..., :3]
        check(changed == np.any(rgb != source(t)[0], -1).sum() and
              lo == rgb[..., 0].min() and hi == rgb[..., 0].max(), "Unexpected input or range")
    return rgba[..., :3], hashes


def recordings(lab, model, report, pin):
    base = load(REAL/f"{model}-1-v3-event.json", FIRST[model])
    doc = base if report is None else load(report, pin)
    check(doc["input"] == "stripe" and doc["frames"] == 8 and doc["model"] == model
          and doc["strength"] == 1 and doc["methods"]["v3"] == base["methods"]["v3"], "Reference mismatch")
    wave = load(MOCHI/"evidence/wave40b.json", WAVE)
    bundle = load(HERE/"build.json", BUILD)
    check(digest(HERE/"one_shader.py") == bundle["program"], "Shader generation code")
    wd = lab/"large"/("wave-"+wave["driver_sha256"][:16])
    check(load(wd/"verified.json") == wave and digest(wd/"icd.json") == wave["icd_sha256"]
          and digest(lab/"large"/w.DRIVER) == wave["driver_sha256"], "Wrong driver")
    host = lab/"large/build/trained"
    check(digest(host) == wave["host_sha256"], "Wrong host")
    proof = dict(report_sha256=pin, reference=FIRST[model], build=BUILD, driver=wave["driver_sha256"],
                 wave_record=WAVE, methods={})
    signals = []
    for method in (("v3",) if report is None else ("v3", "chime")):
        check(method in doc["methods"], "Missing method, no substitution")
        name, weight = b.MODEL[model]
        root = model if method == "v3" else model+"-chime"
        folder = lab/("build/renodx/v3" if method == "v3" else "power41/overlays/chime")
        one.common(folder)
        pins = dict(zip(b.PAIR, b.PAIRS["v3"][1:])) if method == "v3" else bundle["shaders"][method]
        files = {host: wave["host_sha256"]}
        for k in b.PAIR:
            files[folder/k] = pins[k]
        files[lab/"power41/1"/root/"dlssnr-amd"/name] = weight
        check(all(digest(p) == h for p, h in files.items()), "Wrong host, weight or SPIR-V")
        launch = dict(frames=8, scene="stripe", model=model, strength=1, method=method, env=wave["env"],
                      driver=wave["driver_sha256"], files={p.name:h for p, h in files.items()})
        signature = "".join(f"{h}  {p}\n" for p,h in files.items())
        rows = doc["methods"][method]["records"]
        check(len(rows) == 2, "Two complete repeats required")
        rec = proof["methods"][method] = dict(launch=launch, frame_sha256=rows[0]["frame_sha256"])
        raw = []
        for r, trial in zip(rows, ("power", "powerrep")):
            identity(r, model, method)
            rgb, rec[trial] = confirm(wd/f"p1-{model}-{method}-{trial}", r, launch, signature)
            raw.append(rgb)
        check(np.array_equal(*raw) and rows[0]["measurements"] == rows[1]["measurements"],
              "Nonmatching repeats")
        signals.extend(raw if report is None else [raw[0]])
    return signals, proof, doc


def sides(a, axis):
    return (a[:, :-1], a[:, 1:]) if axis == "x" else (a[:-1, :], a[1:, :])


def edge(a, axis):
    lo, hi = sides(a, axis)
    return hi-lo


def dot(a, b):
    return (a*b).sum(-1, dtype=np.int32)


def colour(a):
    return a[..., ::2]-a[..., 1:2]


def masks(wall, stripe, opened, axis):
    y, x = np.ogrid[:wall.shape[0], :wall.shape[1]]
    coord = x[:, 1:] if axis == "x" else y[1:]
    l, r = sides(wall, axis)
    a, b = sides(stripe, axis)
    o, u = sides(opened, axis)
    never = l & r
    return dict(boundary=never & (coord%16 == 0), interior=never & (coord%16 != 0),
                only16=never & (coord%32 == 16), repeat32=never & (coord%32 == 0),
                contour=a ^ b, flat=a & b, reveal=o & u)


def gradient(src, v, cur):
    p, q, a = dot(src, src), dot(v, v), dot(cur, cur)
    alignment = dot(v, cur)
    before, after = dot(src, v), dot(src, cur)
    delta = dot(cur-v, cur-v)
    err0, err = p+q-2*before, p+a-2*after
    return dict(source=p, v3=q, compared=a, difference=delta,
                weaker=a < q, stronger=a > q, v3_edges=q > 0,
                lost=(q > 0) & (a == 0), reversed=alignment < 0, added=(q == 0) & (a > 0),
                v3_error=err0, error=err, closer=err < err0, farther=err > err0,
                new_reverse=(after < 0) & (before >= 0), old_reverse=before < 0,
                new_source_flat=(a == 0) & (q > 0) & (p > 0))


def accumulate(out, fields, mask, t, axis):
    n = int(mask.sum())
    out["n"] = out.get("n", 0)+n
    for key, a in fields.items():
        out[key] = out.get(key, 0)+int(a[mask].sum(dtype=np.int64))
    loss = fields["error"]-fields["v3_error"]
    out.setdefault("worst_loss", None)
    if n and out["farther"]:
        z = np.where(mask, loss, 0)
        if z.max() > (out["worst_loss"] or {}).get("increase", 0):
            y, x = map(int, np.unravel_index(z.argmax(), z.shape))
            out["worst_loss"] = dict(frame=t, x=x, y=y, axis=axis, increase=int(z[y,x]))


def rms(n, denom):
    return round((n/denom)**.5, 8) if denom else None


def detail(v, cur):
    check(v.shape == cur.shape == (8, 320, 320, 3) and v.dtype == cur.dtype == np.uint8, "RGB8")
    wall = ~np.logical_or.reduce([source(t)[1] for t in range(8)])
    groups, frames = {}, []
    last = None
    for t in range(8):
        src, stripe = source(t)
        opened = last & ~stripe if last is not None else np.zeros_like(stripe)
        a, b = v[t].astype(np.int32), cur[t].astype(np.int32)
        d = b-a
        frames.append(dict(t=t, changed=int(np.any(d != 0, axis=-1).sum()),
                           rgb=rms(int(dot(d, d).sum()), d.size),
                           colour=rms(int(dot(colour(d), colour(d)).sum()), d.size*2//3),
                           max_rgb=int(abs(d).max())))
        for axis in ("x", "y"):
            zones = masks(wall, stripe, opened, axis)
            for space, transform in (("rgb", lambda a:a), ("colour", colour)):
                fields = gradient(*(transform(edge(m, axis)) for m in (src, a, b)))
                for label, mask in zones.items():
                    if not t and label == "reveal":
                        continue
                    for period in ("all", "first" if not t else "later"):
                        key = "/".join((period, space, axis, label))
                        accumulate(groups.setdefault(key, {}), fields, mask, t, axis)
        last = stripe
    for key, row in groups.items():
        denom = (3 if "/rgb/" in key else 2)*row["n"]
        for stat in ("source", "v3", "compared", "difference", "v3_error", "error"):
            row[stat+"_rms"] = rms(row[stat], denom)
    return dict(frames=frames, groups=groups)


def moving(v, cur):
    """Compare consecutive contour gradients after translating the old contour 8 pixels."""
    rows = []
    old = {}
    for t in range(8):
        src, mask = source(t)
        for axis in ("x", "y"):
            lo, hi = sides(mask, axis)
            y, x = np.nonzero(lo ^ hi)
            now = [edge(pic, axis)[y, x] for pic in (src, v[t].astype(np.int32), cur[t].astype(np.int32))]
            if t:
                py, px, previous = old[axis]
                check(np.array_equal(py,y) and np.array_equal(px+8,x), "Contour tracking")
                # Adjacent wall pixels differ at consecutive times. Separate that known source motion.
                ds, dv, dc = [a-b for a,b in zip(now, previous)]
                for key, op in (("rgb", lambda a:a), ("colour", colour)):
                    u, z = op(dv-ds), op(dc-ds)
                    baseline, compared = dot(u,u), dot(z,z)
                    rows.append(dict(t=t, axis=axis, signal=key, pairs=len(y),
                                     v3=int(baseline.sum()), compared=int(compared.sum()),
                                     higher=int((compared>baseline).sum()), lower=int((compared<baseline).sum()),
                                     stable_v3=int((baseline==0).sum()),
                                     new_step=int(((baseline==0) & (abs(z).max(-1)>1)).sum())))
            old[axis] = y, x, now
    return rows


def report(lab, model, candidate, pin):
    check(candidate is None or pin, "Supply the matched Chime report SHA")
    (v, cur), proofs, doc = recordings(lab, model, candidate, pin)
    null = candidate is None
    other = "v3" if null else "chime"
    scores = detail(v, cur)
    scores["moving"] = moving(v, cur)
    for method, which in (("v3", "v3"), (other, "compared")):
        ref = doc["methods"][method]["metrics"]
        if which == "compared":
            check([r["rgb"] for r in scores["frames"]] == ref["frame_rms_vs_v3"], "Wrong frame RMS")
        for key, previous in ref["wall_edges"].items():
            axis, zone = key.split("_")
            r = scores["groups"][f"all/rgb/{axis}/{zone}"]
            check(r["n"] == previous["n"] and r[which+"_rms"] == previous["edge_rms"],
                  "Wall support or gradient mismatch")
            if which == "compared":
                check(r["difference_rms"] == previous["delta_vs_v3"] and
                      r["error_rms"] == previous["delta_vs_source"], "Wall differences disagree")
    if null:
        check(all(r["changed"] == 0 for r in scores["frames"]) and
              all(r["difference"] == 0 for r in scores["groups"].values()), "Null differs")
    return dict(kind="V3-repeat-null" if null else "V3-Chime", strength=1, model=model,
                identity=proofs, measurements=scores,
                scripts={p.name:digest(p) for p in
                         (Path(__file__), HERE/"one_shader.py", MOCHI/"build.py", MOCHI/"wavecheck.py")})


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--lab", type=Path, default=LAB)
    p.add_argument("--model", choices=FIRST, required=True)
    mode = p.add_mutually_exclusive_group(required=True)
    mode.add_argument("--null", action="store_true")
    mode.add_argument("--report", type=Path, help="matched.py report containing V3 and Chime")
    p.add_argument("--pin", help="independent SHA256 of matched.py report")
    p.add_argument("--out", type=Path, required=True)
    a = p.parse_args()
    check(not (a.null and a.pin), "Use --pin only with --report")
    doc = report(a.lab.resolve(), a.model, a.report, a.pin)
    output = json.dumps(doc, allow_nan=False, sort_keys=True, indent=1)+"\n"
    if a.out.exists():
        check(a.out.read_text() == output, "Saved comparison changed")
    else:
        with a.out.open("x") as f:
            f.write(output)
    print(a.model, doc["kind"], digest(a.out))


if __name__ == "__main__":
    main()
