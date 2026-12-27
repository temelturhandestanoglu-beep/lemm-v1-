"""Tek seçim, aynı merkezler. Arşivdeki RGB8 çiftlerinde bağımsız ayrıntı denetimi."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import runpy
from types import SimpleNamespace
import numpy as np

D = Path(__file__).resolve().parent
EV = D/"evidence"
OLD = SimpleNamespace(**runpy.run_path(str(D/"replaydev26.py")))
ADDRESS = SimpleNamespace(**runpy.run_path(str(D/"replay25.py")))
B = SimpleNamespace(**runpy.run_path(str(D/"blind26.py")))
CAM = B.P
FAMILIES = ("orchard", "camera", "fringe")
ARMS = ("pike", "crest", "filament")
REFS = ("V3", "echo")
NETS = ("base", "alt")
PINS = {
    "surface_orchard": "3b10b2b959e3ed33f773cce8198dd10b5e0b4a0d4ab3d18e48913f6e90e6ab9c",
    "fix26_old": "8f28fef8e0ced2b1b0d6bf0e5ccfb6ffb82a9c951fc70abd52e45a239a57c97d",
    "fix26_camera": "66b44ad4a1a77cb121af6c5d11efd5eea94ad469c6a9c45a8325f626d0ab7e75",
    "fix26stats": "e211330d2c2f858332bc4936af58cdc0daade29c7f044676ea2014cac993656c",
    "scoreblind26": "794a51338821ac3faad5c30d4621c64d3fa0520cb9a475e516ea4c4a0c9e158e",
    "phaseveil_scene": "a0a2e19d909a5994bb2caddcb501b1c1b30bc7dd622064c4031f9fd76d5e447d",
    "blind26_scene": "fff8cf98351773dc9f1961510a38cff98df114a1af3718117dded3dab8acaeb0",
}
SOURCES = {
    "replay25.py": "3ea352db22201066c7755ecf095d4746357a67fbea6b135815dcf5ab22d5dbca",
    "replaydev26.py": "745317675e6e2984dad94994ca726a66fe4a70a178837915f022bff0e9477653",
    "phaseveil.py": "4174b1a961d51436df418ee826af37fc0c0757816d00125a16f6f46c7c2ec2b4",
    "blind26.py": "defb575fb1e146f2d2115db4a187dbf1774c877cca5d2384fc67198e02140096",
}
require = OLD.require


def digest(v):
    return sha256(v.read_bytes() if isinstance(v, Path) else np.ascontiguousarray(v)).hexdigest()


def verify(path, expected):
    require(digest(path) == expected, "SHA-256 " + str(path))


def frozen(pin):
    """Önce seçim özeti, sonra yalnız seçilmiş adın kimliği ve önceki karşılaştırıcılar."""
    selection = EV/"selection27.json"
    require(selection.exists() and len(pin) == 64, "Önce seçim kaydını sabitleyin")
    sel = json.loads(OLD.checked(selection, pin))
    name = sel["name"]
    require(name in ARMS, "Beklenmeyen seçim")
    for key, h in {**SOURCES, **sel["sources"]}.items():
        verify(D/key, h)
    method = json.loads(OLD.checked(EV/"lantern27_method.json", sel["manifest"]))
    require(method[-1]["name"] == name and method[:-1] == json.loads((EV/"blind26_method.json").read_text()),
            "Yöntem listesi")
    matrix = json.loads((EV/"rb26d_matrix.json").read_text())
    refs = dict(PINS)
    for key, h in matrix["sources"].items():
        verify(D/key, h)
        if key.startswith("evidence/"):
            stem = Path(key).stem
            require(refs.get(stem, h) == h, "Kayıt özeti "+stem)
            refs[stem] = h
    files = [*PINS, "crest26stats", "crest26_old", "crest26_camera", "rb26d_score"]
    docs = {k: json.loads(OLD.checked(EV/(k+".json"), refs[k])) for k in files}
    chosen = {m["name"]: m for m in method if m["name"] in (*REFS, name)}
    require(list(chosen) == [*REFS, name], "Denetim sırası")
    for key, row in chosen.items():
        verify(Path(row["source"]), row["source_sha256"])
        for file, h in row["spv_sha256"].items():
            verify(Path(row["directory"])/file, h)
        job = {"V3": "surface_orchard", "echo": "fix26stats"}.get(key, "crest26stats")
        capture = docs[job]["capture"]
        if key == "V3":
            for file, h in row["spv_sha256"].items():
                require(capture["binaries"][file] == h, file)
        else:
            for file, h in {"v.comp": row["source_sha256"], **row["spv_sha256"]}.items():
                require(capture["generated"][key+"/"+file] == h, key+"/"+file)
    return name, chosen, docs, matrix["results"][name]


def same_shader(x, y):
    return all(x[k] == y[k] for k in ("name", "source_sha256", "spv_sha256"))


def trace(folder, doc, net, module, chosen, methods):
    require(doc["strength"] == 3., "Güç")
    verify(folder/"record.json", doc["record_sha256"])
    verify(folder/"manifest.json", doc["manifest_sha256"])
    verify(folder/"prepared.json", doc["prepared_sha256"])
    rec = json.loads((folder/"record.json").read_text())
    require(rec["files"] == doc["files"] and [m["name"] for m in rec["methods"]] == list(methods), "Ham kaynak")
    for m in rec["methods"]:
        key = m["name"]
        if key not in chosen:
            continue
        require(same_shader(m, chosen[key]), "Shader kimliği "+key)
        for file, h in {"v.comp": m["source_sha256"], **m["spv_sha256"]}.items():
            verify(folder/"methods"/key/file, h)
    src = folder/(net+".bin")
    verify(src, doc["files"][net]["trace"])
    for scene, raw in module.blocks(src, methods):
        blocks = dict(zip(methods, raw, strict=True))
        for key in set(chosen).intersection(blocks):
            require(digest(blocks[key]) == doc["files"][net]["cases"][scene][key], scene+"/"+key)
        yield scene, blocks


def old_trace(folder, doc, net, names):
    require(doc["strength"] == 3., "Güç")
    capture = doc["capture"]
    raw = OLD.checked(folder/(net+".bin"), capture["files"][net]["trace"])
    require(len(raw) == sum(OLD.OLD.values())*len(names)*36, "İz uzunluğu")
    pos = 0
    for k, n in OLD.OLD.items():
        size = 36*len(names)*n
        a = np.frombuffer(raw, np.uint8, size, pos).reshape(len(names), 2, 6, n, 3)
        yield k, dict(zip(names, a, strict=True))
        pos += size


def streams(root, chosen, docs, name):
    for net in NETS:
        refs = docs["fix26_old"]["records"]
        current = docs["crest26_old"]["records"]
        old = old_trace(root/"orchardsurface/tmpil6ayty9", docs["surface_orchard"], net,
                        OLD.JOBS[0]["orchardsurface/tmpil6ayty9"])
        echo = old_trace(root/"fix26", docs["fix26stats"], net, ("plum", "echo", "_", "__"))
        arm = old_trace(root/"crest26", docs["crest26stats"], net, ("plum", *ARMS))
        for (scene, v), (p, e), (q, a) in zip(old, echo, arm, strict=True):
            require(scene == p == q and np.array_equal(v["plum"], e["plum"])
                    and np.array_equal(v["plum"], a["plum"]), "Plum kontrolü")
            tag = net+"/"+scene
            xyz = ADDRESS.coordinates(scene).astype("<i4")
            require(digest(xyz) == OLD.XYZ[scene.split("/")[1]], "Merkez sırası")
            outputs = {"V3": v["V3"], "echo": e["echo"], name: a[name]}
            for m, source in zip(outputs, ("surface_orchard", "fix26stats", "crest26stats"), strict=True):
                require(digest(outputs[m]) == docs[source]["records"][tag]["sha"][m], tag+"/"+m)
            yield "orchard", tag, xyz, outputs, refs[tag], current[tag]
    for key, module, meta, job, prior, job_dir, prior_dir in (
            ("camera", CAM, "phaseveil_scene", "crest26_camera", "fix26_camera", "cam26e/run", "cam26fix/run"),
            ("fringe", B, "blind26_scene", "rb26d_score", "scoreblind26", "rb26d/run", "blind26a")):
        cur, ref = docs[job], docs[prior]
        require(list(cur["live"]) == (["V3", "cadence", "echo", *ARMS] if key == "camera"
                                      else ["V3", *ARMS]), "Aday sırası")
        for net in NETS:
            fresh = trace(root/job_dir, cur, net, module, chosen, cur["live"])
            earlier = trace(root/prior_dir, ref, net, module, chosen, ref.get("live", ref["names"]))
            for scene, (tag, a), (old, v) in zip(module.CASES, fresh, earlier, strict=True):
                require(scene == tag == old and np.array_equal(v["V3"], a["V3"]), "Yeniden üretilen V3")
                if key == "camera":
                    require(np.array_equal(v["echo"], a["echo"]), "Yeniden üretilen Echo")
                xyz = module.coordinates(scene)
                pin = docs[meta]["cases"][scene]
                require(len(xyz) == pin["n"] and digest(xyz) == pin["address_sha256"], "Adresler")
                tag = net+"/"+scene
                outputs = {"V3": v["V3"], "echo": v["echo"], name: a[name]}
                yield key, tag, xyz, outputs, ref["records"][tag], cur["records"][tag]


def neighbours(xyz, axis):
    x, y, t = xyz.T
    require((np.diff(384*y+x) > 0).all() and x.min() >= 1 and x.max() < 383
            and y.min() >= 1 and y.max() < 215 and t.min() >= 1 and t.max() <= 6, "Kapsam")
    grid = np.full((216, 384), -1, np.int32)
    grid[y, x] = np.arange(len(x))
    j = grid[y+int(axis=="y"), x+int(axis=="x")]
    i = np.flatnonzero((j >= 0) & (t[j] == t))
    return i, j[i]


def opponent(values):
    return values[..., ::2]-values[..., 1:2]


def jump(ref, selected):
    """Girdi işaretli adım dizisi. Referans sabitken 0, 1 ve >1 ayrı."""
    a, b = [abs(d).max(-1) for d in (ref, selected)]
    stable = a == 0
    return {"stable": int(stable.sum()), "zero": int((stable & (b == 0)).sum()),
            "one": int((stable & (b == 1)).sum()), "over": int((stable & (b > 1)).sum()),
            "smaller": int((b < a).sum()), "same": int((b == a).sum()), "larger": int((b > a).sum())}


def where(xyz, i, age):
    x, y, start = map(int, xyz[i])
    return {"x": x, "y": y, "start": start, "age": age+1, "frame": start+age}


def peak(xyz, index, delta, mask, start=0, other=None):
    if not mask.any():
        return None
    a, j = map(int, np.unravel_index(np.where(mask, delta, -1).argmax(), delta.shape))
    d = where(xyz, index[j], a+start)
    if other is not None:
        d["neighbour"] = xyz[other[j], :2].tolist()
    return dict(**d, delta=int(delta[a, j]))


def steps(xyz, arrays, name, colour):
    values = {k: np.diff(a[0].astype(np.int32), axis=0) for k, a in arrays.items()}
    if colour:
        values = {k: opponent(a) for k, a in values.items()}
    v, e, n = [values[k] for k in (*REFS, name)]
    mags = [abs(x).max(-1) for x in (v, e, n)]
    zero, one = mags[0] == 0, mags[1]
    added = zero & (one <= 1) & (mags[2] > 1)
    removed = zero & (one > 1) & (mags[2] <= 1)
    return dict(v3=jump(v, n), echo=jump(e, n), echo_vs_v3=jump(v, e),
                added=int(added.sum()), removed=int(removed.sum()),
                worst_added=peak(xyz, np.arange(len(xyz)), mags[2], added, 1))


def edges(a, i, j):
    return np.subtract(a[:, :, j], a[:, :, i], dtype=np.int32)


def indicators(e):
    event, bare = e
    sq = lambda q: (q*q).sum(axis=-1, dtype=np.int32)
    a, b = sq(event), sq(bare)
    return dict(scene=a, reference=b, error=sq(event-bare), lost=(a == 0) & (b > 0),
                reversed=(event*bare).sum(-1) < 0, weaker=a < b, new=(a > 0) & (b == 0))


def risk(xyz, i, j, values, name):
    totals = {m: {k: int(v.sum(dtype=np.int64)) for k, v in z.items()} for m, z in values.items()}
    changes = {}
    for ref in REFS:
        old, current = values[ref], values[name]
        row = {}
        for key in ("lost", "reversed", "weaker", "new"):
            add, gone = current[key] & ~old[key], old[key] & ~current[key]
            row[key] = dict(added=int(add.sum()), removed=int(gone.sum()),
                            pairs_added=int(add.any(0).sum()))
        delta = current["error"] - old["error"]
        row["higher"] = int((delta > 0).sum())
        row["lower"] = int((delta < 0).sum())
        row["worst"] = peak(xyz, i, delta, delta > 0, other=j)
        changes[ref] = row
    return dict(samples=6*len(i), scores=totals, changes=changes)


SELECTION = "b8838edba9490bdf2e90be9b4dee3063a082389e2feba373ce0b8ff803689c2f"


def one_case(xyz, arrays, ref, cur, name):
    n = len(xyz)
    require(n == cur["n"] == ref["n"], "Örnek sayısı")
    require(cur["sha"]["V3"] == ref["sha"]["V3"], "V3 özeti")
    records = {"V3": cur, "echo": ref, name: cur}
    for k, a in arrays.items():
        rec = records[k]
        require(a.shape == (2, 6, n, 3) and a.dtype == np.uint8 and digest(a) == rec["sha"][k], k)
        e = a[0].astype(np.int32)-a[1]
        require(digest(e.astype("<i2")) == rec["scores"][k]["signed_sha256"], "İşaretli eş özeti")
    matched = {}
    for k in REFS:
        same = (arrays[k][1] == arrays[name][1]).all(-1)
        exact = (arrays[k][0] == arrays[name][0]).all(-1)
        matched[k] = dict(centres=int(same.all(0).sum()), samples=int(same.sum()),
                          event_centres=int(exact.all(0).sum()), event_samples=int(exact.sum()))
    signals = {}
    for metric in ("step", "colour"):
        a = signals[metric] = steps(xyz, arrays, name, metric == "colour")
        for m, rel in ((name, "v3"), ("echo", "echo_vs_v3")):
            prev = records[m]["jumps"][m]["scene"][metric]
            require(a[rel]["over"] == sum(prev["new"]) and a[rel]["stable"] == sum(prev["stable"]),
                    "Geçiş sayısı")
        require(a["v3"]["over"]-a["echo_vs_v3"]["over"] == a["added"]-a["removed"], "Geçiş farkı")
    grid = {}
    for axis in ("x", "y"):
        i, j = neighbours(xyz, axis)
        row = grid[axis] = {}
        for channel in ("rgb", "colour"):
            values = {}
            for m, y in arrays.items():
                grad = edges(y, i, j)
                z = values[m] = indicators(grad if channel == "rgb" else opponent(grad))
                if channel == "rgb":
                    prior = records[m]["edges"][axis]
                    require(len(i) == prior["pairs"], "Kenar sayısı")
                    for key, v in z.items():
                        require(v.sum(1, dtype=np.int64).tolist() == prior["stats"][m][key], m+"/"+axis+"/"+key)
            row[channel] = risk(xyz, i, j, values, name)
    return dict(n=n, address=digest(xyz), raw={k: digest(a) for k, a in arrays.items()},
                match=matched, steps=signals, grid=grid)


def sum_table(rows):
    """Yalnız sayısal alanları topla. Adresler kendi koşullarında kalır."""
    rows = list(rows)
    if isinstance(rows[0], dict):
        return {k: sum_table(row[k] for row in rows) for k in rows[0] if k not in ("worst", "worst_added")}
    return sum(rows)


def group_summary(rows):
    rows = list(rows)
    out = dict(n=sum(r["n"] for r in rows), cases=len(rows),
               match=sum_table(r["match"] for r in rows), steps=sum_table(r["steps"] for r in rows))
    for key, d in (("rgb", 3), ("colour", 2)):
        v = out[key] = sum_table(r["grid"][a][key] for r in rows for a in ("x", "y"))
        for s in v["scores"].values():
            for k in ("error", "scene", "reference"):
                s[k+"_rms"] = (s[k]/(d*v["samples"]))**.5
    return out


def report(root):
    name, chosen, docs, matrix = frozen(SELECTION)
    table = {k: {} for k in FAMILIES}
    for family, tag, xyz, arrays, ref, cur in streams(root, chosen, docs, name):
        table[family][tag] = one_case(xyz, arrays, ref, cur, name)
        print(family, tag, flush=True)
    groups = {k: group_summary(v.values()) for k, v in table.items()}
    for n, key in zip((8, 12, 16), FAMILIES, strict=True):
        g = groups[key]
        require(n == g["cases"] == matrix[key]["n"], "Grup")
        for metric in ("step", "colour"):
            require(g["steps"][metric]["v3"]["over"] == matrix[key]["new"]["scene_"+metric], metric)
        require(g["rgb"]["changes"]["V3"]["new"]["added"] == matrix[key]["new"]["edges"], "Yeni kenar")
    groups["all"] = group_summary(r for section in table.values() for r in section.values())
    return dict(name=name, selection=SELECTION, methods=chosen, sources={**SOURCES, "clean27.py": digest(Path(__file__))},
                summary=groups, details=table)


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--root", type=Path, default=Path("/workspace/scratch"))
    cli.add_argument("--out", type=Path)
    args = cli.parse_args()
    result = report(args.root)
    if args.out:
        with args.out.open("x") as f:
            json.dump(result, f, separators=(",", ":"), allow_nan=False)
            f.write("\n")
    else:
        require(result == json.loads((EV/"clean27.json").read_text()), "Tekrar farklı")
    print(result["name"], result["summary"]["all"]["n"], "merkez")


if __name__ == "__main__":
    main()
