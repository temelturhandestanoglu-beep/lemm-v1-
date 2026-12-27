"""Shuttle, 3,00. Açık kakma zeminindeki ilk iki yaşın gösterim ölçümü."""
import argparse
from hashlib import sha256
import json
import os
from pathlib import Path
import runpy
import shutil
import tempfile
from types import SimpleNamespace, FunctionType
import numpy as np

D = Path(__file__).resolve().parent
W = SimpleNamespace(**runpy.run_path(str(D/"wireprobe26.py")))
C = SimpleNamespace(**runpy.run_path(str(D/"brake28.py")))
P, F = W.P, C.P
require = P.require
SCORE = D/"evidence/shuttle28_camera.json"
RECORD = D/"evidence/dyeprobe29.json"
SOURCE = Path("/workspace/scratch/shuttle28/shuttle")
CAPTURE = Path("/workspace/scratch/cam28a/run")
TEMP = Path("/workspace/scratch/dyeprobe29")
CASE = "inlay/counter"
PATCH = (158, 99)
NETS = ("base", "alt")
N = 99
TYPES = ("two_warm", "two_cool", "island_inner")
START, ROWS = 8, N//3
SOURCES = {
    **C.SOURCES,
    "probe26.py": "1da0fb8ac9d6c7ce2ab4507b03502b74ad5dca056a7cca6fc7fca4f30fcdc139",
    "wireprobe26.py": "3d39ff5348bcd0deba8d8398a62d9eeefaa768a98f134eed7a2fbacb4e7bf9e7",
    "brake28.py": "29950d43a7b5346aa476a51b5adc4fc2b90a2f535d51f8d5380da27cf67b3d89",
    "phaseveil.py": "4174b1a961d51436df418ee826af37fc0c0757816d00125a16f6f46c7c2ec2b4",
    "evidence/shuttle28_camera.json": "0884c3adca34d652d4f7ad65ea3f6310b58c8347f2ab3535b6afbd5db7a87ec2",
    "evidence/shuttle28_record.json": "b7db94701f0842aa1cea610ccacb83f0614a4f64e70cef72be3c0584708e02d4",
}


def bank():
    for file, h in SOURCES.items():
        require(P.digest(D/file) == h, file)
    doc = json.loads(SCORE.read_text())
    rec = json.loads((D/"evidence/shuttle28_record.json").read_text())
    require(doc["record_sha256"] == P.digest(CAPTURE/"record.json") == P.digest(D/"evidence/shuttle28_record.json"),
            "çekim kaydı")
    require(doc["files"] == rec["files"] and doc["strength"] == 3., "güç")
    for key, h in rec["generated"].items():
        if key.startswith("methods/shuttle/"):
            require(P.digest(SOURCE/Path(key).name) == h, key)
        elif "/" not in key:
            require(P.digest(CAPTURE/key) == h, key)
    xyz = F.coordinates(CASE)
    require(xyz[:, 1].min() >= START+ROWS, "ayrılmış şerit")
    masks = F.groups(CASE)
    masks.update(C.neighbours_inlay(xyz, masks["base"]))
    raw = {}
    for net in NETS:
        f = CAPTURE/(net+".bin")
        require(P.digest(f) == rec["files"][net]["trace"], net)
        batch = dict(F.blocks(f, doc["live"]))[CASE]
        raw[net] = q = dict(zip(doc["live"], batch, strict=True))
        old = doc["records"][net+"/"+CASE]
        for k in ("V3", "shuttle"):
            require(sha256(q[k]).hexdigest() == old["sha"][k] == rec["files"][net]["cases"][CASE][k], k)
        for table in (old["peaks"]["shuttle"], old["contrasts"]["V3/shuttle"]):
            hit = table["worst_step"]["patch"]
            require((hit["x"], hit["y"], hit["frame"], hit["age"]) == (*PATCH, 5, 2), "yama")
    return rec, xyz, masks, raw


