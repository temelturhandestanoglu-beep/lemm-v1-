"""Read-only, integer recount of stable-V3 colour jumps on the never-covered wall."""
import argparse
import hashlib
import importlib.util
import json
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
D = HERE.parent
LAB = Path("/workspace/scratch/mochi40")
SILVER = "339535b2843c5fafaa8c211a16dbcaef9f6308a65f3dfeb7b6432c06f3772128"
STRIPE = "9047f8a31e5dedee51c019e2822e8306a7b4f977541d4e0647ec6d61544a0765"
WAVE = "8bc2690533e56afa4b74ac38e1c00f341a8cab7e1bc65d267444f4eed8c734c0"


def helper(name):
    spec = importlib.util.spec_from_file_location("phase_"+name, D/(name+".py"))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


build = helper("build")
wave = helper("wavecheck")


def check(ok, message):
    if not ok:
        raise ValueError(message)


def sha(p):
    check(p.is_file() and not p.is_symlink(), f"Missing or linked file: {p}")
    return build.sha(p)


def read(p):
    return json.loads(p.read_bytes())


def wall():
    y, x = np.ogrid[:320, :320]
    # Union of all eight rectangles is [32,112) x [21,300).
    return (x < 32) | (x >= 112) | (y < 21) | (y >= 300)


def source(t, bare):
    y, x = np.ogrid[:320, :320]
    grid = np.empty((320, 320, 3), dtype=np.uint8)
    grid[..., 0], grid[..., 1], grid[..., 2] = 32+x%32, 32+y%32, 32+(x ^ y)%32
    if not bare:
        grid[21:300, 32+8*t:56+8*t] = (240, 190, 100)
    return grid


def validate_run(folder, r, launch, signature, trial):
    expected = {key: r[key] for key in launch}
    check(expected == launch and r["size"] == [320, 320], "Wrong run identity")
    check(read(folder/"record.json") == r, "Run record mismatch")
    check((folder/"files.sha256").read_text() == signature, "Input paths or SHA differ")
    files = ["record.json", "files.sha256", "colour.rgba", "status", "run.log"]
    if (folder/"launch.json").exists():
        files.append("launch.json")
        check(read(folder/"launch.json") == launch, "Run launch differs")
    else:
        check(trial == "c" and r["method"] == "v3", "Missing launch")
    digests = {p: sha(folder/p) for p in files}
    check(digests["colour.rgba"] == r["rgba_sha256"] and digests["run.log"] == r["log_sha256"],
          "Raw or log mismatch")
    text = (folder/"run.log").read_text()
    wave.validate(text, int((folder/"status").read_text()))
    lines = text.splitlines()
    model, bare = r["model"], r["scene"] == "bare"
    layers, label = (152, "CC_SILVER_AARDWOLD") if model == "silver" else (76, "CC_SMALL_FP8")
    check(lines[-1] == "TRAINED_SMOKE_PASS" and lines.count("scene="+r["scene"]) == 1
          and lines.count("Sade slot=3 strength=3") == 1
          and lines.count(f"[nr] network {label} (caller)") == 1
          and lines.count(f"model={model.title()} steps={layers+1} extent=320x320") == 1
          and f"{layers} of {layers} layers have a kernel" in text, "Log identity")
    check((folder/"colour.rgba").stat().st_size == 8*320*320*4, "Bad frame size")
    a = np.memmap(folder/"colour.rgba", mode="r", dtype=np.uint8, shape=(8, 320, 320, 4))
    check((a[..., 3] == 255).all() and [hashlib.sha256(f).hexdigest() for f in a] == r["frame_sha256"],
          "Frame hashes/alpha")
    check(len(r["measurements"]) == 8, "Frame counters")
    for t, (n, c, d, h, changed, lo, hi) in enumerate(r["measurements"]):
        check(n == t and c == 1+(not t) and d == c*(layers+1), "Network calls")
        check(lines.count(f"frame={t} calls={c} dispatches={d} cumulative_history={h} "
                          f"changed={changed} R={lo}..{hi}") == 1, "Counters mismatch")
        check(changed == np.any(a[t, ..., :3] != source(t, bare), axis=-1).sum()
              and a[t, ..., 0].min() == lo and a[t, ..., 0].max() == hi, "Wrong inputs or range")
    return a, digests


