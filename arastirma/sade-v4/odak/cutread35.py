"""Cut 33 puanının salt okunur denetimi. Ham kayıt veya yürütücü açmaz."""
import argparse
from hashlib import sha256
import json
import re
from pathlib import Path

import cutscore34 as S

D = Path(__file__).resolve().parent
PREP = "ce4ca2636fa43e750506b98f9ffd482121d1fa57465ef91b9ace2e69438588b5"
DOC = "29e80b0e9202b404e91e2be9688f75518fabd1a0156f0ef75dd9dbe923c31503"
NETS = ("base", "alt")
CORE = ("mae", "rms", "chroma", "temporal", "changed", "over1", "over2", "max_channel")
SPLITS = ("all", "0-0", "travel", "stop", "entry", "still")
MASKS = ("never_in_stop", "never_extinguished", "returns_in_stop",
         "returns_including_travel", "stop_first_nonzero_after_zero")
LIMITS = (3*255, 2*510**2, 3*510**2)
check = S.require


def valid_sha(value):
    return isinstance(value, str) and re.fullmatch("[a-f0-9]{64}", value)


def load(path, pin):
    check(valid_sha(pin), "SHA-256 gerekli")
    raw = path.read_bytes()
    check(sha256(raw).hexdigest() == pin, "SHA-256 "+path.name)
    return json.loads(raw)


def record_pin(prep, key, files):
    # cutrun34.capture → phaseveilrun.write ile aynı JSON baytları.
    cap = dict(**prep, prepared_sha256=key, files=files)
    return sha256((json.dumps(cap, indent=2, allow_nan=False)+"\n").encode()).hexdigest()


def header(doc, prep, key):
    names = [m["name"] for m in prep["methods"]]
    check(len(names) >= 2 and names[0] == "V3" and len(set(names)) == len(names)
          and doc["candidate"] == prep["candidate"] in names[1:] and doc["names"] == names
          and doc["methods"] == prep["methods"], "aday ve kontrol")
    check(doc["scope"] == "Cut 33" and doc["strength"] == prep["strength"] == 3.
          and doc["version"] == prep["version"] == 3 and doc["area"] == [214, 118]
          and doc["computations_per_method_and_net"] == dict(frames=768, calls=773)
          and prep["calls"] == len(names)*1546 and prep["frames"] == len(names)*1536, "kapsam")
    check(doc["columns"] == list(S.COLUMNS) and doc["peak_columns"] == list(S.PEAK)
          and doc["V3_columns"] == list(S.METRICS)
          and doc["frame_mean_columns"] == ["method", "V3", "delta"], "sütunlar")
    check(doc["sources"] == S.sources() and all(prep["sources"][k] == v for k, v in doc["sources"].items())
          and doc["prepared_sha256"] == key and doc["inputs_sha256"] == prep["input_sha256"]
          and doc["record_sha256"] == record_pin(prep, key, doc["files"]), "ilk kayıt ve kaynaklar")
    check(tuple(doc["files"]) == tuple(doc["records"]) == NETS, "iki ağ")
    for net, info in doc["files"].items():
        check(valid_sha(info["trace"]) and valid_sha(info["log"])
              and list(info["arms"]) == list(doc["records"][net]) == names, "kayıt sırası")
        for signs in info["arms"].values():
            check(set(signs) == set(S.B.ARMS) and all(valid_sha(x) for x in signs.values())
                  and signs["a"] == signs["repeat_a"], "A/A′ özetleri")


