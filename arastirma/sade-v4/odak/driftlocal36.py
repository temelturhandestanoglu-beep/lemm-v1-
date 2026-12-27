"""Drift geliştirme kayıtlarında aynı konumlu Mast karşılaştırması. Yalnız CPU."""
import argparse
from hashlib import sha256
import json
from pathlib import Path

import numpy as np
import drift30 as B

D = Path(__file__).resolve().parent
OUT = D/"evidence/driftlocal36.json"
NETS = ("base", "alt")
NAMES = ("V3", "mast", "spar", "yard", "jib")
BASES = ("V3", "mast")
SURFACES = ("line", "grain", "dark")
INPUT = "73ea0359b569833662d79199f6fc35d240cc8974b884e848feed0c55ec4411d8"
PINS = {
    "drift35a": dict(record="61e838fd1228beff928722c1ae949efa2b7a6bad6bead35b7a77500584d483b5",
                     score="c0eb675beae4a0fcbf4d05f5e9c12929e9f36e68078008311f5350fddbe86aca",
                     review="68869df0b20fdc900b43afcd792a05a956936a2fe20ff6ed135a1d3d067d67fa",
                     methods="375d8e84cb87de3959007d392b816d0ff151ee853568d4ce2d12ac1cff9940fb"),
    "drift36a": dict(record="e8213795ff7e7e4c14ac46b79df5483bc971125212a72a46409a9a7b58215cc6",
                     score="0f14abe278b149b942a213f72d267e77997ff14d0bb95b352f75fb245a531c5a",
                     review="c2f8d96f1ca1cf25e15e581bb2b75ce166061b843ab5a11b85e3f5e0ec23ddc3",
                     methods="d26f973ddde64dae0e273546fad58b272955f4fc05c3635031fb87fd1e35cdec")}


def check(ok, why):
    if not ok:
        raise ValueError(why)


def read(path, pin):
    data = path.read_bytes()
    check(sha256(data).hexdigest() == pin, "SHA "+path.name)
    return json.loads(data)


def load(root):
    spec = read(D/"evidence/drift31_input.json", INPUT)
    data = {}
    for key, pins in PINS.items():
        path = root/key/"run"
        rec = read(path/"record.json", pins["record"])
        for net in NETS:
            info = rec["files"][net]
            names = list(info["cases"][B.CASES[0]])
            raw = (path/(net+".bin")).read_bytes()
            check(sha256(raw).hexdigest() == info["trace"] and len(raw) == spec["bytes_per_method"]*4, net)
            offset = 0
            for case in B.CASES:
                tag = net+"/"+case
                n = spec["cases"][case]["n"]
                block = np.frombuffer(raw, np.uint8, count=144*n, offset=offset).reshape(4, 2, 6, n, 3)
                offset += block.nbytes
                check({m: sha256(a).hexdigest() for m, a in zip(names, block, strict=True)}
                      == info["cases"][case], "ham yöntem "+tag)
                group = data.setdefault(tag, {})
                if group:
                    check(np.array_equal(group["V3"], block[0]), "V3")
                group.update({m: a for m, a in zip(names, block, strict=True) if m in NAMES})
            check(offset == len(raw), "boyut")
    check(all(tuple(v) == NAMES for v in data.values()), "yöntem sırası")
    return data, spec


def opp(u):
    return u[..., ::2]-u[..., 1:2]


def neighbourhood(xyz):
    x, y, t = xyz.T
    lookup = np.full((B.H, B.W), -1, np.int32)
    lookup[y, x] = np.arange(len(x))
    ids = np.stack([lookup[y+v, x+u] for v in (-1, 0, 1) for u in (-1, 0, 1)], axis=1)
    keep = np.all((ids >= 0) & (t[ids] == t[:, None]), axis=1)
    return np.flatnonzero(keep), ids[keep]


def geography(pair, centre, neighbours):
    a = pair.astype(np.int32)
    d = opp(np.diff(a[0], axis=0))
    light = a @ np.array([2126, 7152, 722], np.int32)
    wall = light[1, :, :][:, neighbours]
    y = light[0][:, centre]
    excess = np.minimum(y-wall.min(-1), 0) + np.maximum(y-wall.max(-1), 0)
    return np.max(abs(d), axis=-1), excess


def identities(data, centre, neighbours):
    g = {m: geography(a, centre, neighbours) for m, a in data.items()}
    jump, halo = g["V3"]
    return {m: dict(colour=(jump == 0) & (a > 1), halo=(abs(halo) <= 10000) & (abs(b) > 10000))
            for m, (a, b) in g.items()}, g


def turnover(a, b):
    return dict(added=int((a & ~b).sum()), gone=int((b & ~a).sum()), kept=int((a & b).sum()))


def pin(path):
    return sha256(path.read_bytes()).hexdigest()


