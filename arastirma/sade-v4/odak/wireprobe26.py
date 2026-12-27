"""Açılan telin ve hareketli yamanın gösterim hattını kayıtlı eşle izle."""
import argparse
from hashlib import sha256
import json
import os
from pathlib import Path
import runpy
import shutil
import tempfile
from types import SimpleNamespace
import numpy as np

HERE = Path(__file__).resolve().parent
P = SimpleNamespace(**runpy.run_path(str(HERE/"probe26.py")))
S = SimpleNamespace(**runpy.run_path(str(HERE/"blind26.py")))
PIN = HERE/"evidence/wireprobe26.json"
CASES = {"base": "warm_near/offset", "alt": "cool_near/clear"}
MAIN = [(125, 118), (136, 113), (194, 102)]
PATCH = (244, 81)
START, ROWS, WIDTH = 8, 12, 360
SCALAR = {
    "marker": "123.25", "goT": "float(goT)", "slot": "float(pc.slot)", "v4_valid": "float(v4_valid)",
    "confidence": "now_at(g_place[0]).a", "v4_gap": "v4_gap", "g_used": "g_used", "g_new": "g_new",
    "g_late": "g_late", "g_here": "g_here", "v4_change": "v4_change", "g_line": "float(g_line)",
}
WALL = {"open": "open", "blend": "t", "unknown": "unknown", "pf": "wall.pf", "po": "wall.po",
        "s": "wall.s", "known": "wall.known", "found": "wall.found", "one": "wall.one"}
ADJUST = {"corrected": "1.", "rhoC": "rhoC", "wR": "wR"}
VECTOR = {"x": "b.rgb", "g_fresh": "g_fresh", "input": "(pc.slot==0u?clamp(b.rgb,0.,1.):g_into)",
          "g_shown0": "g_shown[0]", "g_shown1": "g_shown[1]", "g_first": "g_first", "g_both": "g_both",
          "shown0": "shown[0]", "shown1": "shown[1]", "first": "first", "o": "p_after",
          "output": "o"}
WALL_V = {"wall_f": "wall.f", "wall_o": "wall.o", "wall_own": "wall.own", "wall_its": "wall.its"}
ADJUST_V = {"obsU": "obsU", "obsV": "obsV", "freshR": "freshR", "otherR": "otherR"}
PRE = {"wallP": "first", "wallQ": "o"}
STORE = {**WALL, **ADJUST}
STORE_V = {**WALL_V, **ADJUST_V, **PRE}
PROMISE = {**VECTOR, **{k: "p_"+k for k in STORE_V}}
FIELD = {**SCALAR, **{k: "p_"+k for k in STORE},
         **{k+"."+c: v+"."+c for k, v in PROMISE.items() for c in "rgb"}}


def bank(source, capture):
    info, alt_xyz, alt_pixels = P.inputs(source, capture)
    require = P.require
    require(P.digest(capture/"base.bin") == info["files"]["base"]["trace"], "base")
    names = [m["name"] for m in info["methods"]]
    raw = dict(S.blocks(capture/"base.bin", names))[CASES["base"]]
    px = dict(zip(names, raw, strict=True))
    for name in names:
        require(sha256(px[name]).hexdigest() == info["files"]["base"]["cases"][CASES["base"]][name], name)
    xyz = S.coordinates(CASES["base"])
    require(len(xyz) == P.N and min(xyz[:, 1].min(), alt_xyz[:, 1].min()) >= START+ROWS, "şerit")
    return info, {"base": (xyz, px), "alt": (alt_xyz, alt_pixels)}


def selected(data):
    xyz, px = data["base"]
    dx, dy = S.offset("offset")
    wire = S.wall()[1][xyz[:, 1]-dy, xyz[:, 0]-dx] == 2
    def loss(name):
        a, b = px[name][:, 0].astype(np.int32)
        return np.abs(a-b).sum(1)
    diff = loss("echo")-loss("V3")
    out = [int(np.flatnonzero((xyz[:, :2] == pos).all(1)).item()) for pos in MAIN]
    P.require(wire[out].all() and xyz[out, 2].tolist() == [4, 4, 5], "tel adresleri")
    others = [int(j) for j in np.argsort(-diff, kind="stable") if wire[j] and j not in out]
    out.extend(others[:8])
    alt, q = data["alt"]
    delta = P.movement(q["echo"])[0]-P.movement(q["V3"])[0]
    within = (abs(alt[:, :2]-PATCH) <= 2).all(1)
    ids = [int(j) for j in np.argsort(-delta, kind="stable") if within[j]]
    P.require(len(ids) == 25 and (alt[ids, 2] == 1).all(), "tam yama")
    return {"base": out, "alt": ids}


