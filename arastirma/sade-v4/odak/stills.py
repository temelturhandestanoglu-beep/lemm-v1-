"""Sabit görüntüde Eksen'in gruplarını ve karşılaştırma ölçülerini tekrarla."""
import argparse
import hashlib
import importlib.util
import json
import math
import os
from pathlib import Path
from statistics import mean
import sys

sys.dont_write_bytecode = True
for var in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ[var] = "1"
import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
# settled kendi model.py dosyasını yüklüyor. Adayın içe aktardığı
# model.py dosyasıyla karışmasını önle.
paths, previous = sys.path[:], sys.modules.pop("model", None)
try:
    sys.path[:0] = [str(ROOT / subdir) for subdir in ("eksen", "omuz", "koruma")]
    import axis
    from still import st, sub, rms, around
finally:
    sys.path[:] = paths
    sys.modules.pop("model", None)
    if previous is not None:
        sys.modules["model"] = previous

STYLES = ("standard", "natural", "cinematic")
CONTROLS = ("V3", "second", "shield")
ORIGINAL = ("N3", "N1", "dark", "color", "fullcolor", "edge", "horizontal")
DETAIL = ("gradient", "gradient_error", "chroma", "dark_chroma", "target_gradient",
          "target_chroma", "target_dark_chroma")


def chroma(v):
    return v[..., [0, 2]] - v[..., 1:2]


def gradient(v):
    # Sadece bölge içi farklar. Her iki yönde örnek sayıları aynı.
    luma = (v @ axis.L) * 255.
    return math.hypot(rms(np.diff(luma, axis=1)), rms(np.diff(luma, axis=2))) / math.sqrt(2.)


def score(y, ref, one, three, dark, edge, ids):
    if y.shape != ref.shape or not np.isfinite(y).all() or y.min() < -1e-12 or y.max() > 1.+1e-12:
        raise ValueError("Beklenmeyen boyut veya geçersiz RGB değeri")
    e = (y - three) * 255.
    col = chroma(e)
    grad = e[:, :, 1:] - e[:, :, :-1]
    new = ((y <= 1.e-10) | (y >= 1.-1.e-10)) & ((ref > 1.e-10) & (ref < 1.-1.e-10))
    y8, ref8 = np.rint(y * 255.), np.rint(ref * 255.)
    new8 = ((y8 == 0) | (y8 == 255)) & (ref8 > 0) & (ref8 < 255)
    e0 = (((ref-three) * 255.) ** 2).mean((1, 2, 3))
    mse = (e * e).mean((1, 2, 3))
    worse = ids[mse > e0 + 1.e-9]
    row = dict(N3=rms(e), N1=rms(255. * (y-one)), dark=rms(e[dark]), color=rms(col[dark]),
               fullcolor=rms(col), edge=rms(e[dark & edge]),
               horizontal=rms(grad[dark[:, :, 1:] & dark[:, :, :-1]]),
               worse=len(worse), clip=int(new.sum()), clip8=int(new8.sum()),
               diff_max=float(np.max(abs((y-ref) * 255.))), count=int(dark.size),
               dark_count=int(dark.sum()))
    # Ek tanılar karar ölçülerini değiştirmez.
    row.update(tile_N3=np.sqrt(mse).tolist(), worse_ids=worse.tolist(),
               changed8=int(np.any(y8 != ref8, axis=-1).sum()), gradient=gradient(y),
               gradient_error=gradient(y-three), chroma=rms(chroma(y) * 255.),
               dark_chroma=rms(chroma(y[dark]) * 255.), target_gradient=gradient(three),
               target_chroma=rms(chroma(three) * 255.),
               target_dark_chroma=rms(chroma(three[dark]) * 255.))
    assert abs(row["N3"] - math.sqrt(mean(z*z for z in row["tile_N3"]))) < 1.e-10
    return row


