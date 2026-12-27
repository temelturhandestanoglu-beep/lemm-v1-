"""Tanı için Echo gösterim ara değerlerini yalnız Answer'ın puanlanmayan şeridinden oku."""
import argparse
from hashlib import sha256
import json
import os
from pathlib import Path
import runpy
import shutil
import subprocess
import tempfile

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
CORE = ROOT/"third_party/mochizuki/windows/src/core"
FAST = ROOT/"third_party/mochizuki/windows/shaders/renodx-fast"
CAPTURE = HERE/"evidence/blind26_capture.json"
CAPTURE_SHA = "886a106c6409e3dbd30c5f4b4559300ea39a1f240b7385447372e08278718b48"
RECORD = HERE/"evidence/probe26.json"
CASE = "cool_near/clear"
MAIN = (193, 112)
EXTRA = (244, 81)
CHANNELS = ("r", "g", "b")
TOP = 8
ROW = 8
WIDTH = 128
N = 8486
SCALARS = ("marker", "goT", "slot", "trustT", "candidate", "accepted", "floorT", "v4_valid",
           "v4_gap", "g_new", "raw_confidence", "closest", "pred_error")
VECTORS = ("raw", "observed", "input", "xT", "obsT", "inputT", "normT", "d_initial", "dT",
           "gainL", "first", "nextT", "second", "output", "neighbourGain", "predicted")
FIELDS = SCALARS + tuple(v+"."+k for v in VECTORS for k in CHANNELS)


def require(ok, msg):
    if not ok:
        raise ValueError(msg)


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def once(text, anchor, after):
    require(text.count(anchor) == 1, "tek eşleşme gerekli " + anchor)
    return text.replace(anchor, after)


def inputs(source, capture):
    require(digest(CAPTURE) == CAPTURE_SHA, "sabit kayıt")
    info = json.loads(CAPTURE.read_text())
    require(digest(capture/"alt.bin") == info["files"]["alt"]["trace"], "ham iz")
    for key, pin in info["generated"].items():
        if key.startswith("methods/echo/"):
            require(digest(source/Path(key).name) == pin, key)
        elif "/" not in key:
            require(digest(capture/key) == pin, key)
    scene = runpy.run_path(str(HERE/"blind26.py"))
    xyz = scene["coordinates"](CASE)
    require(xyz.shape == (N, 3) and xyz[:, 1].min() > ROW + TOP, "ayrılmış şerit")
    names = [m["name"] for m in info["methods"]]
    blocks = dict(scene["blocks"](capture/"alt.bin", names))[CASE]
    pixels = dict(zip(names, blocks, strict=True))
    for name, raw in pixels.items():
        require(sha256(raw).hexdigest() == info["files"]["alt"]["cases"][CASE][name], name)
    return info, xyz, pixels


def movement(pair):
    e = pair[0].astype(np.int32)-pair[1]
    return (np.diff(e, axis=0)**2).sum(2)


def selection(xyz, pixels):
    delta = movement(pixels["echo"])-movement(pixels["V3"])
    ids = np.argsort(-delta.max(0), kind="stable")[:TOP].tolist()
    extra, = np.flatnonzero((xyz[:, :2] == EXTRA).all(1))
    ids.append(int(extra))
    require(tuple(xyz[ids[0]]) == (*MAIN, 5) and len(set(ids)) == len(ids), "tepe / bölge")
    return ids


def host(text):
    """Yalnız döngü kapsamı ve örnek çıkışı değişir. 12 kare korunur."""
    first = text.index("int main(")
    a, b = text[:first], text[first:]
    b = once(b, "for(int s=0;s<2;s++)for(int e=0;e<4;e++)", "for(int s=1;s<2;s++)for(int e=0;e<1;e++)")
    anchor = "savePair(out,mask,a,b);"
    # RGB8 olarak hostun görüntü belleğinden. Çiftlerin iki görüntüsünde de aynı adresler.
    b = once(b, anchor, anchor + f"""
            if(id==1) for(const Played* p:{{&a,&b}}) for(int t=0;t<int(Length);++t)
                for(int y={ROW};y<{ROW+TOP+1};++y) for(int x=0;x<{WIDTH};++x)
                    out.write((const char*)&p->rgb[t][3*(y*W+x)],3);""")
    b = once(b, "frames==192*count", "count==2 && frames==24*count")
    b = once(b, " frames 8 scenes 0 locked", " frames 1 scene 0 locked")
    return a+b