def inputs(lab, model, event, twins, pin, twin_pin):
    check(sha(event) == pin and sha(D/"evidence/wave40b.json") == WAVE, "Prior SHA mismatch")
    prior, w = read(event), read(D/"evidence/wave40b.json")
    check(prior["input"] == "stripe" and prior["strength"] == 3 and prior["model"] == model
          and prior["frames"] == 8, "Matched report identity")
    wd = lab/"large"/("wave-"+w["driver_sha256"][:16])
    check(read(wd/"verified.json") == w and sha(wd/"icd.json") == w["icd_sha256"]
          and sha(lab/"large"/wave.DRIVER) == w["driver_sha256"], "Driver mismatch")
    ident = dict(wave_sha256=WAVE, driver=w["driver_sha256"], icd=w["icd_sha256"],
                 report=pin, methods={})
    if twins:
        check(sha(twins) == twin_pin, "Twin report SHA mismatch")
        paired = read(twins)
        check(paired["model"] == model and paired["frames"] == 8
              and paired["host_sha256"] == sha(D.parent/"real/trained.cpp")
              and paired["script_sha256"] == sha(D/"stripe.py"), "Wrong paired report")
        ident["stripe_report"] = twin_pin
    archive = {}
    weight_name, weight_sha = build.MODEL[model]
    weights = lab/"assets"/model/"dlssnr-amd"/weight_name
    check(sha(weights) == weight_sha, "Wrong model")
    host = lab/"large/build/trained"
    check(sha(host) == w["host_sha256"], "Wrong host")
    for method in ("v3", "spar"):
        files = {host: w["host_sha256"]}
        for filename, digest in zip(build.PAIR, build.PAIRS[method][1:], strict=True):
            shader = lab/"build/renodx"/method/filename
            check(sha(shader) == digest, "Wrong shader")
            files[shader] = digest
        files[weights] = weight_sha
        signature = "".join(f"{digest}  {p}\n" for p, digest in files.items())
        base = dict(model=model, method=method, frames=8, strength=3, env=w["env"], driver=w["driver_sha256"],
                    files={p.name: v for p, v in files.items()})
        details = ident["methods"][method] = dict(identity=base, runs={})
        first = "c" if method == "v3" else "event"
        pairs = [("stripe", [first, "repeat"], prior["methods"][method]["records"])]
        if twins:
            path = twins.parent/f"{model}-3-{method}.json"
            details["twin_manifest"] = sha(path)
            check(sha(wd/f"{model}-{method}.json") == sha(path), "Twin archive differs")
            full = read(path)
            check(pairs[0][2] == [full[first], full["repeat"]], "Twin series differs from event reference")
            pairs.append(("bare", ["twin", "twin2"], [full["twin"], full["twin2"]]))
        for scene, trials, rows in pairs:
            traces = []
            for trial, row in zip(trials, rows, strict=True):
                name = f"{model}-{method}-{trial}"
                rgba, digests = validate_run(wd/name, row, dict(base, scene=scene), signature, trial)
                details["runs"][trial] = dict(sha=digests, frames=row["frame_sha256"])
                traces.append(rgba)
            check(np.array_equal(*traces) and rows[0]["measurements"] == rows[1]["measurements"],
                  "Repeat differs")
            if twins:
                original = paired["methods"][method]["files"]["event" if scene == "stripe" else "bare"]
                check(original["sha256"] == rows[0]["rgba_sha256"] and
                      Path(original["path"]) == wd/f"{model}-{method}-{trials[0]}/colour.rgba",
                      "Paired report has a different path or RGB stream")
            archive[method, scene] = traces[0][..., :3]
    return archive, ident, prior["methods"]["spar"]["metrics"]


def deltas(rgb):
    # Signed differences in code values. Never subtract uint8 samples in place.
    diff = np.subtract(rgb[1:], rgb[:-1], dtype=np.int16)
    return diff[..., ::2]-diff[..., 1:2]


def magnitude(z):
    return abs(z).max(axis=-1)


def rate(n, k):
    return {"stable": int(n), "new": int(k), "percent": round(100*int(k)/int(n), 6) if n else None}


def tabulate(label, hit, names):
    base = np.bincount(label, minlength=len(names))
    events = np.bincount(label[hit], minlength=len(names))
    return {name: rate(n, k) for name, n, k in zip(names, base, events, strict=True)}


