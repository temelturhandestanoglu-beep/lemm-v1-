r"""Compare Fast 2/3 in three independent RenoDX source trees on Linux.

From a project root, pass each checkout and its matching compiled SPIR-V folder.
The fixture comes from this checkout's tests/fast217.cpp and reno_gpu216_vk.cpp.
Each stage is built separately, including that checkout's own headers.

python3 tests/fast_compare.py \
    --ref217 /path/to/51c9e0a /path/to/217/spv \
    --ref22 /path/to/0aecc09 /path/to/22/spv \
    --candidate . /path/to/current/spv --strict

Requires Python 3.10+, NumPy, glslangValidator, g++ with GNU ld/libstdc++,
the Vulkan loader and a compatible driver (e.g. lavapipe). Set
LEMMYLEVNI_VULKAN_HEADERS if Vulkan headers are outside /usr/include.
The JSON report on stdout records the following synthetic comparisons.

* history uses SDR. Each of the two groups has 12 scenes and one unchanged
  control. Twin sequences differ only before a cut. The fixed and stress
  metrics are the mean absolute RGB differences in exposed areas tracked
  through four frames. The post score uses all pixels from cut to end,
  including controls. The by_filter entries include exact counts and sums.
* vs217 compares the first twin against the 2.1.17 output after skipping
  each clip's first two frames. Its p99 and max fields average the separate
  filter statistics. The iso score compares the same twin after the cut
  on pixels where the 2.1.17 twins agree in every channel.
* colour_sdr and colour_fp16 measure raw channel inequality against 2.1.17
  over frames 1 through 8 of four stills and two opaque pans. The central
  pan is already included in the pan count. FP16 uses relative HDR with a
  simulated 60 Hz clock. Only error magnitudes use a display conversion.

Temporary surfaces and binaries are removed automatically.

The real Vulkan stages use two same-frame surrogate filters. These synthetic
tests cannot measure learned model response or visibility in a game.
"""
import argparse
from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

os.environ["LP_NUM_THREADS"] = "1"
os.environ["OPENBLAS_NUM_THREADS"] = "1"
import numpy as np
import fast_scenes as scenes

FILTERS = ("sharp", "soft")
CORE = Path("third_party/mochizuki/windows/src/core")

WRAPPER = r"""// Everything except scene upload and test selection comes from fast217.cpp.
bool resetFrame(unsigned i) { return i % Length == 0; }
void draw(Frame& colour, Frame& motion, Frame& depth, unsigned i, const Mode&)
{
    static std::ifstream file("frames.bin", std::ios::binary);
    constexpr size_t plane = W * H * 4;
    auto read = [&](Frame& dst, unsigned layer) {
        require(dst.pitch == W * 4, "Unexpected pitch");
        file.seekg((4 * (i % (N / 2)) + layer) * plane);
        file.read(reinterpret_cast<char*>(dst.mapped), plane);
        require(file.good(), "Incomplete surface input");
    };
#ifdef HALF_TEST
    require(colour.pitch == W * 8, "Unexpected FP16 pitch");
    std::array<uint8_t, plane> bytes;
    file.seekg((4 * (i % (N / 2)) + i / (N / 2)) * plane);
    file.read(reinterpret_cast<char*>(bytes.data()), plane);
    require(file.good(), "Incomplete FP16 input");
    for (unsigned j = 0; j < plane; ++j) {
        const _Float16 v = _Float16(j % 4 == 3 ? 1.f : 2.5375f * std::pow(bytes[j]/255.f, 2.2f));
        std::memcpy(colour.mapped + 2*j, &v, 2);
    }
#else
    read(colour, i / (N / 2));
#endif
    read(motion, 2);
    read(depth, 3);
}
// ---- run() from fast217.cpp ----
} // namespace

int main(int argc, char** argv) try
{
    require(argc == 5, "Expected filter, shader directory, mode and output");
    option("NR_RENODX_ROBUST","1");
    option("NR_RDX_CD","0");
    option("NR_RENODX_PROF","0");
    option("NR_RDX_SDR_INPLACE","1");
    Gpu gpu;
    gpu.open(false);
    Surrogate net(gpu,argv[1]);
    const std::string key(argv[3]);
    const int n=key.back()-'0';
    Mode mode{argv[3],key.starts_with("real") ? -n : key.starts_with("ext") ? 1 : 0};
    mode.strength=float(n);
    mode.depth=key.starts_with("depth");
    mode.vectors=!key.starts_with("nomv");
    std::ofstream out(argv[4],std::ios::binary);
    for (const auto& image : run(gpu,net,argv[2],mode))
        out.write(reinterpret_cast<const char*>(image.data()),image.size());
    out.close();
    require(out.good(),"Surface readback failed");
}
catch (const std::exception& e)
{
    std::fprintf(stderr,"%s\n",e.what());
    return 1;
}
"""
EDIT = r"""#version 450
layout(local_size_x=8,local_size_y=8) in;
layout(set=0,binding=0,rgba16f) uniform readonly image2D src;
layout(set=0,binding=1,rgba16f) uniform writeonly image2D dst;
vec3 tap(ivec2 p) { return imageLoad(src,clamp(p,ivec2(0),imageSize(src)-1)).rgb; }
void main(){
  ivec2 p=ivec2(gl_GlobalInvocationID.xy);
  if(any(greaterThanEqual(p,imageSize(src))))return;
  vec4 a=imageLoad(src,p); vec3 x=clamp(a.rgb,0.,1.);
  vec3 broad=(tap(p+ivec2(-3,0))+tap(p+ivec2(3,0))+tap(p+ivec2(0,-3))+tap(p+ivec2(0,3)))*.25;
  vec3 diag=(tap(p+ivec2(-1,-1))+tap(p+ivec2(1,1))+tap(p+ivec2(-1,1))+tap(p+ivec2(1,-1)))*.25;
  float lum=dot(x,vec3(.2126,.7152,.0722));
#ifdef SOFT
  vec3 delta=.22*(diag-x)+.08*(broad-x)+x*(1.-x)*(vec3(-.08,.11,.32)+.45*(x.brg-.5))+.09*(vec3(lum)-x);
#else
  vec3 contrast=clamp(x-.54*broad-.46*diag,-.12,.12);
  vec3 delta=.27*contrast+x*(1.-x)*(.58*(lum-.44)+vec3(.09,-.07,-.15))+.055*(x-x.gbr);
#endif
  imageStore(dst,p,vec4(clamp(x+delta,0.,1.),a.a));
}
"""

