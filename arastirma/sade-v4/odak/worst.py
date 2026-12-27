"""Settle ve V3 için aynı noktadaki farkları tüm akışlarda tara. Python 3, NumPy, g++ 14."""
import argparse
import hashlib
import json
import multiprocessing
import os
from pathlib import Path
import subprocess
import sys
import tempfile
from types import SimpleNamespace

sys.dont_write_bytecode = True
for variable in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ[variable] = "1"
import numpy as np
import longrun as camera
import returning
import foliage
import recoverymodel

HERE = Path(__file__).resolve().parent
LOCK = {
    "longrun_recovery": "236765f421c093fa31497e53f72e6db53ec7ef67684864ff0117ce97ccbacd16",
    "returning": "1d6a57ade8dafd5761fe42b7abdbf33b5171a6433896657904dd2a690dda012d",
    "foliage_recovery": "da4ed74bc42445a4d9d6671d411fe60f81ea687bc537928573ad40e88b702169",
}
load_native = camera.load_lib


def records():
    data = {}
    for name, digest in LOCK.items():
        raw = (HERE / "evidence" / (name + ".json")).read_bytes()
        assert hashlib.sha256(raw).hexdigest() == digest, name
        data[name] = json.loads(raw)
    assert data["returning"]["sha256"] == returning.sources()
    assert data["foliage_recovery"]["sha256"] == foliage.hashes(HERE/"recoverymodel.py")
    assert data["longrun_recovery"]["sha256"] == camera.digests([HERE/"recoverymodel.py"])
    return data


def keep(out, label, key, a, b, t, x=None, y=None):
    # Compare the two methods at the same location, never their independent maxima.
    delta = float(b) - float(a)
    if label not in out or delta > out[label][0]:
        out[label] = (delta, float(a), float(b), key, int(t),
                      None if x is None else (int(x), int(y)))


def frames(out, label, key, t, values, origin):
    i, j = np.unravel_index((values[1]-values[0]).argmax(), values.shape[1:])
    keep(out, label, key, *values[:, i, j], t, j+origin, i+origin)


def patch(values, side):
    # Difference of summed-area entries, separately for signed R, G, B.
    h, w = values.shape[1:3]
    z = np.zeros((2, h+1, w+1, 3))
    np.cumsum(values, axis=1, out=z[:, 1:, 1:])
    np.cumsum(z, axis=2, out=z)
    s = z[:, side:, side:] - z[:, :-side, side:] - z[:, side:, :-side] + z[:, :-side, :-side]
    return np.sqrt(np.mean((s/(side*side))**2, axis=-1))


def colour_step(diff):
    return abs(diff[..., [0, 2]] - diff[..., 1:2]).max(-1)


def encoded(z):
    return np.rint(z.astype(np.float16).astype(float)*255.)


def translate(z, dx, dy):
    # A constant subpixel translation over a core with the original six-pixel margin.
    m = camera.MARGIN
    sx, sy = int(np.floor(dx)), int(np.floor(dy))
    a, b = dx-sx, dy-sy
    def view(x, y):
        return z[:, m+y:z.shape[1]-m+y, m+x:z.shape[2]-m+x]
    return ((1.-b)*((1.-a)*view(sx, sy)+a*view(sx+1, sy)) +
            b*((1.-a)*view(sx, sy+1)+a*view(sx+1, sy+1)))


