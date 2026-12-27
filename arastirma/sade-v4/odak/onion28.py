"""V3 rengi sabitken görülen adımların temiz eş ve girdi hareketine göre ayrımı."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import runpy
from types import SimpleNamespace

import numpy as np

D = Path(__file__).resolve().parent
E = D/"evidence"
L = SimpleNamespace(**runpy.run_path(str(D/"lantern27.py")))
B = L.B
METHODS = ("V3", "filament", "rivet", "tenon")
JOBS = {
    "lantern": (L, "lantern27_input", ("lantern27a", "lantern27_score"),
                ("fener27b", "fener27b_score"), ("dark", "line", "grain")),
    "fringe": (B, "blind26_scene", ("rb26d", "rb26d_score"),
               ("rb27a", "rb27a_score"), ("flat", "gaps", "wire", "blue", "red")),
}
PINS = {
    "rb26d_score": "b86a274d33a35ba560fe0a5cde236470210284e07d0710b70605424eb83cca59",
    "rb27a_score": "1abd995954f39623c98598e674e80ddc628ac58551b37b6b8130470c74713336",
    "lantern27_score": "3c791a0978d016e7e2ac09c63088f62b7e53a081d7b9300729b8dcc649f2d601",
    "fener27b_score": "246b744302d278da191d0839bd6221823572265f2f1c05de021a43c3cbc3b0e7",
    "rivetsteps27": "e29404bf6f644a5c748d0ebad59f6f508f8a46cd0e6a67de446ee8b30fdebcee",
    "assess27": "418b5e6c465ffa4121c7b979ed87fd7e8554e928565fe5693c081613ed307355",
    "blind26_scene": "fff8cf98351773dc9f1961510a38cff98df114a1af3718117dded3dab8acaeb0",
    "lantern27_input": "071db0e8874ae64ba97d98783676c0b1f6be530647e6d79f646bc42989cd0aee",
}
SCRIPT = {
    "blind26.py": "defb575fb1e146f2d2115db4a187dbf1774c877cca5d2384fc67198e02140096",
    "lantern27.py": "05a548c0d3ad52fec610c0d4bc0c7eac2b50642f7cda8bb9d41286494ba181c1",
    "phaseveil.py": "4174b1a961d51436df418ee826af37fc0c0757816d00125a16f6f46c7c2ec2b4",
}


def require(ok, message):
    if not ok:
        raise ValueError(message)


def digest(data):
    return sha256(data.read_bytes() if isinstance(data, Path) else np.ascontiguousarray(data)).hexdigest()


def frozen():
    for key, pin in SCRIPT.items():
        require(digest(D/key) == pin, key)
    docs = {}
    for k, pin in PINS.items():
        p = E/(k+".json")
        require(digest(p) == pin, k)
        docs[k] = json.loads(p.read_text())
    return docs


def raw(root, mod, net, job, docs):
    key, score = job
    d = docs[score]
    run = root/key/"run"
    require(d["strength"] == 3., "güç")
    methods = d.get("live", d["names"])
    for f in ("manifest", "prepared", "record"):
        require(digest(run/(f+".json")) == d[f+"_sha256"], key+"/"+f)
    path = run/(net+".bin")
    require(digest(path) == d["files"][net]["trace"], str(path))
    for scene, values in mod.blocks(path, methods):
        tag = net+"/"+scene
        p = dict(zip(methods, values, strict=True))
        for k in set(p).intersection(METHODS):
            require(digest(p[k]) == d["records"][tag]["sha"][k] == d["files"][net]["cases"][scene][k], tag)
        yield scene, p


def streams(root, family, docs):
    mod, fixture, first, later, labels = JOBS[family]
    for net in ("base", "alt"):
        for scene, (s1, a), (s2, b) in zip(mod.CASES, raw(root, mod, net, first, docs),
                                           raw(root, mod, net, later, docs), strict=True):
            tag = net+"/"+scene
            require(scene == s1 == s2 and np.array_equal(a["V3"], b["V3"]), tag)
            n = docs[fixture]["cases"][scene]
            xyz = mod.coordinates(scene)
            require(digest(xyz) == n["address_sha256"] and len(xyz) == n["n"], "adres "+tag)
            arrays = {"V3": a["V3"], "filament": a["filament"], "rivet": b["rivet"], "tenon": b["tenon"]}
            masks = mod.groups(scene)
            require(np.all(sum(masks[k].astype(int) for k in labels) == 1), "yüzey "+tag)
            for k, y in arrays.items():
                score = docs[first[1] if k in METHODS[:2] else later[1]]["records"][tag]
                age = events(arrays["V3"], y).sum(1).tolist()
                require(age == score["jumps"][k]["scene"]["colour"]["new"], "adım "+tag+"/"+k)
            yield tag, xyz, arrays, {k: masks[k] for k in labels}


def colour(a):
    return a[..., ::2]-a[..., 1:2]


def magnitude(a):
    return np.abs(a).max(-1)


def delta(a):
    return np.diff(colour(a.astype(np.int32)), axis=0)


def events(v3, candidate):
    return (magnitude(delta(v3[0])) == 0) & (magnitude(delta(candidate[0])) > 1)


def scene_input(family, case, xyz):
    """Açıldıktan sonra olay ve eş için aynı, fiziksel girdi renkleri."""
    mod = JOBS[family][0]
    a, b = mod.parts(case)
    x, y, t = xyz.T
    frames = t[None]+np.arange(6)[:, None]
    require(not mod.layers(b)[frames, y, x].any(), "merkez hâlâ örtülü")
    if family == "fringe":
        dx, dy = B.offset(b)
        rgb = B.wall()[0][y-dy, x-dx]
        return np.broadcast_to(rgb, (6, len(t), 3))
    data = np.empty((6, len(t), 3), np.uint8)
    for frame in np.unique(frames):
        j, i = np.nonzero(frames == frame)
        data[j, i] = L.wall(a, L.tick(b, int(frame)))[y[i], x[i]]
    return data


def negative(a, b):
    return (a*b).sum(-1) < 0


def classify(raw, arrays, method="tenon"):
    scene = {k: delta(a[0]) for k, a in arrays.items()}
    bare = {k: delta(a[1]) for k, a in arrays.items()}
    wall = delta(raw)
    quiet = magnitude(scene["V3"]) == 0
    marks = {k: quiet & (magnitude(v) > 1) for k, v in scene.items()}
    hit = marks[method]
    a, b = scene[method], bare[method]
    prev = arrays[method]
    e = colour(prev[0].astype(np.int32)-prev[1])
    residual = a-b
    require(np.array_equal(np.diff(e, axis=0), residual), "işaretli eş farkı")
    before, after = magnitude(e[:-1]), magnitude(e[1:])
    own = magnitude(b) > 1
    f = magnitude(bare["filament"]) > 1
    keep = hit & marks["filament"]
    moving = magnitude(np.diff(raw.astype(np.int32), axis=0)) > 0
    pulse = magnitude(wall) > 0
    aligned = (a == b).all(-1)
    z = {
        "all": np.ones_like(quiet), "v3_stable": quiet,
        "filament": marks["filament"], "rivet": marks["rivet"], "tenon": marks["tenon"],
        "same_filament": keep, "added": hit & ~marks["filament"], "gone": marks["filament"] & ~hit,
        "same_rivet": hit & marks["rivet"], "vs_rivet_added": hit & ~marks["rivet"],
        "vs_rivet_gone": marks["rivet"] & ~hit, "own_only": hit & own & ~f,
        "filament_only": hit & ~own & f, "both": hit & own & f, "neither": hit & ~own & ~f,
        "bare_v3": hit & (magnitude(bare["V3"]) > 1),
        "bare_rivet": hit & (magnitude(bare["rivet"]) > 1),
        "bare_any": hit & (magnitude(b) > 0), "bare_big": hit & own,
        "bare_exact": hit & aligned, "opposes_bare": hit & negative(a, b),
        "opposes_large_bare": hit & own & negative(a, b),
        "opposes_filament_bare": hit & negative(a, bare["filament"]),
        "opposes_v3_bare": hit & negative(a, bare["V3"]),
        "opposes_input": hit & negative(a, wall), "input_colour": hit & pulse,
        "input_rgb": hit & moving, "input_bare_big": hit & pulse & own,
        "input_quiet_bare_big": hit & ~pulse & own, "input_bare_exact": hit & pulse & aligned,
        "input_quiet_bare_exact": hit & ~pulse & aligned,
        "v3_bare_quiet_total": quiet & (magnitude(bare["V3"]) == 0),
        "v3_bare_quiet": hit & (magnitude(bare["V3"]) == 0),
        "input_quiet_v3_quiet": hit & ~pulse & (magnitude(bare["V3"]) == 0),
        "residual_big": hit & (magnitude(residual) > 1), "residual_flip": hit & negative(e[:-1], e[1:]),
        "return": hit & (before > 0) & (after == 0),
        "onset": hit & (before == 0) & (after > 0),
        "clean_both": hit & (before == 0) & (after == 0),
        "off_both": hit & (before > 0) & (after > 0),
        "return_input_static": hit & ~moving & (before > 0) & (after == 0),
        "rgb_return": hit & (prev[0, 1:] == prev[1, 1:]).all(-1)
                      & (prev[0, :-1] != prev[1, :-1]).any(-1),
        "rise": hit & (before < after), "fall": hit & (before > after),
        "v3_rgb_quiet": hit & (np.diff(arrays["V3"][0].astype(np.int32), axis=0) == 0).all(-1),
        "equal_filament_pair": hit & (a == scene["filament"]).all(-1) & (b == bare["filament"]).all(-1),
        "added_bare_big": hit & ~marks["filament"] & own,
        "added_bare_exact": hit & ~marks["filament"] & aligned,
        "added_filament_bare": hit & ~marks["filament"] & f,
        "added_bare_zero_error": hit & ~marks["filament"] & (before == 0) & (after == 0),
        "added_input_colour": hit & ~marks["filament"] & pulse,
        "added_return": hit & ~marks["filament"] & (before > 0) & (after == 0),
    }
    require(np.array_equal(hit, z["return"] | z["onset"] | z["clean_both"] | z["off_both"]), "hata türü")
    return z


def early(fields):
    h0, h1 = fields["tenon"][:2]
    return dict(only_first=h0 & ~h1, only_second=h1 & ~h0, both=h0 & h1,
                both_then_return=h0 & h1 & fields["return"][1],
                new_then_return=h0 & h1 & fields["onset"][0] & fields["return"][1],
                flip_then_return=h0 & h1 & fields["residual_flip"][0] & fields["return"][1])


def tally(fields, groups):
    return {label: {k: a[:, mask].sum(1).tolist() for k, a in fields.items()} for label, mask in groups.items()}


def peak(xyz, arrays, raw, mask):
    if not mask.any():
        return None
    s = magnitude(delta(arrays["tenon"][0]))
    j, i = map(int, np.unravel_index(np.where(mask, s, -1).argmax(), s.shape))
    x, y, t = map(int, xyz[i])
    return dict(x=x, y=y, start=t, age=j+2, frame=t+j+1, peak=int(s[j, i]),
                source=raw[j:j+2, i].tolist(),
                rgb={k: v[:, j:j+2, i].tolist() for k, v in arrays.items()})


def total(rows):
    return {k: np.sum([r[k] for r in rows], axis=0).tolist() for k in rows[0]}


def collect(root):
    docs = frozen()
    output = {}
    for family, (_, _, _, _, labels) in JOBS.items():
        cases = {}
        for tag, xyz, arrays, masks in streams(root, family, docs):
            scene = tag.split("/", 1)[1]
            raw_input = scene_input(family, scene, xyz)
            z = classify(raw_input, arrays)
            groups = dict(all=np.ones(len(xyz), bool), **masks, even=xyz[:, 2] % 2 == 0, odd=xyz[:, 2] % 2 != 0)
            scores = tally(z, groups)
            initial = {group: {k: int((m & mask).sum()) for k, m in early(z).items()}
                       for group, mask in groups.items()}
            # Referansların kendi eş artımları da aynı hesapla, aynı adreslerde değerlendirilir.
            comparisons = {}
            for method in ("filament", "rivet"):
                cmp = classify(raw_input, arrays, method)
                keys = ("bare_big", "bare_exact", "opposes_bare", "input_colour",
                        "opposes_input", "return", "onset", "off_both", "clean_both", "residual_big")
                comparisons[method] = {k: cmp[k].sum(1).tolist() for k in keys}
            if family == "lantern":
                rec = docs["assess27"]["changes"][tag]["tenon"]
                for new, old in (("added", "added"), ("gone", "gone"), ("same_filament", "both")):
                    require(scores["all"][new] == rec[old], tag+"/"+new)
            else:
                rec = docs["rivetsteps27"]["records"][tag]["tenon"]
                for label in labels:
                    for new, old in (("added", "added"), ("gone", "old_only"), ("tenon", "after")):
                        require(scores[label][new] == rec[label][old], tag+"/"+new)
            new_cases = []
            for j, index in np.argwhere(z["added"]):
                selected = np.zeros_like(z["added"])
                selected[j, index] = True
                new_cases.append(peak(xyz, arrays, raw_input, selected))
            cases[tag] = dict(n=len(xyz), rgb={k: digest(y) for k, y in arrays.items()}, address=digest(xyz),
                              early=initial, added_cases=new_cases,
                              input=digest(raw_input), scores=scores, other=comparisons,
                              peaks={k: peak(xyz, arrays, raw_input, z[k]) for k in
                                     ("tenon", "opposes_bare", "opposes_input", "added", "return", "onset")})
        summary = {label: total([r["scores"][label] for r in cases.values()]) for label in groups}
        refs = {m: total([r["other"][m] for r in cases.values()]) for m in comparisons}
        sub = {scene: total([r["scores"]["all"] for tag, r in cases.items() if tag.split("/")[1] == scene])
               for scene in JOBS[family][0].SURFACES}
        initial = {g: {k: sum(row["early"][g][k] for row in cases.values()) for k in initial[g]} for g in groups}
        output[family] = dict(summary=summary, refs=refs, surface=sub, early=initial, cases=cases)
    return dict(pins=PINS, source={**SCRIPT, "onion28.py": digest(Path(__file__))}, results=output)


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--root", type=Path, default=Path("/workspace/scratch"))
    cli.add_argument("--out", type=Path)
    args = cli.parse_args()
    result = collect(args.root)
    if args.out:
        with args.out.open("x") as f:
            json.dump(result, f, separators=(",", ":"), allow_nan=False)
            f.write("\n")
    else:
        require(result == json.loads((E/"onion28.json").read_text()), "Tekrar farklı")
    for key, info in result["results"].items():
        print(key, info["summary"]["all"]["tenon"])


if __name__ == "__main__":
    main()
