"""3,00. Tek bir gölge akışındaki RGB8 sapmasını Shuttle gösteriminde izle."""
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

D = Path(__file__).resolve().parent
A = SimpleNamespace(**runpy.run_path(str(D/"dyeprobe29.py")))
L = SimpleNamespace(**runpy.run_path(str(D/"lantern27.py")))
P, require = A.P, A.require
TEMP = Path("/workspace/scratch/shadeprobe30")
CAP = Path("/workspace/scratch/fener28a/run")
SOURCE = A.SOURCE
OUT = D/"evidence/shadeprobe30.json"
NET, CASE = "alt", "shadow/fps30"
CENTER = (229, 146)
FRAMES = (6, 7, 8)
PINS = {
    "evidence/fener28a_score.json": "352a3dce983354a505f4f53fc638b92a9cc87525d0ab08dd4ace056322c6cd0a",
    "evidence/lantern27_input.json": "071db0e8874ae64ba97d98783676c0b1f6be530647e6d79f646bc42989cd0aee",
    "lantern27.py": "05a548c0d3ad52fec610c0d4bc0c7eac2b50642f7cda8bb9d41286494ba181c1",
    "dyeprobe29.py": "67b48a4e608939591278338738399586f7069c2e31e6f69acbda59c4f1d84eaa",
    **{k: A.SOURCES[k] for k in ("probe26.py", "wireprobe26.py", "phaseveil.py", "blind26.py")},
}
START, ROWS = 8, 19
EXTRA = ("inputT", "normT", "obsT", "dT_raw", "dT", "src26", "gainL", "value26",
         "nextT_raw", "nextT", "pairA28", "pairB28", "v4_before", "twiceP", "twiceQ",
         "v4_twice", "v4_raw", "v4_first", "p_prior", "q_prior", "guardP", "guardQ", "guard",
         "guard_first", "guard_second", "guard_mask", "available")


def bank():
    for k, h in PINS.items():
        require(P.digest(D/k) == h, k)
    score = json.loads((D/"evidence/fener28a_score.json").read_text())
    rec = json.loads((CAP/"record.json").read_text())
    require(score["record_sha256"] == P.digest(CAP/"record.json")
            and P.digest(CAP/"score.json") == PINS["evidence/fener28a_score.json"]
            and score["files"] == rec["files"] and score["strength"] == 3., "izler")
    for k, h in rec["generated"].items():
        if k.startswith("methods/shuttle/"):
            require(P.digest(SOURCE/Path(k).name) == h, k)
        elif "/" not in k:
            require(P.digest(CAP/k) == h, k)
    file = CAP/"alt.bin"
    require(rec["files"][NET]["trace"] == P.digest(file), "ham kayıt")
    raw = dict(zip(score["live"], dict(L.blocks(file, score["live"]))[CASE], strict=True))
    row = score["records"][NET+"/"+CASE]
    for k, array in raw.items():
        require(sha256(array).hexdigest() == row["sha"][k] == rec["files"][NET]["cases"][CASE][k], k)
    peak = row["peaks"]["shuttle"]["worst_step"]["pixel"]
    require((peak["x"], peak["y"], peak["frame"], peak["age"]) == (*CENTER, 8, 3)
            and (peak["scores"]["shuttle"], peak["scores"]["V3"]) == (1522, 33), "tepe")
    spec = json.loads(L.RECORD.read_text())["cases"][CASE]
    xyz = L.coordinates(CASE)
    require(sha256(xyz).hexdigest() == spec["address_sha256"] and xyz[:, 1].min() >= START+2*ROWS, "adres")
    inputs = {}
    for key, event in (("event", True), ("control", False)):
        h = sha256()
        rgb = []
        for frame in range(L.LENGTH):
            planes = L.planes(CASE, frame, event)
            for plane in planes:
                h.update(plane)
            rgb.append(planes[0][..., :3])
        require(h.hexdigest() == spec["frames_sha256"][key], key)
        inputs[key] = np.stack(rgb)
    return rec, xyz, raw, inputs