def shader(text, locations):
    """Sadece display sonu çıktı şeridi. Her satırın bir yazarı var."""
    require(len(FIELDS)*4 <= WIDTH*3 and len(locations) == TOP+1, "boyut")
    require(len({(int(x), int(y)) for x, y, _ in locations}) == len(locations), "tekrarlı merkez")
    require(all(y > ROW+TOP for _, y, _ in locations), "şerit çakışması")
    init = """
        bool p_trustT=false, p_candidate=false, p_accepted=false;
        float p_floorT=0.,p_closest=2.,p_pred_error=0.;
        vec3 p_inputT=vec3(0),p_obsT=vec3(0),p_normT=vec3(0),p_d_initial=vec3(0),p_dT=vec3(0);
        vec3 p_gainL=vec3(0),p_nextT=vec3(0),p_neighbourGain=vec3(0),p_predicted=vec3(0);
        vec3 p_second=vec3(0);
"""
    for anchor, addition in [
        ("bool goT=false;", init),
        ("trustT=pc.slot==1u && now_at(g_place[0]).a>=.999;",
         "p_trustT=trustT;p_inputT=inputT;p_obsT=obsT;p_floorT=floorT;p_normT=normT;p_d_initial=dT;"),
        ("if(closestL<2.){", "p_candidate=true;p_closest=closestL;"),
        ("precise vec3 predicted26=(pc.slot==0u?kL:newGain26)*normT;",
         "p_neighbourGain=newGain26;p_predicted=predicted26;p_pred_error=v4_abs(predicted26-obsT);"),
        ("gainL=newGain26;", "p_accepted=true;"),
        ("shown[0]=dT;", "p_dT=dT;p_gainL=gainL;"),
        ("shown[1]=nextT;", "p_nextT=nextT;"),
        ("// V4_ROUTE", "\n            p_second=o;")]:
        text = once(text, anchor, anchor+"\n                    "+addition)
    scalar = ("123.25", "float(goT)", "float(pc.slot)", "float(p_trustT)", "float(p_candidate)",
              "float(p_accepted)", "p_floorT", "float(v4_valid)", "v4_gap", "g_new",
              "now_at(g_place[0]).a", "p_closest", "p_pred_error")
    vector = ("a.rgb", "fresh", "(pc.slot==0u?clamp(b.rgb,0.,1.):g_into)", "b.rgb", "p_obsT", "p_inputT",
              "p_normT", "p_d_initial", "p_dT", "p_gainL", "first", "p_nextT", "p_second",
              "o", "p_neighbourGain", "p_predicted")
    require(len(scalar) == len(SCALARS) and len(vector) == len(VECTORS), "isim")
    expressions = scalar + tuple(v+"."+k for v in vector for k in CHANNELS)
    select = "\n".join(f"if(all(equal(ip,ivec2({x},{y})))) p_row={ROW+i};"
                       for i, (x, y, _) in enumerate(locations))
    # Bir sözcüğü dört RGB8 koduna ayır, her üç sözcük için dört piksel.
    parts = []
    for i in range(0, len(expressions), 3):
        triplet = list(expressions[i:i+3])
        triplet.extend(["0."]*(3-len(triplet)))
        parts.append(f"probe_write(ivec2({4*(i//3)},p_row),floatBitsToUint(vec3({','.join(triplet)})));")
    util = """
void probe_write(ivec2 at, uvec3 words){
    for(int i=0;i<4;++i){
        imageStore(Answer,at+ivec2(i,0),vec4(vec3((words>>(8*i))&uvec3(255u))/255.,1.));
    }
}
"""
    start = "void display(uvec2 px) {"
    text = once(text, start, util+start)
    store = "imageStore(Answer, ip, vec4(clamp(o, 0.0, 1.0), a.a));"
    return once(text, store, f"""
        if(!in_group() || ip.y<{ROW} || ip.y>={ROW+TOP+1} || ip.x>={4*((len(FIELDS)+2)//3)}) {{
            {store}
        }}
        if(in_group()){{
            int p_row=-1;
            {select}
            if(p_row>=0){{
                {" ".join(parts)}
            }}
        }}""")


