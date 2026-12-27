"""Echo'nun 3,00 hesabını iki fazda, geçerli grup belleği varsayımıyla sına."""
import argparse
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile

import numpy as np

import echomodel as model
from parity import F32, HERE, LIMIT, ROOT, SEED, compare, inputs, sha

NAMES = ("bridge", "chord", "slew", "lead")
PREFIX = """#version 460
layout(local_size_x=64) in;
struct Sample { vec4 x,p,q,result,now,own,stats,motion; };
layout(std430, binding=0) buffer Data { Sample rows[]; };
struct Params { uint slot; float strength_delta; vec2 mscale; uvec2 size; };
Params pc;
float v4_gap, v4_energy, g_new;
vec3 v4_mean;
vec2 g_moves;
bool in_group() { return true; }
float pair_detail(ivec2 ip,vec3 c) { return 1.; }
uint line_at(int y) { return 64u*gl_WorkGroupID.x; }
vec4 now_at(uint ix) { return rows[ix/7u].now; }
vec4 own_at(uint ix) { return rows[ix/7u].own; }
"""
SUFFIX = """
void main() {
    uint i=gl_GlobalInvocationID.x;
    if(i>=rows.length()) return;
    pc.slot=uint(rows[i].x.w);
    pc.strength_delta=1.;
    pc.size=uvec2(384,216);
    pc.mscale=rows[i].motion.zw;
    g_moves=rows[i].motion.xy;
    v4_gap=rows[i].p.w;
    g_new=rows[i].q.w;
    v4_mean=rows[i].stats.xyz;
    v4_energy=rows[i].stats.w;
    rows[i].result=vec4(v4_picture(rows[i].x.xyz,rows[i].p.xyz,rows[i].q.xyz),1.);
}
"""


def extract(source):
    peak, = re.findall(r"^float v4_abs\(vec3 [^{}]+\{[^{}]*\}", source, re.M)
    motion, = re.findall(r"^bool valid_move\(vec2 [^{}]+\{[^{}]*\}", source, re.M)
    picture, = re.findall(r"^vec3 v4_limit\(.*?(?=^// END_PICTURE)", source, re.M | re.S)
    return "\n".join((PREFIX, peak, motion, picture, SUFFIX))


def sample():
    base = inputs()
    rows = np.zeros((*base.shape[:2], 8, 4), dtype=F32)
    rows[:, :, :4] = base
    rng = np.random.default_rng(SEED)
    fields = []
    for slot, r in enumerate(rows):
        count = len(r)
        # Ham katkı ve kendi geçmişi, grup belleğindeki gibi yarı hassasiyette.
        now = r[:, 4, :3]
        now[:] = (r[:, slot+1, :3] - r[:, slot, :3]).astype(np.float16)
        step = rng.uniform(-1., 1., now.shape) * rng.choice([0., .25, 2., 6., 16.], (count, 1)) / 255.
        past = r[:, 5, :3]
        past[:] = np.clip(now - step, -1., 1.).astype(np.float16)
        dv = now-past
        # Dört çapraz nokta. Eş ortalamalı yaygın ve tekil değişimler de var.
        diag = rng.uniform(-8/255., 8/255., (count, 4, 3)).astype(F32)
        diag[::6] = 0.
        diag[1::6] = dv[1::6, None]
        diag[2::6] = 0.
        diag[2::6, 0] = 4.*dv[2::6]
        diag[3::6] = -dv[3::6, None]
        diag[4::6] = .5*dv[4::6, None]
        # Shader beşli toplamları alır, NumPy dört komşuyu doğrudan görür.
        r[:, 6, :3] = -.2 * (dv+diag.sum(1))
        r[:, 6, 3:] = .2 * (model.norm(dv)+model.norm(diag).sum(1))
        fields.append((diag.mean(1), model.norm(diag).mean(1)))
        r[:, 2, 3] = rng.choice([0., 0., 0., .25, .5, 1.], count)
        mv = rng.uniform(-1., 1., (count, 2)) * rng.choice([0., 0., .05, .25, .5, 2.], (count, 1))
        r[:, 7, 2:] = [2., .5]
        r[:, 7, :2] = mv / r[:, 7, 2:]
    rows.flags.writeable = False
    return rows, fields