def choose(xyz, raw):
    x, y = CENTER
    points = [CENTER]
    points += [(x+i, y+j) for j in range(-2, 3) for i in range(-2, 3) if i or j]
    points += [(x+i, y+j) for i in (-4, 4) for j in (-4, 4)]
    points += [(x+i, y+j) for i, j in ((-9, 0), (0, -9), (9, 0), (0, 9))]
    signal, clean = raw["shuttle"].astype(np.int32)
    losses = np.square(np.diff(signal-clean, axis=0)[1]).sum(-1)
    for i in np.argsort(-losses, kind="stable"):
        a, b, start = xyz[i].tolist()
        if start == 6 and (a, b) not in points:
            points.append((a, b))
        if len(points) == 3*ROWS:
            break
    require(len(points) == 3*ROWS, "nokta sayısı")
    return points


def host(text):
    before, main = text.split("int main(", 1)
    main = P.once(main, "for(int s=0;s<2;s++)for(int e=0;e<2;e++)", "for(int s=1;s<2;s++)for(int e=0;e<1;e++)")
    pin = "savePair(out,mask,a,b);"
    main = P.once(main, pin, pin+f"""
            if(id==1)for(const Played* p:{{&a,&b}})for(int t=0;t<int(Length);t++)
                for(int y={START};y<{START+2*ROWS};y++)for(int x=0;x<360;x++)
                    out.write((const char*)&p->rgb[t][3*(y*W+x)],3);""")
    main = P.once(main, "frames==160*count", "count==2 && frames==40*count")
    return before+"int main("+P.once(main, "frames 4 scenes 0 locked", "frames 1 scene 0 locked")


def shader(src, points):
    body = A.bind(A.shader, START=START, ROWS=ROWS)(src, np.asarray([(x,y,6) for x,y in points]))
    body = P.once(body, f"ip.y>={START+ROWS} || ip.x>=360", f"ip.y>={START+2*ROWS} || ip.x>=360")
    preamble = "".join(f"vec3 shade_{k}=vec3(0.);" for k in EXTRA)
    def mark(anchor, code):
        nonlocal body
        body = P.once(body, anchor, anchor+"\n"+code+"\n")
    mark("vec3 p_after=vec3(0.);", preamble)
    mark("trustT=pc.slot==1u && now_at(g_place[0]).a>=.999;", "shade_dT_raw=dT;")
    mark("shown[0]=(paired28 && pc.slot==1u)?pairA28:dT;",
         "".join(f"shade_{k}={k};" for k in EXTRA[:3]+EXTRA[4:8]+EXTRA[10:12]))
    mark("precise vec3 nextT=carry26(src26,first,value26,gainL*(first*(1.-first)+floorT));",
         "shade_nextT_raw=nextT;")
    mark("shown[1]=nextT;", "shade_nextT=nextT;")
    mark("if(closestL<2.){", "shade_available=vec3(1.);")
    # Aşağıdaki yerel karşı hesaplar Answer'daki asıl çıktıya veya geçmişe dönmez.
    extra = """
            shade_v4_before=v4_picture(b.rgb,g_first,g_both);
            shade_twiceP=clamp(post(0u,b.rgb,b.rgb+g_fresh),0.,1.);
            shade_twiceQ=clamp(post(1u,shade_twiceP,shade_twiceP+g_fresh),0.,1.);
            shade_v4_twice=v4_picture(b.rgb,shade_twiceP,shade_twiceQ);
            shade_v4_raw=v4_picture(b.rgb,p_wallP,p_wallQ);
            shade_v4_first=v4_picture(b.rgb,first,first);
            shade_p_prior=clamp(post(0u,b.rgb,b.rgb+shade_dT_raw),0.,1.);
            shade_q_prior=clamp(post(1u,shade_p_prior,shade_p_prior+g_fresh),0.,1.);
            shade_guardP=first;shade_guardQ=p_after;shade_guard=o;
            shade_guard_first=o;shade_guard_second=o;
            if(goT && pc.slot==1u && flatR26 && !probeTrust && !paired28 && !probeAccepted){
                bvec3 atLimit=equal(shade_inputT*(1.-shade_inputT),vec3(0.));
                shade_guard_mask=vec3(atLimit);
                vec3 d=mix(shown[0],g_fresh,atLimit);
                shade_guardP=clamp(post(0u,b.rgb,b.rgb+d),0.,1.);
                precise vec3 second=carry26(shade_src26,shade_guardP,shade_value26,
                    shade_gainL*(shade_guardP*(1.-shade_guardP)+1./(255.*255.)));
                vec3 qa=clamp(post(1u,shade_guardP,shade_guardP+second),0.,1.);
                vec3 qb=clamp(post(1u,first,first+mix(shown[1],g_fresh,atLimit)),0.,1.);
                shade_guard_first=v4_picture(b.rgb,shade_guardP,qa);
                shade_guard_second=v4_picture(b.rgb,first,qb);
                shade_guardQ=clamp(post(1u,shade_guardP,shade_guardP+mix(second,g_fresh,atLimit)),0.,1.);
                shade_guard=v4_picture(b.rgb,shade_guardP,shade_guardQ);
            }
"""
    extra += "".join(f"probe_three(address+ivec2({4*j},{ROWS}),floatBitsToUint(shade_{k}));\n"
                     for j, k in enumerate(EXTRA))
    extra += "".join(f"probe_three(address+ivec2({4*j},{ROWS}),uvec3(0u));\n" for j in range(len(EXTRA), 30))
    mark("if(address.x>=0){", extra)
    return body


