# Ek deneylerin yeniden yürütülmesi

[Deney düzeni, kaynak sürümleri ve komutlar](README.md) · [Kask ve duvar](KASK.md) · [Kenar hareketi](KENAR.md) · [Renk kartı](KART.md)

Ana karşılaştırma için yeni 2.2’nin kaynak dizinindeki `tests/fast_compare.py` ve `tests/fast_scenes.py` kullanılır. Diğer ölçümlerin betikleri aşağıdadır. `YONTEM.md` dosyasını boş bir çalışma klasörüne kopyalayın. Aşağıdaki komut bu klasöre yalnızca listedeki dosyaları yazar. Mevcut dosyaların üzerine yazmaz. Deneyler ayrıca çalıştırılır.

```bash
python3 - <<'PY'
from pathlib import Path
import re
expected = ['chroma.py', 'chroma_metrics.py', 'fast_4k.py', 'fast_behind.py', 'fast_holdout.py', 'fast_seams217.py', 'fast_temporal.py', 'readout.py', 'summary.py', 'temporal_scores.py']
text = Path('YONTEM.md').read_text(encoding='utf-8')
parts = re.findall(r'^## ([a-z0-9_]+\.py)\n\n```python\n(.*?)^```$', text, re.M | re.S)
if [name for name, data in parts] != expected or any(Path(n).exists() for n in expected):
    raise SystemExit('Listeyi veya mevcut dosyaları kontrol edin.')
for name, data in parts:
    with open(name, 'x', encoding='utf-8', newline='\n') as f:
        f.write(data)
PY
```

## chroma.py

```python
r"""Track a 24-patch colour target through starts, stops, subpixel shake and a fast pass.

Run on Linux with the tests from the candidate, GNU g++, glslangValidator,
spirv-val, Vulkan and NumPy. No learned weights, game frames or screen capture.
Use one complete release checkout and its compiled shaders per pair of arguments.

python3 -B chroma.py --ref217 v217 v217/spv --ref22 v22 v22/spv \
    --candidate current current/spv --ref221 v221 v221/spv > chroma.json

The first sequence follows a moving opaque target. A matched static control
uses the same frames and patch colours, with the target position held fixed.
Score identical material coordinates. The difference Fast - Real is measured
separately for each strength, frame type and filter. The motion-only residual
is (Fast moving - Real moving) - (Fast still - Real still). This removes the
filter's inherent tint and strength differences even on grayscale surfaces.
FP16 metrics use the same relative display transform as fast_compare.py.
A value reaching reference white in FP16 need not mean storage saturation.
Use --texture for the same test with identical fine texture in every
corresponding frame. Integer offsets keep the texture samples exact.
"""
from concurrent.futures import ThreadPoolExecutor
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

os.environ["LP_NUM_THREADS"] = "1"
os.environ["OPENBLAS_NUM_THREADS"] = "1"
import numpy as np

W, H, F = 256, 128, 40
P = 24
NAMES = ("red", "green", "blue", "yellow", "magenta", "cyan",
         "near_black", "charcoal", "slate", "gray", "silver", "near_white",
         "skin_deep", "skin_med", "skin_fair", "warm_light", "cold_light", "ivory",
         "brick", "forest", "navy", "orange", "violet", "sea")
PATCHES = np.array([
    [245, 15, 20], [15, 240, 22], [22, 23, 245], [243, 237, 18], [240, 30, 235], [12, 230, 233],
    [5, 5, 5], [22, 22, 22], [64, 64, 64], [120, 120, 120], [192, 192, 192], [250, 250, 250],
    [96, 56, 39], [173, 113, 85], [227, 171, 145], [238, 214, 193], [202, 222, 247], [248, 245, 230],
    [58, 15, 14], [12, 55, 24], [14, 16, 54], [238, 124, 31], [120, 64, 163], [28, 124, 135],
], dtype=np.float32)
GROUPS = {"primary": [0, 1, 2], "saturated": list(range(6)), "neutral": list(range(6, 12)),
          "skin": [12, 13, 14], "shadows": [6, 7, 18, 19, 20], "lights": [10, 11, 15, 16, 17]}
PHASES = {"before": (1, 6), "jitter": (6, 12), "slow": (12, 16), "fast": (16, 21),
          "first_stop": (21, 23), "held": (23, 27), "reverse": (27, 32),
          "last_stop": (32, 34), "settled": (34, 40)}
POS = ([(8., 16.)]*6 +
       [(8.5, 15.75), (7.75, 16.5), (8.25, 15.5), (7.5, 16.25), (8.25, 16.5), (8., 16.)] +
       [(8.+2*k, 16.) for k in range(1, 5)] +
       [(16.+17*k, 16.) for k in range(1, 6)] + [(101., 16.)]*6 +
       [(101.-18.5*k, 16.+.5*(k % 2)) for k in range(1, 6)] + [(8.5, 16.5)]*8)
# A channel-symmetric edit maps all equal-channel inputs to equal channels.
# Its monochrome output can expose spurious hue without an intentional tint.
NEUTRAL = """#version 450
layout(local_size_x=8,local_size_y=8) in;
layout(set=0,binding=0,rgba16f) uniform readonly image2D src;
layout(set=0,binding=1,rgba16f) uniform writeonly image2D dst;
vec3 tap(ivec2 p) { return imageLoad(src,clamp(p,ivec2(0),imageSize(src)-1)).rgb; }
void main(){
  ivec2 p=ivec2(gl_GlobalInvocationID.xy);
  if(any(greaterThanEqual(p,imageSize(src))))return;
  vec4 a=imageLoad(src,p); vec3 x=clamp(a.rgb,0.,1.);
  vec3 broad=(tap(p+ivec2(-2,0))+tap(p+ivec2(2,0))+tap(p+ivec2(0,-2))+tap(p+ivec2(0,2)))*.25;
  vec3 y=x+.72*(x-.42)*x*(1.-x)+.15*(x-broad);
  imageStore(dst,p,vec4(clamp(y,0.,1.),a.a));
}
"""
FILTERS = ("neutral", "sharp")
TAGS = ("ref217", "ref22", "candidate", "ref221")
Y, X = np.mgrid[:H, :W]


def positions(textured):
    if not textured:
        return POS
    # Preserve the same movement phases without subpixel resampling.
    return (POS[:6] + [(9., 16.), (8., 17.), (8., 15.), (7., 16.), (8., 17.), (8., 16.)] +
            POS[12:27] + [(101.-18*k, 16.+(k % 2)) for k in range(1, 6)] + [(11., 17.)]*8)


def generate(path, textured):
    assert len(POS) == F and len(PATCHES) == 24
    card = PATCHES.reshape(4, 6, 3).repeat(P, axis=0).repeat(P, axis=1)
    if textured:
        # Broad silk-like gradients, finer crosshatching and microcontrast.
        y, x = np.mgrid[:4*P, :6*P]
        weave = (.12*np.sin(.24*x-.19*y) + .095*np.cos(1.31*x+.71*y)
                 + .074*np.sin(2.27*x-.93*y) + .072*np.sin(1.78*y+.05*x))
        # Within bounds at every point. All neutral samples remain neutral.
        w = weave[..., None]
        card = np.where(w > 0, card + (255-card)*w, card*(1+w))
    trajectory = positions(textured)
    wall = np.full((H, W, 3), 103., np.float32)
    # Invariant witness strips located above and below the target.
    wall[:9] = 148.
    wall[-9:] = 47.
    def shifted(ox, oy):
        base = wall.copy()
        base[oy:oy+4*P, ox:ox+6*P] = card
        return base
    static = shifted(8, 16)
    def rgba(rgb):
        return np.dstack((np.rint(rgb), np.full((H, W), 255))).astype("u1").tobytes()
    with (path / "frames.bin").open("wb") as out:
        for t, (x, y) in enumerate(trajectory):
            ix, iy = int(x), int(y)
            ax, ay = x-ix, y-iy
            # Bilinear subpixel movement. There is no change in the material.
            moving = ((1-ay)*((1-ax)*shifted(ix, iy)+ax*shifted(ix+1, iy)) +
                      ay*((1-ax)*shifted(ix, iy+1)+ax*shifted(ix+1, iy+1)))
            mask = (X+.5 >= x) & (X+.5 < x+6*P) & (Y+.5 >= y) & (Y+.5 < y+4*P)
            mv = np.zeros((H, W, 2), dtype="<f2")
            if t:
                mv[mask] = [trajectory[t-1][0]-x, trajectory[t-1][1]-y]
            out.write(rgba(moving))
            out.write(rgba(static))
            out.write(mv.tobytes())
            out.write(np.full((H, W), .7, "<f4").tobytes())
    # The stock wrapper shares the guide planes between twins. The stationary
    # twin must receive zero vectors instead. Patch only its test uploader.


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def command(argv, folder):
    r = subprocess.run(argv, cwd=folder, text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    if r.returncode or any(s in r.stdout for s in ("Validation Error", "SYNC-HAZARD", "VUID-", "FAIL")):
        raise RuntimeError(f"{argv}\n{r.stdout}")
    return r.stdout


def run(folder, args):
    tests = (args.candidate[0] / "tests").resolve()
    sys.path.insert(0, str(tests))
    import fast_compare as harness
    for key in tuple(os.environ):
        if key.startswith("NR_"):
            del os.environ[key]
    os.environ["NR_RDX_DIRECT_READBACK"] = "1"
    tags = [k for k in TAGS if getattr(args, k)]
    needle = "    read(motion, 2);"
    assert harness.WRAPPER.count(needle) == 1
    harness.WRAPPER = harness.WRAPPER.replace(needle, needle + """
    if (i >= N / 2) std::memset(motion.mapped, 0, plane);""")
    generate(folder, args.texture)
    meta = {"textured": args.texture, "tests": {s: sha(tests/s) for s in ("fast_compare.py", "fast217.cpp", "reno_gpu216_vk.cpp")},
            "inputs": {}, "frames": sha(folder/"frames.bin"), "filters": {}, "renders": {}}
    for name, shader in (("neutral", NEUTRAL), ("sharp", harness.EDIT)):
        file = folder/(name+".comp")
        file.write_text(shader)
        command(["glslangValidator", "-V", "--target-env", "vulkan1.3", file, "-o", name+".spv"], folder)
        meta["filters"][name] = sha(folder/(name+".spv"))
    for tag in tags:
        base, shaders = (p.resolve() for p in getattr(args, tag))
        source = base / "third_party/mochizuki/windows/shaders/renodx-fast/il.comp"
        hashes = {"nr_renodx.cpp": sha(base / harness.CORE / "nr_renodx.cpp"), "il.comp": sha(source)}
        for suffix, flags in (("", []), ("_ga", ["-DNR_STYLE_GRADE_CLOSED"])):
            binary = shaders/("renodx_il"+suffix+".spv")
            command(["glslangValidator", "-V", "--target-env", "vulkan1.3", *flags, "-I"+str(source.parent),
                     source, "-o", "verify.spv"], folder)
            command(["spirv-val", "--target-env", "vulkan1.3", binary], folder)
            hashes[binary.name] = sha(binary)
            if hashes[binary.name] != sha(folder/"verify.spv"):
                raise ValueError(f"{tag} source disagrees with {binary}")
        meta["inputs"][tag] = hashes
    for fmt in ("sdr", "fp16"):
        half = fmt == "fp16"
        for tag in tags:
            base, shaders = (p.resolve() for p in getattr(args, tag))
            print(fmt, tag, file=sys.stderr, flush=True)
            harness.build(folder, half, tests, base/harness.CORE, (W, H, F, 1))
            if sha(base/harness.CORE/"nr_renodx.cpp") != meta["inputs"][tag]["nr_renodx.cpp"]:
                raise ValueError("Source changed")
            def simulate(job):
                filt, mode = job
                name = "-".join((fmt, tag, filt, mode))
                out = folder/name
                command([folder/"fixture", filt+".spv", shaders, mode, out], folder)
                if out.stat().st_size != W*H*F*(12 if half else 6):
                    raise RuntimeError(name)
                digest = sha(out)
                if mode.startswith("real") and tag != "ref217":
                    if digest != meta["renders"]["-".join((fmt, "ref217", filt, mode))]:
                        raise ValueError(f"Real output changed in {tag} at {mode}")
                    out.unlink()
                return name, digest
            with ThreadPoolExecutor(max_workers=args.jobs) as pool:
                jobs = [(filt, mode+str(n)) for n in (2, 3) for mode in ("real", "fast") for filt in FILTERS]
                meta["renders"].update(pool.map(simulate, jobs))
            (folder/"renders.json").write_text(json.dumps(meta, indent=2))
    return meta


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    for name in TAGS:
        parser.add_argument("--"+name, type=Path, nargs=2, required=name != "ref221", metavar=("ROOT", "SPV"))
    parser.add_argument("--texture", action="store_true", help="Use a textured target and integer translations")
    parser.add_argument("--jobs", type=int, choices=(1, 2, 3), default=2)
    parser.add_argument("--work", type=Path, help="Keep readbacks in an empty directory")
    parser.add_argument("--analyse", action="store_true", help="Use completed readbacks from --work")
    args = parser.parse_args()
    if not __debug__:
        parser.error("Python assertions are required")
    with tempfile.TemporaryDirectory() as tmp:
        folder = (args.work or Path(tmp)).resolve()
        folder.mkdir(exist_ok=True)
        if args.analyse:
            meta = json.loads((folder/"renders.json").read_text())
        else:
            if any(folder.iterdir()):
                parser.error("Set --work to an empty directory")
            meta = run(folder, args)
        from chroma_metrics import analyse
        print(json.dumps(analyse(folder, meta), indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
```