def points(data, selected_ids):
    return np.vstack([data[k][0][selected_ids[k]] for k in CASES])


def host(text):
    text = P.host(text)
    old = "for(int s=1;s<2;s++)for(int e=0;e<1;e++)"
    scope = """const bool wire=std::filesystem::path(argv[1]).filename()=="base.spv";
    const int s=wire?0:1, e=wire?1:0;"""
    text = P.once(text, old, scope)
    text = P.once(text, "for(int y=8;y<17;++y) for(int x=0;x<128;++x)",
                  f"for(int y={START};y<{START+ROWS};++y) for(int x=0;x<{WIDTH};++x)")
    return text


def shader(text, loc):
    P.require(len(FIELD) == 90 and len(loc) == ROWS*3 and WIDTH == 360, "düzen")
    P.require(len(set(map(tuple, loc[:, :2]))) == len(loc) and min(loc[:, 1]) >= START+ROWS, "çakışma")
    init = "vec3 p_after=vec3(0.);\n"
    init += "".join(f"float p_{k}=0.;" for k in STORE)
    init += "".join(f"vec3 p_{k}=vec3(0.);" for k in STORE_V)
    def copy(fields):
        return "".join(f"p_{k}={v};" for k, v in fields.items())
    targets = [
        ("bool goT=false;", init),
        ("more = g_new * mix(0.25 * shown[1], pc.slot == 0u ? its : own, known);", copy({**WALL, **WALL_V})),
        ("if (pc.n == 2u && pc.strength_delta != 0.0) {", copy(PRE)),
        ("o=clamp(o+(freshR+otherR),0.,1.);", copy({**ADJUST, **ADJUST_V})),
        ("// V4_ROUTE", "p_after=o;")]
    first = text.index("void display(uvec2 px) {")
    before, part = text[:first], text[first:]
    for anchor, addition in targets:
        part = P.once(part, anchor, anchor+"\n            "+addition)
    func = """
void probe_three(ivec2 at, uvec3 words){
    for(int i=0;i<4;++i)
        imageStore(Answer,at+ivec2(i,0),vec4(vec3((words>>(8*i))&uvec3(255u))/255.,1.));
}
"""
    choose = "\n".join(f"if(all(equal(ip,ivec2({x},{y})))) address=ivec2({120*(i%3)},{START+i//3});"
                       for i, (x, y, _) in enumerate(loc))
    expr = list(FIELD.values())
    save = "\n".join(f"probe_three(address+ivec2({4*i},0),floatBitsToUint(vec3({','.join(expr[i*3:i*3+3])})));"
                     for i in range(30))
    anchor = "imageStore(Answer, ip, vec4(clamp(o, 0.0, 1.0), a.a));"
    return before+func+P.once(part, anchor, f"""
        if(!in_group() || ip.y<{START} || ip.y>={START+ROWS} || ip.x>={WIDTH}) {{ {anchor} }}
        if(in_group()){{
            ivec2 address=ivec2(-1);
            {choose}
            if(address.x>=0){{ {save} }}
        }}
""")


