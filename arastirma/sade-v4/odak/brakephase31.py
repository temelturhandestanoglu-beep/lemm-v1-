"""Harbor ilk kaydı. Fren anında renkteki adımı temiz eş ve iz olarak ayır."""
import argparse
from hashlib import sha256
import json
from pathlib import Path

import numpy as np
import harborrun29 as h
import harborphase30 as previous

B, D, require = h.B, h.D, h.require
ROOT = Path("/workspace/scratch/harbor28a/run")
OUT = D/"evidence/brakephase31.json"
CROSS = "braking/dark/unchanged"
SOURCE = {
    "evidence/harbor28_score.json": "532a5caa9861817ecf7bdafa8eeb4ecd17c947b4b5e64d19d04f4e11c56e4b94",
    "evidence/harbor28_record.json": "637c77db1361982db95ac1774121e738ed347bfde8712dc0b04f34a8160ac192",
    "evidence/harbor28_input.json": "d37ee0b14b58f5ce0acc823a8bcff48b0b4b83d772d566c92e64bb24e47022ca",
    "evidence/harborphase30.json": "0f4156a66138cb001d2ebb227e1f1db3c628ec12ec118a9bca48eab25d75ef6a",
    "harbor28fix.py": "dc47a223361e9353f135c4e698a2775975c18ec927d62aabdcf430aa2a5f1744",
    "harborrun29.py": "5ff99f0157a9caae53668ad2e8254e59869a7e2c39370841c9bf48206327e47d",
    "harborphase30.py": "d780cd838a06f5cbcd9818ae8f67075ea1d59a2feff923c84aefca2c7734f2d1",
}


def first(root):
    for key, pin in SOURCE.items():
        h.R.verify(D/key, pin)
    score, record, check, spec = [h.R.read(D/"evidence"/(k+".json")) for k in
                                   ("harbor28_score", "harbor28_record", "harborphase30", "harbor28_input")]
    pins = h.old_pins(previous.RECORD, previous.PIN)
    for k in ("input", "record", "prepared", "manifest"):
        h.R.verify(root/(k+".json"), pins[k])
    require(record["files"] == score["files"] and score["record_sha256"] == check["record"] == pins["record"]
            and score["strength"] == 3. and score["methods"] == record["methods"] == h.fixed()
            and tuple(score["names"]) == h.PRIOR and check["score"] == pins["score"], "ilk kayıt")
    for k, pin in check["sources"].items():
        h.R.verify(D/k, pin)
    for net in h.R.NETS:
        for ext, what in (("bin", "trace"), ("txt", "log")):
            h.R.verify(root/(net+"."+ext), record["files"][net][what])
    return score, check, spec


def chroma(a):
    a = np.asarray(a, dtype=np.int32)
    return a[..., ::2]-a[..., 1:2]


def peak(a):
    return abs(a).max(-1)


def dot(a, b):
    return (a*b).sum(-1, dtype=np.int64)


def delta(a):
    return a[..., 1, :]-a[..., 0, :]