def build(path, fp16, tests, core, dimensions):
    width, height, length, clips = dimensions
    # Compile a temporary fixture, preserving the uploader, Vulkan operations,
    # stage, path assertions and readback of fast217. The original file is untouched.
    src = (tests / 'fast217.cpp').read_text()
    wrapper = WRAPPER.split('// ---- run() from fast217.cpp ----')
    body = src[src.index('nr::ColourFrame upload('):src.index('// Do not bless')]
    for old, new in [('target=2.f;', 'target=(mode.method==1 ? mode.strength : 2.f);'),
                     ('facts.fast_passes==2.f', 'facts.fast_passes==(mode.method==1 ? mode.strength : 2.f)')]:
        if body.count(old) != 1:
            raise RuntimeError('Unexpected fast217 fixture at ' + old)
        body = body.replace(old, new)
    if fp16:
        # Only the temporary test program changes colour format and readback.
        body = body.replace('c.bufferRowLength=f.pitch/4;', 'c.bufferRowLength=f.pitch/f.texel;')
        body = body.replace('c.bufferRowLength=colour.pitch/4;', 'c.bufferRowLength=colour.pitch/colour.texel;')
        body = body.replace('init(colour,VK_FORMAT_R8G8B8A8_UNORM);',
                            "init(colour,VK_FORMAT_R16G16B16A16_SFLOAT);"
                            "cfg.settings.linear_unit_nits=0.f;")
        body = body.replace('rgb.reserve(W*H*3);', 'rgb.reserve(W*H*6);')
        start = body.index('const auto* p=colour.mapped+colour.plane+y*colour.pitch+x*4;')
        end = body.index('rgb.insert(rgb.end(),p,p+3);', start) + len('rgb.insert(rgb.end(),p,p+3);')
        body = body[:start]+"""const auto* p=colour.mapped+colour.plane+y*colour.pitch+x*8;
                _Float16 vals[4];
                std::memcpy(vals,p,8);
                for (auto v:vals) require(std::isfinite(float(v)),"Nonfinite output");
                require(vals[3]==_Float16(1.f),"Alpha changed");
                rgb.insert(rgb.end(),p,p+6);"""+body[end:]
    cpp = (src[:src.index('constexpr unsigned W =')] +
           f'constexpr unsigned W={width}, H={height}, Length={length}, N={2*clips*length};\n' +
           src[src.index('using Image ='):src.index('int left(')] + body.join(wrapper))
    # The relative-HDR normalisation governor reads steady_clock. Allowing
    # code generation and CPU scheduling to change frame delta would
    # incorrectly count exposure drift as differences between shaders.
    linker = []
    if fp16:
        token = '        draw(colour,motion,depth,i,mode);'
        if cpp.count(token) != 1:
            raise ValueError('Unknown scene loop')
        cpp = cpp.replace(token, '        clockIndex=i;\n'+token)
        cpp = """
#include <chrono>
static unsigned clockIndex;
static unsigned callsToClock;
extern "C" std::chrono::steady_clock::time_point __wrap__ZNSt6chrono3_V212steady_clock3nowEv() noexcept {
    ++callsToClock;
    return std::chrono::steady_clock::time_point(std::chrono::nanoseconds(
        1000000000LL + (1000000000LL * clockIndex) / 60));
}
""" + cpp
        cpp = cpp.replace('    out.close();',
                          '    require(callsToClock>=N,"Missing frame clock");\n    out.close();')
        linker = ['-Wl,--wrap=_ZNSt6chrono3_V212steady_clock3nowEv']
    (path / 'fixture.cpp').write_text(('#define HALF_TEST 1\n' if fp16 else '')+cpp)
    subprocess.run([os.getenv('CXX', 'g++'), '-std=c++20', '-O2', '-pthread',
                    '-I'+os.getenv('LEMMYLEVNI_VULKAN_HEADERS', '/usr/include'),
                    '-I'+str(tests), '-I'+str(core), 'fixture.cpp', core/'nr_renodx.cpp',
                    *linker, '-l:libvulkan.so.1', '-o', 'fixture'], cwd=path, check=True)