## chroma_metrics.py

```python
"""Colour metrics for chroma.py. All outputs use the first, moving sequence
unless marked as fixed. The final control's image and guide never move.
"""
import sys

import numpy as np
from chroma import F, H, W, P, PATCHES, NAMES, GROUPS, PHASES, positions, X, Y, sha, FILTERS

MOTION = np.r_[6:21, 27:32]
FAST = np.r_[16:21, 27:32]
# A 9-pixel inset avoids intentional sharp-filter detail at the boundaries,
# even after three executions of the 3-pixel-radius filter.
YY, XX = np.mgrid[9:15, 9:15].reshape(2, 1, 1, -1)
CELL = np.arange(24)[None, :, None]
CENTER_X = P * (CELL % 6) + XX
CENTER_Y = P * (CELL // 6) + YY
SELECT = np.arange(F)[:, None, None]
def centre(trajectory):
    xy = np.floor(np.asarray(trajectory) + .5).astype(int)
    shift_x, shift_y = xy.T[:, :, None, None]
    return ((0, SELECT, CENTER_Y + shift_y, CENTER_X + shift_x),
            (1, SELECT, CENTER_Y + 16, CENTER_X + 8))
WHITE = float(np.float16(2.5375))


def areas(trajectory):
    masks = {k: [] for k in ("edges", "exposed", "wall", "witness")}
    for t, (x, y) in enumerate(trajectory):
        u, v = X+.5-x, Y+.5-y
        inside = (u >= 0) & (v >= 0) & (u < 6*P) & (v < 4*P)
        outside = np.maximum.reduce([-u, u-6*P, -v, v-4*P])
        shift = t in MOTION
        edge = np.minimum(np.abs((u+P/2) % P-P/2), np.abs((v+P/2) % P-P/2))
        masks["edges"].append(inside & (edge < 2) & shift)
        # Exclude the 1px sub-pixel transition. Exposed wall is opaque and
        # has zero flow throughout. The witness never touches the card.
        masks["exposed"].append((outside >= 1) & previous & shift if t else np.zeros_like(inside))
        masks["wall"].append((outside >= 4) & (Y >= 12) & (Y < H-12) & shift)
        masks["witness"].append(((Y == 4) | (Y == H-5)) & shift)
        previous = outside < -1
    return {k: np.stack(v) for k, v in masks.items()}


def output(raw, half):
    x = raw.astype(np.float64)
    if half:
        x = np.power(np.clip(x / 2.5375, 0, 1), 1/2.2) * 255
    return x


def basic(delta):
    abs_d = np.abs(delta)
    spread = np.ptp(delta, axis=-1)
    return {"mae": float(abs_d.mean()), "p99": float(np.percentile(abs_d, 99)),
            "peak": float(abs_d.max()), "chroma": float(spread.mean()),
            "peak_chroma": float(spread.max()), "over8": int((abs_d > 8).sum())}


def clip(raw, target, half):
    floor = raw <= 0
    ceiling = raw >= (WHITE if half else 255)
    return {"dark": int(floor.sum()), "white": int(ceiling.sum()),
            "added_dark": int(np.count_nonzero(floor & (target > 0))),
            "added_white": int(np.count_nonzero(ceiling & (target < (WHITE if half else 255)))),
            "negative": int((raw < 0).sum())}


def compare(a, r, b, half, static=None, full=False):
    moved, real, baseline = [output(x, half) for x in (a, r, b)]
    e = moved - real
    d = moved - baseline
    result = {"samples": moved.size, "changed217": int((a != b).sum()),
              "vs_real": basic(e), "vs217": basic(d), "clip": clip(a, r, half)}
    if static is not None:
        # Same material position at the same time with and without movement.
        fa, fr = static
        dyn = e - (output(fa, half) - output(fr, half))
        result["motion"] = basic(dyn)
        if full:
            result["motion_bias_rgb"] = dyn.reshape(-1, 3).mean(axis=0).tolist()
    if full:
        result["fast_rgb"] = moved.reshape(-1, 3).mean(axis=0).tolist()
        result["real_rgb"] = real.reshape(-1, 3).mean(axis=0).tolist()
        result["ref217_rgb"] = baseline.reshape(-1, 3).mean(axis=0).tolist()
        result["spread"] = {"fast": float(np.ptp(moved, axis=-1).mean()),
                            "real": float(np.ptp(real, axis=-1).mean()),
                            "ref217": float(np.ptp(baseline, axis=-1).mean())}
        # Spatial variation within individual patches, after removing the
        # intentional spatial response of the matching real pass.
        result["peak_patch_range"] = float(np.ptp(e, axis=-2).max())
    return result


def detail(a, r, b, half, centres):
    # Score identical 6x6 interiors for each patch. Keep a separate record
    # of the worst frame and patch so averages cannot hide short colour shifts.
    def inner(v):
        return v[centres[0]], v[centres[1]]
    (a, fa), (r, fr), (b, fb) = map(inner, (a, r, b))
    def score(sel, indices=slice(None)):
        ix = (sel, indices)
        return compare(a[ix], r[ix], b[ix], half, (fa[ix], fr[ix]), True)

    fixed = compare(fa[1:], fr[1:], fb[1:], half, full=True)
    fixed["neutral"] = compare(fa[1:,6:12], fr[1:,6:12], fb[1:,6:12], half, full=True)
    phases = {name: score(slice(start, end)) for name, (start, end) in PHASES.items()}
    phases["all_moving"] = score(MOTION)
    phases["fast_both"] = score(FAST)
    groups = {name: score(FAST[:, None], np.asarray(indices)[None, :]) for name, indices in GROUPS.items()}
    # Closed loop from known inputs proves that position tracking did not
    # substitute a different colour when the object changed direction.
    worst = {}
    vs217 = output(a, half) - output(b, half)
    real_error = output(a, half) - output(r, half)
    dynamic = real_error - (output(fa, half) - output(fr, half))
    for key, delta in (("motion", dynamic), ("vs217", vs217), ("vs_real", real_error)):
        patch = delta.mean(axis=2)
        for metric, values in (("rgb", np.abs(patch).max(axis=-1)), ("chroma", np.ptp(patch, axis=-1))):
            t, j = np.unravel_index(values[1:].argmax(), values[1:].shape)
            t += 1
            worst[key+"_"+metric] = {"frame": int(t), "patch": NAMES[j], "delta": patch[t,j].tolist(),
                                    "amount": float(values[t,j])}
    # Reversal and the two rapidly moving directions sample both parities.
    # Store patch-average RGB before and during motion for direct examination.
    tones = {}
    for j, name in enumerate(NAMES):
        tones[name] = {k: output(v[FAST, j], half).mean(axis=(0,1)).tolist()
                       for k, v in (("fast", a), ("real", r), ("baseline", b), ("fixed", fa))}
    # Compare consecutive frames only while their material positions are
    # the same and the image is stationary. A large residual here is visible
    # without a change in position or physical re-illumination.
    stop_frames = np.r_[21:27, 32:40]
    change = np.diff(real_error.mean(axis=2), axis=0)[stop_frames - 1]
    i, j, k = np.unravel_index(np.abs(change).argmax(), change.shape)
    f = int(stop_frames[i])
    jump = {"frame": f, "patch": NAMES[j], "channel": "RGB"[k],
            "amount": float(change[i, j, k]),
            "fast": output(a[f-1:f+1,j], half).mean(axis=1).tolist(),
            "real": output(r[f-1:f+1,j], half).mean(axis=1).tolist()}
    traces = {"fast": output(a[:, 2], half).mean(axis=1).tolist(),
              "real": output(r[:, 2], half).mean(axis=1).tolist(),
              "fixed": output(fa[:, 2], half).mean(axis=1).tolist()}
    return {"fixed": fixed, "phases": phases, "fast_groups": groups, "worst": worst,
            "stop_jump": jump, "blue": traces, "fast_colours": tones}


def analyse(folder, meta):
    tags = list(meta["inputs"])
    textured = meta.get("textured", False)
    trajectory = positions(textured)
    centres = centre(trajectory)
    masks = areas(trajectory)
    frames = np.memmap(folder/"frames.bin", shape=(F, 4, H, W, 4), dtype="u1", mode="r")
    assert sha(folder/"frames.bin") == meta["frames"]
    control = frames[:, :2].swapaxes(0, 1)[centres[1]][..., :3]
    for index in centres:
        values = frames[:, :2].swapaxes(0, 1)[index][..., :3]
        if not (values == control).all() or (not textured and not (values == PATCHES[None, :, None]).all()):
            raise RuntimeError("Target tracking failed")
    assert (frames[:, 0, :, :, :3][masks["exposed"]] == 103).all()
    settings = {
        "dimensions": [W, H, F], "trajectory": trajectory, "textured": textured, "phases_half_open": PHASES,
        "moving_frames": MOTION.tolist(), "fast_frames": FAST.tolist(),
        "card": dict(zip(NAMES, PATCHES.astype(int).tolist())),
        "groups": {k: [NAMES[i] for i in ids] for k, ids in GROUPS.items()},
        "strength": "Fast 2-pass at strength n, Real n complete passes. Same synthetic edit.",
        "control": "Same card held at (8,16) with zero vectors. All centres equal original input RGB.",
        "samples": "RGB channels. Exclude frame 0. Interior = central 6x6 of each 24x24 patch.",
        "units": "0..255 SDR. Relative FP16 display = 255*clip(x/2.5375,0,1)^(1/2.2).",
        "changed217": "Unequal raw channels before display transform versus matching Fast 2.1.17.",
        "motion": "(Fast moving - Real moving) - (Fast fixed - Real fixed), matched frame and material.",
        "chroma": "Per-pixel max(deltaRGB)-min(deltaRGB), mean over region. Zero for pure gray offsets.",
        "spread": "Mean max(RGB)-min(RGB) of each output. For gray patches this is absolute colour cast.",
        "clip": "Raw counts <=0 and >=255 SDR or >=half(2.5375) relative FP16 reference white. Added = newly at this limit vs Real. FP16 white is not a storage limit.",
        "worst": "Peak patch-mean component difference or chroma spread over frames 1..39.",
        "stop_jump": "Largest absolute change of a centre-mean Fast minus Real channel during stationary final positions. Includes the first stationary frame relative to the preceding frame at the same position.",
        "blue": "Mean RGB trace on the blue patch over all 40 frames for Fast, Real and fixed control.",
        "fixed_full": "Raw channels differing from Fast 2.1.17 on the complete stationary target, frames 1 through 39.",
        "edges": "Inner two pixels adjacent to material boundaries, moving frames.",
        "exposed": "Opaque wall now visible and formerly under the moving target. Excludes one-pixel blend.",
        "wall": "Current stationary wall at least 4 pixels from target, moving frames. May include earlier reveals.",
        "witness": "Two invariant horizontal lines above and below the moving target.",
        "real": "All Real outputs were checked for exact equality between source trees.",
        "limits": "Synthetic edits, no learned model or gameplay. Differences against Real or 2.1.17 are not ground-truth visibility."
    }
    results = {}
    for fmt in ("sdr", "fp16"):
        half = fmt == "fp16"
        results[fmt] = {}
        for filt in FILTERS:
            results[fmt][filt] = {}
            for n in ("2", "3"):
                def read(tag, mode):
                    key = "-".join((fmt, tag, filt, mode+n))
                    path = folder/key
                    if sha(path) != meta["renders"][key]:
                        raise ValueError(f"Readback changed for {key}")
                    return np.memmap(path, mode="r", dtype="<f2" if half else "u1", shape=(2,F,H,W,3))
                print("Measuring", fmt, filt, n, file=sys.stderr, flush=True)
                r, b = read("ref217", "real"), read("ref217", "fast")
                scores = results[fmt][filt][n] = {}
                for tag in tags:
                    for mode in ("real", "fast"):
                        key = "-".join((fmt, tag, filt, mode+n))
                        if key not in meta["renders"]:
                            raise RuntimeError("Incomplete renders")
                        if mode == "real" and meta["renders"][key] != meta["renders"][key.replace(tag, "ref217")]:
                            raise ValueError("Inconsistent Real outputs")
                    a = read(tag, "fast")
                    for buf in (a, r):
                        if not np.array_equal(buf[0,:6], buf[1,:6]):
                            raise ValueError(f"Unmatched initial outputs for {tag}/{fmt}/{filt}/{n}")
                    scores[tag] = detail(a, r, b, half, centres)
                    scores[tag]["fixed_full"] = {"samples": a[1,1:].size,
                                                  "changed217": int(np.count_nonzero(a[1,1:] != b[1,1:]))}
                    scores[tag]["surround"] = {name: compare(a[0][mask], r[0][mask], b[0][mask], half)
                                                for name, mask in masks.items()}
    return {"method": settings, "checksums": meta, "results": results}
```

