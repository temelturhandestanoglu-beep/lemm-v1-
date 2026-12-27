"""Harbor shade/fps24. Yalnız Keel38'in gösterim içini iki ağda ölç."""
import argparse
from hashlib import sha256
import json
import os
from pathlib import Path
import shutil
import tempfile

import numpy as np

import brakecheck34 as b
import probe26 as p

D, H, B, R, require = b.D, b.H, b.B, b.H.R, b.require
CASE = "shade/fps24"
NETS = ("base", "alt")
TIMES = (2, 3, 4, 5, 6)
SIDES = ("event", "control")
ROOT = Path("/workspace/scratch")
TEMP = ROOT/"brakeprobe40"
CAP = ROOT/"harbor36a/run"
SRC = ROOT/"keel38/keel38"
OUT = D/"evidence/brakeprobe40.json"
START, WIDTH, ITEMS = 8, 360, 45
FILES = ("lab.inc", "stage.inc", "reversal.inc", "fast217_fixture.inc")
PINS = {
    "brakephase31.py": "d508709e363bd14c10e8ae7a7c203039f1d5f8a7c3fd1c4ef4af1fac522051cd",
    "harbor28.py": "414b38be0aa8fdba868ca20757260cd97d3274953e4ddda976c9e7fd92cb01bb",
    "evidence/harbor38a_record.json": "dfc128f0be19878029bbc21c6542809b408c0bd89f4dcb36b246f901a490a833",
    "evidence/harbor38a_score.json": "0eb1729e95a35d6e616395334cfcaf8b3460c5d6ccf8fc0a29b513765881716f",
    "probe26.py": "1da0fb8ac9d6c7ce2ab4507b03502b74ad5dca056a7cca6fc7fca4f30fcdc139",
    "brakecheck34.py": "87a0e5a10bb15127fb6b452046a5739da3a4ddb32382cf2c3556155e66fe93be",
    "evidence/drift38a_methods.json": "fc308d344ab563824ed0614fef9e52e22eeb20d847b901a0cbf713166b827299",
    "evidence/ballast37brake.json": "688f49fa557db761d044752649391400a8c0c811df3221d48411caa381f4b4c3",
    "evidence/harbor35a_record.json": "234d70438319eb651e9572ce175c405a667cf0bb86221b9e9f47424c49343c4a",
    "evidence/harbor35a_score.json": "14cc6dae313e038a85ad481d765cff3e394ffd2d2c40800b51505420f147df31",
    "evidence/harbor36a_record.json": "0983fadc4d73001037dfa64a2ca8b833fe35b9708137a89b3ee0b1b067953fde",
    "evidence/harbor36a_score.json": "13d7fbaf8b7388cf958c30bc784db90c7a5d2982d53234ea1b7bc5701648f67e",
}
SPV = ("renodx_il_sade.spv", "renodx_il_sade_ga.spv")


def record(tag, name, prior):
    group = "harbor"+tag
    root = ROOT/group/"run"
    meta = R.read(root/"record.json")
    score, info = b.check_score(tag, root, prior)
    require(info["record"] == R.digest(b.E/(group+"_record.json")) and name in info["live"], tag)
    for file in ("surface.cpp", *FILES, "input.json", "base.spv", "alt.spv"):
        R.verify(root/file, meta["generated"][file])
        R.verify(CAP/file, meta["generated"][file])
    data = {}
    for net in NETS:
        row = score["records"][net+"/"+CASE]
        blocks = dict(B.blocks(root/(net+".bin"), info["live"]))[CASE]
        all_methods = dict(zip(info["live"], blocks, strict=True))
        for key in ("V3", name):
            require(b.digest(all_methods[key]) == row["sha"][key] == meta["files"][net]["cases"][CASE][key],
                    tag+" "+net+" "+key)
            b.validate_counts(all_methods[key], all_methods["V3"], row, key)
        data[net] = all_methods["V3"], all_methods[name]
    return data, meta, info


def screen(x, t):
    return int(B.screen_x("fps24", int(x), t))