def provenance(root):
    scores = {}
    for key, pins in PINS.items():
        p = root/key/"run"
        files = {k: read(D/"evidence"/(key+"_"+k+".json"), v) for k, v in pins.items()}
        doc, review, rec = (files[k] for k in ("score", "review", "record"))
        check(review["traces_verified"] and review["sha256"] == {k: v for k, v in pins.items() if k != "review"}
              and doc["purpose"] == "development" and doc["strength"] == 3. and doc["input_sha256"] == INPUT
              and doc["record_sha256"] == pins["record"] and doc["manifest_sha256"] == pins["methods"]
              and doc["methods"] == files["methods"] and doc["files"] == rec["files"]
              and doc["prepared_sha256"] == pin(p/"prepared.json") == rec["prepared_sha256"]
              and doc["sources"]["drift30.py"] == pin(D/"drift30.py"), "kimlik "+key)
        for path, expected in ((p/"score.json", pins["score"]), (p/"input.json", INPUT),
                               (p.parent/"methods.json", pins["methods"])):
            check(pin(path) == expected, path.name)
        for net in NETS:
            check(pin(p/(net+".txt")) == doc["files"][net]["log"], "günlük")
        for tag, row in doc["records"].items():
            group = scores.setdefault(tag, {})
            for name in doc["live"]:
                if name in NAMES:
                    if name in group:
                        check(group[name]["scores"]["V3"] == row["scores"]["V3"]
                              and group[name]["sha"]["V3"] == row["sha"]["V3"], "V3 kimliği")
                    group[name] = row
    return scores


def addresses(spec):
    for case, info in spec["cases"].items():
        xyz, masks = B.coordinates(case), B.groups(case)
        check(sha256(np.ascontiguousarray(xyz)).hexdigest() == info["address_sha256"] and
              sha256(np.stack(list(masks.values()))).hexdigest() == info["masks_sha256"], "adres SHA")
        if case == B.CASES[0]:
            first, groups = xyz, masks
        else:
            check(np.array_equal(first, xyz) and all(np.array_equal(masks[k], groups[k])
                  for k in (*SURFACES, "even", "odd")), "aynı yer")
        x, _, t = xyz.T
        path = B.parts(case)[1]
        screen = np.stack([B.screen_x(path, x, i) for i in range(B.LENGTH)])
        sx = screen[t+np.arange(6)[:, None], np.arange(len(x))].astype("<i4")
        check(sha256(sx).hexdigest() == info["tracked_screen_x_sha256"], "ekran adresi")
    check(np.all(sum(groups[k].astype(int) for k in SURFACES) == 1), "yüzey bölümü")
    return first, groups


def fields(a):
    z = a[0].astype(np.int32)-a[1]
    u = np.diff(z, axis=0)
    return dict(absolute=abs(z).sum(-1), movement=(u*u).sum(-1), chroma=(opp(z)**2).sum(-1))


def mass(d):
    return dict(better=int((d < 0).sum()), worse=int((d > 0).sum()), saved=int(-d[d < 0].sum()),
                spent=int(d[d > 0].sum()), delta=int(d.sum()))


def check_scores(data, score, fs, flags):
    for name, a in data.items():
        rec = score[name]
        check(sha256(a).hexdigest() == rec["sha"][name], "ham eş")
        for key, f in fs[name].items():
            check(f.sum(1).tolist() == rec["scores"][name]["all"][key], "puan "+key)
        for key, hit in flags[name].items():
            old = rec["jumps"][name]["scene"]["colour"]["new"] if key == "colour" else rec["halo"]["stats"][name]["added"]
            check(hit.sum(1).tolist() == old, "olay "+key)


def trace(data, x, y, t, j, start, stop):
    out = {}
    for name, pair in data.items():
        event, bare = pair[:, start:stop, j].astype(np.int32)
        z = event-bare
        u = np.diff(z, axis=0)
        out[name] = dict(event=event.tolist(), clean=bare.tolist(), residual=z.tolist(),
                         opponent=opp(z).tolist(), step_rgb=u.tolist(), event_step_O=opp(np.diff(event, axis=0)).tolist(),
                         energy=(u*u).sum(1).tolist())
    return dict(world=[int(x), int(y)], opening=int(t), ages=[start+1, stop], methods=out)


def witness(data, xyz, j, age, groups):
    return dict(surface=next(k for k in SURFACES if groups[k][j]), **trace(data, *xyz[j], j, max(0, age-1), age+1))


def worst(data, xyz, groups, f, subset=None):
    if subset is not None:
        if not subset.any():
            return None
        f = np.where(subset, f, np.iinfo(np.int64).min)
    a, j = np.unravel_index(f.argmax(), f.shape)
    return dict(delta=int(f[a, j]), **witness(data, xyz, j, int(a)+6-len(f), groups))


def event_change(data, xyz, groups, idx, flags, geo, m, kind):
    old, new = flags["mast"][kind], flags[m][kind]
    col = kind == "colour"
    addr = np.arange(len(xyz)) if col else idx
    value = geo[m][0 if col else 1]
    change = turnover(new, old)
    for label, mask in (("added", new & ~old), ("gone", old & ~new)):
        h, j = np.nonzero(mask)
        # Küçükten büyüğe hedef yaş, sonra dünya y, x. Beyan edilen yaşlar 1 tabanlı.
        age = h+(2 if col else 1)
        ids = addr[j]
        check(len(ids) == change[label], "olay kapsamı")
        change[label+"_ids"] = np.column_stack((age, xyz[ids])).tolist()
    added = new & ~old
    change["worst_added"] = None
    if added.any():
        h, j = np.unravel_index(np.where(added, abs(value), -1).argmax(), value.shape)
        change["worst_added"] = dict(signed=int(value[h, j]),
            **witness(data, xyz, addr[j], int(h)+int(col), groups))
    return change