def trial(data, style, prior, pic):
    x, p, q, n1, n3 = st.read(data, style)
    comp = q + st.boost(x, p, q)
    second = np.broadcast_to(axis.support(x), x.shape)
    ap, ax = around(p-x), around(x)
    neighbours = .25 * sum(st.model.star(x))
    i, j = np.indices((8, 16))
    groups = {}
    for phase in (3, 2, 1, 0):
        ids = (16*i+j)[(j+2*i) % 4 == phase]
        a, b, c, one, three, n, m, ref = [sub(v, phase) for v in (x, p, q, n1, n3, ap, ax, comp)]
        dark = a @ np.array([.25, .50, .25]) <= .105
        edge = np.max(abs(a - sub(neighbours, phase)), -1) >= 5/255.
        shield = axis.pic(a, b, c, n, m, second=sub(second, phase)[..., :1])["shield"]
        rows = {}
        groups[str(phase)] = dict(ids=ids.tolist(), rows=rows)
        if style == "standard" and phase == 3:
            # Ölçümün kendisini sınamak için doğru ve kaydırılmış iki uç örnek.
            ideal = score(three, ref, one, three, dark, edge, ids)
            assert all(ideal[k] == 0 for k in ("N3", "dark", "color", "horizontal", "edge"))
            shifted = score(np.roll(ref, 1, axis=2), ref, one, three, dark, edge, ids)
            assert shifted["worse"] == len(ids)
        for arr in (a, b, c):
            arr.flags.writeable = False
        methods = dict(V3=ref, second=c, shield=shield)
        variants = pic(a, b, c)
        if not variants or methods.keys() & variants.keys():
            raise ValueError("Aday eksik veya denetim adıyla çakışıyor")
        methods.update(variants)
        for name, y in methods.items():
            row = rows[name] = score(y, ref, one, three, dark, edge, ids)
            if name in CONTROLS:
                old = prior[str(phase)][name]
                for key, value in old.items():
                    assert abs(value - row[key]) < 1.e-9, (style, phase, name, key, value, row[key])
        print(style, phase, *[f"{m}={r['N3']:.5f}" for m, r in rows.items()], flush=True)
    assert sorted(k for group in groups.values() for k in group["ids"]) == list(range(128))
    return groups


def summarize(groups, fit):
    # eksen/decision.py ile aynı grup ağırlıkları ve tolerans.
    selected = [group["rows"] for style in groups.values() for phase, group in style.items()
                if (phase == "0") == fit]
    assert len(selected) == (3 if fit else 9)
    assert all(s.keys() == selected[0].keys() for s in selected)
    out = {}
    for name in selected[0]:
        rec = out[name] = {k: math.sqrt(mean(s[name][k]**2 for s in selected))
                           for k in ORIGINAL + DETAIL}
        rec["higher"] = {k: sum(s[name][k] > s["V3"][k] + 1.e-10 for s in selected)
                         for k in ORIGINAL}
        rec["groups"] = len(selected)
        rec["tiles"] = len(selected) * 32
        rec["clip8_groups"] = sum(s[name]["clip8"] > 0 for s in selected)
        for key in ("worse", "clip", "clip8", "changed8", "count", "dark_count"):
            rec[key] = sum(s[name][key] for s in selected)
        rec["diff_max"] = max(s[name]["diff_max"] for s in selected)
    return out


def run(data, pic):
    if not __debug__:
        raise RuntimeError("Kaynak ve karşılaştırma denetimleri için Python -O kullanmayın")
    old = json.loads((ROOT / "eksen/evidence/tiles.json").read_text())
    groups = {s: trial(data, s, old[s], pic) for s in STYLES}
    test, fit = summarize(groups, False), summarize(groups, True)
    assert test.keys() == fit.keys()
    assert test["shield"]["worse"] == 104 and test["shield"]["higher"]["color"] == 5
    return dict(test=test, fit=fit, groups=groups)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("data", type=Path)
    parser.add_argument("--out", type=Path)
    parser.add_argument("--candidate", type=Path, default=HERE / "model.py")
    args = parser.parse_args()
    candidate = args.candidate.resolve()
    suffix = "" if candidate == HERE / "model.py" else "_" + candidate.stem
    dest = args.out or HERE / f"evidence/stills{suffix}.json"
    digest = hashlib.sha256(candidate.read_bytes()).digest()
    sys.path.insert(0, str(candidate.parent))
    spec = importlib.util.spec_from_file_location("stills_candidate", candidate)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    results = run(args.data, module.pic)
    assert hashlib.sha256(candidate.read_bytes()).digest() == digest, "Aday dosyası değişti"
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(json.dumps(results, indent=1, allow_nan=False) + "\n")
