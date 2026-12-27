"""Harbor 28'in sabit puan JSON'unu denetle ve Shuttle karşılaştırmasını yazdır.

Salt okunur. Girdi, hazırlık ve yöntem listesi için depodaki sabit özetleri kullanır.
Ham RGB8, ağ, ikili, yakalama dizini ve günlük dosyasına erişmez.
"""
import argparse
from fractions import Fraction
from hashlib import sha256
import json

import harborrun29 as h
from summary import D, read, sha

require = h.require
REF, NEW = "V3", "shuttle"
SHOW = (REF, "filament", "rivet", "tenon", NEW)
TAGS = tuple(net+"/"+case for net in h.R.NETS for case in h.B.CASES)
# score.all field, divisor per centre, number of observations, local key, maximum per RGB pixel
METRICS = {"mae": ("absolute", 18, 6, "worst", 3*255),
           "temporal": ("movement", 15, 5, "worst_step", 3*510**2),
           "chroma": ("chroma", 12, 6, "worst_chroma", 2*510**2)}
SIZES = ("pixel", "patch", "frame")
PAIRS = [(None, k) for k in SHOW] + [(REF, k) for k in SHOW[1:]] + [(k, NEW) for k in SHOW[1:-1]]


def counts(seq, length, limit, label):
    require(len(seq) == length and all(type(i) is int and 0 <= i <= limit for i in seq), label)
    return sum(seq)


def means(sums, n):
    return {k: (sums[k]/(n*d))**(1 if k == "mae" else .5)
            for k, (_, d, _, _, _) in METRICS.items()}


def measure(row, name):
    n = row["n"]
    fields = row["scores"][name]["all"]
    sums = {k: counts(fields[field], ages, n*bound, field)
            for k, (field, _, ages, _, bound) in METRICS.items()}
    m = means(sums, n)
    require(all(v == row["means"][name][k] for k, v in m.items()), name+" means")
    jump = row["jumps"][name]["scene"]["colour"]
    halo = row["halo"]["stats"][name]
    colour = counts(jump["new"], 5, n, "colour")
    glow = counts(halo["added"], 6, row["halo"]["patches"], "halo")
    require(jump["stable"] == row["jumps"][REF]["scene"]["colour"]["stable"]
            and halo["stable"] == row["halo"]["stats"][REF]["stable"] and row["halo"]["unit"] == 10000,
            name+" V3 masks")
    any_step = row["small_steps"][name]["colour_any"]
    require(all(a <= b <= c <= n for a, b, c in zip(jump["new"], any_step, jump["stable"], strict=True))
            and all(a <= min(b, c) and max(b, c) <= row["halo"]["patches"]
                    for a, b, c in zip(halo["added"], halo["stable"], halo["over1"], strict=True)),
            name+" event bounds")
    new = dict(scene_colour=colour, halo=glow)
    require(all(row["regressions"][name]["new"][k] == v for k, v in new.items())
            and (name != REF or colour == glow == 0), name+" event counts")
    return dict(means=m, new=new, sums=sums)


def pixel_error(path, age, key):
    rgb = path[age-1]
    require(len(path) == 6 and len(rgb) == 3 and all(-255 <= c <= 255 for c in rgb), "RGB8 error")
    if key == "mae":
        return sum(map(abs, rgb))
    if key == "temporal":
        return sum((a-b)**2 for a, b in zip(rgb, path[age-2], strict=True))
    r, g, b = rgb
    return (r-g)**2+(b-g)**2


def local(hit, key, size, name, ref, tag, row, starts):
    """Validate raw sums at the same location. A frame is ranked by its signed mean."""
    scores, frame, delta = hit["scores"], hit["frame"], hit["delta"]
    require(tuple(scores) == tuple(row["scores"]) and type(frame) is int and 0 <= frame < h.B.LENGTH
            and type(delta) is int and delta == scores[name]-(scores[ref] if ref else 0), "local delta")
    first = 2 if key == "temporal" else 1
    if size == "frame":
        count = sum(n for start, n in enumerate(starts, 1) if first <= frame-start+1 <= 6)
        require(count > 0 and hit["count"] == count and hit["mean"] == delta/count, "frame mean")
        position = dict(count=count, mean=hit["mean"])
    else:
        x, y, age = (hit[k] for k in ("x", "y", "age"))
        start = frame-age+1
        require(all(type(i) is int for i in (x, y, age)) and first <= age <= 6
                and 1 <= start <= len(starts) and starts[start-1] > 0
                and 0 <= x < h.B.W and 0 <= y < h.B.H, "world address")
        spot = row["spots"][f"{x}/{y}"]
        require(spot["start"] == start, "opening age")
        if size == "pixel":
            require(all(scores[k] == pixel_error(spot["signed"][k], age, key) for k in SHOW), "pixel score")
        count = 25 if size == "patch" else 1
        sx = h.B.screen_x(tag.split("/")[-1], x, frame)
        position = dict(x=x, y=y, screen_x=sx, age=age)
    bound = METRICS[key][-1]*count
    require(all(type(i) is int and 0 <= i <= bound for i in scores.values()), "local bounds")
    return dict(tag=tag, frame=frame, **position, delta=delta, scores={k: scores[k] for k in SHOW})