## fast_4k.py

```python
"""Replay the 4K moving foreground with three matching stages and shaders.

See README.md. The independent input and the surrogate come from the
immutable 2.2.1 source. Output is JSON. No game or model files are loaded.
"""
import argparse
from contextlib import contextmanager
from pathlib import Path
import json
import os
import sys
import tempfile
import numpy as np


@contextmanager
def compiler_output():
    # glslangValidator writes file names to fd 1. Reserve stdout for JSON.
    sys.stdout.flush()
    saved = os.dup(1)
    try:
        os.dup2(2,1)
        yield
    finally:
        sys.stdout.flush()
        os.dup2(saved,1)
        os.close(saved)


def history(images, reference):
    """Keep RGB sums exact. The wall mask follows the actual background flow."""
    result = {}
    for f in range(3, 6):
        for j in range(0, 2160, 64):
            y, x = np.ogrid[j:min(2160, j + 64), :3840]
            t = f - 3

            def radius(u, v, time):
                return np.hypot((u - 1880 - 23.625*time)*.97,
                                np.maximum(np.abs(v - 1060 + time) - 365., 0.))

            r = radius(x, y, t)
            old = radius(x + 5.625, y + .375, t - 1)
            one, two = images[:, f, j:j+64].astype('i2')
            target = reference[0, f, j:j+64]
            masks = {'interior': r < 580, 'rim': (r >= 580) & (r < 591),
                     'uncovered': (r >= 591) & (old < 591),
                     'background': (r >= 591) & (old >= 591)}
            for k, m in masks.items():
                row = result.setdefault(k, dict(samples=0, absolute=0, peak=0, vs217=0))
                if m.any():
                    a = one[m]
                    diff = np.abs(a - two[m])
                    row['samples'] += a.size
                    row['absolute'] += int(diff.sum())
                    row['peak'] = max(row['peak'], int(diff.max()))
                    row['vs217'] += int(np.abs(a - target[m]).sum())
    for k in ('samples', 'absolute', 'vs217'):
        result[k] = sum(result[name][k] for name in masks)
    assert result['samples'] == 74649600
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--fixture', type=Path, required=True, help='2.2.1 checkout dc3148b')
    for name in ('ref217','ref22','candidate'):
        parser.add_argument('--'+name, type=Path, nargs=2, required=True, metavar=('ROOT','SPV'))
    args = parser.parse_args()
    if not __debug__:
        parser.error('Enable Python assertions')
    for key in tuple(os.environ):
        if key.startswith('NR_'):
            del os.environ[key]
    os.environ['NR_RDX_DIRECT_READBACK'] = '1'
    sys.path.insert(0, str(args.fixture.resolve() / 'tests/fast_surface'))
    import compare, large
    report = {}
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp).resolve()
        large.generate(path / 'frames.bin', 'pillar', 3840, 2160)
        references = {}
        for name in ('ref217','ref22','candidate'):
            source, shaders = getattr(args, name)
            compare.CORE = source.resolve() / 'third_party/mochizuki/windows/src/core'
            with compiler_output():
                compare.build(path, dimensions=(3840,2160,6,1), shader=compare.HERE/'tone.comp',
                              filters=('tone','alternate'))
            report[name] = {}
            for n in ('2','3'):
                key = name+n
                images = large.render(path, shaders, 'fast'+n, key, 3840, 2160)
                if name == 'ref217':
                    references[n] = images
                scores = history(images, references[n])
                report[name][n] = scores
                print(key, scores['absolute'], scores['uncovered']['absolute'], file=sys.stderr, flush=True)
                del images
                if name != 'ref217':
                    (path/key).unlink()
        references.clear()
    json.dump(report,sys.stdout,indent=2)
    print()


if __name__ == '__main__':
    main()
```

