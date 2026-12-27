"""Yalnız kayıtlı RGB8 eşleri. Karşı hareket ve fren için adresli ayrım."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import runpy
from types import SimpleNamespace

import numpy as np

D = Path(__file__).resolve().parent
E = D/"evidence"
O = SimpleNamespace(**runpy.run_path(str(D/"onion28.py")))
P = O.L.P
R = SimpleNamespace(**runpy.run_path(str(D/"replay25.py")))
require = O.require
JOBS = (("cam26e", "crest26_camera"), ("cam27a", "rivet27_camera"))
ARCHIVE = {
    "crest26_camera": "ddec8f0065482075a372f9330cbc2d8b8494fb5e803376c001d3b7427ca1f58c",
    "rivet27_camera": "1bbc15f60be87036aecab1e83010e0eec3d43c976722998c0fd47c9796ffe77a",
    "phaseveil_scene": "a0a2e19d909a5994bb2caddcb501b1c1b30bc7dd622064c4031f9fd76d5e447d",
    "rb27a_matrix": "c46f59a22c633bafb7027c036667b024b172f78f928e39b6038233eea7309594",
}
SOURCES = {
    **O.SCRIPT,
    "replay25.py": "3ea352db22201066c7755ecf095d4746357a67fbea6b135815dcf5ab22d5dbca",
    "onion28.py": "1c8c58f61b1760f98ec72368c075e35e02c848b31e0b690827ed08c6533be710",
}
METHODS = O.METHODS


def frozen():
    for key, h in SOURCES.items():
        require(O.digest(D/key) == h, key)
    docs = {}
    for key, h in ARCHIVE.items():
        data = (E/(key+".json")).read_bytes()
        require(sha256(data).hexdigest() == h, key)
        docs[key] = json.loads(data)
    return docs


def streams(root, docs):
    for net in ("base", "alt"):
        before, after = [O.raw(root, P, net, j, docs) for j in JOBS]
        for scene, (a, u), (b, v) in zip(P.CASES, before, after, strict=True):
            tag = net+"/"+scene
            require(scene == a == b and all(np.array_equal(u[k], v[k]) for k in ("V3", "echo", "cadence")), tag)
            arrays = {"V3": v["V3"], "filament": u["filament"], "rivet": v["rivet"], "tenon": v["tenon"]}
            xyz = P.coordinates(scene)
            x, y, t = xyz.T
            surface, motion = P.parts(scene)
            rgb, labels = P.background(surface)
            layers = P.layers(motion)
            masks = P.groups(scene)
            rec = docs["phaseveil_scene"]["cases"][scene]
            require(O.digest(xyz) == rec["address_sha256"] and O.digest(layers) == rec["layers_sha256"]
                    and O.digest(np.stack(list(masks.values()))) == rec["masks_sha256"], "adresler")
            require(not layers[t+np.arange(6)[:, None], y, x].any(), "örtülü yer")
            require((sum(masks[l].astype(int) for l in labels) == 1).all(), "bölümleme")
            raw = np.broadcast_to(rgb[y, x], (6, len(t), 3))
            yield tag, xyz, arrays, raw, masks, tuple(labels)


def observe(xyz, arrays, raw):
    z = O.classify(raw, arrays)
    t = xyz[:, 2]
    z["stop"] = z["tenon"] & (t+np.arange(5)[:, None] >= 6)
    z["stop_ref"] = z["v3_stable"] & (t+np.arange(5)[:, None] >= 6)
    z["returns_v3"] = z["tenon"] & (O.magnitude(O.delta(arrays["V3"][1])) == 0) & z["return"]
    return z


def neighbours_inlay(xyz, base):
    """Adanın zemini, sadece yatay/düşey dört komşusunda çizgi bulunmasına göre."""
    _, labels = P.background("inlay")
    x, y, _ = xyz.T
    require(np.array_equal(base, labels["base"][y, x]), "kakma")
    def count(label):
        return np.stack([labels[label][y+v, x+u] for u, v in [(1, 0), (0, 1), (-1, 0), (0, -1)]]).sum(0)
    adj = 4-count("base")
    warm, cool = count("warm"), count("cool")
    return {"island_inner": base & (adj == 0), "island_one": base & (adj == 1),
            "island_two": base & (adj == 2), "island_corner": base & (adj >= 3),
            "two_warm": base & (adj == 2) & (warm == 2),
            "two_cool": base & (adj == 2) & (cool == 2),
            "two_mixed": base & (adj == 2) & (warm != 2) & (cool != 2)}


def patches(xyz, z, fields, rec):
    groups = R.windows(xyz)
    out = {}
    for key, other in (("movement", "worst_step"), ("absolute", "worst"), ("chroma", "worst_chroma")):
        h = R.extremes(fields["V3"][key], fields["tenon"][key], xyz, groups)
        R.verify_local(h, rec["contrasts"]["V3/tenon"][other], "tenon")
        hi = fields["tenon"][key]
        raw = R.extremes(np.zeros_like(hi), hi, xyz, groups)
        for size, v in raw.items():
            target = rec["peaks"]["tenon"][other][size]
            require(all(target[k] == v[k] for k in ("x", "y", "frame", "age", "delta")), "mutlak tepe")
        out[key] = dict(increase=h, maximum={k: {p: t for p, t in v.items() if p not in ("v3", "delta")}
                                            for k, v in raw.items()})
    marks = z["tenon"].astype(np.int32)
    for label, scores in (("jump", marks), ("jump_total", marks.sum(0, keepdims=True))):
        hits = R.extremes(np.zeros_like(scores), scores, xyz, groups)
        p = hits["patch"]
        witness = {k: p[k] for k in ("x", "y", "value")}
        if label == "jump":
            witness.update(age=p["age"], frame=p["frame"])
        witness["start"] = p["frame"]-p["age"]+1
        out[label] = witness
    return out


def breakdown(tag, xyz, arrays, raw, masks, labels, docs):
    fields = {}
    z = observe(xyz, arrays, raw)
    net, surface, motion = tag.split("/")
    for key, pair in arrays.items():
        doc = "crest26_camera" if key == "filament" else "rivet27_camera"
        rec = docs[doc]["records"][tag]
        fields[key] = R.fields(pair)
        require(R.totals(fields[key]) == rec["scores"][key]["all"], "yaş toplamları "+key)
        if key != "V3":
            require(z[key].sum(1).tolist() == rec["jumps"][key]["scene"]["colour"]["new"], key)
    x, y, t = xyz.T
    spatial = {**masks}
    if surface == "inlay":
        spatial.update(neighbours_inlay(xyz, masks["base"]))
    groups = {**spatial, "all": np.ones(len(xyz), bool)}
    hits = O.tally(z, groups)
    start = O.tally(z, {str(k): t == k for k in range(1, 7)})
    # Bağımsız fiziksel kare ekseninde iki levhanın da durduğu geçiş 6→7 ile başlar.
    target = t[None]+np.arange(1, 6)[:, None]
    timeline = {k: np.bincount(target[z[k]], minlength=12).tolist()
                for k in ("all", "v3_stable", "tenon", "filament", "rivet", "added", "gone", "return")}
    other = {}
    for method in ("filament", "rivet"):
        q = O.classify(raw, arrays, method)
        other[method] = {k: q[k].sum(1).tolist() for k in
                         ("bare_any", "bare_big", "bare_exact", "residual_big", "return", "opposes_bare")}
    return dict(n=len(xyz), address=O.digest(xyz), raw={k: O.digest(a) for k, a in arrays.items()},
                surface=surface, motion=motion, net=net, summary=hits["all"], groups=hits, starts=start,
                underlying=list(labels), by_frame=timeline, other=other,
                peaks=patches(xyz, z, fields, docs["rivet27_camera"]["records"][tag]),
                example={key: O.peak(xyz, arrays, raw, z[key]) for key in ("tenon", "added", "opposes_bare")})


def aggregate(cases):
    rows = list(cases.values())
    out = dict(all=O.total([r["summary"] for r in rows]))
    for typ in ("surface", "motion", "net"):
        out[typ] = {v: O.total([r["summary"] for r in rows if r[typ] == v]) for v in sorted({r[typ] for r in rows})}
    out["groups"] = {}
    for surf in P.SURFACES:
        matching = [r for r in rows if r["surface"] == surf]
        for label in matching[0]["groups"]:
            out["groups"][surf+"/"+label] = O.total([r["groups"][label] for r in matching])
    out["by_frame"] = {m: O.total([r["by_frame"] for r in rows if r["motion"] == m]) for m in P.EVENTS}
    out["other"] = {m: O.total([r["other"][m] for r in rows]) for m in ("filament", "rivet")}
    out["peaks"] = {}
    for key in ("jump", "jump_total", "movement", "absolute", "chroma"):
        if key.startswith("jump"):
            k, r = max(cases.items(), key=lambda pair: pair[1]["peaks"][key]["value"])
            out["peaks"][key] = dict(case=k, **r["peaks"][key])
        else:
            out["peaks"][key] = {}
            for comparison, value in (("increase", "delta"), ("maximum", "value")):
                k, r = max(cases.items(), key=lambda pair: pair[1]["peaks"][key][comparison]["patch"][value])
                out["peaks"][key][comparison] = dict(case=k, **r["peaks"][key][comparison]["patch"])
    return out


def collect(root):
    docs = frozen()
    data = {}
    for tag, xyz, arrays, raw, masks, labels in streams(root, docs):
        data[tag] = breakdown(tag, xyz, arrays, raw, masks, labels, docs)
    result = aggregate(data)
    for m in METHODS[1:]:
        baseline = sum(z["regressions"][m]["new"]["scene_colour"] for z in
                       docs["crest26_camera" if m == "filament" else "rivet27_camera"]["records"].values())
        require(sum(result["all"][m]) == baseline, "toplam "+m)
        if m != "filament":
            require(baseline == docs["rb27a_matrix"]["results"][m]["camera"]["new"]["scene_colour"], m)
    return dict(pins=ARCHIVE, sources={**SOURCES, "brake28.py": O.digest(Path(__file__))},
                directions={m: np.diff(P.centers(m), axis=0).tolist() for m in P.EVENTS}, summary=result, cases=data)


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--root", type=Path, default=Path("/workspace/scratch"))
    cli.add_argument("--out", type=Path)
    args = cli.parse_args()
    report = collect(args.root)
    if args.out:
        with args.out.open("x") as f:
            json.dump(report, f, separators=(",", ":"), allow_nan=False)
            f.write("\n")
    else:
        require(json.loads((E/"brake28.json").read_text()) == report, "tekrar farklı")
    print(report["summary"]["all"]["tenon"])


if __name__ == "__main__":
    main()
