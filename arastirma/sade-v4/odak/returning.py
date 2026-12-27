"""Bir yüzeyde kısa ve uzun örtülme, iki nesne ve ters yönden dönüş."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import sys

sys.dont_write_bytecode = True
for key in ("OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "OMP_NUM_THREADS", "NUMEXPR_NUM_THREADS"):
    os.environ[key] = "1"
import numpy as np
import blind
import residualmodel
import recoverymodel

D = Path(__file__).resolve().parent
q, d, axis = blind.q, blind.d, blind.axis
NAMES = ("V3", "shield", "flux", "reclaim", "settle", "hinge", "balance")
SEED = 731524
ORDERS = {"SLS": (0, 1, 0), "LSL": (1, 0, 1)}
PASSES = ("east", "south", "west")
FILES = ("blind.py", "residualmodel.py", "recoverymodel.py", "echomodel.py",
         "evidence/residualweights.json", "evidence/weights.json", "evidence/gradweights.json",
         "../bagimsiz/directional.py", "../koruma/quiet/quiet.py", "../eksen/axis.py",
         "../omuz/candidates.py", "../eksen/evidence/fit.json", "../eksen/evidence/joint.json")
LOCK = "ca67b03fec91c29d2960b58be8457ada96250b52b3c77ddae4f51e6def5d4f37"


def digest(data):
    return hashlib.sha256(data).hexdigest()


def sources():
    pins = {s: digest((D/s).read_bytes()) for s in FILES}
    assert digest(json.dumps(pins, sort_keys=True).encode()) == LOCK
    pins["returning.py"] = digest(Path(__file__).read_bytes())
    return pins


def walls():
    y, x = q.R, q.C
    grain = np.random.default_rng(SEED).integers(-3, 4, size=y.shape)
    low = 14 + grain + ((x + 3*y) % 9 < 2)*4
    waves = np.rint(37 + 13*np.cos(.29*x-.63*y) + grain)
    tint = np.where(((2*x + y) % 17 < 9)[..., None], [19, -9, 6], [-8, 5, 17])
    return {"low": (low[..., None]+[1, -3, 4])/255.,
            "waves": (waves[..., None]+tint)/255.}


def route(hz, order):
    x, y = q.C-44, q.R-23
    kept = (x >= -10) & (x < 10) & (y >= -9) & (y < 9)
    n = hz//5
    frames = [np.zeros_like(x)]*4
    opened = []
    durations = []
    for j, (coord, side) in enumerate(((x,y), (y,x), (-x,y))):
        pause = ORDERS[order][j]*(hz//3)
        ticks = np.r_[np.arange(-n,1), np.zeros(pause), np.arange(1,n+1)]
        z = coord[None] - (450.*ticks/hz)[:, None, None]
        hit = (z >= -15.) & (z < 15.) & (abs(side) <= 12)
        duration = hz//15 + pause
        assert np.all(hit.sum(0)[kept] == duration)
        durations.append(duration)
        first = len(hit) - np.argmax(hit[::-1], axis=0)
        kept &= z[np.minimum(first, len(hit)-1), q.R, q.C] < -17.
        opened.append(first+len(frames))
        frames.extend(hit.astype(int)*(2 if j == 1 else 1))
    frames.extend([np.zeros_like(x)]*6)
    frames = np.stack(frames)
    row, col = np.where(kept)
    assert len(row) and np.all(((frames[1:] > 0) & (frames[:-1] == 0)).sum(0)[kept] == 3)
    times = np.stack(opened)[:, None, kept] + np.arange(6)[None, :, None]
    for v in range(-2,3):
        for u in range(-2,3):
            assert not frames[times,row+v,col+u].any()
    assert frames[times[:,0]-1,row,col].all() and not frames[:,6,7].any()
    return frames, row, col, times, durations


def observe(wall, op, phase, route, check_only):
    frames, row, col, times, durations = route
    # İki akışın geçmişi bağımsızdır. Sadece ölçüm pencerelerini sakla.
    data = np.full((*times.shape, 2, 6, 3), np.nan)
    states = [None, None]
    colors = np.array([[0, 0, 0], [214, 38, 117], [17, 198, 135]])/255.
    for t, mask in enumerate(frames):
        slot = (t+phase)%2
        event, age, nodes = np.where(times == t)
        idx = row[nodes], col[nodes]
        figure = np.where(mask[..., None] > 0, colors[mask], wall)
        checks = []
        for k, img in enumerate((wall, figure)):
            args, states[k] = d.step(img, op, slot, 0., states[k])
            x,p,b,unused,_,other,past,trust,age_in,mv = args
            assert unused is None and trust.min() == 1. and not age_in.any() and not mv.any()
            checks.append(np.stack([arr[6,7] for arr in (x,p,b,past)]))
            if not len(nodes):
                continue
            assert np.array_equal(x[idx], wall[idx])
            n = axis.around(other if slot else p-x)
            v3 = b+q.boost(x,p,b)
            data[event,age,nodes,k] = np.stack([a[idx] for a in (x,p,b,past,n,v3)], -2)
        np.testing.assert_array_equal(*checks)
    assert np.isfinite(data).all()
    slots = (times+phase)%2
    m = np.broadcast_to(axis.around(wall)[row,col,None,:], data[...,0,:].shape)
    second = np.broadcast_to(axis.support(wall)[row,col,None,:], m.shape[:-1]+(1,))
    labels = NAMES[:3] if check_only else NAMES
    result = np.full((*times.shape, 2, len(labels), 3), np.nan)
    for slot in (0,1):
        pick = slots == slot
        x,p,b,past,n,v3 = np.moveaxis(data[pick], -2, 0)
        cfg = dict(slot=slot, past=past)
        shield = axis.pic(x,p,b,n,m[pick],second=second[pick],**cfg)["shield"]
        flux = residualmodel.pic(x,p,b,**cfg)["flux"]
        candidates = {} if check_only else recoverymodel.pic(x,p,b,**cfg)
        assert tuple(candidates) == labels[3:]
        result[pick] = np.stack([v3,shield,flux,*candidates.values()], -2)
    assert np.isfinite(result).all() and result.min() >= 0. and result.max() <= 1.
    np.testing.assert_array_equal(result[:, -1, :, 0], result[:, -1, :, 1])
    return result


def score(samples):
    out = {}
    for k, arr in (("raw", samples*255.),
                   ("fp16_rgb8", np.rint(samples.astype(np.float16).astype(float)*255.))):
        error = arr[:,:,1] - arr[:,:,0]
        exposed = np.ones(error.shape[:2], bool)
        zeros = np.zeros_like(error[0])
        stats = blind.metrics(error, exposed, zeros, zeros)
        # Kontrol ve sürüklenme ölçülmedi. Yer tutucu değerler rapora girmez.
        del stats["control"], stats["static_drift"]
        stats["age3plus"] = abs(error[2:]).mean((0,1,3)).tolist()
        stats["late_peak"] = abs(error[2:]).max((0,1,3)).tolist()
        out[k] = stats
    return out


def run(check_only):
    pins = sources()
    print("Kaynak SHA-256", pins["returning.py"], "girdiler", LOCK, flush=True)
    cases, routes = {}, {}
    controls = hashlib.sha256()
    for hz in blind.RATES:
        for order in ORDERS:
            geometry = route(hz, order)
            frames, row, col, times, duration = geometry
            routes[f"{hz}/{order}"] = dict(frames=len(frames), points=len(row), dwell=duration)
            for wall_name,wall in walls().items():
                for op in q.MODELS:
                    for phase in (0,1):
                        z = observe(wall, op, phase, geometry, check_only)
                        controls.update(np.ascontiguousarray(z[..., :3, :], dtype="<f8").tobytes())
                        if check_only:
                            continue
                        for i, direction in enumerate(PASSES):
                            key = f"{hz}/{order}/{wall_name}/{op}/{phase}/{direction}"
                            cases[key] = dict(points=len(row), dwell=duration[i], **score(z[i]))
        print(hz, flush=True)
    assert pins == sources()
    report = dict(names=NAMES, sha256=pins, controls=controls.hexdigest(),
                  seed=SEED, routes=routes)
    print("V3, Shield, Flux", report["controls"], flush=True)
    if not check_only:
        assert len(cases) == 192
        report.update(cases=cases, summary=blind.summary(cases))
        report["by_duration"] = {
            label:blind.summary({k:v for k,v in cases.items() if (v["dwell"] == int(k.split('/')[0])//15) == short})
            for label,short in (("short",True),("long",False))}
        report["by_pass"] = {key:blind.summary({k:v for k,v in cases.items() if k.endswith("/"+key)})
                             for key in PASSES}
    return report


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Python -O kullanmayın")
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--controls", help="Önceki üç kontrolün ortak SHA-256 değeri")
    p.add_argument("--out", type=Path, default=D/"evidence/returning.json")
    a = p.parse_args()
    report = run(not a.controls)
    if a.controls:
        assert report["controls"] == a.controls
        a.out.write_text(json.dumps(report, allow_nan=False, separators=(",",":"))+"\n")
