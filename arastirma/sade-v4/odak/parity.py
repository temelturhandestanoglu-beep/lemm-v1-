"""Odak 3,00 için grup içindeki v4_picture ile NumPy hesabını kanal kanal karşılaştır."""
import argparse
import hashlib
import itertools
import json
import os
from pathlib import Path
import re
import runpy
import subprocess
import sys
import tempfile

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
SEED = 310219
LIMIT = 0.0001
F32 = np.float32
PREFIX = """#version 460
layout(local_size_x=64) in;
struct Sample { vec4 x,p,q,result; };
layout(std430, binding=0) buffer Data { Sample rows[]; };
struct Params { uint slot; float strength_delta; };
Params pc;
float v4_gap;
bool in_group() { return true; }
float pair_detail(ivec2 ip,vec3 c) { return 1.; }
"""
SUFFIX = """
void main() {
    uint i=gl_GlobalInvocationID.x;
    if(i>=rows.length()) return;
    pc.slot=uint(rows[i].x.w);
    pc.strength_delta=1.;
    v4_gap=rows[i].p.w;
    rows[i].result=vec4(v4_picture(rows[i].x.xyz,rows[i].p.xyz,rows[i].q.xyz),1.);
}
"""


def extract(source):
    helper, = re.findall(r"^float v4_abs\(vec3 [^{}]+\{[^{}]*\}", source, re.M)
    picture, = re.findall(r"^vec3 v4_picture\(.*?(?=^// END_PICTURE)", source, re.M | re.S)
    return PREFIX + helper + "\n" + picture + SUFFIX


