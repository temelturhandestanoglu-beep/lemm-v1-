"""Pinion 3,00. Yalnız alt ağ, cool_near/offset, ilk iki açık yaşın gösterim izi."""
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
S = SimpleNamespace(**runpy.run_path(str(D/"shadeprobe30.py")))
B = SimpleNamespace(**runpy.run_path(str(D/"blind26.py")))
A, P, require = S.A, S.P, S.require
TEMP = Path("/workspace/scratch/spike32")
CAP = Path("/workspace/scratch/rb31a/run")
OLD = Path("/workspace/scratch/rb28a/run")
SRC = Path("/workspace/scratch/pinion31/pinion")
OUT = D/"evidence/spike32.json"
CASE, TWIN = "cool_near/offset", "cool_near/jitter_offset"
CENTER = (200, 117)
ROWS, START = 11, 8
EXTRA = S.EXTRA+("neighbour", "prediction", "tested_gain")
PINS = {
    "shadeprobe30.py": "1b0757225dcb8a975eba3b10898e091ec7b8449c1f239dd46d0eaeeeae71b6d1",
    "evidence/rb31a_record.json": "c971a0a174b1ae8a807c0bbd58faa386ccfc9495e5d135b966a4fab432696140",
    "evidence/rb31a_score.json": "5beadcfa1e83f5b8cff50fe9e8f9fef60c8e613119b050d293040fd036fa5793",
    "evidence/rb28a_score.json": "7c2326c2cab38729e0e7d77547f598ec9e96c0a042fe170c0c7e3ddf31d35df4",
    "evidence/blind26_scene.json": "fff8cf98351773dc9f1961510a38cff98df114a1af3718117dded3dab8acaeb0",
    **{k: S.PINS[k] for k in ("dyeprobe29.py", "probe26.py", "wireprobe26.py", "blind26.py", "phaseveil.py")}
}


def bank():
    for key, pin in PINS.items():
        require(P.digest(D/key) == pin, key)
    traces = {}
    for root, name in ((CAP, "rb31a"), (OLD, "rb28a")):
        score = json.loads((D/"evidence"/(name+"_score.json")).read_text())
        metadata = json.loads((root/"record.json").read_text())
        require(score["record_sha256"] == P.digest(root/"record.json") and score["strength"] == 3.
                and score["files"] == metadata["files"], name)
        path = root/"alt.bin"
        require(P.digest(path) == metadata["files"]["alt"]["trace"], name)
        if root == CAP:
            rec = metadata
            require(score["record_sha256"] == PINS["evidence/rb31a_record.json"], "çekim")
            for k, h in rec["generated"].items():
                if k.startswith("methods/pinion/"):
                    require(P.digest(SRC/Path(k).name) == h, k)
                elif "/" not in k:
                    require(P.digest(root/k) == h, k)
        for case, block in B.blocks(path, score["live"]):
            if case not in (CASE, TWIN):
                continue
            row = score["records"]["alt/"+case]
            values = traces.setdefault(case, {})
            for k, pixels in zip(score["live"], block, strict=True):
                require(sha256(pixels).hexdigest() == row["sha"][k] == metadata["files"]["alt"]["cases"][case][k], k)
                if k == "V3" and k in values:
                    require(np.array_equal(values[k], pixels), "V3")
                if k in ("V3", "pinion", "shuttle", "capstan", "spindle"):
                    values[k] = pixels
            if root == CAP:
                hit = row["peaks"]["pinion"]["worst_step"]["pixel"]
                require((hit["x"], hit["y"], hit["age"], hit["frame"], hit["delta"]) ==
                        (*CENTER, 2, 6, 1445), "ilk kayıt")
    spec = json.loads(B.RECORD.read_text())["cases"]
    xyz = B.coordinates(CASE)
    for case in traces:
        require(sha256(xyz).hexdigest() == spec[case]["address_sha256"]
                and np.array_equal(xyz, B.coordinates(case)), "adresler")
    require(min(xyz[:, 1]) >= START+2*ROWS, "iz şeridi")
    inputs = {}
    for label, event in (("event", True), ("control", False)):
        h = sha256()
        rgb = []
        for frame in range(B.LENGTH):
            planes = B.planes(CASE, frame, event)
            for plane in planes:
                h.update(plane)
            rgb.append(planes[0][..., :3])
        require(h.hexdigest() == spec[CASE]["frames_sha256"][label], label)
        inputs[label] = np.stack(rgb)
    return rec, xyz, traces, inputs


def choose(xyz, raw):
    losses = P.movement(raw["pinion"])[0]
    valid = xyz[:, 2] == 5
    ids = np.flatnonzero(valid)
    ids = ids[np.argsort(-losses[ids], kind="stable")[:3*ROWS]]
    pts = [tuple(xyz[j, :2].tolist()) for j in ids]
    require(pts[0] == CENTER and len(pts) == 3*ROWS, "adres")
    return pts