def capture(tmp, points):
    (tmp/"surface.cpp").write_text(host((CAP/"surface.cpp").read_text()))
    for k in ("stage.inc", "lab.inc", "reversal.inc", "fast217_fixture.inc"):
        shutil.copyfile(CAP/k, tmp/k)
    d = tmp/"shade"
    d.mkdir()
    for spv in SOURCE.glob("*.spv"):
        shutil.copyfile(spv, d/spv.name)
    (d/"v.comp").write_text(shader((SOURCE/"v.comp").read_text(), points))
    for suffix, flags in (("", []), ("_ga", ["-DNR_STYLE_GRADE_CLOSED"])):
        target = d/("renodx_il_sade"+suffix+".spv")
        P.invoke("glslangValidator", "-V", "--target-env", "vulkan1.3", "-DLEMMY_SADE", *flags,
                 "-I"+str(P.FAST), d/"v.comp", "-o", target)
        P.invoke("spirv-val", "--target-env", "vulkan1.3", target)
    P.invoke(os.environ.get("CXX", "g++"), "-std=c++20", "-O1", "-pthread", "-DSADE_LIGHT_AGES",
             "-I"+str(P.CORE), "-I"+str(tmp), "-Itests",
             "-I"+os.environ.get("LEMMYLEVNI_VULKAN_HEADERS", "/usr/include"),
             tmp/"surface.cpp", P.CORE/"nr_renodx.cpp", "-l:libvulkan.so.1", "-o", tmp/"surface")
    require("ACHECK 4" in P.invoke(tmp/"surface", "--self-check"), "sahne")
    log = P.invoke(tmp/"surface", CAP/"alt.spv", SOURCE, d, tmp/"alt.bin")
    (tmp/"alt.txt").write_text(log)
    print(log.splitlines()[0], log.splitlines()[-1], flush=True)


def decode(blob):
    data = np.frombuffer(blob, np.uint8).reshape(2, L.LENGTH, 2, 3*ROWS, 30, 4, 3)
    p = data.swapaxes(-1, -2).copy().view("<f4").reshape(2, L.LENGTH, 2, 3*ROWS, 90)
    require(np.isfinite(p[:, 1:]).all() and (p[:, 1:, 0, :, 0] == 123.25).all(), "iz alanı")
    require(not p[:, 1:, 1, :, 3*len(EXTRA):].any(), "şerit sonu")
    return p


