"""Drift 31. Sabit dünya merkezlerinde Pinion−V3 geçiş enerjisi tanısı, yalnız CPU."""
import argparse
from hashlib import sha256
import json
from pathlib import Path

import numpy as np
import driftread32 as R

D, B, SHOW = R.r.D, R.B, R.SHOW
OUT = D / "evidence/driftloss35.json"
RECORD = "79f06d58f5b7bc632d0060e5b992ada38a3f2b1fa667b2a61de7db43d87bd523"
SCORE = "757998ec3294090cc71d3b250991e7b44ecde266d117d8a5f7453d594fd85cc9"
REVIEW = "c23c4a8510b2f427bb09044513d05cbe22d822ae589d232065346178f340d45e"
SURFACE = ("dark", "grain", "line")
CAMERA = ("moving", "entry", "after")


def check(ok, why):
    if not ok:
        raise ValueError(why)


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def residual(pair):
    check(pair.dtype == np.uint8 and pair.ndim == 4 and pair.shape[:2] == (2, 6)
          and pair.shape[-1] == 3, "RGB8 çift boyutu")
    return pair[0].astype(np.int32) - pair[1]


def energy(u):
    return (u * u).sum(-1, dtype=np.int64)


def colour(u):
    """u, n×3 işaretli RGB adımı. Ortak ve fark enerjisini tamsayılarla sakla."""
    n = len(u)
    parts = (u * u).sum(0, dtype=np.int64)
    total = int(parts.sum())
    gray3 = int((u.sum(1)**2).sum())
    colour3 = int(energy(u - np.roll(u, 1, axis=-1)).sum())
    check(gray3 + colour3 == 3 * total, "ortogonal renk ayrımı")
    signed = u.sum(0, dtype=np.int64)
    coherent_n = int(signed @ signed)
    check(0 <= coherent_n <= n * total, "ortalama vektör karesi")
    return dict(n=n, rgb=parts.tolist(), signed=signed.tolist(), total=total,
                gray3=gray3, colour3=colour3, coherent_n=coherent_n)


def split(t, last, groups):
    # Açılışta değiştirilebilen rehber ve adımın sonundaki kamera zamanı ayrı.
    clock = t[None, :] + np.arange(1, 6)[:, None]
    windows = dict(zip(CAMERA, (clock <= last, clock == last + 1, clock > last + 1)))
    guides = dict(targeted=groups["would_edit"], other_moving=groups["moving_unedited"],
                  stopped=t > last)
    for masks in (windows, guides, {k: groups[k] for k in SURFACE}):
        check(np.all(sum(m.astype(int) for m in masks.values()) == 1), "bölümleme")
    check(not np.any(guides["targeted"] & (t > last)), "hareket dışı vektör")
    return guides, windows


def count(v, p):
    d = p - v
    return dict(n=d.size, V3=int(v.sum()), pinion=int(p.sum()), delta=int(d.sum()),
                worse=int((d > 0).sum()), better=int((d < 0).sum()),
                loss=int(d[d > 0].sum()), gain=int(-d[d < 0].sum()))


def group(E, mask):
    v, h, p = (E[m][:, mask] for m in SHOW)
    out = count(v, p)
    out.update(centres=count(v.sum(0), p.sum(0)), shuttle=int(h.sum()),
               ages={m: E[m][:, mask].sum(1).tolist() for m in SHOW})
    return out


def peak(a, xyz, path, d, mask):
    i, j = np.unravel_index(np.where(mask, d, np.iinfo(np.int64).min).argmax(), d.shape)
    x, y, start = map(int, xyz[j])
    frames = [start + int(i) + k for k in (0, 1)]
    return dict(index=int(j), world=[x, y], opening=start, from_age=int(i)+1, frames=frames,
                screen_x=[int(B.screen_x(path, x, t)) for t in frames], delta=int(d[i, j]),
                pairs={m: a[m][:, i:i+2, j].tolist() for m in SHOW})


def pulse(z, mask):
    # Yalnız çizgi. Aynı artık vektörü iki fazda farklı yaşlarda ortaya çıkıyor mu?
    s = z[:, mask]
    if s.shape[1] == 0:
        return dict(n=0)
    return dict(n=s.shape[1], sum_rgb=s.sum(1).tolist(),
                zero=np.all(s == 0, axis=-1).sum(1).tolist(),
                repeat_260=np.all(s == [2, 6, 0], axis=-1).sum(1).tolist(),
                transitions=[colour(u) for u in np.diff(s, axis=0)])


