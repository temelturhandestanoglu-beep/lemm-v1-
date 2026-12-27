"""Harbor 3,00. Sabit koyu fren geçişlerinde karşıt renk ile iz enerjisini ayırır."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
from types import FunctionType

import numpy as np
import brakecheck37 as prior

b, R, check = prior.b, prior.R, prior.require
B, P, D = b.B, b.prior, b.D
OUT = b.E/"brakecolour39.json"
NAMES = ("V3", "spar", "tiller")
PINS = {
    "brakecheck34.py": prior.PINS["brakecheck34.py"],
    "brakecheck37.py": "6e478a5c8535183861bfbbfc3432c8c808d4bf8f154cc9bef8ac060b3a019f07",
    "evidence/ballast37brake.json": "688f49fa557db761d044752649391400a8c0c811df3221d48411caa381f4b4c3",
}


def bank(root):
    for k, pin in PINS.items():
        R.verify(D/k, pin)
    truth = R.read(D/"evidence/ballast37brake.json")
    keep = {"28": ("V3",), "34a": ("tiller",), "36a": ("spar",)}
    for key in ("34a", "36a"):
        for kind in ("record", "score"):
            R.verify(b.E/f"harbor{key}_{kind}.json", truth["source"][key][kind])
    reader = FunctionType(b.bank.__code__, dict(vars(b), KEEP=keep))
    data, provenance = reader((), root, None)
    check(provenance == {k: truth["source"][k] for k in keep}, "önceki koşular")
    return data, provenance, truth


def extract(data, truth):
    spec = R.read(b.H.INPUT)["cases"]
    result = []
    for idx, tag in enumerate(b.CASES):
        _, case = tag.split("/", 1)
        surface, rate = B.parts(case)
        m = data[tag]
        g = b.geometry(case, spec[case])
        mask = g["brake"] & g["dark"] & g["same"]
        age, j = np.nonzero(mask)
        x, y, opened = g["xyz"][j].T
        t = g["t"][age, j]
        view = g["view"]
        before, after = view[t]-view[t-1], view[t+1]-view[t]
        check(np.all((before > after) & (after > 0)), "fren")
        rgb = g["input"][t, j]
        clean = g["input"][t-1, j]
        check(np.all(rgb == g["input"][t+1, j]), "koyu girişler eşit")
        layers = B.layers(rate)
        origin = layers[opened-1, y, x]
        check(np.all(origin != 0) and not np.any(layers[t, y, x] | layers[t+1, y, x]), "örtü durumu")
        # Gerçek geçişin sol ve sağ uçlarında oyun rengi, vektör ve derinlik.
        for i in np.unique(np.r_[t, t+1]):
            k = (t == i) | (t+1 == i)
            screen = (x[k]-view[i]) % B.W
            image, mv, depth = B.planes(case, int(i))
            check(np.array_equal(image[y[k], screen, :3], rgb[k]) and
                  np.all(mv[y[k], screen] == [view[i]-view[i-1], 0]) and
                  np.all(depth[y[k], screen] == .875), "açık yüzey rehberi")
        pair = {k: P.pick(m[k], age, j) for k in NAMES}
        for name in NAMES:
            counts = prior.compare(m[name], m["V3"], g)["dark_same"]["counts"]
            old = truth["records"][tag]["groups"]["dark_same"][name]
            for k in ("n", "energy", "scene_stable", "scene_jump", "also_clean", "control_jump", "paired_jump"):
                check(counts[k] == old[k], tag+" "+k)
        result.append(dict(case=np.full(len(t), idx), x=x, y=y, age=age+1, t=t, opened=opened,
                           before=before, after=after, wall=rgb, previous=clean, panel=(origin & 1) != 0,
                           **pair))
    return {k: np.concatenate([a[k] for a in result]) for k in result[0]}


def floor_rgb(target, left=None, maximum=255):
    """Renk sıçramasız RGB adımının temiz adıma asgari kare uzaklığı. Uçlar serbest veya sol sabit."""
    a = np.asarray(target, dtype=np.int32)
    check(a.ndim == 2 and a.shape[1] == 3 and 0 < maximum <= 255
          and np.all(abs(a) <= maximum), "adım alanı")
    if left is None:
        lo, hi = np.full_like(a, -maximum), np.full_like(a, maximum)
    else:
        lo = -np.asarray(left, dtype=np.int32)
        check(lo.shape == a.shape and np.all((-maximum <= lo) & (lo <= 0)), "sol uç")
        hi = maximum + lo
    result = np.empty(len(a), np.int32)
    g = np.arange(-maximum, maximum+1, dtype=np.int32)[None, :]
    for i in range(0, len(a), 256):
        block = slice(i, i+256)
        ok = (g >= lo[block, 1:2]) & (g <= hi[block, 1:2])
        q = (g - a[block, 1:2])**2
        for c in (0, 2):
            low = np.maximum(g-1, lo[block, c:c+1])
            high = np.minimum(g+1, hi[block, c:c+1])
            ok &= low <= high
            z = a[block, c:c+1]
            q += (np.minimum(np.maximum(z, low), high)-z)**2
        result[block] = np.where(ok, q, 10**9).min(1)
    check(np.all(result <= (a*a).sum(1)), "sabit RGB adımı üst sınırı")
    return result


def classify(v, pair):
    """Her satır tek geçiş, iki kol ve iki uç. V3 sabitliği olay koluna aittir."""
    v, pair = v.astype(np.int32), pair.astype(np.int32)
    old = P.compare(v, pair)
    stable, hit = old["stable"], old["jump"]
    a, c = pair[:, 0], pair[:, 1]
    e, clean = P.delta(a), P.delta(c)
    u, w = P.chroma(e), P.chroma(clean)
    h = u-w
    energy, ref = old["shuttle"], old["v3"]
    d = energy-ref
    same = P.peak(w) > 1
    residual = P.peak(h) > 1
    # Üç karşı hesap aynı V3 paydasına bağlı. Baytlar sonraki kareye taşınmaz.
    right = stable & (P.peak(P.chroma(c[:, 1]-a[:, 0])) > 1)
    ideal = stable & same
    exact = P.dot(a[:, 0]-c[:, 0], a[:, 0]-c[:, 0])
    free, fixed = np.zeros(len(hit), np.int32), np.zeros(len(hit), np.int32)
    free[stable] = floor_rgb(clean[stable])
    fixed[stable] = floor_rgb(clean[stable], a[stable, 0])
    check(np.array_equal(free > 0, ideal) and np.all(fixed >= free)
          and np.all(fixed[stable & ~hit] <= energy[stable & ~hit]), "sınır sağlaması")
    kinds = dict(clean_only=(same & ~residual), residual_only=(~same & residual),
                 both=same & residual, combined=~(same | residual))
    split = {k: hit & x for k, x in kinds.items()}
    check(np.array_equal(sum(x.astype(int) for x in split.values()), hit.astype(int)), "renk ayrımı")
    masks = dict(hit=hit, stable=stable, clean_over=same, residual_over=residual,
                 clean_and_hit=hit & same, identical=old["identical"], **split,
                 current_clean=right, both_clean=ideal, gain=d < 0, loss=d > 0,
                 floor_over_v3=free > ref, fixed_over_v3=fixed > ref,
                 floor_over_actual=free > energy, fixed_over_actual=fixed > energy)
    nums = dict(energy=energy, V3=ref, delta=d, saved=np.maximum(-d, 0), spent=np.maximum(d, 0),
                scene_sq=P.dot(u, u), clean_sq=P.dot(w, w), residual_sq=P.dot(h, h),
                cross=2*P.dot(w, h), current_clean_energy=exact, floor=free, fixed_floor=fixed,
                compulsory=np.maximum(free-ref, 0), fixed_compulsory=np.maximum(fixed-ref, 0))
    check(np.array_equal(nums["scene_sq"], nums["clean_sq"]+nums["residual_sq"]+nums["cross"]), "renk enerjisi")
    return masks, nums


def counts(masks, nums, hit):
    return dict(n=int(hit.sum()), **{k: int((hit & v).sum()) for k, v in masks.items()},
                **{k: int(v[hit].sum()) for k, v in nums.items()})


def table(d, m, n):
    def groups(key, picks):
        return {k: counts(m, n, (x & key)) for k, x in picks.items()}
    hit = m["hit"]
    yes = np.ones_like(hit)
    cases = {tag: d["case"] == i for i, tag in enumerate(b.CASES)}
    ages = {str(i): d["age"] == i for i in range(1, 6)}
    prior_light = np.any(d["wall"] != d["previous"], axis=-1)
    slots = {"1-0": d["t"]%2 == 1, "0-1": d["t"]%2 == 0}
    motions = {str(i)+"-"+str(j): (d["before"] == i) & (d["after"] == j)
               for i, j in np.unique(np.stack((d["before"], d["after"]), axis=-1), axis=0)}
    labels = {"/".join((tag, k)): c & z for tag, c in cases.items() for k, z in slots.items() if (c & z).any()}
    rgb = {",".join(map(str, x)): (d["wall"] == x).all(1) for x in np.unique(d["wall"], axis=0)}
    parts = dict(case=cases, age=ages, slots=slots, case_slot=labels, camera=motions, rgb=rgb,
                 exposure={"changed_before": prior_light, "same_before": ~prior_light},
                 occluder={"panel": d["panel"], "rail": ~d["panel"]})
    out = dict(all=counts(m, n, yes), stable=counts(m, n, m["stable"]), jumps=counts(m, n, hit),
               no_jump=counts(m, n, ~hit), by={k: groups(yes, v) for k, v in parts.items()},
               among_jumps={k: groups(hit, v) for k, v in parts.items() if k != "rgb"},
               classes=groups(yes, {k: m[k] for k in ("clean_only", "residual_only", "both", "combined")}),
               instead={})
    for key in ("both_clean", "current_clean"):
        alt = m[key]
        out["instead"][key] = groups(yes, dict(kept=hit & alt, gone=hit & ~alt, added=~hit & alt))
    return out


def report(root):
    data, provenance, truth = bank(root)
    d = extract(data, truth)
    methods, reports = {}, {}
    for name in NAMES:
        m, n = methods[name] = classify(d["V3"], d[name])
        old = truth["totals"]["all"]["dark_same"][name]
        check(int(m["stable"].sum()) == old["scene_stable"] == 11540 and
              int(m["hit"].sum()) == old["scene_jump"] and int(n["energy"].sum()) == old["energy"]
              and len(m["hit"]) == old["n"] == 46752, name+" sabit ayrım")
        reports[name] = table(d, m, n)
    spar, tiller = methods["spar"][0]["hit"], methods["tiller"][0]["hit"]
    compare = {k: {method: counts(*methods[method], hit) for method in NAMES} for k, hit in
               dict(both=spar & tiller, removed=spar & ~tiller, added=~spar & tiller,
                    neither=~(spar | tiller)).items()}
    return dict(strength=3., inputs=provenance, sources={**PINS, "brakecolour39.py": R.digest(D/"brakecolour39.py")},
                ids={k: b.digest(v) for k, v in d.items()}, methods=reports, spar_to_tiller=compare,
                clean_changed=int(np.any(d["spar"][:, 1] != d["tiller"][:, 1], axis=(1, 2)).sum()))


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("root", type=Path, nargs="?", default=b.ROOT)
    cli.add_argument("--record", action="store_true")
    args = cli.parse_args()
    out = report(args.root)
    raw = (json.dumps(out, sort_keys=True, separators=(",", ":"), allow_nan=False)+"\n").encode()
    if args.record:
        with OUT.open("xb") as f:
            f.write(raw)
    else:
        check(OUT.read_bytes() == raw, "özet tekrarı")
    print(sha256(raw).hexdigest())


if __name__ == "__main__":
    main()
