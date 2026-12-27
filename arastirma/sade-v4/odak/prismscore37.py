"""PRISM37. Dondurulmuş çekimi CPU'da puanlar. Tam çekimden önce yalnız küçük yapay sınamalar."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
from types import SimpleNamespace

import numpy as np

import lanternrun27 as L
import phaseveilscore as S

D = Path(__file__).resolve().parent
NETS, RATES = ("base", "alt"), (30, 60)
CORE = ("absolute", "squared", "movement", "chroma")
PINS = {"PRISM37-PLAN.md": "238a99a92284780d46d31758fb18064a83ab5f114d99dc1045ed42e5fb9c3a77",
        "phaseveilscore.py": "f22d2566185568c955fee3a0a063a4db499f96ce76aada1a1d76111a6b92a803",
        "phaseveilrun.py": "26c5c3d321596afa904aae136cd69aa58b781cdde49c5945aa44c262bf231e88",
        "lanternrun27.py": "6dfbf6874d7379194d574a611ceca75868b2f697ba4fb6f4cc18695b5e0fb90e"}
require, digest = S.require, S.digest


def analysis(scene, length):
    # Drift ile aynı iki boyut uyarlaması. Phaseveil eşikleri ve konum sırası sabit.
    p = SimpleNamespace(W=scene.W, H=scene.H, AGES=6, LENGTH=length)
    geometry = L.adapt(S.geometry, "t.max() <= 6", "t.max() <= P.LENGTH-P.AGES", P=p)
    return L.bind(S.analyse, geometry=geometry, _pool=L.bind(S._pool, P=p))


def address(scene, fps, case):
    xyz = scene.coordinates(fps, case)
    length = scene.length(fps)
    require(xyz.dtype == np.dtype("<i4") and xyz.ndim == 2 and xyz.shape[1] == 3
            and len(xyz) > 1000, "dünya adresleri")
    x, y, start = xyz.T
    t = start + np.arange(6, dtype=np.int32)[:, None]
    sx = np.asarray(scene.screen_x(fps, case, x, t), dtype="<i4")
    require(sx.shape == t.shape and t.min() >= 1 and t.max() < length
            and sx.min() >= 5 and sx.max() < scene.W-5 and y.min() >= 5 and y.max() < scene.H-5
            and np.all(np.diff(y.astype(np.int64)*scene.W+x) > 0), "zaman, pay veya sıra")
    groups = scene.groups(fps, case)
    require(all(m.shape == (len(x),) and m.dtype == bool for m in groups.values()), "maskeler")
    for a, b in (("phase1", "phase5"), ("fixed", "pulse"), ("even", "odd")):
        require(np.all(groups[a] ^ groups[b]), "ayrık grup "+a)
    require(np.array_equal(groups["odd"], start%2 == 1), "açılış yuvası")
    masks = scene.line_masks()
    for key, values in masks.items():
        require(np.array_equal(groups[key], values[y, x]), "motif "+key)
    return xyz, t, sx, groups


def gather(a, t, y, sx, audit=False):
    if not audit:
        return np.ascontiguousarray(a[:, t, y, sx])
    # İkinci okumada kare sırasına göre, düz tampon adresleriyle.
    side, length, h, w, _ = a.shape
    out = np.empty((side, *t.shape, 3), np.uint8)
    flat = a.reshape(side, length*h*w, 3)
    for age in range(len(t)):
        index = (t[age].astype(np.int64)*h+y)*w+sx[age]
        out[:, age] = flat[:, index]
    return out


def clean(scene, fps, case, pins):
    require(len(pins) == scene.length(fps), "temiz kare sayısı")
    images = []
    for i, row in enumerate(pins):
        planes = scene.planes(fps, case, i, event=False)
        require([digest(a) for a in planes] == row, "temiz girdi SHA")
        images.append(planes[0][..., :3])
    return np.stack(images)


def compare(values, keys):
    # Her yöntem kendinden önceki tüm kontrollerle yalnız aynı gözlemler üzerinde karşılaştırılır.
    out = {}
    for j, name in enumerate(values):
        for base in list(values)[:j]:
            row = out[base+"/"+name] = {}
            for k in keys:
                d = values[name][k].astype(np.int64)-values[base][k]
                row[k] = dict(delta=int(d.sum()), higher=int((d > 0).sum()), lower=int((d < 0).sum()),
                              positive=int(d[d > 0].sum()), negative=int(-d[d < 0].sum()))
    return out


def grouped(pixels, rec, groups):
    fields = {name: S.fields(v) for name, v in pixels.items()}
    changes = {name: abs(S.opponent(np.diff(v[0].astype(np.int32), axis=0))).max(2)
               for name, v in pixels.items()}
    steady = changes["V3"] == 0
    for k, mask in groups.items():
        n = int(mask.sum())
        if not n:
            rec["groups"][k] = dict(n=0, sums=None, means=None, contrasts=None, colour=None)
            continue
        row = rec["groups"][k]
        row["means"] = {m: S.means(s, n) for m, s in row["sums"].items()}
        row["contrasts"] = compare({m: {z: f[z][:, mask] for z in CORE}
                                    for m, f in fields.items()}, CORE)
        row["colour"] = dict(stable=int(steady[:, mask].sum()),
                             added={m: int((steady[:, mask] & (v[:, mask] > 1)).sum())
                                    for m, v in changes.items()})


def detail_fields(z, edges):
    i, j = edges.T
    return S.opponent(z[:, i].astype(np.int32)-z[:, j])


def contrast(x, v):
    # Koşullar kanal başına ve iki boyutlu karşıt renk doğrultusunda ayrı.
    q, r = (a*a for a in (x, v))
    u, w = q.sum(-1), r.sum(-1)
    dot = (x*v).sum(-1)
    return dict(input_sq=u, output_sq=w, error_sq=u+w-2*dot, dot=dot, reversed=dot < 0,
                weaker=w < u, stronger=w > u, erased=(u > 0) & (w == 0), new=(u == 0) & (w > 0),
                rg=x[..., 0], bg=x[..., 1], rg_clean=v[..., 0], bg_clean=v[..., 1],
                rg_abs=abs(x[..., 0]), bg_abs=abs(x[..., 1]),
                rg_clean_abs=abs(v[..., 0]), bg_clean_abs=abs(v[..., 1]),
                rg_flip=x[..., 0]*v[..., 0] < 0, bg_flip=x[..., 1]*v[..., 1] < 0,
                rg_lower=abs(v[..., 0]) < abs(x[..., 0]), bg_lower=abs(v[..., 1]) < abs(x[..., 1]))


def detail_stats(game, pixels, edges):
    if not len(edges):
        return dict(pairs=0, sums=None, contrasts=None)
    x = detail_fields(game, edges)
    fields = {m: contrast(x, detail_fields(v[1], edges)) for m, v in pixels.items()}
    return dict(pairs=len(edges), sums={m: {k: a.sum(1).tolist() for k, a in f.items()}
                                       for m, f in fields.items()},
                contrasts=compare(fields, ("error_sq", "weaker", "reversed", "erased")))


def details(scene, fps, case, xyz, groups, game, pixels, rec):
    result = {}
    for axis, delta in (("x", [1, 0, 0]), ("y", [0, 1, 0])):
        parts = scene.detail_pairs(fps, case, axis)
        require(set(parts) == {"all", "line", "dark"}
                and len(parts["all"]) == rec["edges"][axis]["pairs"], "çift sayısı")
        items = result[axis] = {}
        for k, edges in parts.items():
            require(edges.ndim == 2 and edges.shape[1] == 2 and edges.dtype.kind == "i"
                    and np.all((edges >= 0) & (edges < len(xyz))), "çift kapsamı")
            i, j = edges.T
            step = xyz[j]-xyz[i]
            require(np.all((abs(step) if k != "all" else step) == delta)
                    and len(np.unique(np.minimum(i, j))) == len(i), "çift geometrisi")
            item = items[k] = dict(sha256=digest(edges), **detail_stats(game, pixels, edges))
            if k == "line":
                require(np.all(groups["line"][i] & groups["background"][j]), "çizgi yönü")
                item["by_line"] = {key: detail_stats(game, pixels, edges[groups[key][i]]) for key in
                                   ("even", "odd", "phase1", "phase5", "hair", "plant", "fixed", "pulse")}
    return result


def measure(values, steps):
    """Düzleştirilmiş RGB artıkları ve fiziksel zaman aralığı aynı geçişler."""
    n, nt = len(values), len(steps)
    a = int(abs(values).sum())
    q = int((values**2).sum())
    h = int((S.opponent(values)**2).sum())
    u = int((steps**2).sum())
    return dict(n=n, transitions=nt, absolute=a, squared=q, movement=u, chroma=h,
                mae=a/(3*n) if n else None, rms=(q/(3*n))**.5 if n else None,
                chroma_rms=(h/(2*n))**.5 if n else None, temporal=(u/(3*nt))**.5 if nt else None)


def residual(pair):
    return pair[0].astype(np.int32)-pair[1]


def matched(left, right, width, height):
    """İki hızın ortak dünya noktası VE ortak 1/60 saniye anı. Aynı fiziksel 2/60 aralığı."""
    def keys(xyz, scale):
        x, y, t = xyz.astype(np.int64).T
        clock = (t+np.arange(6)[:, None])*scale
        return (clock*height+y)*width+x
    low, a = left
    high, b = right
    lo, hi = keys(low, 2), keys(high, 1)
    k, i, j = np.intersect1d(lo, hi, assume_unique=True, return_indices=True)
    distance = 2*width*height
    end, curr, prev = np.intersect1d(k, k+distance, assume_unique=True, return_indices=True)
    require(np.array_equal(k[curr]-k[prev], np.full(len(end), distance)), "ortak zaman")
    def table(arr):
        return measure(arr, arr[curr]-arr[prev])
    out = {}
    for name in a:
        u, v = residual(a[name]).reshape(-1, 3)[i], residual(b[name]).reshape(-1, 3)[j]
        out[name] = {"30": table(u), "60": table(v), "60-30": table(v-u)}
    return dict(n=len(k), transitions=len(end), sha256=digest(k.astype("<i8")),
                ticks=np.bincount(k//(width*height), minlength=25).tolist(), scores=out)


def twin(left, right, fps):
    xyz, a = left
    other, b = right
    require(np.array_equal(xyz, other), "rehber ikizi adresi")
    t = (xyz[:, 2]+np.arange(6)[:, None])*(60//fps)
    masks = dict(all=t >= 0, moving=t <= 14, entry=t == 14+60//fps, still=t > 14+60//fps)
    result = {}
    for m in a:
        event, bare = b[m].astype(np.int32)-a[m]
        row = result[m] = {}
        for label, v in (("event", event), ("bare", bare), ("residual", event-bare)):
            d = np.diff(v, axis=0)
            row[label] = {k: measure(v[mask], d[mask[1:]]) for k, mask in masks.items()}
    return result


def factor(left, right, swap):
    xyz, a = left
    require(np.array_equal(xyz, right[0]), "yön/kanal ikizi adresi")
    methods = {}
    for name, v in a.items():
        other = right[1][name]
        if swap:
            other = other[..., ::-1]
        e = residual(other)-residual(v)
        score = measure(e.reshape(-1, 3), np.diff(e, axis=0).reshape(-1, 3))
        diff = compare({"left": S.fields(v), "right": S.fields(other)}, CORE)
        methods[name] = dict(residual_difference=score, change=diff["left/right"])
    return dict(n=len(xyz), swap_rb=swap, methods=methods)


def score_case(scene, fps, case, names, raw, signs, bare_inputs, audit=False):
    length = scene.length(fps)
    require(raw.shape == (len(names), 2, length, scene.H, scene.W, 3) and raw.dtype == np.uint8,
            "ham blok boyutu")
    require({k: digest(a) for k, a in zip(names, raw, strict=True)} == signs, "ham blok SHA")
    xyz, time, sx, groups = address(scene, fps, case)
    y = xyz[:, 1]
    if audit:
        # İlk okumanın toplu projeksiyonunu her yaş ve açılış zamanı için ayrı denetle.
        for t in np.unique(time):
            age, idx = np.nonzero(time == t)
            require(np.array_equal(sx[age, idx], scene.screen_x(fps, case, xyz[idx, 0], int(t))),
                    "ekran hizalaması")
    pixels = {name: gather(a, time, y, sx, audit) for name, a in zip(names, raw, strict=True)}
    game = gather(clean(scene, fps, case, bare_inputs)[None], time, y, sx, audit)[0]
    rec = analysis(scene, length)(xyz, pixels, {k: v for k, v in groups.items() if v.any()})
    require(rec["patches"] > 0 and rec["halo"]["patches"] > 0, "boş yama")
    grouped(pixels, rec, groups)
    rec.update(address_sha256=digest(xyz), screen_sha256=digest(sx),
               starts=np.bincount(xyz[:, 2], minlength=length)[1:].tolist(),
               masks_sha256={k: digest(v) for k, v in groups.items()},
               game_sha256=digest(game), detail=details(scene, fps, case, xyz, groups, game, pixels, rec))
    return rec, (xyz, pixels)


def source_pins():
    result = {k: S.R.digest(D/k) for k in (*PINS, "prism37.py", "prismrun37.py", "prismscore37.py",
                                            "test_prismscore37.py", "PRISMSCORE37.md")}
    require(all(result[k] == v for k, v in PINS.items()), "değişmiş temel kaynak")
    return result


def header(doc, source, prepared_pin):
    names = doc["names"]
    require(doc["version"] == 3 and doc["strength"] == 3. and doc["size"] == [368, 208]
            and doc["frames"] == 3648 and doc["calls"] == 3840, "ölçek ve çağrı")
    require(len(set(names)) == 3 and names == ["V3", "mast", doc["candidate"]]
            and [m["name"] for m in doc["methods"]] == names and set(doc["files"]) == set(NETS),
            "yöntem ve ağ sırası")
    require(doc["prepared_sha256"] == prepared_pin and all(doc["sources"].get(k) == h
            for k, h in source.items()), "kaynak ve hazırlık")
    return names


def report(root, prepared_pin, record_pin, audit=False):
    # Dondurmadan önce yalnız yapay sınamalar. Koşucunun gerçek yürütme yolu çağrılmaz.
    import prism37 as p
    import prismrun37 as run
    sources = source_pins()
    require(S.R.digest(root/"run.json") == record_pin, "ilk kayıt SHA")
    doc = run.verify(root, prepared_pin, record_pin)
    require(doc == json.loads((root/"run.json").read_bytes()), "doğrulanmış çekim")
    names = header(doc, sources, prepared_pin)
    require((p.W, p.H, p.AGES, p.MARGIN) == (368, 208, 6, 5)
            and [p.length(fps) for fps in RATES] == [13, 25], "sahne düzeni")
    expected = {d+"/"+c+"/"+g for d in ("normal", "mirror") for c in ("rgb", "bgr")
                for g in ("exact", "spill")}
    for fps in RATES:
        for case in p.cases(fps):
            require(p.check_masks(fps, case), "örtü ve fiziksel sınıf denetimi")
    records, twins, shared, axes = {}, {}, {}, {}
    for net in NETS:
        aligned = {}
        for fps in RATES:
            cases = p.cases(fps)
            key = net+"/"+str(fps)
            require(len(cases) == 8 and set(cases) == expected, "faktör kapsamı")
            info = doc["files"][net][str(fps)]
            require(set(info["cases"]) == expected, "ham koşul kapsamı")
            current = {}
            for wanted, (case, raw) in zip(cases, run.blocks(root, net, fps), strict=True):
                require(case == wanted, "koşul sırası")
                pins = doc["input"][str(fps)]["frames"][case][1]
                rec, item = score_case(p, fps, case, names, raw, info["cases"][case], pins, audit)
                if current:
                    require(np.array_equal(item[0], next(iter(current.values()))[0]), "eşli konumlar")
                records[key+"/"+case] = rec
                current[case] = item
                if fps == 60:
                    shared[net+"/"+case] = matched(aligned[case], item, p.W, p.H)
            for case in cases:
                if case.endswith("/exact"):
                    stem = case.rsplit("/", 1)[0]
                    twins[key+"/"+stem] = twin(current[case], current[stem+"/spill"], fps)
                for label, before, after in (("mirror", "normal", "mirror"), ("bgr", "rgb", "bgr")):
                    if before in case.split("/"):
                        other = case.replace(before, after)
                        axes[key+"/"+case+"/"+label] = factor(current[case], current[other], label == "bgr")
            if fps == 30:
                aligned = current
    require(len(records) == len(axes) == 32 and len(shared) == len(twins) == 16, "kapsam")
    require(S.R.digest(root/"run.json") == record_pin and sources == source_pins(), "değişmiş kayıt")
    return dict(scope="PRISM37", record_sha256=record_pin, **{k: doc[k] for k in
                ("names", "candidate", "strength", "version", "methods", "frames", "calls", "files",
                 "prepared_sha256", "manifest_sha256")}, sources=sources, records=records,
                matched=shared, twins=twins, axes=axes)


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("root", type=Path)
    cli.add_argument("--prepared-sha", required=True)
    cli.add_argument("--record-sha", required=True)
    mode = cli.add_mutually_exclusive_group(required=True)
    mode.add_argument("--draft", type=Path)
    mode.add_argument("--verify", type=Path)
    a = cli.parse_args()
    doc = report(a.root, a.prepared_sha, a.record_sha, audit=a.verify is not None)
    raw = (json.dumps(doc, ensure_ascii=False, allow_nan=False, separators=(",", ":"))+"\n").encode()
    if a.draft:
        with a.draft.open("xb") as f:
            f.write(raw)
    else:
        require(a.verify.read_bytes() == raw, "tam puan tekrarı")
    print("taslak" if a.draft else "doğrulandı", sha256(raw).hexdigest())


if __name__ == "__main__":
    main()