## fast_behind.py

```python
"""SDR, fixed helmet and moving wall. Two histories, identical input after the switch.

Use the dc3148b fixture and three complete source/SPIR-V pairs. For example
python3 -B fast_behind.py --fixture v221 --ref217 v217 v217/spv \
    --ref22 old22 old22/spv --candidate new22 new22/spv > behind.json

Dependencies are NumPy, Python 3.10+, g++ with Vulkan headers and loader,
glslangValidator, spirv-val and a Vulkan device such as lavapipe.
The dc3148b fixture supplies tests/fast_surface/compare.py and tone.comp.
No model inference, game data, frame generation, upscaler or scene depth.
"""
import argparse
from concurrent.futures import ThreadPoolExecutor
import contextlib
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

for name in ("OPENBLAS_NUM_THREADS", "LP_NUM_THREADS", "OMP_NUM_THREADS"):
    os.environ[name] = "1"
import numpy as np

W,H,F = 192,112,14
SPEEDS = (1.5,4.,11.)
# Repeat both directions with both odd and even switch frames.
CLIPS = [(4.,7)]+[(direction*speed,cut) for speed in SPEEDS
                  for direction in (-1,1) for cut in (7,8)]
N = len(CLIPS)
Y,X = np.mgrid[:H,:W]


def radius(x):
    return np.hypot((x-95.5)*.93,Y-53.5)


def generate(path):
    d=radius(X)
    foreground=d<24.
    glow=112*np.exp(-.32*(d-19.5)**2)+53*np.exp(-.018*((X-85)**2+(Y-44)**2))
    detail=10*np.cos(.4*Y+.1*X)+6*np.sin(.3*X-.15*Y)
    shell=(glow+detail)[...,None]
    colours=([180.,118.,45.],[29.,72.,153.])
    neutral=[76.,83.,92.]
    masks={k:np.zeros((N,F,H,W),bool) for k in ("tracked","first","wall","helmet")}
    with path.open("wb") as file:
        for i,(v,cut) in enumerate(CLIPS):
            for t in range(F):
                # At frame cut both foreground colours become the same.
                age=t-cut
                u=X-v*age
                l=22*np.sin(.08*u+.052*Y)+14*np.cos(.11*Y-.063*u)+6*np.sin(.53*u-.15*Y)
                wall=l[...,None]+np.stack((106+6*np.cos(.35*Y),94+5*np.sin(.2*u),
                                            83+8*np.cos(.14*u+.08*Y)),axis=2)
                for branch in (0,1):
                    c=neutral if age>=0 or i==0 else colours[branch]
                    rgb=np.where(foreground[...,None],shell+c,wall)
                    rgba=np.dstack([np.rint(rgb).clip(0,255),X*0+255]).astype("u1")
                    file.write(rgba.tobytes())
                # Current -> previous. Silhouette fixed, background moves by v.
                mv=np.zeros((H,W,2),dtype="<f2")
                if t: mv[~foreground,0]=-v
                file.write(mv.tobytes())
                file.write(np.ones((H,W),dtype="<f4").tobytes())  # Not bound.
                if not i or age<0:
                    continue
                masks["wall"][i,t]=~foreground
                masks["helmet"][i,t]=foreground
                if age<4:
                    # Trace back *once* to continuous wall coordinates, without
                    # rounding individual 1.5-pixel displacements. The same strip
                    # was occluded at the last unequal input and visible at cut.
                    before=radius(X-v*(age+1))<24.
                    first=radius(X-v*age)>=24.
                    tracked=before & first & ~foreground
                    if not np.any(tracked): raise RuntimeError("Empty strip")
                    masks["tracked"][i,t]=tracked
                    if age==0: masks["first"][i,t]=tracked
    return masks


def describe(x):
    return dict(total=int(x.sum()),count=x.size,changed=int(np.count_nonzero(x)),
                peak=int(x.max()),mae=float(x.mean()))


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


@contextlib.contextmanager
def quiet_compiler():
    # compare.build invokes glslangValidator with inherited stdout.
    sys.stdout.flush()
    saved=os.dup(1)
    try:
        os.dup2(2,1)
        yield
    finally:
        os.dup2(saved,1)
        os.close(saved)


def run():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--fixture",type=Path,required=True)
    for key in ("ref217","ref22","candidate"):
        p.add_argument("--"+key,type=Path,nargs=2,required=True)
    args=p.parse_args()
    for k in list(os.environ):
        if k.startswith("NR_"): del os.environ[k]
    os.environ["NR_RDX_DIRECT_READBACK"]="1"
    sys.path.insert(0,str(args.fixture.resolve()/"tests/fast_surface"))
    import compare
    groups={"all":np.arange(N)>0}
    for speed in SPEEDS:
        groups[str(speed)]=np.array([i>0 and abs(v)==speed for i,(v,cut) in enumerate(CLIPS)])
    for direction,name in ((1,"right"),(-1,"left")):
        groups[name]=np.array([i>0 and v*direction>0 for i,(v,cut) in enumerate(CLIPS)])
    report=dict(format="8-bit SDR",width=W,height=H,frames=F,velocities_and_cuts=CLIPS,
                control_index=0,tracked_frames=4,depth=False,filter="tone.comp",
                filter_sha256=digest(compare.HERE/"tone.comp"),sources={},results={})
    with tempfile.TemporaryDirectory() as temp:
        root=Path(temp)
        masks=generate(root/"frames.bin")
        report["frames_sha256"]=digest(root/"frames.bin")
        for key in ("ref217","ref22","candidate"):
            tree,shaders=(v.resolve() for v in getattr(args,key))
            compare.CORE=tree/"third_party/mochizuki/windows/src/core"
            src=tree/"third_party/mochizuki/windows/shaders/renodx-fast/il.comp"
            spv=shaders/"renodx_il.spv"
            subprocess.run(["glslangValidator","-V","--target-env","vulkan1.3","-I"+str(src.parent),
                            src,"-o",root/"check.spv"],check=True,stdout=subprocess.DEVNULL)
            subprocess.run(["spirv-val","--target-env","vulkan1.3",spv],check=True)
            if digest(root/"check.spv")!=digest(spv): raise RuntimeError("Source mismatch "+key)
            report["sources"][key]={f.name:digest(f) for f in (src,spv,compare.CORE/"nr_renodx.cpp")}
            print(key,report["sources"][key],file=sys.stderr,flush=True)
            with quiet_compiler():
                compare.build(root,dimensions=(W,H,F,N),shader=compare.HERE/"tone.comp",filters=("tone","other"))
            def job(n):
                result=subprocess.run([root/"fixture","tone.spv",shaders,"fast"+n,"out"+n],
                                      cwd=root,text=True,stdout=subprocess.PIPE,stderr=subprocess.STDOUT)
                if result.returncode or any(s in result.stdout for s in ("VUID-","SYNC-HAZARD","Validation Error","FAIL")):
                    raise RuntimeError(result.stdout)
            with ThreadPoolExecutor(max_workers=2) as pool:
                list(pool.map(job,("2","3")))
            sample={}
            for n in ("2","3"):
                a,b=np.fromfile(root/("out"+n),dtype="u1").reshape(2,N,F,H,W,3)
                if not np.array_equal(a[0],b[0]): raise RuntimeError("Control mismatch")
                if any(np.array_equal(a[i,cut-1],b[i,cut-1]) for i,(_,cut) in enumerate(CLIPS) if i):
                    raise RuntimeError("Missing foreground difference")
                error=np.abs(a.astype("i2")-b)
                scores={}
                for name,sel in groups.items():
                    scores[name]={metric:describe(error[mask & sel[:,None,None,None]])
                                  for metric,mask in masks.items()}
                scores["by_frame"]=[]
                for age in range(4):
                    t=np.arange(F)[None,:]==np.array([cut+age for _,cut in CLIPS])[:,None]
                    scores["by_frame"].append(describe(error[masks["tracked"] & t[:,:,None,None]]))
                sample[n]=scores
                print(key,n,scores["all"],file=sys.stderr,flush=True)
            report["results"][key]=sample
    print(json.dumps(report,indent=2,allow_nan=False))


if __name__=="__main__":
    run()
```

## fast_holdout.py