def inputs():
    rng = np.random.default_rng(SEED)
    full = rng.random((16384, 3, 3), dtype=F32)
    local = rng.random(full.shape, dtype=F32)
    local[::2, 0] *= 64 / 255.
    for step in (1, 2):
        delta = (local[:, step] - .5) * (36 / 255.)
        local[:, step] = np.clip(local[:, step-1] + delta, 0., 1.)
    # Siyah, beyaz, ana renkler ve eşiklerdeki gri üçlüleri.
    corners = np.array(list(itertools.product((0, 1), repeat=9)), F32).reshape(-1, 3, 3)
    levels = [0, .6, 1, 6, 14, 18, 28, 30, 45, 60, 64, 128, 241, 254.4, 255]
    gray = np.array(list(itertools.product(levels, repeat=3)), F32) / 255.
    # Değişmeyen rampa ve iki ardışık FP16 değerinin tam ortaları.
    ramp = np.arange(256, dtype=F32) / 255.
    half = ramp[:-1].astype(np.float16)
    mid = (half.astype(F32) + np.nextafter(half, np.float16(1)).astype(F32)) * .5
    flat = np.broadcast_to(np.r_[ramp, mid][:, None, None], (len(ramp)+len(mid), 3, 3))
    rgb = np.concatenate([full, local, corners, gray[:, :, None].repeat(3, axis=2), flat])
    gaps = np.r_[np.repeat(np.array([0, .25, .5, .75, 1], F32), len(rgb)),
                 rng.random(len(rgb), dtype=F32)]
    rows = np.zeros((2, len(gaps), 4, 4), dtype=F32)
    rows[:, :, :3, :3] = np.tile(rgb, (len(gaps)//len(rgb), 1, 1))
    rows[1, :, 0, 3] = 1
    rows[:, :, 1, 3] = gaps
    rows[:, :, 3] = np.nan
    rows.flags.writeable = False
    return rows


def half_round(arr):
    h = arr.astype(np.float16)
    rounded = h.astype(float)
    # Tam orta nokta ile yalnızca yuvarlama sınırının aşılmasını ayır.
    direction = np.where(arr > rounded, 1., -1.).astype(np.float16)
    adjacent = np.nextafter(h, direction).astype(float)
    return rounded, arr == (rounded + adjacent) * .5


def compare(sample, expected, result):
    for arr in (expected, result):
        if (arr.shape != (len(sample), 3) or not np.isfinite(arr).all()
                or arr.min() < 0. or arr.max() > 1.):
            raise ValueError("Geçersiz RGB")
    diff = np.abs(expected.astype(float) - result) * 255.
    i, k = np.unravel_index(np.argmax(diff), diff.shape)
    a, tie_a = half_round(expected)
    b, tie_b = half_round(result)
    changed = a != b
    discrete = np.abs(np.rint(a * 255.) - np.rint(b * 255.))
    return dict(pixels=len(sample), channels=diff.size, over_limit=int((diff > LIMIT).sum()),
                max_rgb8=float(diff.max()), worst=dict(index=int(i), channel="RGB"[k],
                    x_p_q=sample[i, :3, :3].tolist(), gap=float(sample[i, 1, 3]),
                    numpy=float(expected[i, k]), vulkan=float(result[i, k])),
                fp16=dict(numpy_ties=int(tie_a.sum()), vulkan_ties=int(tie_b.sum()),
                    changed=int(changed.sum()), changed_at_tie=int((changed & (tie_a | tie_b)).sum()),
                    max_rgb8=float((np.abs(a-b)*255.).max()),
                    rounded_rgb8_changed=int(np.count_nonzero(discrete)), rounded_rgb8_max=int(discrete.max())))


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def run(tmp, args):
    sources = dict(test=Path(__file__), runner=HERE / "parity.cpp", candidate=args.candidate,
                   shader=args.shader)
    if args.candidate.resolve() == HERE / "fitmodel.py":
        sources["weights"] = HERE / "evidence/weights.json"
    hashes = {k: sha(p) for k, p in sources.items()}
    subprocess.run([sys.executable, "-B", args.shader.resolve(), tmp], cwd=ROOT, check=True)
    exe = tmp / "parity"
    include = os.environ.get("LEMMYLEVNI_VULKAN_HEADERS", "/usr/include")
    subprocess.run(["g++", "-std=c++20", "-I", include, sources["runner"], "-l:libvulkan.so.1",
                    "-o", exe], check=True)
    rows = inputs()
    data = tmp / "samples.bin"
    rows.tofile(data)
    hashes["samples"] = sha(data)
    sys.path.insert(0, str(args.candidate.resolve().parent))
    pic = runpy.run_path(str(args.candidate))["pic"]
    reference = [pic(r[:, 0, :3], r[:, 1, :3], r[:, 2, :3], slot=s, gap=r[:, 1, 3:4])
                 for s, r in enumerate(rows)]
    results = {}
    for name in args.names:
        clean = tmp / (name + "_clean.comp")
        shader, spv, out = tmp / "one.comp", tmp / "one.spv", tmp / (name + ".bin")
        shader.write_text(extract(clean.read_text()))
        subprocess.run(["glslangValidator", "-V", "--target-env", "vulkan1.3", shader,
                        "-o", spv], check=True)
        subprocess.run(["spirv-val", "--target-env", "vulkan1.3", spv], check=True)
        proc = subprocess.run([exe, spv, data, out], capture_output=True, text=True)
        if proc.returncode or re.search(r"Validation Error|SYNC-HAZARD|VUID-|\bERROR\b", proc.stdout+proc.stderr):
            raise RuntimeError(proc.stdout + proc.stderr)
        actual = np.fromfile(out, dtype=F32).reshape(rows.shape)
        if not np.array_equal(actual[:, :, :3], rows[:, :, :3]) or not (actual[:, :, 3, 3] == 1.).all():
            raise ValueError("Girdi değişti veya eksik çıktı")
        slots = [compare(r, reference[s][name], actual[s, :, 3, :3]) for s, r in enumerate(rows)]
        results[name] = dict(clean=sha(clean), kernel=sha(shader), spirv=sha(spv), slots=slots)
        print(name, [(s["max_rgb8"], s["over_limit"], s["fp16"]["changed"]) for s in slots])
    if not all(sha(p) == hashes[k] for k, p in sources.items()):
        raise RuntimeError("Kaynaklar ölçüm sırasında değişti")
    return dict(seed=SEED, strength=3., grouped=True, limit_rgb8=LIMIT, numpy=np.__version__,
                driver=proc.stdout.strip(), compiler=subprocess.check_output(
                    ["glslangValidator", "--version"], text=True).splitlines()[0],
                sha256=hashes, results=results)


if __name__ == "__main__":
    sys.dont_write_bytecode = True
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--candidate", type=Path, default=HERE / "model.py")
    parser.add_argument("--shader", type=Path, default=HERE / "shader.py")
    parser.add_argument("--names", nargs="+", default=["solo", "union", "secant"])
    parser.add_argument("--out", type=Path)
    args = parser.parse_args()
    if not __debug__ or len(set(args.names)) != len(args.names) or any(
            not re.fullmatch(r"[\w-]+", name) for name in args.names):
        parser.error("Normal Python ve benzersiz aday adları gerekli")
    if args.out is None:
        suffix = "" if args.candidate.resolve() == HERE / "model.py" else "_" + args.candidate.stem
        args.out = HERE / f"evidence/parity{suffix}.json"
    with tempfile.TemporaryDirectory() as tmp:
        report = run(Path(tmp), args)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(report, indent=2, allow_nan=False) + "\n")
    if any(s["over_limit"] for r in report["results"].values() for s in r["slots"]):
        sys.exit("Kanal hatası 0,0001 RGB8 sınırını aştı")