def camera_track(job):
    library, key, method = job
    size, rate, op, phase = key.split("/")
    w, h = map(int, size.split("x"))
    hz = int(rate)
    native = load_native(library)
    events = {}
    frame = -1
    methods = [0, method]

    def scan(width, height, channels, margin, side, dx, dy, rgb, target, previous,
             error, prior, x, before, row):
        # Read a copy of the two error frames after scoring. Do not replace the
        # simulator, its reference target, masks, model calls or history.
        nonlocal frame
        native.score(width, height, channels, margin, side, dx, dy, rgb, target,
                     previous, error, prior, x, before, row)
        frame += 1
        t = frame % (hz*camera.HALF)
        if t < hz//5:
            return
        split = "doğru" if frame < hz*camera.HALF else "kusurlu"
        label = split + " · "
        loc = key+"/"+camera.group(t/hz)
        area = np.s_[margin:-margin, margin:-margin]
        curr = error[methods, area[0], area[1]]
        pixel = np.abs(curr).max(-1)
        frames(events, label+"piksel", loc, frame, pixel, margin)
        for j, name in ((0, "RGB"), (1, "zaman")):
            if j and t/hz == 7.4:
                continue
            field = curr if not j else curr-translate(previous[methods], dx, dy)
            rms = np.sqrt(row[methods, j])
            keep(events, label+name+" kare", loc, *rms, frame)
            zones = patch(field, side)
            assert np.max(abs(zones.max((1, 2))-row[methods, 5+3*j])) < 1.e-9
            frames(events, label+name+" bölge", loc, frame, zones, margin)
        if dx == dy == 0. and t/hz != 7.4:
            a = encoded(rgb[methods, area[0], area[1]])-encoded(prior[methods, area[0], area[1]])
            step = colour_step(a)
            new = (x[area] == before[area]).all(-1) & (step[0] == 0.) & (step[1] > 1.+camera.EPS)
            assert new.sum() == row[method, 11]
            if new.any():
                frames(events, label+"yeni renk adımı", loc, frame, step*new, margin)

    # Process-local adapter for the unchanged longrun.worker. The native scorer
    # still produces the entire historical record, checked below.
    camera.load_lib = lambda _: SimpleNamespace(controls=native.controls, reproject=native.reproject, score=scan)
    try:
        result = camera.worker((library, [str(HERE/"recoverymodel.py")], w, h, hz, op, int(phase)))
    finally:
        camera.load_lib = load_native
    assert frame+1 == 2*camera.HALF*hz
    return result, events


def motion(data, jobs):
    measured = {}
    assert len(data["cases"]) == 32
    with tempfile.TemporaryDirectory() as tmp:
        library = str(Path(tmp)/"scan.so")
        subprocess.run(["g++", "-std=c++17", "-O3", "-ffp-contract=off", "-fno-strict-aliasing",
                        "-shared", "-fPIC", "-x", "c++", "-", "-o", library],
                       input=camera.NATIVE, text=True, check=True)
        tasks = [(library, k, data["names"].index("settle")) for k in data["cases"]]
        with multiprocessing.get_context("spawn").Pool(jobs) as pool:
            for (key, names, scores), events in pool.imap(camera_track, tasks):
                assert names == data["names"] and scores == data["cases"][key], key
                for label, result in events.items():
                    if label not in measured or result[0] > measured[label][0]:
                        measured[label] = result
    return measured


def picked(out, label, key, values, coords):
    # Input axes: observed positions, [V3, Settle].
    i = np.argmax(values[:, 1]-values[:, 0])
    t, y, x = coords[i]
    keep(out, label, key, *values[i], t, x, y)


def returning_scan(data):
    labels = data["names"]
    selected = [labels.index("V3"), labels.index("settle")]
    assert labels == list(returning.NAMES) and len(data["cases"]) == 192
    out = {}
    measured = 0
    for hz in returning.blind.RATES:
        for order in returning.ORDERS:
            geometry = returning.route(hz, order)
            _, y, x, times, _ = geometry
            for wall, grid in returning.walls().items():
                for op in returning.q.MODELS:
                    for phase in (0, 1):
                        samples = returning.observe(grid, op, phase, geometry, False)
                        for j, direction in enumerate(returning.PASSES):
                            key = f"{hz}/{order}/{wall}/{op}/{phase}/{direction}"
                            old = data["cases"][key]
                            assert all(old[k] == v for k, v in returning.score(samples[j]).items())
                            measured += 1
                            z = encoded(samples[j])
                            error = (z[:, :, 1]-z[:, :, 0])[:, :, selected]
                            coords = np.stack(np.broadcast_arrays(times[j], y, x), axis=-1)
                            mag = abs(error).max(-1)
                            for age in (0, 1, 2):
                                picked(out, f"yaş {age+1} piksel", key, mag[age], coords[age])
                            stepped = abs(np.diff(error[:3], axis=0)).max(-1)
                            for name, m, pos, cutoff in (("yeni alan", mag[:3], coords[:3], 2.),
                                                         ("yeni adım", stepped, coords[1:3], 1.)):
                                mask = ((m[..., 0] <= 2.) if cutoff == 2. else (m[..., 0] == 0.)) & (m[..., 1] > cutoff)
                                k = "new_area" if cutoff == 2. else "new_step"
                                assert mask.sum() == old["fp16_rgb8"][k][selected[1]]
                                if mask.any():
                                    picked(out, name, key, m[mask], pos[mask])
    assert measured == len(data["cases"])
    return out


