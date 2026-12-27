"""Build three separate V4 display hypotheses. No Vulkan loader or inference."""
import argparse
from hashlib import sha256
import json
import os
import re
from pathlib import Path
import shutil
import subprocess
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
FAST = ROOT / "third_party/mochizuki/windows/shaders/renodx-fast"
TEMPLATE = "9a8bfe70bcab34970bbe23c8c36079f17401de85a562c156d482ee776bc64852"
COMMON = "ff0ae263be7e901daa0fb796074dcdc9c0be215c82b5375f2002841fbf85acc8"
VARIANTS = ("chime", "swell", "lilt")
PAIR = ("renodx_il_sade.spv", "renodx_il_sade_ga.spv")
SAVE = "g_answer = a; g_frame = b; g_fresh = fresh;"
ROUTE = "else { o = pair_strength(first,o,pc.strength_delta,1.0); }"
GAIN = {
    "chime": "",
    "swell": """precise float excessOne=max(0.,2.*dot(fresh,shiftOne-fresh));
                precise float normOne=(dot(shiftOne,shiftOne)+dot(fresh,fresh))+3./(255.*255.);
                rawOne+=fresh*(excessOne/normOne);""",
    "lilt": """precise vec3 excessOne=max(vec3(0.),(2.*fresh)*(shiftOne-fresh));
                precise vec3 normOne=(shiftOne*shiftOne+fresh*fresh)+vec3(1./(255.*255.));
                rawOne+=fresh*(excessOne/normOne);""",
}
BODY = """else {
                // X=frame, I=actual network input, R=raw response. R-(I-X) equals X+(R-I).
                precise vec3 shiftOne=g_into-b.rgb;
                precise vec3 rawOne=a.rgb-shiftOne;
                @GAIN@
                precise vec3 soloOne=clamp(post(0u,b.rgb,rawOne),0.,1.);
                precise float secondOne=1.+pc.strength_delta;
                o=soloOne+secondOne*(clamp(o,0.,1.)-soloOne);
            }"""


def check(ok, msg):
    if not ok:
        raise ValueError(msg)


def sha(path):
    with path.open("rb") as f:
        h = sha256()
        for part in iter(lambda: f.read(1 << 20), b""):
            h.update(part)
    return h.hexdigest()


def generate(source, name):
    check(name in VARIANTS, "unknown model")
    check(sha256(source.encode()).hexdigest() == TEMPLATE, "Sill source changed")
    check(source.count(SAVE) == source.count(ROUTE) == 1, "unexpected source markers")
    new = source.replace(SAVE, SAVE + " g_into = into;").replace(ROUTE, BODY.replace("@GAIN@", GAIN[name]))
    for token in ("imageLoad(", "imageStore(", "texelFetch(", "barrier(", "st_meta(", "st("):
        op = re.compile(r"\b" + re.escape(token))
        check(len(op.findall(source)) == len(op.findall(new)), "new access: " + token)
    return new


def common(folder):
    files = sorted(p for p in folder.iterdir() if p.name not in PAIR)
    check(all(p.is_file() and not p.is_symlink() for p in files), "unexpected file")
    rows = "".join(f"{sha(p)}  {p.name}\n" for p in files)
    check(len(files) == 41 and sha256(rows.encode()).hexdigest() == COMMON, "support files changed")
    return files


def compile_all(template, support, out):
    check(not out.resolve().is_relative_to(ROOT), "place binaries outside the checkout")
    source = template.read_text()
    shared = common(support)
    out.mkdir(exist_ok=True, parents=True)
    check(not any(out.iterdir()), "empty output required")
    env = dict(os.environ, TMPDIR=str(out.resolve()))
    result = dict(template=TEMPLATE, common=COMMON, program=sha(Path(__file__)), shaders={},
                  compiler=subprocess.check_output(["glslangValidator", "--version"], env=env,
                                                   text=True).splitlines()[0])
    with TemporaryDirectory(dir=out) as work:
        stage = Path(work)
        for name in VARIANTS:
            folder = stage / name
            folder.mkdir()
            for file in shared:
                shutil.copyfile(file, folder / file.name)
            path = stage / (name + ".comp")
            path.write_text(generate(source, name))
            hashes = {"source": sha(path)}
            for k, target in enumerate(PAIR):
                flags = ["-DNR_STYLE_GRADE_CLOSED"] if k else []
                dest = folder / target
                subprocess.run(["glslangValidator", "-V", "--target-env", "vulkan1.3",
                                "-DLEMMY_SADE", *flags, "-I"+str(FAST), path, "-o", dest],
                               env=env, check=True)
                subprocess.run(["spirv-val", "--target-env", "vulkan1.3", dest], env=env, check=True)
                hashes[target] = sha(dest)
            common(folder)
            result["shaders"][name] = hashes
        (stage / "record.json").write_text(json.dumps(result, indent=2, sort_keys=True) + "\n")
        for item in sorted(stage.iterdir()):
            item.rename(out / item.name)
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("sill", type=Path)
    parser.add_argument("support", type=Path)
    parser.add_argument("out", type=Path)
    args = parser.parse_args()
    print(json.dumps(compile_all(args.sill, args.support, args.out), indent=2))