```python
"""Cross-check two extra SDR sets from dc3148b against independent cores."""
from pathlib import Path
import tempfile
import json
import sys
import os
import argparse
import subprocess
import numpy as np
from fast_4k import compiler_output


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--fixture', type=Path, required=True, help='2.2.1 checkout dc3148b')
    for name in ('ref217','ref22','candidate'):
        parser.add_argument('--'+name, type=Path, nargs=2, required=True, metavar=('ROOT','SPV'))
    args = parser.parse_args()
    if not __debug__:
        parser.error('Enable Python assertions')
    for key in tuple(os.environ):
        if key.startswith('NR_'):
            del os.environ[key]
    os.environ['NR_RDX_DIRECT_READBACK'] = '1'
    sys.path.insert(0, str(args.fixture.resolve() / 'tests/fast_surface'))
    import compare, holdout, blind
    from holdout import W, H, F, N, CUTS
    results = {}
    with tempfile.TemporaryDirectory() as tmp:
        p = Path(tmp).resolve()
        for group in ('ref217', 'ref22', 'candidate'):
            source, shaders = getattr(args,group)
            compare.CORE = source.resolve() / 'third_party/mochizuki/windows/src/core'
            with compiler_output():
                compare.build(p, dimensions=(W,H,F,N), shader=compare.HERE/'tone.comp',
                              filters=('tone','alternate'))
            results[group] = {}
            for suite in ('holdout','blind'):
                path = p / 'frames.bin'
                post = np.arange(F)[None,:] >= CUTS[:,None]
                post[0] = False
                areas = dict(whole=post)
                if suite == 'holdout':
                    a,b = holdout.generate(path)
                    areas.update(screen=a, tracked=b)
                else:
                    blind.generate(path)
                results[group][suite] = {}
                for n in ('2', '3'):
                    r = subprocess.run([p/'fixture','tone.spv',shaders.resolve(),'fast'+n,'readback'],
                                       cwd=p,capture_output=True,text=True)
                    output = r.stdout+r.stderr
                    if r.returncode or any(e in output for e in ('VUID-', 'SYNC-HAZARD','Validation Error','FAIL')):
                        raise RuntimeError(output)
                    a,b = np.fromfile(p/'readback',dtype='u1').reshape(2,N,F,H,W,3)
                    assert np.array_equal(a[0], b[0])
                    diff = abs(a.astype('i2')-b)
                    scores = {}
                    for key,mask in areas.items():
                        e = diff[mask]
                        scores[key] = dict(total=int(e.sum()), count=e.size, peak=int(e.max()))
                    results[group][suite][n] = scores
                    print(group,suite,n,[x['total'] for x in scores.values()],file=sys.stderr,flush=True)
    print(json.dumps(results, indent=2))


if __name__ == '__main__':
    main()
```

## fast_seams217.py

```python
"""Independent 16px grid comparison with a matching core and SPIR-V for each version.

Use alongside the candidate tests/fast_compare.py and fast_scenes.py. For example
python3 -B fast_seams217.py --ref217 path/to/217 path/to/217/spv \
  --ref22 path/to/22 path/to/22/spv --ref221 path/to/221 path/to/221/spv \
  --candidate . path/to/new/spv > results.json

Dependencies are the same as fast_compare.py plus spirv-val. Use matching
glslangValidator for input verification. A GNU linker freezes the HDR clock at
60 Hz in all four variants. Fast and Real use the same stage release, clips and
synthetic edits. No learned model or game frame is included.
"""
import argparse
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import hashlib
import json
import os
import subprocess
import sys
import tempfile

os.environ["LP_NUM_THREADS"]="1"
os.environ["OPENBLAS_NUM_THREADS"]="1"
import numpy as np

W,H,F,S = 192,112,16,4
X,Y = np.meshgrid(np.arange(W), np.arange(H))
DX,DY = 7,5


def generate(path):
    # A flat and a textured background, each with a second starting position
    # offset from the compute grid. Every clip starts with a temporal reset.
    dist=np.zeros((S,F,H,W))
    with (path / 'frames.bin').open('wb') as out:
        for s in range(S):
            xx=X-(s%2)*DX; yy=Y-(s%2)*DY
            for i in range(F):
                speed=4.25 if s<2 else 3.5
                x=xx-53-i*speed
                y=yy-45
                l=np.hypot(x*.94,y)
                d=l-22
                dist[s,i]=d
                fade=np.clip(.5-d,0,1)
                if s<2:
                    wall=np.broadcast_to([87,96,109], (H,W,3))
                else:
                    a=8*np.cos(.17*xx+.08*yy)+19*np.cos(.029*yy-.044*xx)+8*np.sin(.055*xx+.025*yy)+.09*xx
                    a+=2*np.cos(.4*yy+1.5*xx)+2*np.sin(1.9*yy-.82*xx)
                    wall=(a[...,None]+[112,81,56])
                glow=177*np.exp(-.22*(l-18)**2)+75*np.exp(-.016*((x+10)**2+(y+11)**2))
                peak=21*np.cos(.28*y)+14*np.sin(.10*x+.11*y)+5*np.cos(.8*x+.6*y)
                helm=(glow+peak)[...,None]+[53,57,66]
                for b in (0,1):
                    rgb=wall+fade[...,None]*(helm+np.array([108,-31,-18])*(b and i<7)-wall)
                    rgba=np.dstack([rgb,X*0+255]).round().clip(0,255).astype('u1')
                    out.write(rgba.tobytes())
                mv=np.stack([-speed*(d<0)*(i>0),0.*x],axis=-1).astype('<f2')
                out.write(mv.tobytes());out.write(np.where(d<0,.2,.9).astype('<f4').tobytes())
    return dist.astype('f')


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def verify(path, source, shaders, compare):
    shader = source / "third_party/mochizuki/windows/shaders/renodx-fast/il.comp"
    checks = {"nr_renodx.cpp": sha(source/compare.CORE/"nr_renodx.cpp"), "il.comp":sha(shader)}
    for suffix, flags in (("", []), ("_ga", ["-DNR_STYLE_GRADE_CLOSED"])):
        dest = path/"verify.spv"
        ref = shaders / ("renodx_il"+suffix+".spv")
        subprocess.run(["glslangValidator", "-V", "--target-env", "vulkan1.3", *flags,
                        "-I"+str(shader.parent), shader, "-o", dest], check=True, stdout=subprocess.DEVNULL)
        subprocess.run(["spirv-val", "--target-env", "vulkan1.3", ref], check=True)
        if sha(ref)!=sha(dest):
            raise ValueError(f"{ref.name} does not match its source")
        checks[ref.name] = sha(ref)
    return checks


def score(path,dist,fp16,tag,n,flat,filters):
    interior=(X>12)&(X<W-DX-12)&(Y>10)&(Y<H-DY-10)
    wall=(dist>7)&(dist<34)&interior&(np.arange(F)[None,:,None,None]>=4)
    wall[(slice(2,4) if flat else slice(0,2))] = False

    def read(group,f,mode):
        name=path/f"{group}-{f}-{mode}{n}"
        data=np.memmap(name,dtype="<f2" if fp16 else "u1",mode="r",shape=(2,S,F,H,W,3))
        rgb=data[0].astype("f")
        return np.power(np.clip(rgb/2.5375,0,1),1/2.2)*255 if fp16 else rgb

    across,nearby,wall_error,temporal=[],[],[],[]
    vs217,exact217=[],[]
    for f in filters:
        rgb=read(tag,f,"fast")
        e=rgb-read(tag,f,"real")
        diff=rgb[wall]-read("ref217",f,"fast")[wall]
        vs217.append(np.abs(diff).mean())
        exact217.append(np.mean(diff==0.0))
        wall_error.append(np.abs(e[wall]).mean())
        temporal.append(np.abs(np.diff(e,axis=1)[wall[:,1:] & wall[:,:-1]]).mean())
        for axis,grid in ((3,X),(2,Y)):
            good = wall & (grid%16==0)
            for offset in (1,-1,2):
                good &= np.roll(wall,offset,axis=axis)
            jump=np.abs(e-np.roll(e,1,axis=axis))
            across.append(jump[good])
            nearby.append(.5*(np.roll(jump,1,axis=axis)[good]+np.roll(jump,-1,axis=axis)[good]))
    a,b=np.vstack(across),np.vstack(nearby)
    if (not flat and a.size!=102438) or not a.size or not np.isfinite(a+b).all():
        raise ValueError("Unexpected coverage")
    return dict(samples=int(a.size),grid=float(a.mean()),control=float(b.mean()),
                excess=float((a-b).mean()),mae_real=float(np.mean(wall_error)),
                temporal=float(np.mean(temporal)),mae_217=float(np.mean(vs217)),
                same_217=float(np.mean(exact217)))


def main():
    tags=("ref217","candidate","ref221","ref22")
    p=argparse.ArgumentParser(description=__doc__,formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--tests",type=Path,default=Path(__file__).resolve().parent)
    p.add_argument("--jobs",type=int,choices=(1,2),default=2)
    for tag in tags:
        p.add_argument("--"+tag,type=Path,nargs=2,required=True,metavar=("ROOT","SPV"))
    args=p.parse_args()
    tests=args.tests.resolve()
    sys.path.insert(0,str(tests))
    import fast_compare as compare
    for key in list(os.environ):
        if key.startswith("NR_"):
            del os.environ[key]
    os.environ["NR_RDX_DIRECT_READBACK"]="1"
    report={"tests":{n:sha(tests/n) for n in ["fast217.cpp","fast_compare.py","fast_scenes.py","reno_gpu216_vk.cpp"]},
            "inputs":{}}
    with tempfile.TemporaryDirectory() as td:
        root=Path(td)
        for tag in tags:
            source,shaders=(p.resolve() for p in getattr(args,tag))
            report["inputs"][tag]=verify(root,source,shaders,compare)
            print(tag,report["inputs"][tag],file=sys.stderr,flush=True)
    for fp16 in (False,True):
        suite="fp16" if fp16 else "sdr"
        report[suite]={}
        with tempfile.TemporaryDirectory() as td:
            path=Path(td)
            dist=generate(path)
            report["frames"]=sha(path/"frames.bin")
            compare.build_filters(path)
            hashes={}
            for tag in tags:
                source,shaders=(p.resolve() for p in getattr(args,tag))
                print("Running",suite,tag,file=sys.stderr,flush=True)
                compare.build(path,fp16,tests,source/compare.CORE,(W,H,F,S))
                def simulate(job):
                    f,mode=job
                    out=path/f"{tag}-{f}-{mode}"
                    proc=subprocess.run([path/"fixture",f+".spv",shaders,mode,out],cwd=path,
                                        stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True)
                    if proc.returncode or any(s in proc.stdout for s in ("VUID-","Validation Error","SYNC-HAZARD")):
                        raise RuntimeError(f"{suite} {tag} {f} {mode} {proc.stdout}")
                    if out.stat().st_size!=W*H*F*S*(12 if fp16 else 6):
                        raise RuntimeError(f"Unexpected output for {tag} {mode}")
                with ThreadPoolExecutor(max_workers=args.jobs) as pool:
                    list(pool.map(simulate, [(f,m+str(n)) for m in ("fast","real") for n in (2,3) for f in compare.FILTERS]))
                report[suite][tag]={}
                for n in (2,3):
                    for f in compare.FILTERS:
                        key=f+"-real"+str(n)
                        digest=sha(path/f"{tag}-{key}")
                        if hashes.setdefault(key,digest)!=digest:
                            raise ValueError(f"Real pass output diverged for {tag} {key}")
                    for surface in ("textured","flat"):
                        k=f"{surface}{n}"
                        row=score(path,dist,fp16,tag,n,surface=="flat",compare.FILTERS)
                        report[suite][tag][k]=row
                        print(suite,tag,k," ".join(f"{s}={v:.7g}" for s,v in row.items()),file=sys.stderr,flush=True)
                if verify(path,source,shaders,compare)!=report["inputs"][tag]:
                    raise ValueError("Input changed during test")
                if tag!="ref217":
                    for item in path.glob(tag+"-*"):
                        item.unlink()
            report[suite]["real_checksums"]=hashes
    print(json.dumps(report,indent=2,allow_nan=False))


if __name__=="__main__":
    main()
```