def endpoint(z, v, k):
    """Sabit ilk ve k+1. artık arasında k adet tamsayı RGB adımının en az enerjisi."""
    check(1 <= k < len(z) and v.shape == (len(z)-1, z.shape[1]), "uç boyutu")
    d = np.abs(z[k] - z[0])
    q, r = np.divmod(d, k)
    lower = ((k-r)*q**2 + r*(q+1)**2).sum(-1)
    continuous_k = energy(d)
    observed = energy(np.diff(z[:k+1], axis=0)).sum(0)
    reference = v[:k].sum(0)
    check(np.all((continuous_k <= k*lower) & (lower <= observed)), "tamsayı alt sınır")
    return dict(k=k, n=len(lower), continuous_k=int(continuous_k.sum()), minimum=int(lower.sum()),
                pinion=int(observed.sum()), V3=int(reference.sum()), forced=int((lower > reference).sum()),
                forced_loss=int(np.maximum(0, lower-reference).sum()))


def analyse(a, xyz, groups, path, rec, deep):
    z = {m: residual(a[m]) for m in SHOW}
    u = {m: np.diff(v, axis=0) for m, v in z.items()}
    E = {m: energy(v) for m, v in u.items()}
    d = E["pinion"] - E["V3"]
    for m in SHOW:
        check(E[m].sum(1).tolist() == rec["scores"][m]["all"]["movement"], "yaş enerjisi")
    line = groups["line"]
    guides, windows = split(xyz[:, 2], B.LAST_MOVING[path], groups)
    allmask = np.ones(len(xyz), bool)
    row = dict(all=group(E, allmask), surface={k: group(E, groups[k]) for k in SURFACE},
               line_pair_differences=int(np.any(a["pinion"][:, :, line] != a["shuttle"][:, :, line], axis=-1).sum()),
               phase={k: group(E, line & groups[k]) for k in ("odd", "even")},
               max_step=peak(a, xyz, path, d, allmask), max_line=peak(a, xyz, path, d, line))
    if deep:
        row["opening"] = {k: group(E, m) for k, m in {**guides, **{
            key: groups[key] for key in ("front", "rear", "odd", "even", *R.GROUPS)}}.items()}
        row["clock"] = {}
        for k, window in windows.items():
            row["clock"][k] = {j: [count(v[hit], p[hit]) for v, p, hit in
                zip(E["V3"], E["pinion"], window & mask, strict=True)]
                for j, mask in {"all": allmask, "line": line}.items()}
        row["intersections"] = {s+"/"+k: group(E, groups[s] & mask)
            for s in SURFACE for k, mask in {**guides, **{
                name: groups[name] for name in ("odd", "even", "front", "rear")}}.items()}
        row["line_pulse"] = {k: {m: pulse(z[m], line & groups[k]) for m in ("V3", "pinion")}
                             for k in ("odd", "even")}
        row["line_endpoint"] = {k: {str(h): endpoint(z["pinion"][:, mask], E["V3"][:, mask], h)
                                    for h in (2, 5)}
                                for k, mask in {"all": line, "odd": line & groups["odd"],
                                                "even": line & groups["even"]}.items()}
        row["colour"] = {s: {m: colour(u[m][:, groups[s]].reshape(-1, 3))
                             for m in ("V3", "pinion")} for s in SURFACE}
    return row, u, d


def shift(before, after, hit):
    # Aynı satırlarda farklı rehber, V3'ün de değiştiğini hesaba kat.
    parts = {}
    for name in ("V3", "pinion"):
        v = before[name][hit]
        change = after[name][hit] - v
        mixed = 2 * int((v * change).sum())
        square = int(energy(change).sum())
        delta = int((energy(after[name][hit]) - energy(v)).sum())
        check(mixed + square == delta, "ikiz özdeşliği")
        parts[name] = dict(changed=int(np.any(change != 0, axis=-1).sum()),
                           cross=mixed, square=square, delta=delta)
    return dict(n=int(hit.sum()), **parts, delta=parts["pinion"]["delta"] - parts["V3"]["delta"])


def common(deltas, mask):
    values = np.stack([d[:, mask] for d in deltas])
    def partition(a):
        worse, better = (a > 0).all(0), (a < 0).all(0)
        return dict(n=worse.size, worse=int(worse.sum()), better=int(better.sum()),
                    loss=a[:, worse].sum(1).tolist(), gain=(-a[:, better]).sum(1).tolist())
    return dict(steps=partition(values), centres=partition(values.sum(1)))