def host(text):
    head, main = text.split("int main(", 1)
    main = P.once(main, "for(int s=0;s<2;s++)for(int e=0;e<4;e++)", "for(int s=1;s<2;s++)for(int e=1;e<2;e++)")
    anchor = "savePair(out,mask,a,b);"
    main = P.once(main, anchor, anchor+f"""
            if(id==1)for(const Played* p:{{&a,&b}})for(int t=0;t<int(Length);t++)
                for(int y={START};y<{START+2*ROWS};y++)for(int x=0;x<360;x++)
                    out.write((const char*)&p->rgb[t][3*(y*W+x)],3);""")
    main = P.once(main, "frames==192*count", "count==2 && frames==24*count")
    return head+"int main("+P.once(main, "frames 8 scenes 0 locked", "frames 1 scene 0 locked")


def shader(src, points):
    body = A.bind(S.shader, ROWS=ROWS, START=START, EXTRA=EXTRA)(src, points)
    # Bağımsız karşı hesapta yalnız kırmızıda ölçeklemeyi kaldır. Asıl taşımayı değiştirme.
    body = P.once(body, "bvec3 atLimit=equal(shade_inputT*(1.-shade_inputT),vec3(0.));",
                  "bvec3 atLimit=bvec3(true,false,false);")
    anchor = "if(v4_abs(predicted26-obsT)<=.5/255.){"
    return P.once(body, anchor, "shade_neighbour=colourL;shade_prediction=predicted26;"
                  "shade_tested_gain=newGain26;"+anchor)


def capture(tmp, points):
    (tmp/"surface.cpp").write_text(host((CAP/"surface.cpp").read_text()))
    for k in ("stage.inc", "lab.inc", "reversal.inc", "fast217_fixture.inc"):
        shutil.copyfile(CAP/k, tmp/k)
    d = tmp/"spike"
    d.mkdir()
    for spv in SRC.glob("*.spv"):
        shutil.copyfile(spv, d/spv.name)
    (d/"v.comp").write_text(shader((SRC/"v.comp").read_text(), points))
    for suffix, flags in (("", []), ("_ga", ["-DNR_STYLE_GRADE_CLOSED"])):
        target = d/("renodx_il_sade"+suffix+".spv")
        P.invoke("glslangValidator", "-V", "--target-env", "vulkan1.3", "-DLEMMY_SADE", *flags,
                 "-I"+str(P.FAST), d/"v.comp", "-o", target)
        P.invoke("spirv-val", "--target-env", "vulkan1.3", target)
    P.invoke(os.environ.get("CXX", "g++"), "-std=c++20", "-O1", "-pthread", "-DSADE_LIGHT_AGES",
             "-I"+str(P.CORE), "-I"+str(tmp), "-Itests",
             "-I"+os.environ.get("LEMMYLEVNI_VULKAN_HEADERS", "/usr/include"),
             tmp/"surface.cpp", P.CORE/"nr_renodx.cpp", "-l:libvulkan.so.1", "-o", tmp/"surface")
    require("ACHECK 8" in P.invoke(tmp/"surface", "--self-check"), "sahne")
    log = P.invoke(tmp/"surface", CAP/"alt.spv", SRC, d, tmp/"alt.bin")
    (tmp/"alt.txt").write_text(log)
    print(log.splitlines()[0], log.splitlines()[-1], flush=True)


decode = A.bind(S.decode, L=B, ROWS=ROWS, EXTRA=EXTRA)
unpack = A.bind(S.sample, EXTRA=EXTRA)


def predicted(i, z, f):
    """İzdeki F ve I ile salt yerel taşıma hesabı. Dönüşler kanallara göre."""
    i, z, f = [np.asarray(q, dtype=np.float32) for q in (i, z, f)]
    den = i*(1-i)+np.float32(1./255**2)
    cap = z*(1-z)+np.float32(1./255**2)
    gain = f/den
    prior = gain*cap
    near = np.minimum(i, 1-i)
    h = np.float32(.5/255.)
    width = h*(abs(1-2*i)+h)
    ok = not np.any(abs(f) > den)
    accepted = {
        "pinion": (near > 0) & ok,
        "spindle": (near > h) & ok,
        "capstan": (near > h) & (abs(prior)*width <= h*(den-width)) & ok
    }
    return dict(gain=gain.tolist(), den=den.tolist(), prior=prior.tolist(),
                pass_scale={k: keep.tolist() for k, keep in accepted.items()},
                result={k: np.where(keep, prior, f).tolist() for k, keep in accepted.items()})


def fields(bits, rgb, frame):
    d = unpack(bits[0], bits[1], rgb, frame)
    if not d["available"]:
        d["prediction"] = d["tested_gain"] = d["neighbour"] = None
    else:
        d["test_max_code"] = float(255*np.max(abs(np.asarray(d["prediction"])-d["g_fresh"])))
        require(int(d["test_max_code"] <= .5) == d["accepted"], "destek")
    if d["goT"]:
        forward = predicted(d["src26"], d["first"], d["value26"])
        require(np.allclose(d["nextT_raw"], forward["result"]["pinion"], atol=2e-7, rtol=2e-6),
                "ikinci işlem")
        require(np.allclose(d["gainL"], forward["gain"], atol=2e-7, rtol=2e-6), "katsayı")
        d["second_transport"] = forward
        if d["slot"]:
            backward = predicted(d["inputT"], d["x"], d["obsT"])
            require(np.allclose(d["dT_raw"], backward["result"]["pinion"], atol=2e-7, rtol=2e-6),
                    "ilk işlem")
            d["first_transport"] = backward
    return d