def compile_stage(source, capture, tmp, loc):
    (tmp/"surface.cpp").write_text(host((capture/"surface.cpp").read_text()))
    for name in ("stage.inc", "lab.inc", "reversal.inc", "fast217_fixture.inc"):
        shutil.copyfile(capture/name, tmp/name)
    d = tmp/"wire"
    d.mkdir()
    for spv in source.glob("*.spv"):
        shutil.copyfile(spv, d/spv.name)
    (d/"v.comp").write_text(shader((source/"v.comp").read_text(), loc))
    for suffix, flags in (("", []), ("_ga", ["-DNR_STYLE_GRADE_CLOSED"])):
        target = d/("renodx_il_sade"+suffix+".spv")
        P.invoke("glslangValidator", "-V", "--target-env", "vulkan1.3", "-DLEMMY_SADE",
                 *flags, "-I"+str(P.FAST), d/"v.comp", "-o", target)
        P.invoke("spirv-val", "--target-env", "vulkan1.3", target)
    P.invoke(os.environ.get("CXX", "g++"), "-std=c++20", "-O1", "-pthread", "-DSADE_LIGHT_AGES",
             "-I"+str(P.CORE), "-I"+str(tmp), "-Itests",
             "-I"+os.environ.get("LEMMYLEVNI_VULKAN_HEADERS", "/usr/include"),
             tmp/"surface.cpp", P.CORE/"nr_renodx.cpp", "-l:libvulkan.so.1", "-o", tmp/"surface")
    P.require("ACHECK 8" in P.invoke(tmp/"surface", "--self-check"), "sahne")


def capture_both(source, capture, tmp):
    for net, case in CASES.items():
        log = P.invoke(tmp/"surface", capture/(net+".spv"), source, tmp/"wire", tmp/(net+".bin"))
        (tmp/(net+".txt")).write_text(log)
        print(net, case, log.splitlines()[0], log.splitlines()[-1], flush=True)


def decode(blob):
    data = np.frombuffer(blob, np.uint8).reshape(2, 12, ROWS*3, 30, 4, 3)
    return data.swapaxes(-2, -1).copy().view("<f4").reshape(2, 12, ROWS*3, len(FIELD))


def sample(values):
    P.require(np.isfinite(values).all(), "sonlu değer")
    d = dict(zip(FIELD, values.tolist(), strict=True))
    P.require(d["marker"] == 123.25, "bayt sırası")
    for key in ("slot", "goT", "v4_valid", "corrected"):
        P.require(d[key] in (0., 1.), key)
        d[key] = int(d[key])
    if not d["corrected"]:
        d["rhoC"] = d["wR"] = None
        for key in ADJUST_V:
            for c in "rgb":
                d[key+"."+c] = None
    if d["goT"] or d["g_new"] <= 0:
        for key in WALL:
            d[key] = None
        for key in WALL_V:
            for c in "rgb":
                d[key+"."+c] = None
    d = {**{k: v for k, v in d.items() if "." not in k},
         **{k: [d[k+"."+c] for c in "rgb"] for k in PROMISE}}
    d["g_into"] = d["input"] if d["slot"] else None
    return d


STAGES = ("input", "g_fresh", "g_shown0", "g_shown1", "shown0", "shown1",
          "g_first", "wallP", "first", "g_both", "wallQ", "o", "output")


def branch_values(a, b):
    """Eş akıştaki aynı aşamaya göre RGB imzalı fark. Kod ölçeği, henüz yuvarlama yok."""
    return {key: ((np.array(a[key])-np.array(b[key]))*255).tolist() for key in STAGES}


def diagnostics(e, c):
    """Karşılaştırma için eşe göre ara hatalar. Öğrenme veya piksel müdahalesi içermez."""
    def l1(a, b):
        return 255*float(abs(np.array(a)-np.array(b)).sum())
    slot = e["slot"]
    q = np.clip(np.array(e["x"])+e["wall_own"]+np.array(e["wall_its"]), 0, 1)
    return dict(q_wall_pair=l1(q, c["o"]), q_before=l1(e["wallQ"], c["o"]),
                q_after=l1(e["o"], c["o"]), p_before=l1(e["wallP"], c["first"]),
                p_after=l1(e["first"], c["first"]), fresh=l1(e["g_fresh"], c["g_fresh"]),
                own_fresh=l1(e["wall_own"], e["g_fresh"]), own=l1(e["wall_own"], c["g_shown"+str(slot)]),
                its=l1(e["wall_its"], c["g_shown"+str(1-slot)]),
                other_start=l1(e["g_shown"+str(1-slot)], c["g_shown"+str(1-slot)]),
                other_post=l1(e["shown"+str(1-slot)], c["g_shown"+str(1-slot)]))


