"""3,00 grup hesabında iki geçişin geçmiş ve güven koşullarını ayrı doğrula."""
import argparse
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile

import numpy as np

import echomodel
import echoparity
import residualmodel
from parity import F32, HERE, LIMIT, ROOT, SEED, compare, sha

NAMES = ("flux", "orient", "split", "equal")


def reference(slot, r):
    x, p, q = (r[:, i, :3] for i in range(3))
    args = dict(slot=slot, raw=r[:, 4, :3], past=r[:, 5, :3],
                gap=r[:, 1, 3:4], age=r[:, 2, 3:4])
    bridge = echomodel.pic(x, p, q, slot=slot, gap=args["gap"])["bridge"]
    output = residualmodel.pic(x, p, q, **args)
    assert tuple(output) == NAMES
    for name in NAMES:
        assert np.max(abs(output[name]-bridge)) > 1./255., (slot, name)
    # Her sınamayı bütün örneklere uygula. Yaş ve güven için ayrı uçlar.
    for key, value in (("past", args["raw"]), ("age", np.ones_like(args["age"])),
                       ("gap", np.ones_like(args["gap"]))):
        cfg = {**args, key:value}
        values = residualmodel.pic(x, p, q, **cfg)
        control = bridge if key != "gap" else echomodel.pic(x, p, q, slot=slot, gap=value)["bridge"]
        for name in NAMES:
            np.testing.assert_array_equal(values[name], control, err_msg=f"{name}/{slot}/{key}")
    return output, bridge


def extract(source):
    # Grup dışındaki kenar yordamı burada çağrılmaz.
    code = echoparity.extract(source)
    assert code.count("float pair_detail(") == 1 and code.count("v4_edge(") == 1
    assert "if(!in_group()) d*=mix(1.,v4_edge(" in code
    return code.replace("float pair_detail(", "float v4_edge(")


def evaluate(exe, spv, path, out, rows, reference):
    proc = subprocess.run([exe, spv, path, out], capture_output=True, text=True)
    if proc.returncode or re.search(r"Validation Error|SYNC-HAZARD|VUID-|\bERROR\b", proc.stdout+proc.stderr):
        raise RuntimeError(proc.stdout+proc.stderr)
    actual = np.fromfile(out, dtype=F32).reshape(rows.shape)
    if not ((actual[:, :, 3, 3] == 1.).all()
            and np.array_equal(actual[:, :, :3], rows[:, :, :3])
            and np.array_equal(actual[:, :, 4:], rows[:, :, 4:])):
        raise ValueError("Girdi değişti veya eksik çıktı")
    slots = [compare(r, reference[s], actual[s, :, 3, :3]) for s, r in enumerate(rows)]
    return slots, proc.stdout.strip()


def run(tmp):
    files = dict(test=Path(__file__), runner=HERE/"parity.cpp", candidate=HERE/"residualmodel.py",
                 shader=HERE/"residualshader.py", parity=HERE/"parity.py", echo=HERE/"echoparity.py",
                 echomodel=HERE/"echomodel.py", echoshader=HERE/"echoshader.py",
                 weights=HERE/"evidence/weights.json", gradweights=HERE/"evidence/gradweights.json",
                 residualweights=HERE/"evidence/residualweights.json")
    hashes = {k:sha(p) for k,p in files.items()}
    subprocess.run([sys.executable, "-B", files["shader"], tmp], cwd=ROOT, check=True)
    exe = tmp/"parity"
    inc = os.environ.get("LEMMYLEVNI_VULKAN_HEADERS", "/usr/include")
    subprocess.run(["g++", "-std=c++20", "-I", inc, files["runner"], "-l:libvulkan.so.1",
                    "-o", exe], check=True)
    rows, _ = echoparity.sample()
    data = tmp/"samples.bin"
    rows.tofile(data)
    hashes["samples"] = sha(data)
    # Kullanılamayan geçmişte bütün örnekler Bridge'e dönmeli.
    disabled = rows.copy()
    disabled[:, :, 6, 3] = -1.
    fallback = tmp/"disabled.bin"
    disabled.tofile(fallback)
    hashes["disabled"] = sha(fallback)
    expected, bridge = zip(*(reference(s, r) for s,r in enumerate(rows)), strict=True)
    results = {}
    for name in NAMES:
        clean = tmp/(name + "_clean.comp")
        shader, spv, out = tmp/"one.comp", tmp/"one.spv", tmp/(name + ".bin")
        shader.write_text(extract(clean.read_text()))
        subprocess.run(["glslangValidator", "-V", "--target-env", "vulkan1.3", shader,
                        "-o", spv], check=True)
        subprocess.run(["spirv-val", "--target-env", "vulkan1.3", spv], check=True)
        slots, driver = evaluate(exe, spv, data, out, rows, [m[name] for m in expected])
        check, other = evaluate(exe, spv, fallback, out, disabled, bridge)
        assert driver == other and not any(s["over_limit"] for s in check), (name, check)
        results[name] = dict(clean=sha(clean), kernel=sha(shader), spirv=sha(spv), slots=slots)
        print(name, [(s["max_rgb8"], s["over_limit"], s["fp16"]["changed"]) for s in slots])
    if not all(sha(p) == hashes[k] for k,p in files.items()):
        raise RuntimeError("Ölçüm sırasında kaynak değişti")
    return dict(seed=SEED, strength=3., grouped=True, limit_rgb8=LIMIT, numpy=np.__version__,
                driver=driver, compiler=subprocess.check_output(
                    ["glslangValidator", "--version"], text=True).splitlines()[0],
                sha256=hashes, results=results)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=HERE/"evidence/parity_residual.json")
    args = parser.parse_args()
    if not __debug__:
        parser.error("Denetimler için Python -O kullanmayın")
    with tempfile.TemporaryDirectory() as tmp:
        report = run(Path(tmp))
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(report, indent=2, allow_nan=False) + "\n")
    if any(s["over_limit"] for r in report["results"].values() for s in r["slots"]):
        sys.exit("Kanal hatası 0,0001 RGB8 sınırını aştı")