def build_filters(path):
    shader = path / "edit.comp"
    shader.write_text(EDIT)
    for filt, defines in (("sharp", []), ("soft", ["-DSOFT"])):
        subprocess.run(["glslangValidator", "-V", "--target-env", "vulkan1.3",
                        *defines, shader, "-o", filt + ".spv"],
                       cwd=path, check=True, stdout=sys.stderr)


W, H, F = 192, 96, 9
NAMES = ("bars", "ramps", "shadows", "texture", "pan-smooth", "pan-detail")
S = len(NAMES)
Y, X = np.mgrid[:H, :W]
VECTORS = ((0, 0), (0, 0), (0, 0), (0, 0), (3, 1), (-2, -1))


def colour(i, x, y):
    tx, ty = x * (2 * np.pi / W), y * (2 * np.pi / H)
    if i == 0:
        rgb = np.array([[255, 255, 255], [248, 212, 25], [20, 233, 233], [13, 204, 59],
                        [227, 28, 202], [225, 20, 32], [30, 34, 249], [0, 0, 0]])[x // (W // 8)]
        rgb = np.where((y > 47)[..., None], rgb * .28, rgb)
    elif i == 1:
        ramp = x * 255 / (W - 1)
        rgb = np.stack([ramp, np.where(y < H / 2, ramp, 255 - ramp),
                        np.where(y < H / 2, ramp, y * 255 / (H - 1))], -1)
    elif i == 2:
        ramp = x / (W - 1)
        rgb = (ramp**2 * 35)[..., None] + [0, 2, 5] + np.sin(17 * tx + 3 * ty)[..., None] * 1.3
        rgb = np.where((y > 60)[..., None], 255 - rgb[..., ::-1], rgb)
    else:
        light = 20 * np.sin(4 * tx + ty) + 17 * np.cos(ty - 2 * tx) + 5 * np.cos(11 * tx - 7 * ty)
        detail = 13 * np.sin(37 * tx + 27 * ty) + 19 * np.cos(55 * tx - 9 * ty)
        rgb = (light + (detail if i != 4 else 0))[..., None] + np.stack(
            [115 + 42 * np.sin(tx), 141 + 38 * np.sin(ty), 99 + 25 * np.cos(ty * 2)], -1)
    return np.rint(rgb).clip(0, 255).astype("u1")


def generate_colour(path):
    with (path / "frames.bin").open("wb") as out:
        for i, (u, v) in enumerate(VECTORS):
            frame = colour(i, X, Y)
            for f in range(F):
                rgb = np.roll(frame, (v * f, u * f), axis=(0, 1))
                rgba = np.dstack([rgb, np.full((H, W), 255, dtype="u1")])
                out.write(rgba.tobytes() * 2)
                out.write(np.broadcast_to(np.array([-u, -v], "<f2") * (f > 0), (H, W, 2)).tobytes())
                out.write(np.full((H, W), .8, "<f4").tobytes())


def colour_score(folder, tag, strength, fp16):
    def read(name, filt):
        values = np.fromfile(folder / f"{name}-{filt}-{strength}", dtype="<f2" if fp16 else "u1")
        values = values.reshape(2, S, F, H, W, 3)
        if not fp16 and not np.array_equal(values[0], values[1]):
            raise RuntimeError("Twin mismatch on identical SDR input")
        return values[0]

    # Equality is checked on raw output, before display conversion.
    def display(values):
        v = values.astype("f")
        return np.power(np.clip(v / 2.5375, 0, 1), 1 / 2.2) * 255 if fp16 else v

    changed, diff = [], []
    for filt in FILTERS:
        a, b = read("ref217", filt), read(tag, filt)
        changed.append(a != b)
        diff.append(display(b) - display(a))
    changed, diff = np.stack(changed), np.stack(diff)
    result = {}
    # The 40/20 pixel insets protect a 24/8 pixel pan plus filter margins.
    # The central pan is a subset of the full pan. Exclude frame 0 in each.
    for name, idx, sy, sx in (("still", slice(4), 0, 0), ("pan", slice(4, None), 0, 0),
                              ("central_pan", slice(4, None), 20, 40)):
        region = np.s_[:, idx, 1:, sy:H-sy, sx:W-sx, :]
        x, c = diff[region], changed[region]
        result[name] = {
            "changed": int(c.sum()), "samples": c.size,
            "mae": float(np.abs(x).mean()), "peak": float(np.abs(x).max()),
            "drift": float(np.abs(x.mean(axis=(3, 4))).mean()),
            "changes_by_scene": dict(zip(NAMES[idx], map(int, c.sum(axis=(0, 2, 3, 4, 5))))),
        }
    return result


def history_score(folder, tag, strength, masks):
    length, height, width = scenes.F, scenes.H, scenes.W
    k = len(scenes.cuts)
    post = np.arange(length)[None, :] >= np.tile(scenes.cuts, 2)[:, None]

    def read(name, filt):
        data = np.memmap(folder / f"{name}-{filt}-{strength}", mode="r", dtype="u1",
                         shape=(2, 2*k, length, height, width, 3))
        return data.astype("f")

    def error(values):
        return {
            "sum": int(values.sum(dtype=np.int64)), "samples": values.size,
            "changed": int(np.count_nonzero(values)), "peak": int(values.max()),
        }

    history, colour, iso = [], [], []
    results = {}
    for filt in FILTERS:
        a, b = read(tag, filt), read("ref217", filt)
        e, d = np.abs(a[0] - a[1]), a[0] - b[0]
        if e[::k].any():
            raise RuntimeError("Identical motion controls changed")
        for j, cut in enumerate(np.tile(scenes.cuts, 2)):
            if j % k and not e[j, cut - 1].any():
                raise RuntimeError("Missing colour contrast before reveal")
        # A/B changes only the earlier foreground. Both clips have identical
        # colour, motion and depth starting at the cut. The mask follows the
        # last covered strip during its first four exposed frames.
        values = (e[:k][masks[0]], e[k:][masks[1]], e[post])
        history.append([v.mean() for v in values])
        results[filt] = dict(zip(("fixed", "stress", "post"), map(error, values)))
        for j, names in enumerate((scenes.fixed_names, scenes.stress_names)):
            results[filt][("fixed", "stress")[j]]["scenes"] = {
                name: error(e[j*k+i][masks[j, i]]) for i, name in enumerate(names) if i
            }
        # The legacy post mean includes the two unchanged controls. The
        # legacy colour probes use the first twin and skip frames 0 and 1.
        x = np.abs(d[:, 2:])
        colour.append([x.mean(), np.percentile(x, 99), np.max(x), np.mean(x == 0) * 100,
                       np.abs(d[:, 2:].mean(axis=(2, 3))).mean()])
        clear = np.max(np.abs(b[0] - b[1]), axis=-1) == 0
        iso.append(np.abs(d).mean(-1)[post][clear[post]].mean())

    # Each filter has equal weight. Preserve the original float32 reductions,
    # and expose the integer numerators and denominators for independent checks.
    return {
        "history": dict(zip(("fixed", "stress", "post"), map(float, np.mean(history, axis=0)))),
        "vs217": dict(zip(("mean", "p99", "max", "exact_percent", "bias"),
                          map(float, np.mean(colour, axis=0)))),
        "iso": float(np.mean(iso)), "by_filter": results,
    }


def run_suite(folder, args, suite):
    fp16 = suite == "colour_fp16"
    if suite == "history":
        dimensions = (scenes.W, scenes.H, scenes.F, 2 * len(scenes.cuts))
        masks = scenes.generate(folder / "frames.bin")
    else:
        dimensions = (W, H, F, S)
        generate_colour(folder)
    build_filters(folder)
    results = {}
    for tag in ("ref217", "ref22", "candidate"):
        base, shaders = getattr(args, tag)
        print(f"{suite} {tag}", file=sys.stderr, flush=True)
        build(folder, fp16, args.tests.resolve(), base.resolve() / CORE, dimensions)
        results[tag] = {}
        for n in (2, 3):
            def simulate(filt):
                outfile = folder / f"{tag}-{filt}-{n}"
                process = subprocess.run([folder / "fixture", filt + ".spv", shaders.resolve(),
                                          f"fast{n}", outfile], cwd=folder, text=True,
                                         stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
                if process.returncode or any(s in process.stdout for s in
                                             ("Validation Error", "VUID-", "SYNC-HAZARD")):
                    raise RuntimeError(f"{suite} {tag} {filt} {n}\n{process.stdout}")
                if outfile.stat().st_size != int(np.prod(dimensions)) * (12 if fp16 else 6):
                    raise RuntimeError(f"Wrong readback size for {outfile}")
            with ThreadPoolExecutor(max_workers=args.jobs) as pool:
                list(pool.map(simulate, FILTERS))
            if suite == "history":
                result = history_score(folder, tag, n, masks)
                print(n, result["history"], file=sys.stderr, flush=True)
            else:
                result = colour_score(folder, tag, n, fp16)
                print(n, {k: v["changed"] for k, v in result.items()}, file=sys.stderr, flush=True)
            results[tag][str(n)] = result
    return results


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    for name in ("ref217", "ref22", "candidate"):
        parser.add_argument("--" + name, type=Path, nargs=2, required=True, metavar=("ROOT", "SPV"))
    parser.add_argument("--tests", type=Path, default=Path(__file__).resolve().parent)
    parser.add_argument("--jobs", type=int, choices=(1, 2), default=2)
    parser.add_argument("--strict", action="store_true",
                        help="Require unchanged stills and pans and reduced history error vs 2.1.17 (at least 95 percent) and old 2.2")
    parser.add_argument("--suite", choices=("all", "history", "colour_sdr", "colour_fp16"), default="all")
    args = parser.parse_args()
    if not __debug__:
        parser.error("Python assertions are required")
    for key in tuple(os.environ):
        if key.startswith("NR_"):
            del os.environ[key]
    os.environ["NR_RDX_DIRECT_READBACK"] = "1"
    for name in ("ref217", "ref22", "candidate"):
        base, spv = getattr(args, name)
        for file in (base / CORE / "nr_renodx.cpp", spv / "renodx_il.spv"):
            if not file.is_file():
                parser.error(f"Missing {file}")
    report, failures = {}, []
    for suite in ("history", "colour_sdr", "colour_fp16"):
        if args.suite not in ("all", suite):
            continue
        with tempfile.TemporaryDirectory() as tmp:
            report[suite] = results = run_suite(Path(tmp).resolve(), args, suite)
        for n, candidate in results["candidate"].items():
            if suite == "history":
                for region in ("fixed", "stress"):
                    if candidate["history"][region] >= results["ref22"][n]["history"][region]:
                        failures.append(f"Fast {n} {region} history did not improve")
                    if candidate["history"][region] > 0.05 * results["ref217"][n]["history"][region]:
                        failures.append(f"Fast {n} {region} missed the 95 percent reduction target")
            else:
                for region in ("still", "pan", "central_pan"):
                    if candidate[region]["changed"]:
                        failures.append(f"Fast {n} {suite} {region} changed")
    json.dump(report, sys.stdout, indent=2, allow_nan=False)
    print()
    if args.strict and failures:
        raise SystemExit("\n".join(failures))


if __name__ == "__main__":
    main()