def foliage_scan(data):
    ids = [data["names"].index(k) for k in ("V3", "settle")]
    output = {}
    assert len(data["cases"]) == 64
    for key, old in data["cases"].items():
        kind, hz, wall, op, phase = key.split("/")
        path, stopped, masks = foliage.path(foliage.sprite(kind), int(hz))
        grid = foliage.walls()[wall]
        assert old["counts"] == {k: int(m.sum()) for k, m in masks.items()}
        state = None
        static, pairs = {}, []
        for i, layer in enumerate(path):
            slot = (i+int(phase))%2
            inp = grid*(1.-layer[..., 3:])+layer[..., :3]
            args, state = foliage.d.step(inp, op, slot, 0., state)
            assert args[3] is None
            settle = recoverymodel.batch(args)["settle"]
            pred = np.stack([args[2]+foliage.q.boost(*args[:3]), settle], axis=2)
            if i < 2:
                static[slot] = pred
            pairs.append((pred, static[slot]))
        fig, blank = np.moveaxis(np.asarray(pairs), 1, 0)
        for code, fn in (("raw", lambda z: z*255.), ("fp16_rgb8", encoded)):
            stats = foliage.score(fn(fig), fn(blank), path, stopped, masks)
            for zone in ("halo", "never", "reveal", "stop", "steps"):
                for name, v in stats[zone].items():
                    saved = old[code][zone][name]
                    if isinstance(saved, list):
                        saved = [saved[i] for i in ids]
                    if name in ("mae", "colour", "rms", "frame_mean"):
                        np.testing.assert_allclose(v, saved, atol=foliage.EPS, rtol=0.)
                    else:
                        assert v == saved, (key, code, zone, name)
        e = encoded(fig)-encoded(blank)
        for region, label in (("halo", "yakın"), ("never", "hiç örtülmeyen"), ("reveal", "açılan"), ("stop", "duruş")):
            mask = masks[region]
            picked(output, label, key, abs(e[mask]).max(-1), np.argwhere(mask))
        positions = np.argwhere(masks["steps"])
        t, y, x = positions.T
        magnitude = colour_step(e[t, y, x]-e[t-1, y, x])
        picked(output, "renk adımı", key, magnitude, positions)
        event = (magnitude[:, 0] == 0.) & (magnitude[:, 1] > 1.+foliage.EPS)
        if event.any():
            picked(output, "yeni renk adımı", key, magnitude[event], positions[event])
    return output


def table(entries):
    lines = ["| Ölçü | Koşul | Kare | x, y | V3 | Settle | Artış |",
             "| --- | --- | ---: | ---: | ---: | ---: | ---: |"]
    for label, (delta, base, value, key, t, pos) in entries.items():
        xy = f"{pos[0]}, {pos[1]}" if pos else "—"
        numbers = " | ".join(f"{v:.4f}".replace(".", ",") for v in (base, value, delta))
        lines.append(f"| {label} | `{key}` | {t} | {xy} | {numbers} |")
    return "\n".join(lines)


def main():
    if not __debug__:
        raise RuntimeError("Denetimler için Python -O kullanmayın")
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--jobs", type=int, choices=(1, 2), default=2)
    p.add_argument("--show", action="store_true", help="Tabloları yazdır, WORST.md karşılaştırmasını atla")
    args = p.parse_args()
    data = records()
    tables = []
    for run in (lambda: motion(data["longrun_recovery"], args.jobs),
                lambda: returning_scan(data["returning"]), lambda: foliage_scan(data["foliage_recovery"])):
        result = table(run())
        print(result, flush=True)
        tables.append(result)
    assert records() == data
    if not args.show:
        doc = (HERE/"WORST.md").read_text()
        assert all(t in doc for t in tables)
        print("WORST.md eşleşti.")


if __name__ == "__main__":
    main()