def pairwise(stable, hit):
    # Adjacent end frames 2/3, 4/5 and 6/7 with the same location eligible at both endpoints.
    both = stable[1::2] & stable[2::2]
    a, b = hit[1::2][both], hit[2::2][both]
    return dict(n=len(a), even_only=int((a & ~b).sum()), odd_only=int((b & ~a).sum()),
                both=int((a & b).sum()), neither=int((~a & ~b).sum()))


def bins(t, y, x):
    # Distance to either rectangle touched by the step, not to an object-free twin.
    dx = np.maximum(32+8*(t-1)-x, x-(55+8*t))
    dy = np.maximum(21-y, y-299)
    nearest = np.maximum(dx, dy)
    path = np.maximum(np.maximum(32-x, x-111), dy)
    dist = lambda z: np.searchsorted([4, 16, 32, 64, 128], z)
    d = ["1..4", "5..16", "17..32", "33..64", "65..128", "129+"]
    a, b = np.minimum(x%16, 15-x%16), np.minimum(y%16, 15-y%16)
    e = np.minimum(a, b)
    seam = ((x%32 == 31) | (x%32 == 0) | (y%32 == 31) | (y%32 == 0))
    center = np.maximum(abs(2*x-319), abs(2*y-319))//80
    return {
        "frame": (t-1, list("1234567")),
        "parity": (t%2, ["even", "odd"]),
        "spatial_parity": (2*(y%2)+x%2, ["00", "01", "10", "11"]),
        "block_border": ((a == 0).astype(int)+2*(b == 0), ["inside", "x", "y", "corner"]),
        "block_depth": (e, list("01234567")),
        "texture_seam": (np.where(seam, 2, np.where(e == 0, 1, 0)), ["inside", "16_only", "32"]),
        "screen_center": (center, ["0..39", "40..79", "80..119", "120..159"]),
        "stripe_step": (dist(nearest), d), "stripe_sweep": (dist(path), d),
    }


def control(rows, ix, hit, ds, x, y, t):
    vb, sb = (rows[key, "bare"] for key in ("v3", "spar"))
    same = np.ones(len(hit), dtype=bool)
    for k in ("v3", "spar"):
        for end in (t-1, t):
            same &= (rows[k, "stripe"][end, y, x] == rows[k, "bare"][end, y, x]).all(-1)
    all_stable = (magnitude(deltas(vb)) == 0) & wall()
    bare_d = deltas(sb)
    all_hit = all_stable & (magnitude(bare_d) > 1)
    stable, db = all_stable[ix], bare_d[ix]
    same_delta = (ds == db).all(-1)
    repeat = magnitude(db) > 1
    def sub(m):
        return rate(m.sum(), (m & hit).sum())
    def by_phase(mask):
        return {which: rate(n.sum(), (n & mask).sum())
                for which, n in (("even", stable & (t%2 == 0)), ("odd", stable & (t%2 != 0)))}
    return dict(identical_rgb=sub(same), different_rgb=sub(~same), v3_bare_stable=sub(stable),
                independent_bare=rate(all_stable.sum(), all_hit.sum()),
                bare_frames=[rate(s.sum(), h.sum()) for s, h in zip(all_stable, all_hit)],
                parity_event=by_phase(hit), parity_bare=by_phase(repeat),
                bare_paired=pairwise(all_stable, all_hit),
                stable_bare_new=int((stable & repeat).sum()),
                both_jump=int((stable & repeat & hit).sum()),
                same_signed_jump=int((stable & same_delta & hit).sum()),
                event_only=int((stable & hit & ~repeat).sum()),
                bare_only=int((stable & ~hit & repeat).sum()),
                unstable_v3_bare=int((~stable & hit).sum()),
                changed_colour_step=int((hit & ~same_delta).sum()))