def compare(v, sh):
    """[adres, olay/temiz, sol/sağ, RGB]. Eşiklerden önce işaretli farklar."""
    a, b = [np.asarray(z, dtype=np.int32) for z in (v, sh)]
    va, vc = delta(chroma(a)).transpose(1, 0, 2)
    sa, sc = delta(chroma(b)).transpose(1, 0, 2)
    stable = peak(va) == 0
    new = stable & (peak(sa) > 1)
    rem = sa-sc
    vr = va-vc
    clean = peak(sc) > 1
    residual = peak(rem) > 1
    equal = (b[:, 0] == b[:, 1]).all(-1)
    require(np.array_equal(sa, sc+rem), "renk adımı")
    out = dict(n=np.ones(len(a), bool), stable=stable, jump=new, also_clean=new & clean,
               identical=new & equal.all(-1), v3=dot(delta(a[:, 0]-a[:, 1]), delta(a[:, 0]-a[:, 1])),
               shuttle=dot(delta(b[:, 0]-b[:, 1]), delta(b[:, 0]-b[:, 1])))
    # Tüm sütunlar yalnız özgün V3 sabitliğinde. Sayımların paydası değişmez.
    out.update({k: stable & val for k, val in {
        "clean_big": clean, "residual_big": residual, "v3_clean_fixed": peak(vc) == 0,
        "instead_clean_added": clean & ~new, "instead_clean_gone": ~clean & new,
        "instead_residual_added": residual & ~new, "instead_residual_gone": ~residual & new,
        "rgb_v3_static": peak(delta(a[:, 0])) == 0, "both_exact": equal.all(-1)
    }.items()})
    # Önce veya sonra yalnız bir ucun aynı yöntemdeki temiz eşi. Yeni aday çıktısı üretmez.
    event, bare = chroma(b).transpose(1, 0, 2, 3)
    for key, step in (("left", event[:, 1]-bare[:, 0]), ("right", bare[:, 1]-event[:, 0])):
        hit = peak(step) > 1
        out[key+"_clean_gone"] = new & ~hit
        out[key+"_clean_added"] = stable & ~new & hit
        out[key+"_clean_total"] = stable & hit
    out.update({"jump_"+k: new & val for k, val in {
        "rgb_v3_static": peak(delta(a[:, 0])) == 0,
        "v3_clean_fixed": peak(vc) == 0, "v3_clean_big": peak(vc) > 1,
        "v3_clean_opposes": dot(sa, vc) < 0, "v3_clean_aligns": dot(sa, vc) > 0,
        "clean_opposes": dot(sa, sc) < 0, "clean_aligns": dot(sa, sc) > 0,
        "both_big": clean & residual, "clean_alone": clean & ~residual,
        "residual_alone": residual & ~clean, "neither_big": ~residual & ~clean,
        "rem_zero": peak(rem) == 0, "rem_opposes": dot(sc, rem) < 0,
        "rem_worse": peak(rem) > peak(vr), "rem_better": peak(rem) < peak(vr),
        "rem_left_only": ~equal[:, 0] & equal[:, 1], "rem_right_only": equal[:, 0] & ~equal[:, 1],
        "rem_both": ~equal.any(-1), "rem_none": equal.all(-1)
    }.items()})
    for k, z in {"scene_ss": dot(sa, sa), "clean_ss": dot(sc, sc), "residual_ss": dot(rem, rem),
                 "v3_residual_ss": dot(vr, vr), "twice_cross": 2*dot(sc, rem)}.items():
        out["jump_"+k] = z*new
    return out


def counts(columns, mask=None):
    row = {k: int(value.sum() if mask is None else value[mask].sum()) for k, value in columns.items()}
    require(sum(row["jump_"+k] for k in ("clean_alone", "residual_alone", "both_big", "neither_big"))
            == sum(row["jump_rem_"+k] for k in ("none", "left_only", "right_only", "both")) == row["jump"],
            "ayrışım")
    require(row["jump_scene_ss"] == row["jump_clean_ss"]+row["jump_residual_ss"]+row["jump_twice_cross"],
            "kareler")
    return row


def verify_scene(case, spec):
    _, e = B.parts(case)
    xyz = B.coordinates(case)
    masks = B.groups(case)
    x, y, t = xyz.T
    view = np.asarray([B.camera(e, i) for i in range(B.LENGTH)])
    screen = ((x-view[t+np.arange(6)[:, None]]) % B.W).astype("<i4")
    for k, value in (("address", xyz), ("layers", B.layers(e)), ("masks", np.stack(list(masks.values()))),
                     ("tracked_screen_x", screen)):
        require(sha256(value).hexdigest() == spec[k+"_sha256"], case+" "+k)
    require(not B.layers(e)[t+np.arange(6)[:, None], y, x].any() and
            (B.layers(e)[t-1, y, x] != 0).all(), "açık adres")
    return xyz, masks, view


def pick(pair, ages, indices):
    return pair[:, ages[:, None]+np.array([0, 1]), indices[:, None]].transpose(1, 0, 2, 3).astype(np.int32)