def reference(slot, r, field, energy):
    x, p, q = (r[:, i, :3] for i in range(3))
    motion = r[:, 7, :2]*r[:, 7, 2:]
    args = dict(slot=slot, past=r[:, 5, :3], raw=r[:, 4, :3], gap=r[:, 1, 3:4],
                age=r[:, 2, 3:4], mv=motion, field=field, energy=energy)
    result = model.pic(x, p, q, **args)
    assert tuple(result) == NAMES
    # Sabit bir görüntünün yanlışlıkla bütün denetimleri geçmesini önle.
    for key, value in (("past", args["raw"]), ("mv", None), ("age", 0.),
                       ("energy", None), ("field", None)):
        alt = model.pic(x, p, q, **{**args, key:value})
        assert np.array_equal(alt["bridge"], result["bridge"])
        for name in NAMES[1:]:
            assert np.max(abs(result[name]-alt[name])) > 1./255., (slot, key, name)
    return result


def run(tmp):
    files = dict(test=Path(__file__), runner=HERE/"parity.cpp", candidate=HERE/"echomodel.py",
                 shader=HERE/"echoshader.py", parity=HERE/"parity.py",
                 weights=HERE/"evidence/weights.json", gradweights=HERE/"evidence/gradweights.json")
    hashes = {k:sha(p) for k,p in files.items()}
    subprocess.run([sys.executable, "-B", files["shader"], tmp], cwd=ROOT, check=True)
    exe = tmp/"parity"
    inc = os.environ.get("LEMMYLEVNI_VULKAN_HEADERS", "/usr/include")
    subprocess.run(["g++", "-std=c++20", "-I", inc, files["runner"], "-l:libvulkan.so.1",
                    "-o", exe], check=True)
    rows, fields = sample()
    data = tmp/"samples.bin"
    rows.tofile(data)
    hashes["samples"] = sha(data)
    expected = [reference(s, r, *fields[s]) for s, r in enumerate(rows)]
    results = {}
    for name in NAMES:
        clean = tmp/(name + "_clean.comp")
        shader, spv, out = tmp/"one.comp", tmp/"one.spv", tmp/(name + ".bin")
        shader.write_text(extract(clean.read_text()))
        subprocess.run(["glslangValidator", "-V", "--target-env", "vulkan1.3", shader,
                        "-o", spv], check=True)
        subprocess.run(["spirv-val", "--target-env", "vulkan1.3", spv], check=True)
        proc = subprocess.run([exe, spv, data, out], capture_output=True, text=True)
        if proc.returncode or re.search(r"Validation Error|SYNC-HAZARD|VUID-|\bERROR\b", proc.stdout+proc.stderr):
            raise RuntimeError(proc.stdout + proc.stderr)
        actual = np.fromfile(out, dtype=F32).reshape(rows.shape)
        if not ((actual[:, :, 3, 3] == 1.).all()
                and np.array_equal(actual[:, :, :3], rows[:, :, :3])
                and np.array_equal(actual[:, :, 4:], rows[:, :, 4:])):
            raise ValueError("Girdi değişti veya eksik çıktı")
        slots = [compare(r, expected[s][name], actual[s, :, 3, :3]) for s, r in enumerate(rows)]
        results[name] = dict(clean=sha(clean), kernel=sha(shader), spirv=sha(spv), slots=slots)
        print(name, [(s["max_rgb8"], s["over_limit"], s["fp16"]["changed"]) for s in slots])
    if not all(sha(p) == hashes[k] for k,p in files.items()):
        raise RuntimeError("Ölçüm sırasında kaynak değişti")
    return dict(seed=SEED, strength=3., grouped=True, limit_rgb8=LIMIT, numpy=np.__version__,
                driver=proc.stdout.strip(), compiler=subprocess.check_output(
                    ["glslangValidator", "--version"], text=True).splitlines()[0],
                sha256=hashes, results=results)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=HERE/"evidence/parity_echo.json")
    args = parser.parse_args()
    if not __debug__:
        parser.error("Denetimler için Python -O kullanmayın")
    with tempfile.TemporaryDirectory() as tmp:
        report = run(Path(tmp))
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(report, indent=2, allow_nan=False) + "\n")
    if any(s["over_limit"] for r in report["results"].values() for s in r["slots"]):
        sys.exit("Kanal hatası 0,0001 RGB8 sınırını aştı")