def locations(tag, rec, starts, values):
    output = {}
    for ref, m in PAIRS:
        label = ref+"/"+m if ref else m
        source = rec["contrasts"][label] if ref else rec["peaks"][m]
        out = output[label] = {}
        for key, (field, _, _, marker, _) in METRICS.items():
            if ref:
                p = source[field]
                require(p["total"] == values[m]["sums"][key]-values[ref]["sums"][key]
                        == sum(p["positive"])-sum(p["negative"]), label+" contrast")
            out[marker] = {size: local(source[marker][size], key, size, m, ref, tag, rec, starts)
                           for size in SIZES}
    return output


def worst(rows):
    """Keep the first case on an exact tie. Never divide a patch by its number of pixels."""
    def rank(hit):
        return Fraction(hit["delta"], hit.get("count", 1))
    return {label: {marker: {size: max((r["worst"][label][marker][size] for r in rows.values()), key=rank)
                              for size in SIZES} for marker in table}
            for label, table in rows[TAGS[0]]["worst"].items()}


def summary(records, spec):
    require(tuple(records) == TAGS, "eight Harbor cases in original order")
    rows = {}
    for tag, rec in records.items():
        case = spec["cases"][tag.split("/", 1)[1]]
        require(rec["n"] == case["n"] == sum(case["starts"]) > 0 and rec["patches"] > 0, "case n")
        values = {m: measure(rec, m) for m in SHOW}
        for name, v in values.items():
            v["higher"] = [k for k in METRICS if v["means"][k] > values[REF]["means"][k]]
            require(v["higher"] == [k for k in rec["regressions"][name]["higher"] if k in METRICS],
                    name+" regressions")
        rows[tag] = dict(n=rec["n"], patches=rec["patches"], values=values,
                         worst=locations(tag, rec, case["starts"], values))
    n = sum(row["n"] for row in rows.values())
    totals = {}
    for name in SHOW:
        tests = [r["values"][name] for r in rows.values()]
        sums = {key: sum(test["sums"][key] for test in tests) for key in METRICS}
        new = {key: sum(test["new"][key] for test in tests) for key in ("scene_colour", "halo")}
        stats = {}
        for k in METRICS:
            pairs = [(r["values"][name]["means"][k], r["values"][REF]["means"][k]) for r in rows.values()]
            stats[k] = dict(wins=sum(a < b for a, b in pairs), ties=sum(a == b for a, b in pairs),
                            losses=sum(a > b for a, b in pairs))
        bad = [tag for tag, r in rows.items() if r["values"][name]["higher"]]
        totals[name] = dict(means=means(sums, n), sums=sums, new=new, losses=len(bad), loss_cases=bad,
                            versus_V3=stats)
    return dict(candidate=NEW, reference=REF, conditions=len(rows), n=n, totals=totals,
                worst=worst(rows), records=rows)


def report(score_sha=None, record_sha=None):
    """Rebuild the capture JSON digest from frozen preparation and embedded file identities."""
    path = D/"evidence/harbor28_score.json"
    score_pin = sha(path)
    require(score_sha is None or score_sha == score_pin, "score SHA")
    doc = read("harbor28_score")
    h.R.verify(h.PREPARED, h.BASE["prepared"])
    capture = dict(**read("harbor28_prepared"), prepared_sha256=h.BASE["prepared"], files=doc["files"])
    raw = (json.dumps(capture, indent=2, allow_nan=False)+"\n").encode()
    pin = sha256(raw).hexdigest()
    require(record_sha is None or pin == record_sha, "record SHA")
    h.check_previous(doc, h.old_pins(pin, score_pin))
    result = summary(doc["records"], h.scene())
    require(sha(path) == score_pin, "score changed")
    return dict(score_sha256=score_pin, record_sha256=pin, input_sha256=h.BASE["input"],
                strength=doc["strength"], frames=doc["frames"], **result)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--score-sha")
    p.add_argument("--record-sha")
    p.add_argument("--brief", action="store_true", help="Koşul başına konum tablolarını çıkar")
    args = p.parse_args()
    result = report(args.score_sha, args.record_sha)
    if args.brief:
        for row in result["records"].values():
            del row["worst"]
    print(json.dumps(result, ensure_ascii=False, allow_nan=False, indent=2))


if __name__ == "__main__":
    main()