## fast_temporal.py

```python
"""Synthetic constant-helmet SDR comparison, using independent RenoDX stages.

Repeat against source trees and matching SPIR-V sets, for example
python3 -B fast_temporal.py --fixture v221 --ref217 v217 v217/spv \
  --ref22 old22 old22/spv --ref221 v221 v221/spv \
  --candidate next next/spv > temporal.json

Use the dc3148b checkout for --fixture. The harness is tests/fast_surface/compare.py
with its unchanged fast217 Vulkan upload, model callback and readback. The two
stateless surrogate filters are tone.comp and edit.comp (default sharp variant).
Requires Python 3.10+, NumPy, g++, glslangValidator, spirv-val and Vulkan.
Set LEMMYLEVNI_VULKAN_HEADERS for Vulkan headers outside /usr/include.
No game, depth, learned model, frame generation or upscaler is involved.
"""
import argparse
from concurrent.futures import ThreadPoolExecutor
import contextlib
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
for key in ("OPENBLAS_NUM_THREADS","LP_NUM_THREADS","OMP_NUM_THREADS"):
    os.environ[key]="1"
import numpy as np

W,H,F=192,112,16
V=(0.,-1.5,1.5,-4.,4.,-11.,11.)
N=len(V)
Y,X=np.mgrid[:H,:W]
START=2
GUARD=12
TAGS=("ref217","candidate","ref22","ref221")
FILTERS={"tone":"tone.comp","sharp":"edit.comp"}


def radius(x):
    return np.hypot((x-95.5)*.93,Y-53.5)


D=radius(X)
FG=D<24.
IN=(X>=GUARD)&(X<W-GUARD)&(Y>=GUARD)&(Y<H-GUARD)


def gen(path):
    glow=112*np.exp(-.32*(D-19.5)**2)+53*np.exp(-.018*((X-85)**2+(Y-44)**2))
    detail=10*np.cos(.4*Y+.1*X)+6*np.sin(.3*X-.15*Y)
    shell=(glow+detail)[...,None]+[76.,83.,92.]
    with path.open("wb") as out:
        for v in V:
            for t in range(F):
                u=X-v*(t-7)
                lum=22*np.sin(.08*u+.052*Y)+14*np.cos(.11*Y-.063*u)+6*np.sin(.53*u-.15*Y)
                wall=lum[...,None]+np.stack((106+6*np.cos(.35*Y),94+5*np.sin(.2*u),
                                             83+8*np.cos(.14*u+.08*Y)),axis=2)
                rgb=np.where(FG[...,None],shell,wall)
                rgba=np.dstack((np.rint(rgb).clip(0,255),0*Y+255)).astype("u1")
                out.write(rgba.tobytes()*2)
                mv=np.zeros((H,W,2),dtype="<f2")
                if t:
                    mv[~FG,0]=-v
                out.write(mv.tobytes())
                out.write(np.ones((H,W),dtype="<f4").tobytes())


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


@contextlib.contextmanager
def compiler_messages():
    sys.stdout.flush()
    saved=os.dup(1)
    try:
        os.dup2(2,1)
        yield
    finally:
        os.dup2(saved,1)
        os.close(saved)


def read(folder,tag,filt,mode):
    p=folder/f"{tag}-{filt}-{mode}"
    return np.memmap(p,dtype="u1",mode="r",shape=(N,F,H,W,3))


def render(root,compare,tree,shaders,tag,sources):
    compare.CORE=tree/"third_party/mochizuki/windows/src/core"
    src=tree/"third_party/mochizuki/windows/shaders/renodx-fast/il.comp"
    spv=shaders/"renodx_il.spv"
    files=(src,spv,compare.CORE/"nr_renodx.cpp")
    sources[tag]={p.name:digest(p) for p in files}
    subprocess.run(["glslangValidator","-V","--target-env","vulkan1.3","-I"+str(src.parent),
                    src,"-o",root/"check.spv"],check=True,stdout=subprocess.DEVNULL)
    subprocess.run(["spirv-val","--target-env","vulkan1.3",spv],check=True)
    if digest(root/"check.spv")!=digest(spv):
        raise RuntimeError(f"SPIR-V source mismatch on {tag}")
    print("Stage",tag,sources[tag],file=sys.stderr,flush=True)
    with compiler_messages():
        compare.build(root,dimensions=(W,H,F,N))
        subprocess.run(["glslangValidator","-V","--target-env","vulkan1.3",
                        compare.HERE/"tone.comp","-o",root/"tone.spv"],check=True)
    def job(params):
        filt,mode=params
        out=root/f"{tag}-{filt}-{mode}"
        proc=subprocess.run([root/"fixture",filt+".spv",shaders,mode,out],
                            cwd=root,text=True,stdout=subprocess.PIPE,stderr=subprocess.STDOUT)
        if proc.returncode or any(s in proc.stdout for s in ("VUID-","SYNC-HAZARD","Validation Error","FAIL")):
            raise RuntimeError(proc.stdout)
        raw=np.memmap(out,dtype="u1",mode="r",shape=(2,N,F,H,W,3))
        if out.stat().st_size!=2*N*F*H*W*3 or not np.array_equal(raw[0],raw[1]):
            raise RuntimeError("Readback mismatch")
        del raw
        with out.open("r+b") as f:
            f.truncate(N*F*H*W*3)
        if tag!="ref217" and mode.startswith("real") and digest(out)!=digest(root/f"ref217-{filt}-{mode}"):
            raise ValueError(f"Unexpected change in Real output on {tag} {mode}")
    with ThreadPoolExecutor(max_workers=2) as pool:
        for f in FILTERS:
            list(pool.map(job,[(f,k+str(n)) for k in ("fast","real") for n in (2,3)]))
            print("Read back",tag,f,file=sys.stderr,flush=True)
    if sources[tag]!={p.name:digest(p) for p in files}:
        raise ValueError("Input changed during test")


def run():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--fixture",type=Path,required=True)
    for key in TAGS:
        p.add_argument("--"+key,nargs=2,required=True,type=Path)
    args=p.parse_args()
    for k in list(os.environ):
        if k.startswith("NR_"):
            del os.environ[k]
    os.environ["NR_RDX_DIRECT_READBACK"]="1"
    sys.path.insert(0,str(args.fixture.resolve()/"tests/fast_surface"))
    import compare
    report={"scene":{"size":[W,H],"frames":F,"velocities":V,"start":START,"guard":GUARD,
                     "depth":False,"format":"SDR UNORM8"},
            "sources":{},"controls":{},"results":{},
            "fixture_sha256":{f:digest(compare.HERE/f) for f in (*FILTERS.values(),"compare.py","fixture.in")}}
    with tempfile.TemporaryDirectory() as td:
        root=Path(td)
        gen(root/"frames.bin")
        report["inputs_sha256"]=digest(root/"frames.bin")
        for tag in TAGS:
            tree,shaders=(v.resolve() for v in getattr(args,tag))
            render(root,compare,tree,shaders,tag,report["sources"])
            print("Completed",tag,sum(x.stat().st_size for x in root.iterdir()),file=sys.stderr,flush=True)
        from temporal_scores import analyse
        report["controls"]["matching_real_sha256"]={f+str(n):digest(root/f"ref217-{f}-real{n}") for f in FILTERS for n in (2,3)}
        analyse(sys.modules[__name__],root,report)
    print(json.dumps(report,indent=2,allow_nan=False))


if __name__=="__main__":
    run()
```

