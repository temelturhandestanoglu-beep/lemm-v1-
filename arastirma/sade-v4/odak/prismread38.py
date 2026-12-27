"""PRISM37. Kilit, hazırlık, çekim, puan ve bağımsız C++ JSON'larından salt okunur özet."""
import argparse
from fractions import Fraction
from hashlib import sha256
from itertools import product
import json
import math
from pathlib import Path
import re
import sys

D = Path(__file__).resolve().parent
DIM = dict(net=("base", "alt"), fps=("30", "60"), side=("normal", "mirror"),
           colour=("rgb", "bgr"), guide=("exact", "spill"))
TAGS = tuple("/".join(p) for p in product(*DIM.values()))
CASES = tuple("/".join(p) for p in product(DIM["side"], DIM["colour"], DIM["guide"]))
LENGTH = {"30": 13, "60": 25}
MASKS = ("phase1", "phase5", "fixed", "pulse", "hair", "plant", "background", "line",
         "dark", "light", "even", "odd", "near", "far", "would_edit")
LINES = ("even", "odd", "phase1", "phase5", "hair", "plant", "fixed", "pulse")
METRICS = {"mae": ("absolute", 18, "worst", 765),
           "temporal": ("movement", 15, "worst_step", 3*510**2),
           "chroma": ("chroma", 12, "worst_chroma", 2*510**2)}
FIELDS = ("absolute", "squared", "chroma", "movement", "away", "toward", "cross", "tv", "common3")
LOG_MEANS = ("mae", "rms", "chroma", "temporal", "away")
SIZES = ("pixel", "patch", "frame")
PLAN = "238a99a92284780d46d31758fb18064a83ab5f114d99dc1045ed42e5fb9c3a77"
SELECT = "evidence/selection37.json"
CONTROL = "evidence/drift35a_methods.json"
CPP = ("prismcheck37.py", "prismcheck37.cpp", "test_prismcheck37.py")
SCORER = ("PRISM37-PLAN.md", "phaseveilscore.py", "phaseveilrun.py", "lanternrun27.py",
          "prism37.py", "prismrun37.py", "prismscore37.py", "test_prismscore37.py", "PRISMSCORE37.md")


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def is_hash(pin):
    return isinstance(pin, str) and re.fullmatch("[0-9a-f]{64}", pin) is not None


def unique(items):
    obj = dict(items)
    require(len(items) == len(obj), "yinelenen JSON anahtarı")
    return obj


def load(path, pin):
    raw = Path(path).read_bytes()
    require(is_hash(pin) and sha256(raw).hexdigest() == pin, "SHA-256 " + str(path))
    return json.loads(raw, object_pairs_hook=unique, parse_constant=lambda x: require(False, x))


def identities(lock, prep, run, score, audit, select, controls):
    """Bağlı belgeler dışarıdan verilen iki SHA ile okunmuş olmalı."""
    names = score["names"]
    methods = lock["methods"]
    require(names == ["V3", "mast", select["selected"]] and len(set(names)) == 3
            and [m["name"] for m in methods] == names and lock["candidate"] == names[-1], "aday ve sıra")
    require(methods == [[m for m in controls if m["name"] == label][0] for label in names[:2]]
            + [select["selected_row"]] and select["methods"]["mast"] == methods[1]
            and select["methods"][names[-1]] == methods[-1] and select["strength"] == 3., "geliştirme eşliği")
    for k in ("spv_sha256", "source_sha256"):
        require(methods[-1][k] == select["selected_program"][k], "seçilen program")
    require(min(select["order"], key=select["ranking"].__getitem__) == names[-1], "seçim sırası")
    require(score["scope"] == "PRISM37" and score["version"] == 3 and score["strength"] == 3.
            and score["frames"] == 3648 and score["calls"] == 3840 and lock["size"] == [368, 208]
            and lock["rates"] == [30, 60] and tuple(lock["cases"]) == CASES, "PRISM37 kapsamı")
    require(prep == dict(lock, manifest_sha256=score["manifest_sha256"], input=prep["input"])
            and run == dict(prep, prepared_sha256=score["prepared_sha256"], files=score["files"])
            and all(run[k] == score[k] for k in ("names", "methods", "candidate", "version", "strength",
                                                 "frames", "calls")), "kilit → hazırlık → kayıt")
    require(all(audit[k] == score[k] for k in ("prepared_sha256", "record_sha256", "names"))
            and tuple(audit["records"]) == tuple(score["records"]) == TAGS
            and is_hash(audit["executable"]), "C++ kimliği ve kapsamı")
    sources = lock["sources"]
    require(sources[SELECT] == lock["selection_sha256"] and sources["PRISM37-PLAN.md"] == PLAN
            and sources[CONTROL] == "375d8e84cb87de3959007d392b816d0ff151ee853568d4ce2d12ac1cff9940fb",
            "plan ve seçim özeti")
    for nameset, src in ((SCORER, score["sources"]), (CPP, audit["sources"])):
        require(set(src) == set(nameset) and all(is_hash(v) and sources[k] == v for k, v in src.items()),
                "puan veya C++ kaynakları")
    require(set(run["files"]) == set(DIM["net"]), "ağlar")
    for net, rates in run["files"].items():
        require(set(rates) == set(LENGTH), net)
        for frame in rates.values():
            require(is_hash(frame["trace"]) and is_hash(frame["log"]) and tuple(frame["cases"]) == CASES
                    and all(tuple(z) == tuple(names) and all(map(is_hash, z.values()))
                            for z in frame["cases"].values()), "ham özetler")
    return names