def channel_stats(before, after, changed):
    # Her satır aynı adayın kendi temiz eşiyle karşılaştırılır. Değişen olay RGB'si seçilir.
    a, b = ((p[0].astype(np.int32)-p[1])[changed] for p in (before, after))
    def stats(x, y):
        return dict(before=x.sum(0).tolist(), after=y.sum(0).tolist(),
                    before_sq=(x*x).sum(0).tolist(), after_sq=(y*y).sum(0).tolist(),
                    sign_flip=(x*y < 0).sum(0).tolist(), to_zero=((x != 0) & (y == 0)).sum(0).tolist(),
                    worse=(abs(y) > abs(x)).sum(0).tolist(), better=(abs(y) < abs(x)).sum(0).tolist())
    return dict(n=len(a), rgb=stats(a, b), opponent=stats(opp(a), opp(b)))


def compare(data, fs, flags, geo, xyz, groups, centres, m):
    d = fs[m]["movement"]-fs["mast"]["movement"]
    d3 = fs[m]["movement"]-fs["V3"]["movement"]
    clean = np.any(data[m][1] != data["mast"][1], axis=-1)
    event = np.any(data[m][0] != data["mast"][0], axis=-1)
    groups_out = {}
    for key in SURFACES:
        mask = groups[key]
        w = d[:, mask]
        groups_out[key] = dict(centres=int(mask.sum()), movement=mass(w), vs_V3=mass(d3[:, mask]),
            by_age=[mass(f) for f in w], by_opening={k: mass(d[:, mask & groups[k]]) for k in ("odd", "even")},
            absolute=mass((fs[m]["absolute"]-fs["mast"]["absolute"])[:, mask]),
            chroma=mass((fs[m]["chroma"]-fs["mast"]["chroma"])[:, mask]),
            event=event[:, mask].sum(1).tolist(), clean=clean[:, mask].sum(1).tolist(),
            colour=turnover(flags[m]["colour"][:, mask], flags["mast"]["colour"][:, mask]),
            halo=turnover(flags[m]["halo"][:, mask[centres]], flags["mast"]["halo"][:, mask[centres]]))
    jump = {key: event_change(data, xyz, groups, centres, flags, geo, m, key) for key in ("colour", "halo")}
    return dict(overall=mass(d), vs_V3=mass(d3), clean=int(clean.sum()), event=int(event.sum()),
                event_sha=sha256(data[m][0]).hexdigest(), clean_sha=sha256(data[m][1]).hexdigest(),
                clean_vs_V3=int(np.any(data[m][1] != data["V3"][1], axis=-1).sum()),
                signs=channel_stats(data["mast"], data[m], event),
                changed_ids_sha=sha256(np.ascontiguousarray(event)).hexdigest(),
                identities={k: sha256(np.ascontiguousarray(flags[m][k])).hexdigest() for k in jump},
                surfaces=groups_out, events=jump, max_loss=worst(data, xyz, groups, d, d > 0),
                max_gain=worst(data, xyz, groups, -d, d < 0), max_loss_V3=worst(data, xyz, groups, d3),
                new_above_V3=worst(data, xyz, groups, d3, (d3 > 0) & (d3-d <= 0)))


def run(root):
    data, spec = load(root)
    scores = provenance(root)
    xyz, groups = addresses(spec)
    i, p = neighbourhood(xyz)
    pos, = np.flatnonzero((xyz[:, 0] == 221) & (xyz[:, 1] == 159))
    records = {}
    for tag, pairs in data.items():
        flags, geo = identities(pairs, i, p)
        fs = {m: fields(a) for m, a in pairs.items()}
        check_scores(pairs, scores[tag], fs, flags)
        records[tag] = dict(sample=trace(pairs, *xyz[pos], pos, 0, 6),
            mast={k: int(z.sum()) for k, z in flags["mast"].items()},
            mast_identities={k: sha256(np.ascontiguousarray(v)).hexdigest() for k, v in flags["mast"].items()},
            compared={m: compare(pairs, fs, flags, geo, xyz, groups, i, m) for m in NAMES[2:]})
    return dict(strength=3., input_sha256=INPUT, pins=PINS, n=len(xyz), patches3=len(i),
                sources={k: pin(D/k) for k in ("driftlocal36.py", "drift30.py")}, records=records)


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("root", type=Path)
    cli.add_argument("--record", action="store_true")
    args = cli.parse_args()
    out = run(args.root)
    raw = (json.dumps(out, sort_keys=True, allow_nan=False, separators=(",", ":"))+"\n").encode()
    if args.record:
        with OUT.open("xb") as f:
            f.write(raw)
    else:
        check(raw == OUT.read_bytes(), "bayt tekrarı")
    print(sha256(raw).hexdigest())


if __name__ == "__main__":
    main()