def invoke(*args):
    env = {k: v for k, v in os.environ.items() if not k.startswith("NR_IL_") and k != "SADE_HUE_TEST"}
    env.update(NR_RDX_DIRECT_READBACK="1", LP_NUM_THREADS="1")
    p = subprocess.run(args, cwd=ROOT, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    if p.returncode:
        raise RuntimeError(p.stdout[-3000:])
    return p.stdout


def compile_and_run(source, capture, tmp, loc):
    (tmp/"surface.cpp").write_text(host((capture/"surface.cpp").read_text()))
    for name in ("stage.inc", "lab.inc", "reversal.inc", "fast217_fixture.inc"):
        shutil.copyfile(capture/name, tmp/name)
    d = tmp/"trace"
    d.mkdir()
    for spv in source.glob("*.spv"):
        shutil.copyfile(spv, d/spv.name)
    (d/"v.comp").write_text(shader((source/"v.comp").read_text(), loc))
    for suffix, flags in (("", []), ("_ga", ["-DNR_STYLE_GRADE_CLOSED"])):
        target = d/("renodx_il_sade"+suffix+".spv")
        invoke("glslangValidator", "-V", "--target-env", "vulkan1.3", "-DLEMMY_SADE",
               *flags, "-I"+str(FAST), d/"v.comp", "-o", target)
        invoke("spirv-val", "--target-env", "vulkan1.3", target)
    invoke(os.environ.get("CXX", "g++"), "-std=c++20", "-O1", "-pthread", "-DSADE_LIGHT_AGES",
           "-I"+str(CORE), "-I"+str(tmp), "-Itests",
           "-I"+os.environ.get("LEMMYLEVNI_VULKAN_HEADERS", "/usr/include"),
           tmp/"surface.cpp", CORE/"nr_renodx.cpp", "-l:libvulkan.so.1", "-o", tmp/"surface")
    require("ACHECK 8" in invoke(tmp/"surface", "--self-check"), "sahne denetimi")
    log = invoke(tmp/"surface", capture/"alt.spv", source, d, tmp/"trace.bin")
    (tmp/"trace.txt").write_text(log)
    require(log.splitlines()[-1] == "ADONE 48 frames 1 scene 0 locked" and "Validation Error" not in log, log[-500:])


def unpack(blob):
    """Her 4 RGB8 pikselde 3 küçük uçlu float32."""
    y = np.frombuffer(blob, np.uint8).reshape(2, 12, TOP+1, WIDTH//4, 4, 3)
    a = y.swapaxes(-1, -2).copy().view("<f4").reshape(2, 12, TOP+1, WIDTH*3//4)
    return a[..., :len(FIELDS)]


def read_values(array):
    require(array.shape == (len(FIELDS),) and array[0] == 123.25, "bayt işareti")
    require(np.isfinite(array).all(), "sonlu değer")
    d = dict(zip(FIELDS, array.tolist(), strict=True))
    for k in ("goT", "trustT", "candidate", "accepted", "v4_valid", "slot"):
        require(d[k] in (0, 1), "ikili " + k)
        d[k] = int(d[k])
    require(not d["accepted"] or (d["candidate"] and not d["trustT"]), "komşu")
    require(not d["trustT"] or d["slot"] == 1, "yuva")
    if not d["goT"]:
        for k in ("obsT", "inputT", "normT", "d_initial", "dT", "nextT", "gainL"):
            for c in CHANNELS:
                d[k+"."+c] = None
        d["floorT"] = None
    if not d["candidate"]:
        for k in ("neighbourGain", "predicted"):
            for c in CHANNELS:
                d[k+"."+c] = None
        d["pred_error"] = d["closest"] = None
    return d


def summarize(source, capture, tmp):
    info, xyz, pixels = inputs(source, capture)
    ids = selection(xyz, pixels)
    expected = pixels["echo"].tobytes()
    data = (tmp/"trace.bin").read_bytes()
    end = len(expected)
    require(data[:end] == expected, "özgün RGB8")
    require(data[end:2*end] == expected, "tanı RGB8")
    log = (tmp/"trace.txt").read_text()
    require(log.splitlines()[0] == info["device"], "cihaz")
    require(log.splitlines()[-1] == "ADONE 48 frames 1 scene 0 locked"
            and "Validation Error" not in log, "kapsam")
    decoded = unpack(data[2*end:])
    records = []
    comparison = {name: movement(p) for name, p in pixels.items()}
    for j, idx in enumerate(ids):
        x, y, t = map(int, xyz[idx])
        motion = {k: int(v[0, idx]) for k, v in comparison.items()}
        samples = []
        for scene, name in enumerate(("event", "control")):
            for age in (1, 2):
                frame = t + age - 1
                raw = decoded[scene, frame, j]
                d = read_values(raw)
                rgb = pixels["echo"][scene, age-1, idx].tolist()
                samples.append(dict(source=name, age=age, frame=frame, rgb8=rgb, values=d,
                                    words_sha256=sha256(raw.tobytes()).hexdigest()))
        records.append(dict(x=x, y=y, index=idx, start=t, movement=motion, samples=samples))
    pins = {k: digest(tmp/k) for k in ("surface.cpp", "trace/v.comp", "trace/renodx_il_sade.spv",
                                      "trace/renodx_il_sade_ga.spv", "trace.bin")}
    pins["alt.spv"] = digest(capture/"alt.spv")
    pins["source"] = digest(source/"v.comp")
    pins["capture"] = digest(CAPTURE)
    pins["probe26.py"] = digest(Path(__file__))
    pins["blind26.py"] = digest(HERE/"blind26.py")
    return dict(case="alt/"+CASE, device=info["device"], methods=["echo", "probe"], frames=48,
                centres=N, equal_bytes=end, original_sha256=sha256(expected).hexdigest(),
                probe_sha256=sha256(data[end:2*end]).hexdigest(), top=TOP, slots=list(FIELDS),
                pins=pins, records=records)


def main():
    a = argparse.ArgumentParser(description=__doc__)
    a.add_argument("--source", type=Path, default=Path("/workspace/scratch/fix26/echo"))
    a.add_argument("--capture", type=Path, default=Path("/workspace/scratch/blind26a"))
    a.add_argument("--reuse", type=Path)
    a.add_argument("--out", type=Path)
    args = a.parse_args()
    source, capture = args.source.resolve(), args.capture.resolve()
    tmp = args.reuse or Path(tempfile.mkdtemp(prefix="probe26_", dir="/workspace/scratch"))
    print(tmp, flush=True)
    _, xyz, px = inputs(source, capture)
    loc = xyz[selection(xyz, px)]
    if not args.reuse:
        compile_and_run(source, capture, tmp, loc)
    require((tmp/"surface.cpp").read_text() == host((capture/"surface.cpp").read_text()), "host")
    require((tmp/"trace/v.comp").read_text() == shader((source/"v.comp").read_text(), loc), "shader")
    out = summarize(source, capture, tmp)
    if args.out:
        with args.out.open("x") as handle:
            json.dump(out, handle, indent=2, allow_nan=False)
            handle.write("\n")
    else:
        require(out == json.loads(RECORD.read_text()), "kayıt eşleşmesi")
    print(out["equal_bytes"], "bayt eş, örnek", len(out["records"])*4)


if __name__ == "__main__":
    main()