def choose(xyz, masks, raw):
    box = np.flatnonzero((abs(xyz[:, :2]-PATCH) <= 2).all(1))
    require(len(box) == 25 and (xyz[box, 2] == 4).all(), "yama")
    ids = box.tolist()
    rng = np.random.default_rng(29015899)
    for name in TYPES:
        for slot in (0, 1):
            pool = np.flatnonzero(masks[name] & (xyz[:, 2] % 2 == slot) & ~np.isin(np.arange(len(xyz)), box))
            ids.extend(sorted(rng.choice(pool, 12, replace=False).tolist()))
    for net in NETS:
        step = C.O.magnitude(C.O.delta(raw[net]["shuttle"][0]))[0]
        stable = C.O.magnitude(C.O.delta(raw[net]["V3"][0]))[0] == 0
        ok = stable & masks["base"] & ~np.isin(np.arange(len(xyz)), ids)
        ids.append(int(np.where(ok, step, -1).argmax()))
    require(len(ids) == len(set(ids)) == N, "adresler")
    return ids


def host(text):
    a, b = text.split("int main(", 1)
    b = P.once(b, "for(int s=0;s<3;s++)for(int e=0;e<2;e++)", "for(int s=2;s<3;s++)for(int e=0;e<1;e++)")
    anchor = "savePair(out,mask,a,b);"
    b = P.once(b, anchor, anchor+f"""
            if(id==1) for(const Played* p:{{&a,&b}}) for(int t=0;t<int(Length);++t)
                for(int y={START};y<{START+ROWS};++y) for(int x=0;x<360;++x)
                    out.write((const char*)&p->rgb[t][3*(y*W+x)],3);""")
    b = P.once(b, "frames==144*count", "count==2 && frames==24*count")
    return a+"int main("+P.once(b, " frames 6 scenes 0 locked", " frames 1 scene 0 locked")


def bind(fn, **keys):
    return FunctionType(fn.__code__, dict(fn.__globals__, **keys))


# 90 sözcükte iki gösterim katkısı, iki evre ve özgün yuvadaki eski bilgiler.
# Dört geçici alanın gerçek anlamı sample içinde geri yüklenir.
EXTRA = {"wall_f": "own_at(g_place[0]).rgb", "wall_o": "probePrev",
         "obsU": "vec3(float(flatR26),float(reuse27),float(paired28))",
         "obsV": "vec3(float(probeCrest),float(probeTrust),float(probeAccepted))"}
FIELD = {k: (EXTRA[k.split(".")[0]]+"."+k[-1] if k.split(".")[0] in EXTRA else v)
         for k, v in W.FIELD.items()}


def shader(text, loc):
    src = "bool goT=false,flatR26=false,reuse27=false,paired28=false;"
    text = P.once(text, src, "bool goT=false;bool flatR26=false,reuse27=false,paired28=false;"
                  "bool probeCrest=false,probeTrust=false,probeAccepted=false;")
    for token, add in (("goT=reuse27 ||", "probeCrest=crest26;"),
                       ("if(trustT){", "probeTrust=trustT;"),
                       ("gainL=newGain26;", "probeAccepted=true;")):
        text = P.once(text, token, add+token)
    report = bind(W.shader, FIELD=FIELD, ROWS=ROWS, START=START)(text, loc)
    anchor = "if(address.x>=0){"
    return P.once(report, anchor, anchor+"vec3 probeX,probePrev;seen_at(g_place[0],probeX,probePrev);")


def compile_stage(tmp, loc):
    (tmp/"surface.cpp").write_text(host((CAPTURE/"surface.cpp").read_text()))
    for name in ("stage.inc", "lab.inc", "reversal.inc", "fast217_fixture.inc"):
        shutil.copyfile(CAPTURE/name, tmp/name)
    d = tmp/"dye"
    d.mkdir()
    for spv in SOURCE.glob("*.spv"):
        shutil.copyfile(spv, d/spv.name)
    (d/"v.comp").write_text(shader((SOURCE/"v.comp").read_text(), loc))
    for suffix, flags in (("", []), ("_ga", ["-DNR_STYLE_GRADE_CLOSED"])):
        target = d/("renodx_il_sade"+suffix+".spv")
        P.invoke("glslangValidator", "-V", "--target-env", "vulkan1.3", "-DLEMMY_SADE", *flags,
                 "-I"+str(P.FAST), d/"v.comp", "-o", target)
        P.invoke("spirv-val", "--target-env", "vulkan1.3", target)
    P.invoke(os.environ.get("CXX", "g++"), "-std=c++20", "-O1", "-pthread", "-DSADE_LIGHT_AGES",
             "-I"+str(P.CORE), "-I"+str(tmp), "-Itests",
             "-I"+os.environ.get("LEMMYLEVNI_VULKAN_HEADERS", "/usr/include"),
             tmp/"surface.cpp", P.CORE/"nr_renodx.cpp", "-l:libvulkan.so.1", "-o", tmp/"surface")
    require("ACHECK 6" in P.invoke(tmp/"surface", "--self-check"), "sahne")