def measure(case, xyz, masks, view, methods, expected):
    s, e = B.parts(case)
    x, y, start = xyz.T
    f = start+np.arange(5)[:, None]
    braking = previous.motion(view)["braking"][f]
    age, ids = np.nonzero(braking & masks["dark"])
    a, b, t = x[ids], y[ids], f[age, ids]
    # Her fiziksel adımda kamera ile aynı dünya merkezini izle. Aydınlanma baytı değişmeyebilir.
    wall = {}
    for frame in np.unique(np.r_[t-1, t, t+1, t+2]):
        wall[int(frame)] = B.wall(s, B.tick(e, int(frame)))
    def light(frame):
        rgb = np.empty((len(t), 3), np.int32)
        for i in np.unique(frame):
            mask = frame == i
            rgb[mask] = wall[int(i)][b[mask], a[mask]]
        return rgb
    keep = peak(light(t+1)-light(t)) == 0
    prior = (peak(light(t)-light(t-1)) > 0)[keep]
    later = (peak(light(t+2)-light(t+1)) > 0)[keep]
    age, ids, t = age[keep], ids[keep], t[keep]
    v = pick(methods["V3"], age, ids)
    sh = pick(methods["shuttle"], age, ids)
    data = compare(v, sh)
    test = data["jump"]
    change = abs(delta(chroma(sh[:, 0])))
    data["jump_red_axis"] = test & (change[:, 0] > change[:, 1])
    data["jump_blue_axis"] = test & (change[:, 1] > change[:, 0])
    for k, channel in enumerate("rgb"):
        for kind, image in (("v3", v[:, 0]), ("event", sh[:, 0]), ("clean", sh[:, 1])):
            floor = image[:, :, k] == 0
            selection = floor[:, 0] & floor[:, 1] if kind == "v3" else ~floor[:, 0] & floor[:, 1]
            name = channel+("_held_zero" if kind == "v3" else "_entered_zero")
            data[kind+"_"+name] = data["stable"] & selection
            data["jump_"+kind+"_"+name] = test & selection
    # Ek izleme. İki uçtaki RGB özdeşliği ve bir sonraki sabit girişe dönüş.
    exact = (sh[:, 0] == sh[:, 1]).all(-1)
    modes = {"both": exact.all(-1), "left": exact[:, 0] & ~exact[:, 1],
             "right": ~exact[:, 0] & exact[:, 1], "neither": ~exact.any(-1)}
    groups = {}
    for name, partition in {
        "frames": {str(int(i)): t == i for i in np.unique(t)},
        "age": {str(j+1): age == j for j in range(5)},
        "previous_light": {"changed": prior, "stable": ~prior},
        "previous_cover": {"covered": age == 0, "open": age > 0},
        "v3_clean": {"static": data["v3_clean_fixed"], "other": ~data["v3_clean_fixed"]},
        "exact": modes
    }.items():
        groups[name] = {k: counts(data, mask) for k, mask in partition.items()}
    table = counts(data)
    require(all(table[k] == val for k, val in expected.items() if k in table), "ilk kırılım")
    by_frame = {}
    for i in np.unique(t):
        select = t == i
        j = int(i)
        by_frame[str(j)] = dict(ticks=[B.tick(e, j), B.tick(e, j+1)], velocity=np.diff(view[j-1:j+2]).tolist(),
                                ages=[int((data["stable"] & select & (age == u)).sum()) for u in range(5)],
                                jumps=[int((test & select & (age == u)).sum()) for u in range(5)])
    follow = (age < 4) & ~later
    next_pair = pick(methods["shuttle"], age[follow]+1, ids[follow])
    past = delta(chroma(sh[follow]))
    after = delta(chroma(next_pair))
    follow_rows = {}
    for j, label in enumerate(("event", "clean")):
        back = past[:, j]+after[:, j]
        first = test[follow]
        follow_rows[label] = dict(stable=int(data["stable"][follow].sum()), jumps=int(first.sum()),
                                  flips=int((first & (dot(past[:, j], after[:, j]) < 0)).sum()),
                                  return1=int((first & (peak(back) <= 1)).sum()),
                                  exact_return=int((first & (peak(back) == 0)).sum()),
                                  next_big=int((first & (peak(after[:, j]) > 1)).sum()))
        values = sh[follow, j]
        falls = (values[:, 0] > 0) & (values[:, 1] == 0)
        follow_rows[label]["floor"] = int((first & falls.any(-1)).sum())
        follow_rows[label]["dip"] = int((first & (falls & (next_pair[:, j, 1] > 0)).any(-1)).sum())
    # Gösterilen renk adımı yönü. Aynı adayın temiz adımıyla karşılaştırma.
    shift = delta(chroma(sh))
    signature, number = np.unique(shift[test].reshape(-1, 4), axis=0, return_counts=True)
    top = [{"event": signature[k, :2].tolist(), "clean": signature[k, 2:].tolist(), "count": int(number[k])}
           for k in np.argsort(-number, kind="stable")[:6]]
    witness = []
    for select in (test & prior, test & ~prior):
        if not select.any():
            continue
        z = int(np.argmax(np.where(select, peak(shift[:, 0]), -1)))
        idx = ids[z]
        at = int(t[z])
        witness.append(dict(x=int(x[idx]), y=int(y[idx]), first_frame=at, start=int(start[idx]),
                            screen=(x[idx]-view[at:at+2]).tolist(), v3=v[z].tolist(), shuttle=sh[z].tolist(),
                            rgb=wall[at][y[idx], x[idx]].tolist()))
    # Gerçek bir kare iki aralığı paylaşıyor. Ortadaki görüntüyü bir kez değiştirip
    # iki yanındaki tüm adımları, kendi özgün V3 paydalarında ayrı ayrı tekrar say.
    middle = np.where(t == t.min(), t+1, t)
    require(np.all(middle == middle[0]), "ortak kare")
    right_end = t < middle
    intervention = {}
    # Aynı orta karede yalnız sıfıra yeni inen kanallar. Önceki açık kare yoksa dokunma.
    idx_mid = middle-start[ids]
    event = methods["shuttle"][0].astype(np.int32)
    fall = ((idx_mid[:, None] > 0) & (event[np.maximum(idx_mid-1, 0), ids] > 0)
            & (event[idx_mid, ids] == 0))
    mid = methods["shuttle"][1, idx_mid, ids]
    copy = sh[:, 0].copy()
    copy[np.arange(len(t)), right_end.astype(int)] = np.where(fall, mid, event[idx_mid, ids])
    swap = (peak(delta(chroma(copy))) > 1) & data["stable"]
    for label, keep_side in (("before", right_end), ("after", ~right_end)):
        prefix = "right" if label == "before" else "left"
        def count(key):
            return int((data[key] & keep_side).sum())
        intervention[label] = dict(stable=count("stable"), old=count("jump"),
                                   gone=count(prefix+"_clean_gone"), added=count(prefix+"_clean_added"),
                                   remaining=count(prefix+"_clean_total"),
                                   touched=int((keep_side & data["stable"] & fall.any(-1)).sum()),
                                   floor_gone=int((keep_side & test & ~swap).sum()),
                                   floor_added=int((keep_side & ~test & swap).sum()),
                                   floor_remaining=int((keep_side & swap).sum()))
    return dict(all=table, groups=groups, timeline=by_frame, next_constant=follow_rows,
                swap_middle=intervention, modes=top, examples=witness)


