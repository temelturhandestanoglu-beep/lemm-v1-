"""Önceden ayrılmış bölgelerde parlaklık, doku, kontrast ve renk yönünü karşılaştır."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import runpy
import sys

sys.dont_write_bytecode = True
for var in ("OMP_NUM_THREADS", "MKL_NUM_THREADS", "OPENBLAS_NUM_THREADS", "BLIS_NUM_THREADS"):
    os.environ[var] = "1"
import stills
import numpy as np

D = Path(__file__).resolve().parent
E = D / "evidence"
ROOT = D.parent
CONTROL = {"V3": "stills", "shield": "stills", "track": "stills_grad",
           "settle": "stills_recovery", "combined": "stills_invariant"}
PHASES = (3, 2, 1)
EPS = 1.e-10
AXES = (1, 2)
RMS = ("rgb", "light", "detail", "contrast", "range", "chroma")
COUNTS = ("above", "below", "outside", "introduced", "removed", "eligible", "undefined")
LOSSES = (*RMS, "outside", "direction", "peak")


def digest(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def sources(files):
    paths = [D / f for f in ("material.py", "stills.py", "gradmodel.py", "fitmodel.py",
             "recoverymodel.py", "residualmodel.py", "echomodel.py", "invariantmodel.py",
             "invarianttrain.py")]
    paths += [ROOT / f for f in ("koruma/settled.py", "koruma/model.py", "koruma/quiet/quiet.py",
              "koruma/pins.json", "omuz/still.py", "omuz/candidates.py", "eksen/axis.py",
              "eksen/evidence/fit.json", "eksen/evidence/joint.json")]
    paths += [E / (f+".json") for f in (*sorted(set(CONTROL.values())), "weights",
              "gradweights", "residualweights", "invariantweights")]
    hashes = {str(p.relative_to(ROOT)): digest(p) for p in paths}
    for i, p in enumerate(files):
        hashes[f"candidate/{i}/{p.name}"] = digest(p)
    return hashes


def spatial(a, op):
    # Ayrılabilir 5×5 pencere. Bölge sınırlarında yansıtma veya döndürme yok.
    for axis in (1, 2):
        v = np.lib.stride_tricks.sliding_window_view(a, 5, axis=axis)
        a = op(v, axis=-1)
    return a


def features(image, reference=False):
    if (image.ndim != 4 or image.shape[-1] != 3 or min(image.shape[1:3]) < 5
            or not np.isfinite(image).all() or image.min() < -1.e-12 or image.max() > 1.+1.e-12):
        raise ValueError("Geçersiz RGB dizisi")
    y = (image @ stills.axis.L) * 255.
    light = spatial(y, np.mean)
    variance = spatial(y*y, np.mean) - light*light
    # Sabit yamalarda kayan nokta yuvarlamasının yapay kontrast üretmesini önle.
    contrast = np.sqrt(np.where(variance > EPS, variance, 0.))
    detail = y[:, 2:-2, 2:-2] - light
    colour = 255. * stills.chroma(image[:, 2:-2, 2:-2])
    out = dict(rgb=image, y=y[:, 2:-2, 2:-2], light=light, detail=detail,
               contrast=contrast, colour=colour, chroma=np.hypot(colour[..., 0], colour[..., 1]))
    if reference:
        out.update(low=spatial(y, np.min), high=spatial(y, np.max))
    return out


def distance(a, t, v3):
    """Her bölge ayrı bir gözlem. İki hedefin de pencereleri yalnız hedeften gelir."""
    if a["rgb"].shape != t["rgb"].shape or v3["rgb"].shape != t["rgb"].shape:
        raise ValueError("Bölge boyutları farklı")
    def rms(z):
        return np.sqrt((z*z).mean(axis=AXES))
    def count(mask):
        return mask.sum(axis=AXES)
    def mean(z):
        return z.mean(axis=AXES)

    high = a["y"] - t["high"]
    low = t["low"] - a["y"]
    excursion = np.maximum(0., np.maximum(high, low))
    outside = excursion > 1. + EPS
    old = np.maximum(v3["y"]-t["high"], t["low"]-v3["y"]) > 1. + EPS
    eligible = t["chroma"] >= 8. - EPS
    defined = eligible & (a["chroma"] > EPS)
    x, y = a["colour"][..., 0], a["colour"][..., 1]
    u, v = t["colour"][..., 0], t["colour"][..., 1]
    angle = np.degrees(np.arctan2(abs(x*v-y*u), x*u+y*v))
    # Tanımsız açıları sıfır hatayla ödüllendirme. Payda ayrıca kaydedilir.
    angles = np.where(defined, angle, 0.).sum(axis=AXES)
    n = count(defined)
    err = dict(rgb=np.sqrt(np.mean(((a["rgb"]-t["rgb"])*255.)**2, axis=(1, 2, 3))),
               light=rms(a["light"]-t["light"]), light_bias=mean(a["light"]-t["light"]),
               detail=rms(a["detail"]-t["detail"]),
               contrast=rms(a["contrast"]-t["contrast"]),
               contrast_loss=mean(np.maximum(t["contrast"]-a["contrast"], 0.)),
               contrast_gain=mean(np.maximum(a["contrast"]-t["contrast"], 0.)),
               range=rms(excursion), peak=excursion.max(axis=AXES),
               above=count(high > 1.+EPS), below=count(low > 1.+EPS), outside=count(outside),
               introduced=count(outside & ~old), removed=count(old & ~outside),
               chroma=rms(a["chroma"]-t["chroma"]), eligible=count(eligible),
               undefined=count(eligible & ~defined),
               direction=np.divide(angles, n, out=np.full_like(angles, np.nan), where=n > 0))
    return {k: [None if np.isnan(x) else x for x in z.tolist()] for k, z in err.items()}


def summarize(records):
    # Her bölge aynı büyüklükte. Yalnız yönde geçerli piksel sayısıyla ağırlıklandır.
    names = list(records[0]["scores"])
    assert all(list(r["scores"]) == names for r in records)
    labels = [f"{r['style']}/{i}" for r in records for i in r["ids"]]
    assert len(set(labels)) == len(labels)
    result = {}
    for name in names:
        chunks = [r["scores"][name] for r in records]
        values = {key: np.asarray([v for row in chunks for v in row[key]], dtype=float)
                  for key in chunks[0]}
        if name == "V3":
            base = values
        assert np.array_equal(values["outside"], values["above"]+values["below"])
        assert np.array_equal(values["outside"]-base["outside"], values["introduced"]-values["removed"])
        row = result[name] = {}
        for k, arr in values.items():
            if k in COUNTS:
                row[k] = int(arr.sum())
            elif k == "direction":
                n = values["eligible"]-values["undefined"]
                assert np.array_equal(np.isnan(arr), n == 0)
                row[k] = float(np.nansum(arr*n)/n.sum()) if n.sum() else None
            elif k == "peak":
                row[k] = float(arr.max())
            elif k in RMS:
                row[k] = float(np.sqrt(np.mean(arr*arr)))
            else:
                row[k] = float(arr.mean())
        row["paired"] = {}
        for k in LOSSES:
            delta = values[k]-base[k]
            valid = np.isfinite(delta)
            i = int(np.nanargmax(delta)) if valid.any() else None
            # Eski RGB bölge sayacı kare hatada 1e-9 kullanır.
            worse = values[k]**2 > base[k]**2 + 1.e-9 if k == "rgb" else delta > EPS
            row["paired"][k] = dict(n=int(valid.sum()), worse=int(worse.sum()),
                                    max_delta=float(delta[i]) if i is not None else None,
                                    where=labels[i] if i is not None else None)
    return dict(tiles=len(labels), centres=104*104*len(labels), methods=result)


def modules(files):
    functions = {}
    for name, path in (("track", "gradmodel.py"), ("settle", "recoverymodel.py"),
                       ("combined", "invariantmodel.py")):
        functions[name] = runpy.run_path(str(D/path))["pic"]
    extras = []
    for p in files:
        sys.path.insert(0, str(p.parent))
        try:
            extras.append(runpy.run_path(str(p))["pic"])
        finally:
            sys.path.pop(0)
    return functions, extras


def predict(inputs, baseline, functions, extras):
    for a in inputs:
        a.flags.writeable = False
    outputs = dict(baseline)
    for name, fn in functions.items():
        outputs[name] = fn(*inputs)[name]
    for fun in extras:
        new = fun(*inputs)
        if not isinstance(new, dict) or not new or any(not isinstance(n, str) or not n for n in new):
            raise ValueError("Aday, adları ve RGB dizilerini içeren bir sözlük döndürmeli")
        if {n.lower() for n in outputs} & {n.lower() for n in new} or len({n.lower() for n in new}) != len(new):
            raise ValueError("Aday adı yineleniyor")
        outputs.update(new)
    return outputs


def run(folder, files):
    if not __debug__:
        raise RuntimeError("Denetimler açık olmalı. Python -O kullanmayın.")
    hashes = sources(files)
    functions, extras = modules(files)
    archives = {k: json.loads((E/(k+".json")).read_text()) for k in set(CONTROL.values())}
    result = dict(sha256=hashes, phases=PHASES, numpy=np.__version__, targets={})
    i, j = np.indices((8, 16))
    tile = 16*i+j
    for style in stills.STYLES:
        x, p, q, n1, n3 = stills.st.read(folder, style)
        v3 = q + stills.st.boost(x, p, q)
        second = np.broadcast_to(stills.axis.support(x), x.shape)
        ap, ax = stills.around(p-x), stills.around(x)
        for phase in PHASES:
            ids = tile[(j+2*i)%4 == phase].tolist()
            a, b, c, ref, n, m, support = [stills.sub(z, phase) for z in (x,p,q,v3,ap,ax,second)]
            shield = stills.axis.pic(a,b,c,n,m,second=support[..., :1])["shield"]
            assert a.shape == (32,108,108,3)
            outputs = predict((a,b,c), dict(V3=ref, shield=shield), functions, extras)
            samples = {k: features(stills.sub(z, phase), True) for k,z in (("N3",n3), ("N1",n1))}
            base = features(ref)
            for target in samples:
                block = result["targets"].setdefault(target, dict(groups=[], styles={}))
                block["groups"].append(dict(style=style, phase=phase, ids=ids, scores={}))
            for name, image in outputs.items():
                sample = base if name == "V3" else features(image)
                for label, target in samples.items():
                    scores = distance(sample, target, base)
                    result["targets"][label]["groups"][-1]["scores"][name] = scores
                    if name in CONTROL:
                        old = archives[CONTROL[name]]["groups"][style][str(phase)]
                        assert old["ids"] == ids
                        prev = old["rows"][name]
                        np.testing.assert_allclose(stills.rms(np.asarray(scores["rgb"])), prev[label],
                                                   rtol=0., atol=EPS)
                        if label == "N3":
                            np.testing.assert_allclose(scores["rgb"], prev["tile_N3"], rtol=0., atol=EPS)
            print(style, phase, "/".join(outputs), flush=True)
    for label, block in result["targets"].items():
        for style in stills.STYLES:
            groups = [g for g in block["groups"] if g["style"] == style]
            ids = [idx for g in groups for idx in g["ids"]]
            assert sorted(ids) == sorted(tile[(j+2*i)%4 != 0].tolist())
            block["styles"][style] = summarize(groups)
        totals = block["all"] = summarize(block["groups"])
        assert totals["tiles"] == 288
        for name, prev in CONTROL.items():
            old = archives[prev]["test"][name]
            row = totals["methods"][name]
            assert abs(row["rgb"]-old[label]) < EPS
            if label == "N3":
                assert row["paired"]["rgb"]["worse"] == old["worse"]
        print(label, {k: round(v["rgb"], 5) for k,v in totals["methods"].items()})
    assert hashes == sources(files), "Ölçüm sırasında kaynak değişti"
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("data", type=Path)
    parser.add_argument("--candidate", type=Path, nargs="+", default=[])
    parser.add_argument("--out", type=Path)
    args = parser.parse_args()
    files = [p.resolve() for p in args.candidate]
    suffix = "".join("_"+p.stem for p in files)
    dest = args.out or E / ("material"+suffix+".json")
    scores = run(args.data, files)
    dest.write_text(json.dumps(scores, ensure_ascii=False, allow_nan=False, separators=(",", ":"))+"\n")