def series(z, ref, size, length):
    w, h = size
    area = w*h
    frames = z["frames"]
    offset = 16 if length == 80 else 0
    check(z["area"] == area and z["offset"] == offset and len(frames) == len(z["V3"]) == length
          and valid_sha(z["signed_sha256"]), "alan, zaman ve özet")
    for i, row in enumerate(frames):
        check(len(row) == 12 and all(type(v) is int or (i == 0 and j == 10 and v is None)
                                     for j, v in enumerate(row)), "tamsayı satırı")
        r, g, b, a, q, o, c, n, n1, n2, t, m = row
        check((t is None if i == 0 else 0 <= t <= area*LIMITS[2])
              and 0 <= n2 <= n1 <= n <= area and 0 <= m <= 255
              and all((v > 0) == (m > j) for j, v in enumerate((n, n1, n2)))
              and max(n+n1+n2, abs(r)+abs(g)+abs(b)) <= a <= n*3*m and a <= q <= a*m
              and abs(r-g)+abs(b-g) <= o <= 4*m*n and o <= c <= 2*m*o, "değer sınırı")
        check(z["V3"][i] == [ref["frames"][i][j] for j in (3, 6, 10)], "V3 satırı")
    periods = S.PERIODS if length == 128 else {"all": (0, length)}
    if offset:
        periods.update({f"{a}-{a+15}": (a-16, a) for a in range(16, 96, 16)})
        check(z["phases"] == [S.means(frames[q::16], area) for q in range(16)], "çevrim fazı")
    check(z["periods"] == {k: S.means(frames[a:b], area) for k, (a, b) in periods.items()}, "aralık")
    for ix, metric in enumerate(S.METRICS):
        loc = z["local"][metric]
        check(all(len(loc[k]) == length for k in ("frame_mean", "peak", "delta")), "yerel satırlar")
        for i, (peak, rel, means) in enumerate(zip(loc["peak"], loc["delta"], loc["frame_mean"], strict=True)):
            a, b = frames[i][(3, 6, 10)[ix]], z["V3"][i][ix]
            if a is None:
                check(peak is None and rel is None and means is None, "ilk adım")
                continue
            check(means == [a/area, b/area, (a-b)/area], "kare ortalaması")
            vpeak = ref["local"][metric]["peak"][i]
            for k, margin, scale in ((0, 5, 1), (4, 7, 25)):
                for hit in (peak, rel):
                    x, y, p, v = hit[k:k+4]
                    check(len(hit) == 8 and margin <= x < w+10-margin and margin <= y < h+10-margin
                          and 0 <= p <= peak[k+2] <= min(a, LIMITS[ix]*scale)
                          and 0 <= v <= vpeak[k+2] <= min(b, LIMITS[ix]*scale), "tepe sınırı")
                check(rel[k+2]-rel[k+3] >= peak[k+2]-peak[k+3], "aynı konum farkı")
                if z is ref:
                    check(rel[k:k+2] == [margin, margin] and rel[k+2] == rel[k+3]
                          and peak[k+2] == peak[k+3], "V3 kendi farkı")
    check(z["worst"] == S.local_summary(z["local"], frames, z["V3"], area, offset), "en kötü zaman")


def decay(z):
    d, frames, area = z["decay"], z["frames"], z["area"]
    masks = []
    for name in MASKS:
        item = d[name]
        packed = bytes.fromhex(item["bits"])
        m = int.from_bytes(packed, "little")
        check(len(packed) == (area+7)//8 and m.bit_length() <= area and m.bit_count() == item["n"],
              "duruş maskesi")
        masks.append(m)
    absent, steady, again, prior, after_zero = masks
    check(not (absent & (steady | prior | after_zero)) and not (steady & after_zero)
          and not (again & ~(prior & after_zero)), "duruş kesişimi")
    last = max((i for i, f in enumerate(frames) if f[7]), default=None)
    check(d["last"] == last and d["stop_last"] == (last if last is not None and last >= 96 else None),
          "son fark")
    hist, returns = d["stop_last_histogram"], d["returns_per_frame"]
    check(len(hist) == len(returns) == 32 and sum(hist) == area-absent.bit_count()
          and hist[-1] == frames[-1][7] and max(returns) <= prior.bit_count() <= sum(returns),
          "son görünüm ve geri dönüş")
    for i, (count, r) in enumerate(zip(hist, returns, strict=True)):
        changed = frames[96+i][7]
        check(steady.bit_count() <= changed <= sum(hist[i:]) and 0 <= count <= changed
              and 0 <= r <= min(changed, area-frames[95+i][7]), "duruş kapsamı")
    return {**{key: d[key]["n"] for key in MASKS}, "last": last, "stop_last": d["stop_last"],
            "j127": hist[-1], "return_events": sum(returns)}