def sample(value, additional, rgb, frame):
    v = A.sample(value, rgb, frame)
    vectors = additional.reshape(30, 3)[:len(EXTRA)]
    extra = dict(zip(EXTRA, vectors.tolist(), strict=True))
    v["available"] = int(extra.pop("available")[0])
    v["guard_mask"] = list(map(int, extra.pop("guard_mask")))
    if not v["goT"]:
        for k in EXTRA[:12]+("p_prior", "q_prior"):
            extra[k] = None
    else:
        require(extra["inputT"] == v["input"] and extra["obsT"] == v["g_fresh"], "ağ girdisi")
        require(extra["nextT"] == v["shown1"], "ikinci katkı")
        if not v["paired"]:
            require(extra["dT"] == v["shown0"], "ilk katkı")
    v.update(extra)
    if not any(v["guard_mask"]):
        require(np.allclose(v["guard"], v["output"], atol=2e-7, rtol=0), "etkisiz koşul")
    if v["corrected"] == 0:
        require(np.allclose(v["v4_raw"], v["output"], atol=2e-7, rtol=0), "gösterim")
    return v


def carry_check(v):
    """İki işlemde gözlenen taşıma ile doğrudan merkez gözleminin cebirsel eşliği."""
    if not (v["goT"] and v["slot"] and v["flat"] and not v["trust"]
            and not v["accepted"] and not v["paired"]):
        return
    x, i, f, p = [np.asarray(v[k]) for k in ("x", "inputT", "obsT", "first")]
    def norm(u):
        return u*(1-u)+1/255**2
    def moved(z):
        return f if np.any(abs(f) > norm(i)) else f*norm(z)/norm(i)
    for k, expected in (("normT", norm(i)), ("gainL", f/norm(i)), ("dT", moved(x)),
                        ("nextT", moved(p))):
        require(np.allclose(v[k], expected, atol=1.e-7, rtol=2.e-6), k)
    require(v["guard_mask"] == ((i == 0) | (i == 1)).astype(int).tolist(), "uçlar")


def measure(pair):
    a, b = np.asarray(pair, dtype=np.int32)
    residual = a-b
    step = np.diff(residual, axis=0)
    chroma = residual[:, (0, 2)]-residual[:, 1:2]
    return dict(event=a.tolist(), control=b.tolist(), residual=residual.tolist(),
                delta=step.tolist(), movement=np.sum(step*step, 1).tolist(),
                chroma=np.sum(chroma*chroma, 1).tolist())


def scene_totals(xyz, raw):
    result = {}
    ends = xyz[:, 2][None]+np.arange(1, 6)[:, None]
    for name in ("V3", "shuttle"):
        move = P.movement(raw[name])
        stages = {}
        for t in (7, 8):
            p = move[ends == t]
            stages[str(t)] = dict(count=len(p), sum=int(p.sum()), maximum=int(p.max()),
                                  four_largest=np.sort(p)[-4:][::-1].tolist())
        result[name] = dict(total=int(move.sum()), frames=stages)
    return result