def matched(slow, fast, tick):
    """Ortak dünya uçlarında iki hızın aynı fiziksel bölümlerini eşleştir."""
    (lo, left), (hi, right) = slow, fast
    encode = lambda xy: xy[:, 1]*B.W+xy[:, 0]
    positions, i, j = np.intersect1d(encode(lo), encode(hi), assume_unique=True, return_indices=True)
    t, u = tick//2, tick
    a, b = t-lo[i, 2], u-hi[j, 2]
    keep = (a >= 0) & (a < 5) & (b >= 0) & (b < 4) & (lo[i, 0] < 154)
    i, j, a, b = i[keep], j[keep], a[keep], b[keep]
    require(np.array_equal(lo[i, :2], hi[j, :2]) and tick in (6, 8) and
            B.camera("fps24", t) == B.camera("fps48", u) and
            B.camera("fps24", t+1) == B.camera("fps48", u+2), "ortak fiziksel uç")
    # q6–10 arasında ışık formülü sabit. Kayıtlı 48 Hz serisinde arada fazladan bir örnek var.
    def values(key):
        l = chroma(pick(left[key], a, i))
        first = chroma(pick(right[key], b, j))
        second = chroma(pick(right[key], b+1, j))
        require(np.array_equal(first[:, :, 1], second[:, :, 0]), "48 orta örneği")
        hi_ends = np.stack((first[:, :, 0], second[:, :, 1]), axis=2)
        return l, hi_ends, delta(first), delta(second)
    v, vf, va, vb = values("V3")
    q, qf, _, _ = values("shuttle")
    stable = peak(delta(v)[:, 0]) == 0
    stable_f = peak(delta(vf)[:, 0]) == 0
    hit = peak(delta(q)[:, 0]) > 1
    hit_f = peak(delta(qf)[:, 0]) > 1
    each = (peak(va[:, 0]) == 0) & (peak(vb[:, 0]) == 0)
    def summary(select):
        result = dict(n=int(select.sum()), slow=int((hit & select).sum()), fast=int((hit_f & select).sum()),
                      both=int((hit & hit_f & select).sum()), slow_only=int((hit & ~hit_f & select).sum()),
                      fast_only=int((~hit & hit_f & select).sum()))
        for n, label in enumerate(("event", "control")):
            same = peak(q[:, n]-qf[:, n]) == 0
            result[label] = dict(left_equal=int((select & same[:, 0]).sum()),
                                 right_equal=int((select & same[:, 1]).sum()),
                                 step_equal=int((select & (peak(delta(q)[:, n]-delta(qf)[:, n]) == 0)).sum()))
        return result
    return dict(n=len(i), world_sha256=sha256(positions[keep].astype("<i4")).hexdigest(),
                slow_stable=summary(stable), fast_stable=summary(stable_f), both_stable=summary(stable & stable_f),
                each_substep_stable=summary(stable & each), ticks=[tick, tick+2])