def decide(g, data):
    """İki eski sabit merkez, iki ağın uçları ve bir sıçramasız örnek. Eşitlikte ilk y,x."""
    x, y, start = g["xyz"].T
    dark = g["brake"] & g["dark"] & g["same"]
    first = (start == 3) & dark[0]
    both = first.copy()
    chosen, stats = {}, {}

    def add(label, mask, metric):
        require(mask.any(), label)
        i = int(np.where(mask, metric, -1_000_000).argmax())
        require(i not in chosen and first[i], label+" örnek")
        chosen[i] = label

    for pos in ((68, 107), (69, 108)):
        add("prior_"+str(pos[0]), (x == pos[0]) & (y == pos[1]), start)
    for net in NETS:
        v, s = map(b.signals, data[net])
        stable = dark & (v["colour"][0] == 0)
        jump = stable & (s["colour"][0] > 1)
        hit = first & jump[0]
        both &= stable[0] & ~hit
        clean = s["colour"][1, 0] > 1
        delta = s["energy"][0]-v["energy"][0]
        stats[net] = dict(n=int(first.sum()), stable=int((stable[0] & first).sum()), jumps=int(hit.sum()),
                          also_clean=int((hit & clean).sum()), dark_jumps=int(jump.sum()),
                          frames34=int((jump & (g["t"] == 3)).sum()))
        add(net+"_peak", hit, s["colour"][0, 0])
        add(net+"_loss", hit, delta)
        add(net+"_clean" if net == "base" else net+"_event_only", hit & (clean if net == "base" else ~clean),
            s["colour"][0, 0])
    no_jump = first.copy()
    for net in NETS:
        no_jump &= b.signals(data[net][1])["colour"][0, 0] <= 1
    add("no_jump", both if both.any() else no_jump, start)
    return [dict(x=int(x[i]), y=int(y[i]), index=i, reason=r) for i, r in chosen.items()], stats