def capture(tmp):
    for net in NETS:
        log = P.invoke(tmp/"surface", CAPTURE/(net+".spv"), SOURCE, tmp/"dye", tmp/(net+".bin"))
        (tmp/(net+".txt")).write_text(log)
        print(net, log.splitlines()[0], log.splitlines()[-1], flush=True)


def decode(blob):
    data = bind(W.decode, ROWS=ROWS, FIELD=FIELD)(blob)
    # İlk kare sıfırlama kipinde, display tanısı yalnız sonraki karelerde yazılır.
    require(np.isfinite(data[:, 1:]).all() and (data[:, 1:, :, 0] == 123.25).all(), "iz baytları")
    return data


def as_rgb8(v):
    # Bu llvmpipe kaydında [0,1] çıkışı alt yarı duyarlıklı değere indirgeniyor.
    x = np.clip(np.asarray(v), 0, 1)
    h = x.astype(np.float16)
    h = np.where(h > x, np.nextafter(h, np.float16(-np.inf)), h)
    return np.rint(h.astype(float)*255).astype(np.int32).tolist()


def sample(values, rgb, frame):
    flat = dict(zip(FIELD, values.tolist(), strict=True))
    require(flat["marker"] == 123.25 and np.isfinite(values).all(), "alan")
    d = {**{k: v for k, v in flat.items() if "." not in k},
         **{k: [flat[k+"."+c] for c in "rgb"] for k in W.PROMISE}}
    d["old_own"], d["old_other"] = d.pop("wall_f"), d.pop("wall_o")
    d["flat"], d["reuse"], d["paired"] = d.pop("obsU")
    d["crest"], d["trust"], d["accepted"] = d.pop("obsV")
    for k in ("goT", "slot", "v4_valid", "corrected", "flat", "reuse", "paired", "crest", "trust", "accepted"):
        require(d[k] in (0., 1.), k)
        d[k] = int(d[k])
    slot = d["slot"]
    require(slot == frame % 2 and d["g_shown"+str(slot)] == d["g_fresh"], "faz")
    d["g_into"] = d["input"] if slot else None
    require((slot or d["input"] == d["x"]) and as_rgb8(d["output"]) == rgb, "saklama")
    d["rgb8"] = rgb
    if not d["corrected"]:
        d["rhoC"] = d["wR"] = d["freshR"] = d["otherR"] = None
        require(d["first"] == d["wallP"] and d["o"] == d["wallQ"], "düzeltmesiz")
    else:
        require(not d["goT"] and d["v4_gap"] == 0., "düzeltme")
        a, b = np.asarray(d["freshR"]), np.asarray(d["otherR"])
        for k, base, offset in (("first", "wallP", b if slot else a), ("o", "wallQ", a+b)):
            require(np.allclose(np.clip(np.asarray(d[base])+offset, 0, 1), d[k], atol=2e-7, rtol=0), k)
    if d["goT"] or d["g_new"] <= 0:
        for key in (*W.WALL, "wall_own", "wall_its"):
            d[key] = None
    if d["trust"]:
        require(d["goT"] and slot and d["confidence"] >= .999 and d["shown0"] == d["old_other"]
                and d["shown1"] == d["g_fresh"], "güven")
    return d


def chroma(u):
    """Kod biriminde, işaretli R-G ve B-G bileşenlerinin sonsuz normu."""
    x = np.asarray(u)
    return float(np.max(np.abs(x[::2]-x[1])))