def records(decoded, xyz, raw, inputs, points):
    coords = {(int(x), int(y)): (i, int(t)) for i, (x, y, t) in enumerate(xyz)}
    out = []
    for j, (x, y) in enumerate(points):
        idx, start = coords[x, y]
        require(start == 6, "açılma")
        frames = []
        for frame in FRAMES:
            data = {}
            for n, k in enumerate(("event", "control")):
                result = sample(decoded[n, frame, 0, j], decoded[n, frame, 1, j],
                                raw["shuttle"][n, frame-start, idx].tolist(), frame)
                carry_check(result)
                require(A.as_rgb8(result["x"]) == inputs[k][frame, y, x].tolist(), "kaynak")
                data[k] = result
            require(data["event"]["x"] == data["control"]["x"], "eş giriş")
            frames.append(dict(frame=frame, rgb=inputs["event"][frame, y, x].tolist(), **data))
        methods = {key: measure(raw[key][:, :3, idx]) for key in ("V3", "shuttle")}
        def replay(key):
            return measure([[A.as_rgb8(frame[u][key]) for frame in frames] for u in ("event", "control")])
        probes = {key: replay(key) for key in ("guard_first", "guard_second", "guard")}
        both = np.array([[frame[u]["rgb8"] for frame in frames] for u in ("event", "control")])
        both[:, 1] = [A.as_rgb8(frames[1][u]["v4_twice"]) for u in ("event", "control")]
        probes["twice_middle_only"] = measure(both)
        out.append(dict(index=idx, x=x, y=y, frames=frames, counts=methods, diagnostics=probes))
    return out


def summarize(tmp, rec, xyz, raw, inputs, points):
    require((tmp/"surface.cpp").read_text() == host((CAP/"surface.cpp").read_text()), "host")
    require((tmp/"shade/v.comp").read_text() == shader((SOURCE/"v.comp").read_text(), points), "kaynak")
    rebuilt = ("renodx_il_sade.spv", "renodx_il_sade_ga.spv")
    for k, h in rec["generated"].items():
        if k.endswith(".inc"):
            require(P.digest(tmp/k) == h, k)
        if k.startswith("methods/shuttle/") and k.endswith(".spv") and Path(k).name not in rebuilt:
            require(P.digest(tmp/"shade"/Path(k).name) == h, k)
    pins = {k: P.digest(tmp/k) for k in ("surface.cpp", "shade/v.comp", *("shade/"+k for k in rebuilt))}
    pins.update(PINS)
    pins.update({"v.comp": P.digest(SOURCE/"v.comp"), "shadeprobe30.py": P.digest(Path(__file__)),
                 "capture": P.digest(CAP/"record.json")})
    log = (tmp/"alt.txt").read_text().splitlines()
    require(log[0] == rec["device"] and "LLVM 20.1.2" in log[0]
            and log[-1] == "ADONE 80 frames 1 scene 0 locked" and
            all("Validation Error" not in line for line in log), "aygıt")
    blob = (tmp/"alt.bin").read_bytes()
    orig = raw["shuttle"].tobytes()
    z = len(orig)
    require(blob[:z] == orig == blob[z:2*z], "özgün / izlemeli / kayıt")
    values = decode(blob[2*z:])
    rows = records(values, xyz, raw, inputs, points)
    center = rows[0]["counts"]
    require(center["shuttle"]["movement"] == [1521, 1522] and center["V3"]["movement"] == [25, 33], "tepe")
    require(center["shuttle"]["chroma"][1] == 1445 and center["V3"]["chroma"][1] == 17, "renk")
    return dict(pins=pins, case=CASE, net=NET, device=rec["device"], strength=3., frames=80,
                trace=sha256(blob).hexdigest(), captured=sha256(orig).hexdigest(), equal_bytes=z,
                summary=scene_totals(xyz, raw), records=rows)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--reuse", type=Path)
    parser.add_argument("--out", type=Path)
    args = parser.parse_args()
    rec, xyz, raw, inputs = bank()
    points = choose(xyz, raw)
    if args.reuse:
        tmp = args.reuse
    else:
        TEMP.mkdir(exist_ok=True)
        tmp = Path(tempfile.mkdtemp(dir=TEMP))
        print(tmp, flush=True)
        capture(tmp, points)
    report = summarize(tmp, rec, xyz, raw, inputs, points)
    if args.out:
        with args.out.open("x") as file:
            json.dump(report, file, separators=(",", ":"), allow_nan=False)
            file.write("\n")
    else:
        require(json.loads(OUT.read_text()) == report, "kanıt kaydı")
    print("Özgün ve izlemeli çekim eşleşti", report["equal_bytes"], "bayt")


if __name__ == "__main__":
    main()