def analyse(rows):
    v, a = (rows[method, "stripe"] for method in ("v3", "spar"))
    stable = (magnitude(deltas(v)) == 0) & wall()
    jump = deltas(a)
    all_hits = stable & (magnitude(jump) > 1)
    ix = np.nonzero(stable)
    z, y, x = ix
    t = z+1
    dv = np.subtract(v[t, y, x], v[z, y, x], dtype=np.int16)
    da = np.subtract(a[t, y, x], a[z, y, x], dtype=np.int16)
    ds = jump[ix]
    mag, hit = magnitude(ds), all_hits[ix]
    labels = bins(t, y, x)
    labels.update(v3_rgb=(np.sign(dv[:, 1])+1, ["down", "unchanged", "up"]),
                  spar_rgb=(np.minimum(magnitude(da), 2), ["zero", "one", "over1"]))
    tables = {k: tabulate(b, hit, names) for k, (b, names) in labels.items()}
    matched = {}
    for key in ("texture_seam", "stripe_sweep", "block_depth"):
        classes, names = labels[key]
        matched[key] = {kind: tabulate(classes[keep], hit[keep], names)
                        for kind, keep in (("even", t%2 == 0), ("odd_after1", (t > 1) & (t%2 != 0)))}
    repeated = all_hits.sum(0)
    hist = np.bincount(repeated[wall()], minlength=8)
    check(hist @ np.arange(8) == hit.sum(), "Recurrence count")
    maximum = None
    if hit.any():
        j = int(mag.argmax())
        maximum = dict(t=int(t[j]), y=int(y[j]), x=int(x[j]), code=int(mag[j]))
    out = dict(total=rate(hit.size, hit.sum()), peak=maximum, partitions=tables,
               parity_cross=matched, paired=pairwise(stable, all_hits), wall_repeat=hist.tolist(),
               event_size=np.bincount(mag[hit]).tolist(),
               max_hits_at_pixel=int(repeated.max()))
    if maximum:
        stamp = (slice(maximum["t"]-1, maximum["t"]+1), maximum["y"], maximum["x"])
        out["peak_rgb"] = {"/".join(key): v[stamp].tolist() for key, v in rows.items()}
    unit = hit & (magnitude(da) == 1)
    check(np.all((da[unit, 1:2]*da[unit, ::2] == -1).any(-1)), "Opposite unit step identity")
    out["unit_events"] = dict(count=int(unit.sum()), green_up=int((unit & (da[:, 1] > 0)).sum()),
                              green_down=int((unit & (da[:, 1] < 0)).sum()))
    if ("spar", "bare") in rows:
        out["twins"] = control(rows, ix, hit, ds, x, y, t)
    return out


def run(model, lab, event, pin, twins, twin_pin):
    rows, ident, expected = inputs(lab, model, event, twins, pin, twin_pin)
    summary = analyse(rows)
    colour = expected["colour"]
    check(int(wall().sum())*8 == expected["wall_n"] and
          [r["new"] for r in summary["partitions"]["frame"].values()] == colour["per_step_new"]
          and summary["total"]["stable"] == colour["stable"] and summary["total"]["new"] == colour["new"]
          and summary["peak"] == colour["new_peak"], "Independent recount disagrees")
    return dict(model=model, strength=3, file_sha={p.name: sha(p) for p in
                (Path(__file__), D/"build.py", D/"wavecheck.py", D/"matched.py")},
                verified=ident, scope="stripe+bare" if twins else "stripe", diagnostics=summary)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--model", choices=("silver", "small"), default="silver")
    p.add_argument("--lab", type=Path, default=LAB)
    p.add_argument("--event", type=Path)
    p.add_argument("--pin", help="Matched event report SHA, required for Small")
    p.add_argument("--twins", type=Path, help="Path to the paired stripe report with adjacent run records")
    p.add_argument("--twin-pin", help="Paired report SHA, required with --twins for Small")
    p.add_argument("--out", required=True, type=Path)
    args = p.parse_args()
    event = args.event or D/f"evidence/real/{args.model}-3-v3-spar-event.json"
    pin = args.pin or (SILVER if args.model == "silver" else None)
    check(pin is not None, "Supply --pin")
    twin_pin = args.twin_pin or (STRIPE if args.model == "silver" else None)
    check(not args.twins or twin_pin, "Supply --twin-pin")
    data = run(args.model, args.lab.resolve(), event, pin, args.twins, twin_pin)
    content = json.dumps(data, sort_keys=True, indent=2, allow_nan=False)+"\n"
    if args.out.exists():
        check(args.out.read_text() == content, "Previous report differs")
    else:
        with args.out.open("x") as f:
            f.write(content)
    print(args.out, data["diagnostics"]["total"], data["scope"])


if __name__ == "__main__":
    main()