def error(e, c):
    """Karşılıklı gösterim aşamalarının temiz eşten renk uzaklığı."""
    require(e["slot"] == c["slot"] and e["x"] == c["x"], "eşler")
    slot = e["slot"]
    def diff(a, b):
        return chroma((np.asarray(a)-b)*255)
    z = {k: diff(e[k], c[k]) for k in ("input", "g_fresh", "old_own", "old_other", "g_first", "g_both",
                                       "wallP", "wallQ", "first", "o", "output")}
    for name, side in [("own", slot), ("other", 1-slot)]:
        for key in ["g_shown", "shown"]:
            label = key + str(side)
            z[key+"_"+name] = diff(e[label], c[label])
        field = "wall_own" if side == slot else "wall_its"
        z[field] = None if e[field] is None else diff(e[field], c["g_shown"+str(side)])
    z["rgb8"] = chroma(np.asarray(e["rgb8"])-c["rgb8"])
    return z


def transition(pair):
    """Özgün adımla eşten sapma adımı ayrı tutulur."""
    a = np.asarray(pair, np.int32)
    event, control = a[:, 1]-a[:, 0]
    residual = event-control
    return dict(event=event.tolist(), control=control.tolist(), residual=residual.tolist(),
                scene=int(chroma(event)), clean=int(chroma(control)), gap=int(chroma(residual)),
                movement=int(residual@residual))


def means(q):
    out = {}
    for k in q[0]:
        a = [d[k] for d in q if d[k] is not None]
        out[k] = float(np.mean(a)) if a else None
    return out


def group(rows):
    ages = []
    for t in range(2):
        a = [r["steps"][t] for r in rows]
        entry = dict(error=means([v["errors"] for v in a]),
                     equal={k: sum(v["event"][k] == v["clean"][k] for v in a)
                            for k in ("input", "g_fresh", "old_other", "g_both", "wallQ", "o", "output", "rgb8")})
        for label in ("event", "clean"):
            pairs = [v[label] for v in a]
            scalar = ("confidence", "g_here", "g_used", "g_new", "v4_gap", "pf", "blend", "open", "wR")
            avg = means([{k: u[k] for k in scalar} for u in pairs])
            counts = {k: sum(p[k] for p in pairs) for k in
                      ("v4_valid", "goT", "flat", "crest", "paired", "reuse", "trust", "accepted", "corrected")}
            counts["wall"] = sum(p["pf"] is not None for p in pairs)
            counts["gap"] = sum(p["v4_gap"] > 0 for p in pairs)
            entry[label] = dict(counts=counts, mean=avg)
        ages.append(entry)
    transfer = {}
    for label in ("event", "clean"):
        a = np.asarray([r["steps"][0][label]["g_fresh"] for r in rows])
        b = np.asarray([r["steps"][1][label]["old_other"] for r in rows])
        transfer[label] = dict(max_code=float(np.max(abs(a-b))*255), equal=int((a == b).all(1).sum()))
    return dict(n=len(rows), transfer=transfer, v3_stable=sum(v["V3"]["scene"] == 0 for v in rows),
                jumps=sum(v["jump"] for v in rows), clean_jumps=sum(v["shuttle"]["clean"] > 1 for v in rows),
                movement={k: sum(v[k]["movement"] for v in rows) for k in ("V3", "shuttle")}, ages=ages)