def bank():
    for file, pin in {**b.prior.SOURCE, **PINS}.items():
        R.verify(D/file, pin)
    prior = R.read(b.E/"harbor28_score.json")
    a, _, h35 = record("35a", "mast", prior)
    data, meta, h36 = record("36a", "spar", prior)
    for net in NETS:
        require(all(np.array_equal(v, w) for v, w in zip(a[net], data[net], strict=True)), net+" Mast / Spar")
    spec = R.read(H.INPUT)["cases"][CASE]
    g = b.geometry(CASE, spec)
    points, stats = decide(g, data)
    ref = R.read(b.E/"ballast37brake.json")
    for net in NETS:
        require(stats[net]["dark_jumps"] == ref["records"][net+"/"+CASE]["groups"]["dark_same"]["spar"]["scene_jump"],
                "sabit renk sayımı")
    loc = sorted({(screen(pt["x"], t), pt["y"]) for pt in points for t in TIMES})
    require(START+(len(loc)+1)//2 <= min(g["xyz"][:, 1]), "iz şeridi")
    method, = [m for m in R.read(b.E/"drift38a_methods.json") if m["name"] == "keel38"]
    require(Path(method["source"]) == SRC/"v.comp" and Path(method["directory"]) == SRC, "Keel38")
    R.verify(SRC/"v.comp", method["source_sha256"])
    support = {}
    for path in SRC.glob("*.spv"):
        name = path.name
        pin = method["spv_sha256"][name] if name in SPV else meta["generated"]["methods/spar/"+name]
        R.verify(path, pin)
        support[name] = pin
    require(set(SPV) <= set(support), "SPV")
    return dict(points=points, stats=stats, loc=loc, prior=prior, meta=meta, pins={"35a": h35, "36a": h36},
                data=data, method=method, support=support, spec=spec, g=g)


def host(points, rows):
    code = (CAP/"surface.cpp").read_text()
    a, z = code.split("int main(", 1)
    z = p.once(z, "for(int s=0;s<2;s++)for(int e=0;e<2;e++)", "for(int s=1;s<2;s++)for(int e=0;e<1;e++)")
    z = p.once(z, "frames==224*count", "count==1 && frames==56*count")
    z = p.once(z, "frames 4 scenes 0 locked", "frames 1 scene 0 locked")
    indexes = ",".join(str(pt["y"]*B.W+pt["x"]) for pt in points)
    token = "savePair(out,mask,a,b);"
    z = p.once(z, token, token+f"""
            for(const Played* p:{{&a,&b}})for(int t=2;t<=6;t++){{
                for(int pos:{{{indexes}}})out.write((const char*)&p->rgb[t][3*pos],3);
                for(int y={START};y<{START+rows};y++)for(int x=0;x<{WIDTH};x++)
                    out.write((const char*)&p->rgb[t][3*(y*W+x+camera28(t))],3);
            }}""")
    return a+"int main("+z


# 45 vec3 sözcüğü, sözcük başına dört RGB8 merkezi. Sıfırla doldurulanlar yol dışı.
SCALAR = {
    "marker": "123.25", "slot": "float(pc.slot)", "strength_delta": "pc.strength_delta",
    "ip_x": "float(ip.x)", "ip_y": "float(ip.y)", "line": "float(g_line)",
    "goT": "float(goT)", "edge": "float(edge29)", "flat": "float(flatR26)",
    "reuse": "float(reuse27)", "paired": "float(paired28)", "crest": "float(crest26)",
    "v4_valid": "float(v4_valid)", "v4_change": "v4_change", "v4_gap": "v4_gap",
    "g_new": "g_new", "g_late": "g_late", "g_used": "g_used",
    "g_here": "g_here", "trust": "now40.a", "age": "own40.a",
    "move_x": "g_moves.x", "move_y": "g_moves.y", "speed": "length(g_moves*pc.mscale)",
    "t": "t40", "one": "one40", "open": "open40",
    "wall": "wall40", "corrected": "correct40", "unknown": "unknown40",
    "g_new_before": "early40", "trustT": "trust40", "known": "known40",
    "rhoC": "rho40", "wR": "w40", "depth_guide": "float((pc.flags & 2147483648u)!=0u)",
}
VECTOR = {
    "x": "b.rgb", "raw": "a.rgb", "input": "pc.slot==0u?clamp(b.rgb,0.,1.):g_into",
    "now_at": "now40.rgb", "own_at": "own40.rgb", "seen_at": "seen40", "stored": "stored40",
    "fresh": "fresh", "g_fill": "g_fill", "g_first": "g_first", "g_both": "g_both",
    "g_shown0": "g_shown[0]", "g_shown1": "g_shown[1]", "shown0": "shown[0]", "shown1": "shown[1]",
    "mix_own": "beforeOwn40", "mix_other": "beforeOther40", "wall_own": "ownWall40", "wall_its": "its40",
    "wallP": "wallP40", "wallQ": "wallQ40", "first": "first", "o": "after40", "output": "o",
    "before_output": "v4_picture(b.rgb,g_first,g_both)", "correction_f": "cF40", "correction_r": "cR40",
    "wall_f": "f40", "wall_o": "o40", "mask36": "m40", "flag33": "flag40",
    "move_pixels": "vec3(g_moves*pc.mscale,0.)", "gain29": "gain29",
}


def shader(loc):
    code = (SRC/"v.comp").read_text()
    anchor = "void display(uvec2 px) {"
    before, body = code.split(anchor)
    body = p.once(body, "bool crest26=false;", """
        float t40=0.,one40=0.,open40=0.,wall40=0.,correct40=0.,unknown40=0.,known40=0.;
        float trust40=0.,rho40=0.,w40=0.;
        vec3 beforeOwn40=vec3(0.),beforeOther40=vec3(0.),ownWall40=vec3(0.),its40=vec3(0.);
        vec3 cF40=vec3(0.),cR40=vec3(0.),f40=vec3(0.),o40=vec3(0.),m40=vec3(0.),flag40=vec3(0.);
        bool crest26=false;""")
    def after(token, addition):
        nonlocal body
        body = p.once(body, token, token+"\n"+addition+"\n")
    after("const vec3 fresh = g_fresh;", "float early40=g_new;")
    after("shown[0]=(paired28 && pc.slot==1u)?pairA28:dT;",
          "trust40=float(trustT);m40=vec3(mask36);flag40=vec3(flag33);")
    after("more = g_new * mix(0.25 * shown[1], pc.slot == 0u ? its : own, known);", """
            wall40=1.;t40=t;one40=wall.one;open40=open;unknown40=unknown;known40=known;
            beforeOwn40=fresh + (open * wall.pf) * to_f;
            beforeOther40=oth+(open*wall.pf*wall.s*(1.-g_used))*to_f+(open*wall.po*g_used)*to_o;
            ownWall40=own;its40=its;f40=wall.f;o40=wall.o;""")
    after("if (pc.n == 2u && pc.strength_delta != 0.0) {", "wallP40=first;wallQ40=o;")
    after("bool crest26=false;", "vec3 wallP40=vec3(0.),wallQ40=vec3(0.),after40=vec3(0.);")
    after("o=clamp(o+(freshR+otherR),0.,1.);",
          "correct40=1.;rho40=rhoC;w40=wR;cF40=freshR;cR40=otherR;")
    after("// V4_ROUTE", "after40=o;")
    require(len(SCALAR) % 3 == 0 and len(SCALAR)//3 + len(VECTOR) == ITEMS, "düzen")
    rows = (len(loc)+1)//2
    targets = "".join(f"if(all(equal(ip,ivec2({x},{y}))))pos40=ivec2({180*(j%2)},{START+j//2});\n"
                      for j, (x, y) in enumerate(loc))
    scalar = list(SCALAR.values())
    words = ["vec3("+",".join(scalar[i:i+3])+")" for i in range(0, len(scalar), 3)] + list(VECTOR.values())
    writes = "".join(f"emit40(pos40+ivec2({4*j},0),floatBitsToUint({v}));\n" for j, v in enumerate(words))
    emit = """
void emit40(ivec2 pos,uvec3 bits){
    for(int i=0;i<4;i++)imageStore(Answer,pos+ivec2(i,0),vec4(vec3((bits>>(8*i))&uvec3(255u))/255.,1.));
}
"""
    token = "imageStore(Answer, ip, vec4(clamp(o, 0.0, 1.0), a.a));"
    body = p.once(body, token, f"""
        if(!in_group() || ip.y<{START} || ip.y>={START+rows} || ip.x>={WIDTH}){{{token}}}
        if(in_group()){{
            ivec2 pos40=ivec2(-1); {targets}
            if(pos40.x>=0){{
                vec4 now40=now_at(g_place[0]),own40=own_at(g_place[0]);
                vec3 seen40,stored40;seen_at(g_place[0],seen40,stored40);
                {writes}
            }}
        }}""")
    return before+emit+anchor+body


def capture(tmp, bank):
    (tmp/"surface.cpp").write_text(host(bank["points"], (len(bank["loc"])+1)//2))
    for f in FILES:
        shutil.copyfile(CAP/f, tmp/f)
    work = tmp/"keel38"
    work.mkdir()
    for path in SRC.glob("*.spv"):
        shutil.copyfile(path, work/path.name)
    (work/"v.comp").write_text(shader(bank["loc"]))
    for name, opt in zip(SPV, ([], ["-DNR_STYLE_GRADE_CLOSED"])):
        p.invoke("glslangValidator", "-V", "--target-env", "vulkan1.3", "-DLEMMY_SADE", *opt,
                 "-I"+str(p.FAST), work/"v.comp", "-o", work/name)
        p.invoke("spirv-val", "--target-env", "vulkan1.3", work/name)
    p.invoke(os.environ.get("CXX", "g++"), "-std=c++20", "-O1", "-pthread", "-DSADE_LIGHT_AGES",
             "-I"+str(p.CORE), "-I"+str(tmp), "-Itests",
             "-I"+os.environ["LEMMYLEVNI_VULKAN_HEADERS"], tmp/"surface.cpp", p.CORE/"nr_renodx.cpp",
             "-l:libvulkan.so.1", "-o", tmp/"surface")
    require("ACHECK 4" in p.invoke(tmp/"surface", "--self-check"), "sahne")
    for net in NETS:
        print("Başlıyor", net, flush=True)
        log = p.invoke(tmp/"surface", CAP/(net+".spv"), work, tmp/(net+".bin"))
        (tmp/(net+".txt")).write_text(log)
        print(log.splitlines()[0], log.splitlines()[-1], flush=True)


def rgb8(v):
    """Yerel yarım saklama sıfıra doğru, sonra en yakın RGB8 kodu."""
    x = np.clip(np.array(v, dtype=np.float32), 0, 1)
    h = x.astype(np.float16)
    h = np.where(h > x, np.nextafter(h, np.float16(-np.inf)), h)
    return np.rint(h.astype(float)*255).astype(np.int32).tolist()


def unpack(blob, pair, points, loc):
    n, rows = len(points), (len(loc)+1)//2
    require(blob[:pair.nbytes] == pair.tobytes(), "38a RGB8 eşliği")
    v = np.frombuffer(blob, dtype=np.uint8, offset=pair.nbytes).reshape(2, len(TIMES), n+rows*WIDTH, 3)
    addr = v[:, :, n:].reshape(2, len(TIMES), rows*2, ITEMS, 4, 3)
    trace = addr.swapaxes(-1, -2).copy().view("<f4").reshape(2, len(TIMES), rows*2, -1)[:, :, :len(loc)]
    require(np.isfinite(trace).all() and (trace[..., 0] == 123.25).all(), "iz alanı")
    return v[:, :, :n], trace


def sample(vec, rgb, t, xy, planes):
    i = len(SCALAR)
    v = dict(zip(SCALAR, vec[:i].tolist(), strict=True))
    v.update(zip(VECTOR, vec[i:].reshape(-1, 3).tolist(), strict=True))
    for k in ("goT", "slot", "edge", "flat", "reuse", "paired", "crest", "v4_valid",
              "line", "wall", "corrected", "trustT", "depth_guide"):
        require(v[k] in (0., 1.), k)
        v[k] = int(v[k])
    sx, y = xy
    require(v.pop("marker") == 123.25 and (v.pop("ip_x"), v.pop("ip_y")) == xy and
            v["strength_delta"] == 1. and v["slot"] == t%2, "adres / yuva")
    v["g_moves"] = [v.pop("move_x"), v.pop("move_y")]
    v["move_pixels"] = v["move_pixels"][:2]
    v["g_into"] = v["input"] if v["slot"] else None
    v["rgb8"] = rgb.tolist()
    v["pre_rgb8"] = rgb8(v["before_output"])
    v["game_rgb8"] = planes[0][y, sx, :3].tolist()
    v["depth"] = float(planes[2][y, sx])
    require(rgb8(v["output"]) == v["rgb8"] and rgb8(v["x"]) == v["game_rgb8"], "RGB8 kodu")
    require(v["g_moves"] == planes[1][y, sx].tolist() and v["x"] == v["seen_at"], "hareket/girdi")
    require(v["age"] == v["g_here"] and v["g_shown"+str(v["slot"])] == v["fresh"], "yaş / taze")
    require(np.allclose(np.array(v["raw"])-v["input"], v["fresh"], atol=1e-7, rtol=1e-6),
            "taze farkı")
    require((not v["v4_valid"] or (v["trust"] >= .999 and v["g_used"] == 1. and v["v4_gap"] == 0.))
            and (not v["goT"] or (not v["v4_valid"] and v["g_new"] > 0 and v["v4_gap"] == 0.)),
            "geçerlilik ve taşıma")
    require(bool(v["wall"]) == (v["g_new"] > 0 and not v["goT"]), "duvar yolu")
    if v["wall"]:
        require(abs(v["t"]-v["g_new"]*v["one"]) <= 1e-7, "duvar çarpanı")
        for j, a, b0 in ((v["slot"], "mix_own", "wall_own"), (1-v["slot"], "mix_other", "wall_its")):
            estimate = (1-v["t"])*np.array(v[a])+v["t"]*np.array(v[b0])
            require(np.allclose(estimate, v["shown"+str(j)], atol=2e-7, rtol=2e-6), "duvar karışımı")
    else:
        for k in ("open", "t", "one", "unknown", "known", "mix_own", "mix_other", "wall_own",
                  "wall_its", "wall_f", "wall_o"):
            v[k] = None
    if not v["corrected"]:
        require(v["o"] == v["wallQ"] and v["first"] == v["wallP"], "artık düzeltme")
        for k in ("rhoC", "wR", "correction_f", "correction_r"):
            v[k] = None
    return v


def inputs(spec):
    frames = {}
    for side in SIDES:
        frames[side] = {}
        h = sha256()
        for t in range(B.LENGTH):
            planes = B.planes(CASE, t, side == "event")
            for a in planes:
                h.update(a)
            if t in TIMES:
                frames[side][t] = planes
        require(h.hexdigest() == spec["frames_sha256"][side], side)
    return frames


def transition(pair):
    a, b0 = np.asarray(pair, np.int32)
    de, dc = a[1]-a[0], b0[1]-b0[0]
    def colour(step):
        return (step[[0, 2]]-step[1]).tolist()
    return dict(scene=colour(de), clean=colour(dc), paired=colour(de-dc), energy=int((de-dc)@(de-dc)))


def inspect_net(tmp, bank, net, pair, frames):
    log = (tmp/(net+".txt")).read_text().splitlines()
    require(log[0] == bank["meta"]["device"] and "LLVM 20.1.2" in log[0]
            and log[-1] == "ADONE 56 frames 1 scene 0 locked" and
            not any("Validation Error" in a for a in log), "aygıt / kapsam")
    points, loc = bank["points"], bank["loc"]
    rgb, trace = unpack((tmp/(net+".bin")).read_bytes(), pair, points, loc)
    v3, spar = bank["data"][net]
    rows = []
    for j, point in enumerate(points):
        i = point["index"]
        timeline = []
        for k, t in enumerate(TIMES):
            xy = (screen(point["x"], t), point["y"])
            row = dict(frame=t, age=t-2 if t >= 3 else None, screen_x=xy[0])
            for no, side in enumerate(SIDES):
                z = sample(trace[no, k, loc.index(xy)], rgb[no, k, j], t, xy, frames[side][t])
                if t >= 3:
                    require(z["rgb8"] == pair[no, t-3, i].tolist(), "ham merkez")
                    z["V3"] = v3[no, t-3, i].tolist()
                    z["spar"] = spar[no, t-3, i].tolist()
                if t >= 4:
                    prev = timeline[-1][side]
                    z["prior_delta_codes"] = {
                        "stored_vs_previous_fresh": float(255*np.max(abs(np.array(z["stored"])-prev["fresh"]))),
                        "own_vs_previous_stored": float(255*np.max(abs(np.array(z["own_at"])-prev["stored"]))),
                        "own_vs_previous_fresh": float(255*np.max(abs(np.array(z["own_at"])-prev["fresh"])))}
                row[side] = z
            timeline.append(row)
        steps = {m: transition(a[:, :2, i]) for m, a in (("V3", v3), ("spar", spar), ("keel38", pair))}
        for frame in (3, 4):
            v = pair[:, :2, i].copy()
            for no, side in enumerate(SIDES):
                v[no, frame-3] = timeline[frame-2][side]["pre_rgb8"]
            steps["before_"+str(frame)] = transition(v)
        rows.append(dict(**point, steps34=steps, frames=timeline))
    return rows


def summary(tmp, bank):
    points, loc = bank["points"], bank["loc"]
    require((tmp/"surface.cpp").read_text() == host(points, (len(loc)+1)//2) and
            (tmp/"keel38/v.comp").read_text() == shader(loc), "tanı kaynakları")
    data, meta, tag = record("38a", "keel38", bank["prior"])
    method, = [m for m in meta["methods"] if m["name"] == "keel38"]
    require(method == bank["method"] and meta["device"] == bank["meta"]["device"], "38a yöntem")
    for f in FILES:
        R.verify(tmp/f, meta["generated"][f])
    for f, h in bank["support"].items():
        require(h == meta["generated"]["methods/keel38/"+f], "38a destek")
        if f not in SPV:
            R.verify(tmp/"keel38"/f, h)
    frames = inputs(bank["spec"])
    records, coverage = {}, {}
    g = bank["g"]
    dark = g["brake"] & g["dark"] & g["same"]
    for net in NETS:
        ref, keel = data[net]
        v, spar = bank["data"][net]
        require(np.array_equal(v, ref), "38a V3")
        records[net] = inspect_net(tmp, bank, net, keel, frames)
        stable = dark & (b.signals(ref)["colour"][0] == 0)
        mask = stable & (b.signals(spar)["colour"][0] > 1)
        match = stable & (b.signals(keel)["colour"][0] > 1)
        common = mask & match
        first = (np.arange(B.AGES-1)[:, None] == 0) & (g["t"] == 3)
        coverage[net] = dict(**bank["stats"][net], keel38=int(match.sum()), common=int(common.sum()),
                             common34=int((common & (g["t"] == 3)).sum()), common_first=int((common & first).sum()),
                             different_rgb=int(np.any(keel != spar, axis=-1).sum()),
                             sha256=b.digest(keel), spar_sha256=b.digest(spar), equal_bytes=keel.nbytes)
    artifacts = {str(path.relative_to(tmp)): R.digest(path) for path in sorted(tmp.rglob("*")) if path.is_file()}
    return dict(scope=CASE, strength=3., device=meta["device"], frames=112, times=TIMES, screens=loc,
                sources={**PINS, "brakeprobe40.py": R.digest(D/"brakeprobe40.py")},
                capture={**bank["pins"], "38a": tag}, target=method, artifacts=artifacts,
                coverage=coverage, records=records)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--reuse", type=Path)
    parser.add_argument("--out", type=Path)
    args = parser.parse_args()
    data = bank()
    tmp = args.reuse
    if tmp is None:
        TEMP.mkdir(exist_ok=True)
        tmp = Path(tempfile.mkdtemp(dir=TEMP))
        print(tmp, flush=True)
        capture(tmp, data)
    doc = summary(tmp, data)
    raw = (json.dumps(doc, ensure_ascii=False, allow_nan=False, separators=(",", ":"))+"\n").encode()
    if args.out:
        with args.out.open("xb") as f:
            f.write(raw)
    else:
        require(OUT.read_bytes() == raw, "kanıt eşliği")
    print(doc["coverage"], sha256(raw).hexdigest())


if __name__ == "__main__":
    main()