def means(sums, n):
    if not n:
        return None
    return {k: (sums[k] / (n*d))**(1 if k == "mae" else .5) for k, (_, d, _, _) in METRICS.items()}


def series(a, size, limit):
    require(len(a) == size and all(type(v) is int and 0 <= v <= limit for v in a), "sayı dizisi")
    return sum(a)


def measured(sums, n, saved):
    totals = {k: series(sums[field], 5 if k == "temporal" else 6, bound*n)
              for k, (field, _, _, bound) in METRICS.items()}
    avg = means(totals, n)
    require(all(saved[k] == avg[k] for k in avg), "payda veya ortalama")
    return dict(sums=totals, means=avg)


def verify_cpp(rec, names, audit):
    """Yalnız C++ raporunun sabit PC37 satırlarını tekrar ayrıştır."""
    n = rec["n"]
    require(audit["n"] == n, "C++ merkez sayısı")
    max_abs = 0.
    for index, (name, line) in enumerate(zip(names, audit["log"], strict=True)):
        tokens = line.split()
        a, h = rec["scores"][name]["all"], rec["halo"]["stats"][name]
        j = rec["jumps"][name]["scene"]["colour"]
        vals = [index, n, rec["halo"]["patches"], rec["peaks"][name]["worst_step"]["pixel"]["delta"]]
        fields = [a[k] for k in FIELDS] + [j["stable"], j["new"], h["stable"], h["added"]]
        for i, seq in enumerate(fields):
            target = ([0] if 3 <= i <= 10 else []) + seq
            require(len(target) == 6 and all(type(v) is int and v >= 0 for v in target), "C++ yaş sayısı")
            vals.extend(target)
        require(tokens[0] == "PC37" and len(tokens) == 88 and list(map(int, tokens[1:-5])) == vals,
                name + " C++ tam sayı")
        for key, token in zip(LOG_MEANS, tokens[-5:], strict=True):
            err = abs(float(token) - rec["means"][name][key])
            require(err < 1e-10, name + " C++ ortalama")
            max_abs = max(max_abs, err)
    require(max_abs == audit["max_abs"], "C++ azami fark")
    return max_abs


def events(row, name):
    n, box = row["n"], row["halo"]["patches"]
    j, h = row["jumps"], row["halo"]["stats"]
    new, stable = {}, {}
    for kind in ("scene", "control", "paired"):
        for metric in ("step", "colour"):
            z = j[name][kind][metric]
            key = kind+"_"+metric
            new[key] = series(z["new"], 5, n)
            stable[key] = series(z["stable"], 5, n)
            require(z["stable"] == j["V3"][kind][metric]["stable"]
                    and all(a <= b for a, b in zip(z["new"], z["stable"])), key)
    new["halo"] = series(h[name]["added"], 6, box)
    stable["halo"] = series(h[name]["stable"], 6, box)
    require(row["halo"]["unit"] == 10000 and h[name]["stable"] == h["V3"]["stable"]
            and all(a <= min(b, c) and max(b, c) <= box for a, b, c in
                    zip(h[name]["added"], h[name]["stable"], h[name]["over1"], strict=True)), "taşma")
    require((name != "V3" or not any(new.values())) and all(row["regressions"][name]["new"][k] == v
            for k, v in new.items()), "V3'e göre yeni olaylar")
    return dict(new=new, stable=stable, colour_peak=j[name]["scene"]["colour"]["worst"],
                halo_peak=h[name]["worst_added"])