def case(tmp, rec, net, xyz, masks, raw, ids):
    log = (tmp/(net+".txt")).read_text().splitlines()
    require("LLVM 20.1.2" in rec["device"] and log[0] == rec["device"]
            and log[-1] == "ADONE 48 frames 1 scene 0 locked", "ortam")
    data = (tmp/(net+".bin")).read_bytes()
    original = raw["shuttle"].tobytes()
    size = len(original)
    require(data[:size] == original == data[size:2*size], "özgün / izlemeli / kayıt")
    probe = decode(data[2*size:])
    rows = []
    for j, i in enumerate(ids):
        x, y, start = xyz[i].tolist()
        require(start >= 1, "sıfırlama")
        steps = []
        for age in (0, 1):
            t = start + age
            a, b = [sample(probe[v, t, j], raw["shuttle"][v, age, i].tolist(), t) for v in range(2)]
            steps.append(dict(frame=t, event=a, clean=b, errors=error(a, b)))
        methods = {k: transition(raw[k][:, :2, i]) for k in ("V3", "shuttle")}
        jump = methods["V3"]["scene"] == 0 and methods["shuttle"]["scene"] > 1
        kind = "patch" if j < 25 else "sample" if j < 97 else "peak_" + NETS[j-97]
        rows.append(dict(x=x, y=y, index=i, start=start, subset=kind, masks=[k for k, v in masks.items() if v[i]],
                         steps=steps, jump=jump, **methods))
    groups = {"patch": group(rows[:25])}
    patch_base = [r for r in rows[:25] if "base" in r["masks"]]
    groups["patch_base"] = group(patch_base)
    groups["patch_base"]["first_span"] = {
        k: float(np.ptp([r["steps"][0]["event"][k] for r in patch_base], axis=0).max()*255)
        for k in ("g_fresh", "wall_own", "wall_its", "shown0", "shown1")}
    for k in (*TYPES, "two"):
        subset = [r for r in rows if r["subset"] == "sample" and (k in r["masks"] or
                  (k == "two" and "island_two" in r["masks"]))]
        groups[k] = group(subset)
        if k == "two":
            groups["two_jump"] = group([r for r in subset if r["jump"]])
        for phase in (0, 1):
            groups[k+"_"+str(phase)] = group([r for r in subset if r["start"] % 2 == phase])
    doc = json.loads(SCORE.read_text())["records"][net+"/"+CASE]
    expected = doc["contrasts"]["V3/shuttle"]["worst_step"]["patch"]
    for k, v in groups["patch"]["movement"].items():
        require(v == expected["scores"][k], "yama toplamı")
    require(rows[97+NETS.index(net)]["jump"], "seçili sıçrama")
    return dict(trace=sha256(data).hexdigest(), equal_bytes=size, n=len(xyz),
                original_sha256=sha256(original).hexdigest(), records=rows, summary=groups)


def summarize(tmp, rec, xyz, masks, raw, ids):
    require((tmp/"surface.cpp").read_text() == host((CAPTURE/"surface.cpp").read_text()), "host")
    require((tmp/"dye/v.comp").read_text() == shader((SOURCE/"v.comp").read_text(), xyz[ids]), "shader")
    recompiled = ("renodx_il_sade.spv", "renodx_il_sade_ga.spv")
    for key, h in rec["generated"].items():
        if key.startswith("methods/shuttle/") and key.endswith(".spv") and Path(key).name not in recompiled:
            require(P.digest(tmp/"dye"/Path(key).name) == h, key)
        if key.endswith(".inc"):
            require(P.digest(tmp/key) == h, key)
    pins = {k: P.digest(tmp/k) for k in ("surface.cpp", "dye/v.comp", *("dye/"+k for k in recompiled))}
    pins.update(SOURCES)
    pins.update({"v.comp": P.digest(SOURCE/"v.comp"), "dyeprobe29.py": P.digest(Path(__file__))})
    return dict(pins=pins, case=CASE, device=rec["device"], frames=96, fields=FIELD,
                cases={k: case(tmp, rec, k, xyz, masks, raw[k], ids) for k in NETS})


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--reuse", type=Path)
    parser.add_argument("--out", type=Path)
    args = parser.parse_args()
    rec, xyz, masks, raw = bank()
    ids = choose(xyz, masks, raw)
    if not args.reuse:
        TEMP.mkdir(exist_ok=True)
        tmp = Path(tempfile.mkdtemp(dir=TEMP))
        print(tmp, flush=True)
        compile_stage(tmp, xyz[ids])
        capture(tmp)
    else:
        tmp = args.reuse
    result = summarize(tmp, rec, xyz, masks, raw, ids)
    if args.out:
        with args.out.open("x") as f:
            json.dump(result, f, separators=(",", ":"), allow_nan=False)
            f.write("\n")
    else:
        require(result == json.loads(RECORD.read_text()), "tanı kaydı")
    print("Doğrulandı", sum(v["equal_bytes"] for v in result["cases"].values()), "bayt")


if __name__ == "__main__":
    main()