def jumps(z, ref, area, length, control):
    rows = z["frames"]
    check(len(rows) == length and rows[0] is None, "renk boyutu")
    for i, (stable, new) in enumerate(rows[1:], 1):
        check(0 <= new <= stable <= area and stable == ref["frames"][i][0]
              and (not control or not new), "V3 sabit renk")
    parts = S.PERIODS if length == 128 else {"all": (0, length)}
    check(z["periods"] == {key: dict(stable=sum(r[0] for r in rows[max(lo, 1):hi]),
                                      added=sum(r[1] for r in rows[max(lo, 1):hi]))
                            for key, (lo, hi) in parts.items()}, "yeni renk toplamı")
    return {k: z["periods"][k] for k in (("all", "travel", "entry", "still") if length == 128 else ("all",))}


def core(z, key="all"):
    return {k: z["periods"][key][k] for k in CORE}


def relative(z, ref, key):
    a, b = core(z, key), core(ref, key)
    return {k: a[k]-b[k] if a[k] is not None else None for k in CORE}


def method(row, ref, size):
    pairs = row["pairs"]
    check(row["repeat_a"] == dict(identical="a", frames=160, changed=0)
          and set(pairs) == {x+"-"+y for x, y in S.PAIRS}
          and all(set(row[k]) == set(S.MAIN) for k in ("effect", "cycles", "new_colour")), "kol kapsamı")
    for key, z in pairs.items():
        series(z, ref["pairs"][key], size, 128)
    main, control = pairs["b-a"], ref["pairs"]["b-a"]
    result = dict(b_a={k: core(main, k) for k in S.PERIODS},
                  minus_V3={k: relative(main, control, k) for k in SPLITS},
                  worst=main["worst"], decay=decay(main),
                  other_pairs={k: {part: core(z, part) for part in ("all", "0-0", "stop")}
                               for k, z in pairs.items() if k != "b-a"}, arms={})
    def effect(arm, j):
        return row["effect"][arm]["common"]["frames"][j][:3]
    for arm in S.MAIN:
        info = result["arms"][arm] = dict(effect={}, new_colour={}, cycles={})
        parts = ("common", "prefix") if S.B.offset(arm) else ("common",)
        check(set(row["effect"][arm]) == set(row["new_colour"][arm]) == set(parts)
              and set(row["cycles"][arm]) == {"previous", "first"}, "kol bölümleri")
        for part in parts:
            n = 128 if part == "common" else 32
            z = row["effect"][arm][part]
            series(z, ref["effect"][arm][part], size, n)
            info["effect"][part] = core(z)
            info["new_colour"][part] = jumps(row["new_colour"][arm][part],
                ref["new_colour"][arm][part], z["area"], n, row is ref)
        for label, z in row["cycles"][arm].items():
            series(z, ref["cycles"][arm][label], size, 80)
            for j, f in enumerate(z["frames"], 16):
                before = j-16 if label == "previous" else j%16
                check(f[:3] == [a-b for a,b in zip(effect(arm, j), effect(arm, before))], "çevrim işareti")
            info["cycles"][label] = dict(all=core(z), rms_by_cycle=[
                z["periods"][f"{j}-{j+15}"]["rms"] for j in range(16, 96, 16)])
    for x, y in S.PAIRS:
        for j, f in enumerate(pairs[x+"-"+y]["frames"]):
            check(f[:3] == [a-b for a,b in zip(effect(x, j), effect(y, j))], "ortak oyun ve kol işareti")
    return result


def review(path, pin):
    doc = load(path, pin)
    prep = load(D/"evidence/cut34_prepared.json", PREP)
    check(sha256((D/"CUTSCORE34.md").read_bytes()).hexdigest() == DOC, "ölçüm tanımı")
    header(doc, prep, PREP)
    records = {net: {name: method(row, data["V3"], doc["area"]) for name, row in data.items()}
               for net, data in doc["records"].items()}
    return dict(score_sha256=pin, prepared_sha256=PREP, record_sha256=doc["record_sha256"],
                strength=doc["strength"], candidate=doc["candidate"], area=doc["area"], records=records)


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("score", nargs="?", type=Path, default=D/"evidence/cut34_score.json")
    cli.add_argument("--score-sha", "--sha", required=True)
    args = cli.parse_args()
    print(json.dumps(review(args.score, args.score_sha), ensure_ascii=False, allow_nan=False,
                     separators=(",", ":")))


if __name__ == "__main__":
    main()