def verify(rows):
    check(set(rows) == set(R.TAGS), "12 kayıt")
    for tag, row in rows.items():
        total = row["all"]
        for group_set in (row["surface"], row["phase"]):
            target = total if group_set is row["surface"] else row["surface"]["line"]
            for key in ("n", "V3", "pinion", "shuttle", "delta", "gain", "loss", "better", "worse"):
                check(sum(g[key] for g in group_set.values()) == target[key], "alt grup "+key)
        if tag.startswith("alt/") and tag.endswith("/early"):
            for key in ("all", "line"):
                t = total if key == "all" else row["surface"]["line"]
                for m in ("V3", "pinion"):
                    a = [sum(row["clock"][k][key][i][m] for k in CAMERA) for i in range(5)]
                    check(a == t["ages"][m], "kamera × yaş")
                check(sum(h["n"] for c in row["clock"].values() for h in c[key]) == t["n"], "geçiş sayısı")


def report(root):
    doc, spec, pins = R.load(RECORD, SCORE)
    raw_review = (D/"evidence/drift31_review.json").read_bytes()
    check(sha256(raw_review).hexdigest() == REVIEW, "tanı özeti SHA")
    files = {"record.json": RECORD, "manifest.json": pins["methods"], "input.json": pins["input"]}
    for net in R.r.NETS:
        files[net+".txt"] = doc["files"][net]["log"]
        files[net+".bin"] = doc["files"][net]["trace"]
    for name, pin in files.items():
        check(digest(root/name) == pin, name+" SHA")
    check(json.loads(raw_review) == dict(sha256=pins, **R.summary(doc, spec, root)), "eski puan ve ikizler")
    rows, movement, losses, clean = {}, {}, {}, {}
    anchor = B.coordinates("exact/early")
    for net in R.r.NETS:
        raw = (root/(net+".bin")).read_bytes()
        for case, a in R.read_blocks(raw, doc["files"][net], spec, doc["names"]):
            tag = net+"/"+case
            mode, path = B.parts(case)
            xyz, groups = R.r.alignment(case, spec["cases"][case])
            check(np.array_equal(anchor, xyz), "aynı dünya adresi ve açılış")
            deep = net == "alt" and path == "early"
            rows[tag], u, d = analyse(a, xyz, groups, path, doc["records"][tag], deep)
            if deep:
                movement[mode], losses[mode] = u, d
                clean[mode] = [sha256(a[m][1]).hexdigest() for m in SHOW]
    verify(rows)
    g = B.groups("exact/early")
    guides, windows = split(anchor[:, 2], B.LAST_MOVING["early"], g)
    masks = {**guides, **windows, "line": g["line"], "all": np.ones(len(anchor), bool)}
    twins = {}
    for mode in ("spill", "missing"):
        check(clean[mode] == clean["exact"], "çıplak çift")
        twins[mode] = {}
        for k, mask in masks.items():
            hit = np.broadcast_to(mask, losses["exact"].shape)
            delta = shift(movement["exact"], movement[mode], hit)
            check(delta["delta"] == int((losses[mode]-losses["exact"])[hit].sum()), "ikiz fark")
            twins[mode][k] = delta
    same = {key: common([losses[m] for m in B.SURFACES], mask)
            for key, mask in {"all": masks["all"], **{k: g[k] for k in SURFACE}}.items()}
    return dict(sha256={**pins, "review": REVIEW}, raw=files, sources={k: digest(D/k) for k in
                ("driftloss35.py", "drift30.py", "driftrun31.py", "driftread32.py", "DRIFT30.md")},
                strength=doc["strength"], records=rows, alt_early=dict(order=list(B.SURFACES),
                same=same, versus_exact=twins))


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("root", type=Path)
    cli.add_argument("--record", action="store_true", help="yalnız yeni bir özet yaz")
    args = cli.parse_args()
    out = report(args.root)
    raw = (json.dumps(out, allow_nan=False, sort_keys=True, separators=(",", ":"))+"\n").encode()
    if args.record:
        with OUT.open("xb") as f:
            f.write(raw)
    else:
        check(raw == OUT.read_bytes(), "özet tekrarı")
    print(sha256(raw).hexdigest())


if __name__ == "__main__":
    main()