def methods_at(raw, index):
    return {k: S.measure(p[:, :2, index]) for k, p in raw.items()}


def observe(trace, xyz, raw, inputs, points):
    grid = {tuple(z[:2]): j for j, z in enumerate(xyz)}
    rows = []
    for j, (x, y) in enumerate(points):
        i = grid[x, y]
        require(xyz[i, 2] == 5, "ilk açılma")
        counts = methods_at(raw, i)
        pair = raw["pinion"]
        frames = []
        for age in range(2):
            t = 5+age
            d = {}
            for n, k in enumerate(("event", "control")):
                sample = fields(trace[n, t, :, j], pair[n, age, i].tolist(), t)
                require(A.as_rgb8(sample["x"]) == inputs[k][t, y, x].tolist(), "giriş")
                d[k] = sample
            frames.append(dict(frame=t, age=age+1, **d))
        checks = {}
        for name in ("guard_first", "guard_second", "guard", "v4_twice"):
            # Yalnız ilk açık kare. Sonraki özgün RGB, geçmiş ve diğer yöntemler aynı.
            q = pair[:, :2, i].copy()
            q[:, 0] = [A.as_rgb8(frames[0][k][name]) for k in ("event", "control")]
            checks[name] = S.measure(q)
        rows.append(dict(index=i, x=x, y=y, counts=counts, frames=frames, local=checks))
    return rows


def summarize(tmp, rec, xyz, traces, inputs, points):
    require((tmp/"surface.cpp").read_text() == host((CAP/"surface.cpp").read_text()), "host")
    require((tmp/"spike/v.comp").read_text() == shader((SRC/"v.comp").read_text(), points), "shader")
    binaries = ("renodx_il_sade.spv", "renodx_il_sade_ga.spv")
    for k, h in rec["generated"].items():
        if k.endswith(".inc"):
            require(P.digest(tmp/k) == h, k)
        if k.startswith("methods/pinion/") and k.endswith(".spv") and Path(k).name not in binaries:
            require(P.digest(tmp/"spike"/Path(k).name) == h, k)
    pins = {k: P.digest(tmp/k) for k in ("surface.cpp", "spike/v.comp", *("spike/"+k for k in binaries))}
    pins.update(PINS)
    pins.update({"v.comp": P.digest(SRC/"v.comp"), "spike32.py": P.digest(Path(__file__))})
    log = (tmp/"alt.txt").read_text().splitlines()
    require(log[0] == rec["device"] and "LLVM 20.1.2" in log[0]
            and log[-1] == "ADONE 48 frames 1 scene 0 locked" and
            all("Validation Error" not in line for line in log), "aygıt")
    data = (tmp/"alt.bin").read_bytes()
    raw = traces[CASE]
    orig = raw["pinion"].tobytes()
    z = len(orig)
    require(data[:z] == orig == data[z:2*z], "özgün / izlemeli / kayıt")
    records = observe(decode(data[2*z:]), xyz, raw, inputs, points)
    i = records[0]["index"]
    twin = methods_at(traces[TWIN], i)
    for rates in (records[0]["counts"], twin):
        require(rates["pinion"] == rates["shuttle"] == rates["spindle"]
                and rates["pinion"]["residual"] == [[37,0,1], [-1,0,0]]
                and rates["pinion"]["movement"] == [1445], "olay")
    return dict(case=CASE, net="alt", twin=TWIN, pins=pins, device=rec["device"], strength=3., frames=48,
                trace=sha256(data).hexdigest(), captured=sha256(orig).hexdigest(), equal_bytes=z,
                records=records, twin_counts=twin)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--reuse", type=Path)
    parser.add_argument("--out", type=Path)
    args = parser.parse_args()
    rec, xyz, traces, inputs = bank()
    points = choose(xyz, traces[CASE])
    if args.reuse:
        tmp = args.reuse
    else:
        TEMP.mkdir(exist_ok=True)
        tmp = Path(tempfile.mkdtemp(dir=TEMP))
        print(tmp, flush=True)
        capture(tmp, points)
    report = summarize(tmp, rec, xyz, traces, inputs, points)
    if args.out:
        with args.out.open("x") as file:
            json.dump(report, file, separators=(",", ":"), allow_nan=False)
            file.write("\n")
    else:
        require(json.loads(OUT.read_text()) == report, "kanıt kaydı")
    print("Özgün ve izlemeli çekim eşleşti", report["equal_bytes"], "bayt")


if __name__ == "__main__":
    main()