def add(rows):
    return {k: sum(row[k] for row in rows) for k in rows[0]}


def total(rows):
    values = list(rows.values())
    groups = {}
    for axis in ("age", "previous_light", "previous_cover", "v3_clean", "exact"):
        groups[axis] = {key: add([v["groups"][axis][key] for v in values]) for key in values[0]["groups"][axis]}
    result = add([v["all"] for v in values])
    for states in groups.values():
        require(add(list(states.values())) == result, "koşul ayrımı")
    return dict(all=result, groups=groups,
                swap_middle={side: add([v["swap_middle"][side] for v in values]) for side in ("before", "after")},
                next_constant={label: add([v["next_constant"][label] for v in values])
                                                       for label in ("event", "clean")})


def collect(root):
    score, check, spec = first(root)
    rows, twins = {}, {}
    scenes = {case: verify_scene(case, spec["cases"][case]) for case in B.CASES}
    for net in h.R.NETS:
        side = {}
        for case, block in B.blocks(root/(net+".bin"), h.PRIOR):
            key = net+"/"+case
            arrays = dict(zip(h.PRIOR, block, strict=True))
            for name, values in arrays.items():
                require(sha256(values).hexdigest() == score["records"][key]["sha"][name]
                        == score["files"][net]["cases"][case][name], key+" "+name)
            rows[key] = measure(case, *scenes[case], arrays, check["records"][key]["cross"][CROSS])
            side[case] = scenes[case][0], {k: arrays[k] for k in ("V3", "shuttle")}
        for s in B.SURFACES:
            twins[net+"/"+s] = [matched(side[s+"/fps24"], side[s+"/fps48"], tick) for tick in (6, 8)]
    full = total(rows)
    require(tuple(rows) == tuple(check["records"]) and full["all"]["jump"] == 1837
            and full["all"]["stable"] == 11540, "ilk kayıt sayıları")
    shade = total({k: v for k, v in rows.items() if k.endswith("/shade/fps24")})
    return dict(sources={**SOURCE, "brakephase31.py": h.R.digest(Path(__file__))},
                tag=CROSS, total=full, shade24=shade, cases=rows, matched=twins)


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--root", type=Path, default=ROOT)
    cli.add_argument("--save", action="store_true")
    args = cli.parse_args()
    rec = collect(args.root)
    if args.save:
        with OUT.open("x") as file:
            json.dump(rec, file, separators=(",", ":"), allow_nan=False)
            file.write("\n")
    else:
        require(rec == json.loads(OUT.read_text()), "kayıt eşliği")
    print("V3 sabit", rec["total"]["all"]["stable"], "olay", rec["total"]["all"]["jump"])


if __name__ == "__main__":
    main()