## readout.py

```python
from pathlib import Path
from statistics import mean
import sys,json

d=json.loads(Path(__file__).with_name("temporal.json").read_text())
r=d["results"]
tags=("ref217","ref22","ref221","candidate")
labels={"helmet_inner":"Kask içi","helmet_rim":"Kask kenarı","wall_rim":"Duvar kenarı",
        "tracked_wall":"İzlenen duvar","revealed":"Yeni açılan şerit","after_reveal":"Sonraki üç kare"}
surfaces=list(labels)


def joint(n,ref,tag,s,region="moving"):
    rows=[r[f][str(n)][tag][ref][region][s] for f in r]
    assert rows[0]["n"]==rows[1]["n"]
    a={k:mean(x[k] for x in rows) for k in ("mae","chroma_mae")}
    a["peak"]=max(x["peak"] for x in rows)
    a["p99"]=max(x["p99"] for x in rows)
    a["fraction"]=sum(x["over2"] for x in rows)/sum(x["n"] for x in rows)
    a["bias"]=max(abs(z) for x in rows for z in x["bias_rgb"])
    for k in (1,2):
        a["t"+str(k)]=mean(x["lag"+str(k)]["mae"] for x in rows) if rows[0]["lag"+str(k)] else None
    return a


def fmt(x):
    return f"{x:.4f}".replace(".",",") if x is not None else "—"


def row(l):
    print("| "+" | ".join(l)+" |")


def head(l):
    row(l)
    row(["---"]+["---:"]*(len(l)-1))


def hdr(s):
    print("\n## "+s+"\n")


print("""# Sabit kask, hareketli zemin ve renk tutarlılığı

Bu çalışma 192×112 SDR görüntüde ekrana sabitlenen bir kaskı ve kayan dokulu bir duvarı inceler. Kaskın girdi rengi ve biçimi hiç değişmez. Duvar sağa ve sola kare başına 1,5, 4 ve 11 piksel kayar. Her 16 karelik klibin ilk iki karesi ve görüntünün en dışındaki 12 piksel değerlendirme dışıdır. Durağan bir kontrol klibi ayrıca ölçülür. Derinlik verilmez. Kaskta sıfır, duvarda gerçek kaymanın ters yönündeki hareket vektörü kullanılır.

Her sürümün RenoDX aşaması kendi çekirdeği ve gölgelendiricisiyle çalışır. Gerçek 2 ve Gerçek 3 çıktıları ayrı karşılaştırılır. Aynı girdi, aynı filtre ve aynı geçiş sayısı için dört sürümde de Gerçek çıktılar bayt düzeyinde eşittir. Tablolar, iki sentetik filtrenin mutlak hata ortalamalarına eşit ağırlık verir. Tüm değerler 0–255 ölçeğindedir.

Fark her pikselde ve kanalda Hızlı çıktısından ilgili referansı çıkararak hesaplanır. Renk bileşeni için üç kanal çiftinin hataları arasındaki mutlak farkın ortalaması alınır. Bu sayede bütün kanalları aynı miktarda değiştiren bir parlaklık farkı renk kayması olarak sayılmaz. Bu değer algısal renk uzaklığı ölçüsü değildir.

Titreşim, işaretli hatanın aynı yüzeyde bir önceki kareye göre ortalama mutlak değişimidir. Hareket eden dokunun kendisi bu ölçüme doğrudan girmez. Yarım piksellerde doğrusal ara değerleme uygulanır. İki kare aralığında tüm yer değiştirmeler tam pikseldir. Görünürlüğün kesildiği noktalar ve farklı yüzeylere taşan örnekler karşılaştırılmaz. Yeni açılan şeridin önceki karede karşılığı olmadığı için titreşim sütunu boştur.

Kenarlar siluetin iki yanındaki altışar piksellik bölgelerdir. İzlenen duvar, bu kuşağın dışındaki ve önceki iki karede de görülen bölgedir. Yeni açılan şerit, önceki karede kask arkasında kalan duvarı gösterir. Sonraki üç karedeki şerit ayrıca ölçülür. Bu son iki bölge, kenar bölgeleriyle kısmen örtüşebilir ve toplama dâhil edilmemelidir.""")
for ref in ("fast217","real"):
    hdr("Hızlı 2.1.17 ile fark" if ref=="fast217" else "Aynı güçteki Gerçek geçiş ile fark")
    cols=tags[1:] if ref=="fast217" else tags
    head(["Bölge","Güç"]+(["2.1.17"] if ref=="real" else [])+
         ["Eski 2.2","2.2.1","Aday","Aday renk bileşeni","Aday p99","Aday tepe"])
    for s in surfaces:
        for n in (2,3):
            vals=[joint(n,ref,t,s) for t in cols]
            a=vals[-1]
            row([labels[s],str(n),*(fmt(x["mae"]) for x in vals),fmt(a["chroma_mae"]),str(int(a["p99"])),str(int(a["peak"]))])
    print("\nİlk sürüm sütunları ortalama mutlak farkı, p99 sütunu iki filtrenin ayrı ayrı hesaplanan yüzde 99 sınırlarının büyüğünü verir.")
    hdr("Hızlı 2.1.17 farkının zamanla değişimi" if ref=="fast217" else "Gerçek geçiş farkının zamanla değişimi")
    head(["Bölge","Güç"]+(["2.1.17"] if ref=="real" else [])+
         ["Eski 2.2","2.2.1","Aday","Aday iki kare","Aday en büyük kanal sapması"])
    for s in surfaces:
        for n in (2,3):
            vals=[joint(n,ref,t,s) for t in cols]
            a=vals[-1]
            row([labels[s],str(n),*(fmt(x["t1"]) for x in vals),fmt(a["t2"]),fmt(a["bias"])])
    print("\nİlk sürüm sütunları tek kare aralıklı titreşim ölçümüdür. Son sütun, iki filtre ve üç renk kanalı arasında mutlak değeri en büyük işaretli ortalama sapmayı büyüklük olarak gösterir.")
hdr("Sınırlar")
print("Bu deney sabit bir kask ve sentetik bir duvar içindir. Eğitilmiş NR modeli, gerçek oyun karesi, oyuncunun monitörü, kare üretimi ve yükseltici kullanılmadı. Ayrıntılı ölçümler filtre, hız, bölge ve güce göre temporal.json dosyasındadır.")
```

## summary.py