def pixel(path, age, key):
    require(len(path) == 6 and all(len(z) == 3 and all(type(x) is int and abs(x) <= 255 for x in z)
                                  for z in path), "işaretli iz")
    r, g, b = v = path[age-1]
    if key == "mae":
        return sum(map(abs, v))
    if key == "chroma":
        return (r-g)**2 + (b-g)**2
    return sum((a-b)**2 for a, b in zip(v, path[age-2]))


def local(hit, tag, row, key, size, name, ref):
    scores, t, d = hit["scores"], hit["frame"], hit["delta"]
    first = 2 if key == "temporal" else 1
    _, rate, side, _, _ = tag.split("/")
    require(tuple(scores) == tuple(row["scores"]) and type(t) is int and 0 <= t < LENGTH[rate]
            and type(d) is int and d == scores[name] - (scores[ref] if ref else 0), "yerel fark")
    if size == "frame":
        count = sum(n for start, n in enumerate(row["starts"], 1) if first <= t-start+1 <= 6)
        require(count > 0 and hit["count"] == count and hit["mean"] == d/count, "kare paydası")
        pos = dict(count=count, mean=hit["mean"])
    else:
        x, y, age = hit["x"], hit["y"], hit["age"]
        start = t-age+1
        require(first <= age <= 6 and 1 <= start < LENGTH[rate] and row["starts"][start-1] > 0
                and 0 <= x < 368 and 5 <= y < 203, "dünya adresi")
        spot = row["spots"][f"{x}/{y}"]
        require(spot["start"] == start and (size != "pixel" or all(
            scores[m] == pixel(spot["signed"][m], age, key) for m in scores)), "piksel tanığı")
        tick = t * (60 // int(rate))
        col = (x-min(tick, 6)+min(4, max(tick-10, 0))) % 368
        require(5 <= col < 363, "ekran payı")
        pos = dict(x=x, y=y, age=age, screen_x=367-col if side == "mirror" else col)
        count = 25 if size == "patch" else 1
    require(all(type(v) is int and 0 <= v <= METRICS[key][-1]*count for v in scores.values()), "uç sınırı")
    return dict(tag=tag, frame=t, **pos, scores=scores, delta=d)


def locations(tag, rec, names, values):
    worst = {}
    for i, m in enumerate(names):
        for ref in (None, *names[:i]):
            label = ref+"/"+m if ref else m
            src = rec["contrasts"][label] if ref else rec["peaks"][m]
            dst = worst[label] = {}
            for k, (field, _, marker, _) in METRICS.items():
                if ref:
                    part = src[field]
                    require(part["total"] == values[m]["sums"][k] - values[ref]["sums"][k]
                            == sum(part["positive"]) - sum(part["negative"]), "aynı adresli fark")
                dst[marker] = {s: local(src[marker][s], tag, rec, k, s, m, ref) for s in SIZES}
    return worst


def worst(rows):
    def rank(hit):
        return Fraction(hit["delta"], hit.get("count", 1))
    return {k: {marker: {size: max((r["worst"][k][marker][size] for r in rows.values()), key=rank)
                         for size in SIZES} for marker in table}
            for k, table in next(iter(rows.values()))["worst"].items()}


def aggregate(rows, names):
    """Bir koşulun üç ana ölçüsünden biri bile artmışsa kaybı bir kez say."""
    n = sum(v["n"] for v in rows.values())
    if not n:
        return dict(n=0, conditions=0, methods=None, comparisons=None)
    methods, comparisons = {}, {}
    for i, name in enumerate(names):
        cells = [r["values"][name] for r in rows.values()]
        sums = {k: sum(c["sums"][k] for c in cells) for k in METRICS}
        method = methods[name] = dict(sums=sums, means=means(sums, n))
        for key in ("new", "stable"):
            method[key] = {q: sum(c[key][q] for c in cells) for q in cells[0][key]}
        for ref in names[:i]:
            pair = ref+"/"+name
            diffs = {t: {k: r["values"][name]["sums"][k]-r["values"][ref]["sums"][k]
                         for k in METRICS} for t, r in rows.items()}
            lost = [t for t, v in diffs.items() if max(v.values()) > 0]
            stats = {}
            for k in METRICS:
                delta = [v[k] for v in diffs.values()]
                stats[k] = dict(wins=sum(d < 0 for d in delta), ties=delta.count(0),
                                losses=sum(d > 0 for d in delta),
                                delta=method["means"][k]-methods[ref]["means"][k])
            comparisons[pair] = dict(losses=len(lost), loss_cases=lost, metrics=stats)
    return dict(n=n, conditions=len(rows), methods=methods, comparisons=comparisons)


def subgroup(cells, names):
    rows = {}
    for tag, r in cells.items():
        n = r["n"]
        if n == 0:
            require(r["sums"] is r["means"] is r["colour"] is None, "boş grup")
            continue
        values = rows.setdefault(tag, dict(n=n, values={}))["values"]
        stable = r["colour"]["stable"]
        for m in names:
            a = r["colour"]["added"][m]
            require(0 <= a <= stable <= 5*n and (m != "V3" or a == 0), "alt grup renk adımı")
            values[m] = dict(**measured(r["sums"][m], n, r["means"][m]),
                             new=dict(scene_colour=a), stable=dict(scene_colour=stable))
    return aggregate(rows, names)


# Temiz çıktının renk yönü ve genliği, her yaşta aynı çizgi–zemin çiftinde.
DETAIL = ("input_sq", "output_sq", "error_sq", "dot", "weaker", "stronger", "reversed", "erased", "new",
          "rg", "bg", "rg_clean", "bg_clean", "rg_abs", "bg_abs", "rg_clean_abs", "bg_clean_abs",
          "rg_flip", "bg_flip", "rg_lower", "bg_lower")


def line(cells, names):
    pairs = 0
    amounts = {m: dict.fromkeys(DETAIL, 0) for m in names}
    for item in cells:
        p = item["pairs"]
        if not p:
            require(item["sums"] is None, "boş çizgi grubu")
            continue
        require(type(p) is int and p > 0, "çizgi paydası")
        pairs += p
        for m in names:
            q = item["sums"][m]
            for k in DETAIL:
                require(len(q[k]) == 6 and all(type(v) is int for v in q[k]), "çizgi yaşları")
                amounts[m][k] += sum(q[k])
            for k in ("input_sq", "rg", "bg", "rg_abs", "bg_abs"):
                require(q[k] == item["sums"]["V3"][k], "temiz girdi eşliği")
            for a in range(6):
                require(q["error_sq"][a] == q["input_sq"][a]+q["output_sq"][a]-2*q["dot"][a]
                        and 0 <= q["erased"][a] <= q["weaker"][a] <= p
                        and 0 <= q["reversed"][a] <= p and 0 <= q["new"][a] <= q["stronger"][a] <= p,
                        "çizgi kontrastı")
    if not pairs:
        return dict(pairs=0, observations=0, methods=None)
    for r in amounts.values():
        r["error_rms"] = math.sqrt(r["error_sq"]/(12*pairs))
        r["norm_ratio"] = math.sqrt(r["output_sq"]/r["input_sq"]) if r["input_sq"] else None
    return dict(pairs=pairs, observations=pairs*6, methods=amounts)


def detail(rows, names, splits=False):
    result = {}
    for axis in ("x", "y"):
        cells = [z["detail"][axis]["line"] for z in rows.values()]
        out = result[axis] = line(cells, names)
        if splits:
            parts = out["by_line"] = {k: line([r["by_line"][k] for r in cells], names) for k in LINES}
            for i, j in zip(LINES[::2], LINES[1::2]):
                require(parts[i]["pairs"] + parts[j]["pairs"] == out["pairs"], "çizgi grupları")
    return result


def combine_time(cells):
    """Gerçek örnek ve geçiş sayıları farklı olabilir."""
    total = dict.fromkeys(("n", "transitions", "absolute", "squared", "chroma", "movement"), 0)
    for z in cells:
        for k in total:
            require(type(z[k]) is int and z[k] >= 0, "zaman sayıları")
            total[k] += z[k]
        require(all(z[k] == v for k, v in time_means(z).items()), "zaman paydası")
    return dict(**total, **time_means(total))


def time_means(s):
    n, nt = s["n"], s["transitions"]
    return dict(mae=s["absolute"]/(3*n) if n else None, rms=(s["squared"]/(3*n))**.5 if n else None,
                chroma_rms=(s["chroma"]/(2*n))**.5 if n else None,
                temporal=(s["movement"]/(3*nt))**.5 if nt else None)


def matched(doc, names):
    common, twins, axes = doc["matched"], doc["twins"], doc["axes"]
    require(set(common) == {net+"/"+case for net in DIM["net"] for case in CASES}
            and set(twins) == {k.rsplit("/", 1)[0] for k in TAGS}
            and set(axes) == {k+"/"+a for k in TAGS for a, first in (("mirror", "normal"), ("bgr", "rgb"))
                              if first in k.split("/")}, "faktör eşleri")
    for z in common.values():
        require(len(z["ticks"]) == 25 and sum(z["ticks"]) == z["n"] and is_hash(z["sha256"])
                and all((q["n"], q["transitions"]) == (z["n"], z["transitions"])
                        for values in z["scores"].values() for q in values.values()), "ortak zaman")
    shared = {m: {k: combine_time(r["scores"][m][k] for r in common.values())
                  for k in ("30", "60", "60-30")} for m in names}
    effects = {}
    for key in ("mirror", "bgr"):
        effects[key] = {m: combine_time(v["methods"][m]["residual_difference"]
                         for t, v in axes.items() if t.endswith("/"+key)) for m in names}
    for tag, z in axes.items():
        other, kind = tag.rsplit("/", 1)
        require(z["n"] == doc["records"][other]["n"] and z["swap_rb"] == (kind == "bgr"), "yön ikizi")
    periods = ("moving", "entry", "still")
    guides = {}
    for tag, z in twins.items():
        for m in names:
            for side in ("event", "bare", "residual"):
                u = z[m][side]
                require(u["all"]["n"] == 6*doc["records"][tag+"/exact"]["n"]
                        and all(u["all"][k] == sum(u[j][k] for j in periods)
                                for k in ("n", "transitions", "absolute", "squared", "chroma", "movement")),
                        "rehber zaman ayrımı")
    for rate in LENGTH:
        guides[rate] = {m: {side: {p: combine_time(z[m][side][p] for tag, z in twins.items()
                                    if tag.split("/")[1] == rate) for p in ("all", *periods)}
                             for side in ("event", "bare", "residual")} for m in names}
    return dict(matched=shared, guide_difference=guides, factor_difference=effects)


def row_summary(tag, row, names, audit):
    n, length = row["n"], LENGTH[tag.split("/")[1]]
    require(series(row["starts"], length-1, n) == n and not any(row["starts"][length-6:])
            and 0 < row["patches"] <= row["halo"]["patches"] <= n, "adres sayısı")
    require(tuple(row["sha"]) == tuple(names) and set(row["groups"]) == set(MASKS)
            and set(row["masks_sha256"]) == set(MASKS)
            and all(is_hash(h) for h in (*row["sha"].values(), *row["masks_sha256"].values(),
                    row["address_sha256"], row["screen_sha256"], row["game_sha256"])), "dilim kimlikleri")
    values = {}
    for m in names:
        raw = row["scores"][m]["all"]
        a = values[m] = dict(**measured(raw, n, row["means"][m]), **events(row, m))
        require((sum(raw["squared"])/(18*n))**.5 == row["means"][m]["rms"]
                and sum(raw["away"])/(15*n) == row["means"][m]["away"], "diğer ortalamalar")
        a["higher"] = [k for k in METRICS if a["sums"][k] > values["V3"]["sums"][k]]
        require(a["higher"] == [k for k in row["regressions"][m]["higher"] if k in METRICS], "kayıp ölçüleri")
    for k, j, ref in (("phase1", "phase5", n), ("fixed", "pulse", n), ("even", "odd", n),
                      ("hair", "plant", row["groups"]["line"]["n"])):
        require(row["groups"][k]["n"]+row["groups"][j]["n"] == ref, "grup bölümü")
    return dict(n=n, patches=row["patches"], values=values, line=detail({tag: row}, names),
                worst=locations(tag, row, names, values), cpp_error=verify_cpp(row, names, audit))


def summary(doc, audit, names):
    rows, shared = {}, {}
    for tag, rec in doc["records"].items():
        net, rate, side, colour, guide = tag.split("/")
        require(rec["n"] > 1000, "yetersiz merkez")
        for key, value in ((rate, rec["address_sha256"]), ((rate, side), rec["screen_sha256"]),
                           ((rate, side, colour), rec["game_sha256"])):
            require(shared.setdefault(key, value) == value, "ikiz adres veya temiz görüntü")
        rows[tag] = row_summary(tag, rec, names, audit["records"][tag])
    maximum = max(r["cpp_error"] for r in rows.values())
    require(maximum == audit["max_abs"] < 1e-10, "C++ farkı")
    whole = aggregate(rows, names)
    whole.update(line=detail(doc["records"], names, splits=True), worst=worst(rows))
    factors = {}
    for i, (dim, opts) in enumerate(DIM.items()):
        group = factors[dim] = {}
        for option in opts:
            chosen = {k: r for k, r in rows.items() if k.split("/")[i] == option}
            group[option] = dict(**aggregate(chosen, names),
                                 line=detail({k: doc["records"][k] for k in chosen}, names))
    masks = {k: subgroup({t: r["groups"][k] for t, r in doc["records"].items()}, names) for k in MASKS}
    return dict(scope="PRISM37", candidate=names[-1], names=names, strength=3., cpp_max_abs=maximum,
                overall=whole, factors=factors, groups=masks, **matched(doc, names), records=rows)


def report(root, score_file, check_file, score_sha, check_sha, *, record_sha=None, prepared_sha=None,
           manifest_sha=None, selection_sha=None, selection=None):
    audit = load(check_file, check_sha)
    doc = load(score_file, score_sha)
    require(audit["score_sha256"] == score_sha, "C++ puan özeti")
    pins = dict(score=score_sha, check=check_sha, record=doc["record_sha256"],
                prepared=doc["prepared_sha256"], manifest=doc["manifest_sha256"])
    run, prep, lock = [load(root/f, pins[k]) for f, k in (("run.json", "record"),
                      ("prepared.json", "prepared"), ("lock.json", "manifest"))]
    pins["selection"] = lock["selection_sha256"]
    for k, h in zip(("record", "prepared", "manifest", "selection"),
                    (record_sha, prepared_sha, manifest_sha, selection_sha), strict=True):
        require(h is None or pins[k] == h, k+" dış SHA")
    sel = load(selection or D/SELECT, pins["selection"])
    controls = load(D/CONTROL, lock["sources"][CONTROL])
    names = identities(lock, prep, run, doc, audit, sel, controls)
    for key in (*SCORER, *CPP, "select37.py", "test_select37.py", "SELECT37.md"):
        require(sha256((D/key).read_bytes()).hexdigest() == lock["sources"][key], key)
    return dict(sha256=pins, reader=sha256(Path(__file__).read_bytes()).hexdigest(),
                compiler=audit["compiler"], executable=audit["executable"], **summary(doc, audit, names))


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("root", type=Path)
    p.add_argument("--score", type=Path)
    p.add_argument("--check", type=Path)
    p.add_argument("--selection", type=Path)
    for k in ("score", "check", "record", "prepared", "manifest", "selection"):
        p.add_argument("--"+k+"-sha", required=k in ("score", "check"))
    args = vars(p.parse_args())
    root = args.pop("root")
    score_file = args.pop("score") or root/"score.json"
    check_file = args.pop("check") or root/"check.json"
    json.dump(report(root, score_file, check_file, **args), sys.stdout, ensure_ascii=False,
              allow_nan=False, separators=(",", ":"))
    print()


if __name__ == "__main__":
    main()