def by_age(rows):
    result = []
    for age in range(2):
        a = [row["steps"][age] for row in rows]
        series = {k: [s["diagnosis"][k] for s in a] for k in a[0]["diagnosis"]}
        for k in ("pf", "g_used", "one", "confidence", "v4_gap", "wR"):
            series[k] = [s["event"][k] for s in a]
        stats = {k: dict(low=min(v), mean=sum(v)/len(v), high=max(v)) for k, v in series.items()}
        result.append(dict(age=age+1, stats=stats,
                           increase=sum(v > t for v, t in zip(series["q_after"], series["q_before"])),
                           closer=sum(v < t for v, t in zip(series["q_wall_pair"], series["q_after"]))))
    return result


def case_result(tmp, info, net, data, ids, offset):
    xyz, pixels = data
    blob = (tmp/(net+".bin")).read_bytes()
    raw = pixels["echo"].tobytes()
    size = len(raw)
    P.require(blob[:size] == raw and blob[size:2*size] == raw, "RGB8 eşliği "+net)
    decoded = decode(blob[2*size:])
    log = (tmp/(net+".txt")).read_text()
    P.require(log.splitlines()[0] == info["device"] and log.splitlines()[-1] == "ADONE 48 frames 1 scene 0 locked"
              and "Validation Error" not in log, net)
    P.require("AROW "+" ".join(CASES[net].split("/"))+" wire " in log, "sahne "+net)
    scores = {name: P.movement(pixels[name])[0] for name in ("V3", "echo")}
    rows = []
    for j, idx in enumerate(ids, offset):
        x, y, start = map(int, xyz[idx])
        steps = []
        for i in range(2):
            event, control = [sample(decoded[u, start+i, j]) for u in (0, 1)]
            steps.append(dict(frame=start+i, age=i+1, event=event, control=control,
                              delta255=branch_values(event, control), diagnosis=diagnostics(event, control),
                              rgb8={name: pixels[name][:, i, idx].tolist() for name in scores}))
        rows.append(dict(x=x, y=y, start=start, index=idx, move={k: int(v[idx]) for k, v in scores.items()},
                         steps=steps))
    return dict(case=CASES[net], trace=P.digest(tmp/(net+".bin")), equal_bytes=size, n=len(xyz),
                scene_sha256=sha256(raw).hexdigest(), records=rows, summary=by_age(rows))


def summarize(source, capture, tmp, info, data, selection):
    P.require((tmp/"surface.cpp").read_text() == host((capture/"surface.cpp").read_text()), "host")
    P.require((tmp/"wire/v.comp").read_text() == shader((source/"v.comp").read_text(), points(data, selection)),
              "shader")
    cases = {}
    offset = 0
    for net in CASES:
        cases[net] = case_result(tmp, info, net, data[net], selection[net], offset)
        offset += len(selection[net])
    pins = {k: P.digest(tmp/k) for k in ("surface.cpp", "wire/v.comp", "wire/renodx_il_sade.spv",
                                         "wire/renodx_il_sade_ga.spv")}
    pins.update({name: P.digest(HERE/name) for name in ("probe26.py", "blind26.py", "wireprobe26.py")})
    pins["v.comp"] = P.digest(source/"v.comp")
    pins["capture"] = P.digest(P.CAPTURE)
    return dict(pins=pins, frames=96, device=info["device"], fields=list(FIELD), cases=cases)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--capture", type=Path, default=Path("/workspace/scratch/blind26a"))
    p.add_argument("--source", type=Path, default=Path("/workspace/scratch/fix26/echo"))
    p.add_argument("--out", type=Path)
    p.add_argument("--reuse", type=Path)
    args = p.parse_args()
    src, capture = args.source.resolve(), args.capture.resolve()
    info, data = bank(src, capture)
    selection = selected(data)
    tmp = args.reuse or Path(tempfile.mkdtemp(prefix="probe26_wire_", dir="/workspace/scratch"))
    print(tmp, flush=True)
    if not args.reuse:
        compile_stage(src, capture, tmp, points(data, selection))
        capture_both(src, capture, tmp)
    result = summarize(src, capture, tmp, info, data, selection)
    if args.out:
        with args.out.open("x") as f:
            json.dump(result, f, separators=(",", ":"), allow_nan=False)
            f.write("\n")
    else:
        P.require(result == json.loads(PIN.read_text()), "kayıt")
    print("Doğrulandı", sum(case["equal_bytes"] for case in result["cases"].values()), "bayt")


if __name__ == "__main__":
    main()
