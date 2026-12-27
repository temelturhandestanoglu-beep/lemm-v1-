"""Fresh grouped display-kernel evaluation only. Frozen JPEG references and full trust."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import tempfile

for name in ("MKL_NUM_THREADS", "OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "LP_NUM_THREADS"):
    os.environ[name] = "1"
import numpy as np
import stills as s
import fastpair as vk
import orchardmodel

D = Path(__file__).resolve().parent
OUT = D/"evidence/witnessstill25.json"
PINS = {
    "../koruma/pins.json": "19c83b4264ec1e6b7647f04cfc72491a30d761da69ab0f7ec846fc4f35cbd49f",
    "evidence/stills_orchard.json": "8a2f426ed8403c369143bdd84acfbb5c0ded828ba6e0b175db6f196cf0902678",
    "evidence/parity_orchard.json": "c5d8bae3b0c8fb2732150c64576b4c88fa31ab9d9b092e7c5968d9426642e1a8",
    "evidence/reach25stats.json": "eca0bae04134ccccfba40094c37c5a15442a49831762fdcbdc0ef00cafc1c6b6",
}
SHADERS = {
    "witness": "040d26797fc094b7d776be1aa151d8f5d990d8fa8c22144489f71e6860585018",
    "plum": "11c58efa1858bd64bcb57ae13e3bfe587e8c6df22f7616f98704f81cc047b2c5",
}
METHODS = ("V3", "cpu_plum", "witness", "plum")
PHASES = (3, 2, 1)


def sha(b):
    return hashlib.sha256(b).hexdigest()


def read(file):
    return json.loads((D/file).read_text())


def sources(data, shaders):
    doc = {}
    for key in (*PINS, "witnessstill25.py", "parity.cpp", "jointparity.py", "echoparity.py", "fastpair.py",
                "orchardmodel.py", "orchardplan.py", "rgbprojection.py", "stills.py", "../koruma/settled.py",
                "../omuz/still.py", "../koruma/quiet/quiet.py", "../eksen/axis.py", "../v3.sha256"):
        doc[key] = sha((D/key).read_bytes())
    for k, h in PINS.items():
        assert doc[k] == h, k
    for k, h in read("../koruma/pins.json").items():
        if k.endswith(".jpg"):
            doc[k] = sha((data/k).read_bytes())
            assert doc[k] == h, k
    assert sum(k.endswith(".jpg") for k in doc) == 9
    for key, expected in SHADERS.items():
        path = key+"/v.comp"
        doc[path] = sha((shaders/path).read_bytes())
        assert doc[path] == expected == read("evidence/reach25stats.json")["capture"]["generated"][path]
    return doc


def build(tmp, shaders):
    exe = tmp/"parity"
    inc = os.environ.get("LEMMYLEVNI_VULKAN_HEADERS", "/usr/include")
    vk.command(["g++", "-std=c++20", "-I", inc, D/"parity.cpp", "-l:libvulkan.so.1", "-o", exe])
    result = {}
    for name, pin in SHADERS.items():
        source = (shaders/name/"v.comp").read_text()
        assert sha(source.encode()) == pin
        if name == "witness":
            assert "g_new>0. && !v4_valid" in source and "v4_abs(predictL-obsT)>.5/255." in source
        kernel = vk.orchard.band.joint.extract(source)
        assert "predictL" not in kernel and "v4_valid && gap<1." in kernel
        path, binary = tmp/(name+".comp"), tmp/(name+".spv")
        path.write_text(kernel)
        vk.command(["glslangValidator", "-V", "--target-env", "vulkan1.3", path, "-o", binary])
        vk.command(["spirv-val", "--target-env", "vulkan1.3", binary])
        result[name] = dict(clean=pin, kernel=sha(path.read_bytes()), spirv=sha(binary.read_bytes()))
    prior = read("evidence/parity_orchard.json")["results"]["plum"]
    assert all(prior[k] == v for k, v in result["plum"].items())
    return exe, result


def samples(x, p, q):
    a, b, c = [v.astype(np.float32).reshape(-1, 3) for v in (x, p, q)]
    rows = np.zeros((2, len(a), 8, 4), np.float32)
    rows[:, :, :3, :3] = np.stack((a, b, c), axis=1)
    rows[1, :, 0, 3] = 1.
    rows[:, :, 3] = np.nan
    rows[:, :, 4, :3] = np.stack((b-a, c-b))
    rows[:, :, 5, :3] = rows[:, :, 4, :3]
    rows[:, :, 6, 3] = 1.
    return rows


def byte(v):
    return np.rint(v.astype(np.float16).astype(np.float64)*255.).astype(np.uint8)


def compare(a, b):
    delta = abs(a.astype(np.float64)-b)*255.
    return dict(channels=int(a.size), peak=float(delta.max()), over=int((delta > .0001).sum()),
                half=int((a.astype("f2") != b.astype("f2")).sum()), byte=int((byte(a) != byte(b)).sum()))


def apply(tmp, exe, inputs):
    rows = samples(*inputs)
    rows.tofile(tmp/"input.bin")
    assert sha((tmp/"input.bin").read_bytes()) == sha(rows)
    data, hashes = {}, {}
    for name in SHADERS:
        actual = vk.evaluate(tmp, exe, name, rows)
        assert np.array_equal(actual[0].view("u4"), actual[1].view("u4")), name
        data[name] = actual[0].reshape(inputs[0].shape)
        hashes[name] = [sha(slot) for slot in actual]
    return data, dict(input_sha256=sha(rows), slots=hashes, slots_identical=True)


def tile_mse(y, target):
    return (((y-target)*255.)**2).mean((1, 2, 3))


def group_metrics(images, n1, n3, ids, dark, edge):
    record = {}
    for name, y in images.items():
        row = s.score(y, images["V3"], n1, n3, dark, edge, ids)
        e = tile_mse(y, n1)
        row["tile_N1"] = np.sqrt(e).tolist()
        row["worse_N1"] = ids[e > tile_mse(images["V3"], n1)+1.e-9].tolist()
        record[name] = row
    return record


def aggregate(rows, label):
    groups = {style: {str(g["phase"]): dict(rows=g[label]) for g in rows if g["style"] == style}
              for style in s.STYLES}
    result = s.summarize(groups, False)
    for name, entry in result.items():
        entry["worse_N1"] = sum(len(g[label][name]["worse_N1"]) for g in rows)
        for key in ("N1", "N3"):
            tuples = [(g["style"], i, a, b) for g in rows for i, a, b in zip(
                g["ids"], g[label][name]["tile_"+key], g[label]["V3"]["tile_"+key], strict=True)]
            assert len(tuples) == len(set((st, i) for st, i, _, _ in tuples)) == 288
            st, i, a, b = max(tuples, key=lambda z: z[2]-z[3])
            entry["worst_"+key] = dict(style=st, tile=i, value=a, V3=b, delta=a-b)
    return result


def run(data, shaders):
    if not __debug__:
        raise RuntimeError("Run without -O")
    pins = sources(data, shaders)
    prior = read("evidence/stills_orchard.json")
    groups = []
    with tempfile.TemporaryDirectory(prefix="witnessstill25-") as temp:
        tmp = Path(temp)
        exe, kernels = build(tmp, shaders)
        for style in s.STYLES:
            x, p, q, n1, n3 = s.st.read(data, style)
            ref = q+s.st.boost(x, p, q)
            near = .25*sum(s.st.model.star(x))
            for phase in PHASES:
                ids = np.arange(128)
                ids = ids[(ids % 16+2*(ids//16)) % 4 == phase]
                old = prior["groups"][style][str(phase)]
                assert old["ids"] == ids.tolist()
                a, b, c, one, three, baseline, neighbour = [
                    s.sub(v, phase) for v in (x, p, q, n1, n3, ref, near)]
                raw, checks = apply(tmp, exe, (a, b, c))
                cpu = orchardmodel.pic(a, b, c)["plum"]
                checks["witness_vs_cpu"] = compare(raw["witness"], cpu)
                checks["witness_vs_plum"] = compare(raw["witness"], raw["plum"])
                values = dict(V3=baseline, cpu_plum=cpu, **{k: v.astype(float) for k, v in raw.items()})
                dark = a @ np.array([.25, .50, .25]) <= .105
                edge = np.max(abs(a-neighbour), -1) >= 5/255.
                full = group_metrics(values, one, three, ids, dark, edge)
                for k, ctl in (("V3", "V3"), ("cpu_plum", "plum")):
                    for f, y in old["rows"][ctl].items():
                        assert full[k][f] == y, (style, phase, ctl, f)
                stored = group_metrics({k: byte(v)/255. for k, v in values.items()}, one, three, ids, dark, edge)
                groups.append(dict(style=style, phase=phase, ids=ids.tolist(), checks=checks, raw=full, stored=stored))
                print(style, phase, full["witness"]["N3"], checks["witness_vs_cpu"], flush=True)
    assert pins == sources(data, shaders)
    return dict(sources=pins, shader=kernels, driver=vk.orchard.DEVICE, grouped=True, strength=3.,
                gap=0., age=0., change=0., valid=True, slots=2, network_calls=0, groups=groups,
                test={k: aggregate(groups, k) for k in ("raw", "stored")})


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("data", type=Path)
    ap.add_argument("shaders", type=Path)
    ap.add_argument("--record", action="store_true")
    args = ap.parse_args()
    doc = run(args.data, args.shaders)
    if args.record:
        with OUT.open("x") as f:
            json.dump(doc, f, allow_nan=False, separators=(",", ":"))
            f.write("\n")
    else:
        assert read("evidence/witnessstill25.json") == doc
    print("OK", sha(OUT.read_bytes()))


if __name__ == "__main__":
    main()