```python
"""Print a Turkish Markdown report for chroma.py's plain and optional textured card."""
import argparse
import json
from pathlib import Path


def number(value, places=3):
    return f"{value:.{places}f}".replace(".", ",")


def count(value):
    return f"{value:,}".replace(",", ".")


def table(header, rows):
    def line(items):
        print("| " + " | ".join(items) + " |")
    print()
    line(header)
    line(["---"] + ["---:"] * (len(header) - 1))
    for row in rows:
        line(row)
    print()


def load(path, textured):
    data = json.loads(path.read_text(encoding="utf-8"))
    method = data["method"]
    if method["textured"] != textured or method["dimensions"] != [256, 128, 40]:
        raise ValueError(f"Beklenmeyen kart veya kare boyutu: {path}")
    if method["fast_frames"] != [*range(16, 21), *range(27, 32)]:
        raise ValueError(f"Hızlı hareket kareleri değişmiş: {path}")
    return data


def pairs(report, fmt, strength):
    results = report["results"][fmt]
    return [results[filt][strength] for filt in ("neutral", "sharp")]


def average(values):
    values = list(values)
    return sum(values) / len(values)


def mean_colour_distance(paired, tag):
    # Each patch average is already over the matching 10 frames and 6x6
    # centre. Take the absolute value before combining channels and filters.
    def values():
        for group in paired:
            other = group[tag]["fast_colours"]
            for name, row in group["candidate"]["fast_colours"].items():
                for a, b in zip(row["fast"], other[name]["fast"], strict=True):
                    yield abs(a - b)
    return number(average(values()))


def trace(triples):
    return " → ".join(number(rgb[2], 2) for rgb in triples[32:35])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("plain", type=Path)
    parser.add_argument("textured", type=Path, nargs="?")
    args = parser.parse_args()
    cards = {"Düz": load(args.plain, False)}
    if args.textured:
        cards["Dokulu"] = load(args.textured, True)
        for key in ("inputs", "filters", "tests"):
            if cards["Düz"]["checksums"][key] != cards["Dokulu"]["checksums"][key]:
                raise ValueError("Kartlarda aynı kaynak, gölgelendirici ve filtreler kullanılmalı")

    versions = {"ref217": "2.1.17", "ref22": "Eski 2.2"}
    if "ref221" in cards["Düz"]["checksums"]["inputs"]:
        versions["ref221"] = "2.2.1"

    movement, stops = [], []
    fixed_total = fixed_changed = 0
    for card, report in cards.items():
        for fmt in ("sdr", "fp16"):
            for strength in ("2", "3"):
                row = [card, fmt.upper(), strength + ",00"]
                paired = pairs(report, fmt, strength)
                for group in paired:
                    fixed = group["candidate"]["fixed_full"]
                    fixed_total += fixed["samples"]
                    fixed_changed += fixed["changed217"]
                fast = [group["candidate"]["phases"]["fast_both"] for group in paired]
                if any(x["samples"] != 25920 for x in fast):
                    raise ValueError("Yama örneklerinin sayısı değişmiş")
                patches = [mean_colour_distance(paired, v) for v in versions]
                mae = [number(average(x[key]["mae"] for x in fast)) for key in ("vs217", "vs_real")]
                added = [count(sum(x["clip"][key] for x in fast)) for key in ("added_dark", "added_white")]
                movement.append(row + patches + mae + [" / ".join(added)])
                peaks = [max(abs(g[v]["stop_jump"]["amount"]) for g in paired)
                         for v in [*versions, "candidate"]]
                stops.append(row + [number(p, 2) for p in peaks])

    print("# Hızlı 2 Geçiş · Renk kartı")
    print()
    if fixed_changed:
        print(f"Sabit kartta **{count(fixed_total)} kanal örneğinin {count(fixed_changed)} tanesi** "
              "yeni 2.2 ile 2.1.17 arasında farklı çıktı.")
    else:
        print(f"Sabit kartta **{count(fixed_total)} kanal örneğinin tamamı** yeni 2.2 ile 2.1.17’de aynı çıktı.")
    print("İlk kare hariç tüm görüntü, renk dönüşümünden önce karşılaştırıldı.")
    print()
    print("## Hızlı hareket")
    print()
    print("Her satırda 24 renk yamasının 6×6 merkezleri, iki filtre ve iki yönde toplam 10 kare var. "
          "Yama sütunları yeni 2.2 ile ilgili Hızlı sürümün ortalama yama renkleri arasındaki "
          "mutlak farkı gösterir. Örnek sütunlarında her kanalın mutlak farkı ayrı hesaplanıp "
          "ortalaması alınır. Gerçek karşılaştırması 2,00 için iki, 3,00 için üç geçiş kullanır.")
    keys = ["Kart", "Biçim", "Güç"]
    table(keys + ["Yama · " + v for v in versions.values()] +
          ["Örnek · 2.1.17", "Örnek · Gerçek", "Ek siyah / beyaz"], movement)
    print("Son sütun, Gerçek geçişe göre yeni 2.2’de fazladan sınıra ulaşan kanal sayısını verir "
          "(satır başına 51.840 örnek). SDR sınırları 0 ve 255. Göreli FP16’da 0 ve referans "
          "beyazı 2,5375 kullanıldı. FP16’da beyaza ulaşmak tek başına kırpılma kanıtı sayılmaz.")
    print()
    print("## Duruştaki en büyük sıçrama")
    print()
    print("Kart durduğunda yama merkezinde Hızlı ile aynı güçteki Gerçek geçiş arasındaki "
          "farkın bir kareden diğerine değişimi ölçüldü. Tablo, her sürüm için iki duruş, iki "
          "filtre ve tüm renk kanallarındaki en büyük mutlak değişimi gösteriyor.")
    table(keys + list(versions.values()) + ["Yeni 2.2"], stops)
    print("**Mavi yamanın B kanalı** · Düz kart, göreli FP16, `sharp` filtresi. "
          "İkinci duruşun 32 → 33 → 34 numaralı kareleri, ilk kare 0.")
    print()
    for n in ("2", "3"):
        blue = cards["Düz"]["results"]["fp16"]["sharp"][n]["candidate"]["blue"]
        print(f"- {n},00 güçte yeni 2.2 **{trace(blue['fast'])}**, Gerçek {trace(blue['real'])}.")
    print()
    print("Farklar 0–255 ölçeğindedir. Yama ortalamaları kısa parlamaları gizleyebilir. "
          "İki sentetik filtreyle yapılan bu Vulkan deneyi, oyundaki görünürlüğü veya eğitilmiş "
          "modelin davranışını ölçmez.")
    print()
    print("## Tekrar çalıştırma")
    print()
    print("Linux’ta Python 3.10+, NumPy, g++, GNU ld, Vulkan, glslangValidator ve spirv-val gerekir. "
          "Her kaynak klasörünün `spv` altına kendi derlenmiş RenoDX dosyalarını koyun. "
          "Üç betiği aynı klasörden çalıştırın. Ham JSON dosyaları yerel olarak üretilir.")
    print()
    print("```bash")
    cmd = "args=(--ref217 v217 v217/spv --ref22 v22 v22/spv"
    if "ref221" in versions:
        cmd += " --ref221 v221 v221/spv"
    print(cmd + " --candidate aday aday/spv)")
    print('python3 -B chroma.py "${args[@]}" > chroma.json')
    if args.textured:
        print('python3 -B chroma.py "${args[@]}" --texture > texture.json')
    print("python3 -B summary.py chroma.json" + (" texture.json" if args.textured else ""))
    print("```")


if __name__ == "__main__":
    main()
```

## temporal_scores.py

```python
"""Error statistics for fast_temporal. All RGB units refer to the 8-bit surface.

'Chroma' means the average absolute difference between pairs of RGB errors,
not perceptual Delta E. Temporal measurements compare signed errors aligned
to the moving surface. Never include a pair spanning an occlusion. For half
pixels, the previous errors use horizontal linear interpolation at lag 1.
Lag 2 keeps every displacement integral and provides a separate check.
"""
import sys
import numpy as np


def geometry(m,index):
    v=m.V[index]
    x=m.X
    d=m.D
    fg=m.FG
    valid=m.IN
    lag=[]
    for k in (1,2):
        px=x-np.where(fg,0.,k*v)
        x0=np.floor(px).astype("i4")
        x1=np.ceil(px).astype("i4")
        q0=np.clip(x0,0,m.W-1)
        q1=np.clip(x1,0,m.W-1)
        same=valid & m.IN[m.Y,q0] & m.IN[m.Y,q1]
        same &= (m.FG[m.Y,q0]==fg) & (m.FG[m.Y,q1]==fg)
        # The trajectory must stay on the same surface across both steps.
        if k==2:
            same &= lag[0][0]
        lag.append((same,q0,q1))
    exposed=(~fg)&(m.radius(x-v)<24.)
    recently=(~fg)&(~exposed)&np.logical_or.reduce([m.radius(x-j*v)<24. for j in (2,3,4)])
    masks={"helmet_inner":fg&(d<18.),"helmet_rim":fg&(d>=18.),
           "wall_rim":(~fg)&(d<30.),"tracked_wall":(~fg)&(d>=30.)&lag[1][0],
           "revealed":exposed,"after_reveal":recently}
    views={}
    for key,mask in masks.items():
        mask &= valid
        y0,x0=np.nonzero(mask)
        if not y0.size:
            continue
        temporal=[]
        for same,lo,hi in lag:
            y,x1=np.nonzero(mask&same)
            temporal.append((y,x1,lo[y,x1],hi[y,x1]))
        views[key]=((y0,x0),temporal)
    return views


def chroma_sum(rgb):
    # |r-g|+|g-b|+|r-b| = 2*(max-min). Compute the exact integer sum.
    r,g,b=rgb[...,0],rgb[...,1],rgb[...,2]
    return 2*int((np.maximum(np.maximum(r,g),b)-np.minimum(np.minimum(r,g),b)).sum())


def region(err,start,view):
    (yy,xx),lags=view
    a=err[start:,yy,xx,:]
    spatial=np.bincount(np.abs(a).ravel(),minlength=256)
    signed=a.reshape(-1,3).sum(axis=0)
    rec={"spatial":spatial,"rgb":signed,"chroma":chroma_sum(a)}
    for k,(y,x,x0,x1) in enumerate(lags,1):
        # Input times of the pair are both inside the analysis period.
        b=2*err[start+k:,y,x,:]-err[start:-k,y,x0,:]-err[start:-k,y,x1,:]
        rec[f"lag{k}"]=np.bincount(np.abs(b).ravel(),minlength=1021)
        rec[f"opponent{k}"]=chroma_sum(b)
    return rec


def stats(hist,scale):
    n=int(hist.sum())
    if n==0:
        return None
    return {"n":n,"mae":float(np.dot(hist,np.arange(hist.size)))/(n*scale),
            "p99":int(np.searchsorted(hist.cumsum(),(99*n+99)//100))/scale,
            "peak":int(np.flatnonzero(hist)[-1])/scale,
            "over2":int(hist[2*scale+1:].sum())}


def finish(records):
    combined={}
    for data in records:
        for key,record in data.items():
            if key not in combined:
                combined[key]=dict(record)
            else:
                for name,x in record.items():
                    combined[key][name]=combined[key][name]+x
    result={}
    for key,r in combined.items():
        row=stats(r["spatial"],1)
        row["bias_rgb"]=(r["rgb"]/(row["n"]//3)).tolist()
        row["chroma_mae"]=r["chroma"]/row["n"]
        for k in (1,2):
            t=stats(r[f"lag{k}"],2)
            if t:
                t["chroma_mae"]=r[f"opponent{k}"]/(2*t["n"])
            row[f"lag{k}"]=t
        result[key]=row
    return result


def analyse(m,folder,report):
    views=[geometry(m,i) for i in range(m.N)]
    groups={"stationary":[0],"moving":list(range(1,m.N))}
    for v in sorted(set(abs(v) for v in m.V if v)):
        groups[str(v)]=[i for i,x in enumerate(m.V) if abs(x)==v]
    for f in m.FILTERS:
        for n in ("2","3"):
            for tag in ("ref217","candidate","ref22","ref221"):
                fast=m.read(folder,tag,f,"fast"+n)
                for target in ("real","fast217"):
                    if tag=="ref217" and target=="fast217":
                        continue
                    ref=m.read(folder,tag,f,"real"+n) if target=="real" else m.read(folder,"ref217",f,"fast"+n)
                    raw=[]
                    for i,view in enumerate(views):
                        err=fast[i].astype("i2")-ref[i]
                        raw.append({k:region(err,m.START,v) for k,v in view.items()})
                    scores={g:finish([raw[i] for i in indices]) for g,indices in groups.items()}
                    report["results"].setdefault(f,{}).setdefault(n,{}).setdefault(tag,{})[target]=scores
                    print(f,n,tag,target,{k:round(v["mae"],5) for k,v in scores["moving"].items()},
                          file=sys.stderr,flush=True)
```
