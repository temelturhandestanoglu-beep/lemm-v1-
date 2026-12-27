"""Prepare the stock Linux trained host and independent RenoDX overlays. Never runs Vulkan."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import struct
import subprocess
import tempfile
import zipfile

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
REAL = HERE.parent / "real"
CORE = REPO / "third_party/mochizuki/windows/src/core"
RUNTIME = REPO / "tools/build-mochizuki-runtime.cmd"
GLSLANG = Path("/workspace/scratch/lavastudy/root/usr/bin/glslangValidator")
DEFAULT = Path("/workspace/scratch/mochi40")
ARCHIVE = "Lemmylevni-2.1.19-Tam-Kurulum.zip"
ZIP_SHA = "1cece6cf5deb8fc5e1234eb1130c853fb0b003cee8d1304c8c76f364191cffda"
MODEL = {
    "small": ("dlssnr-small.bin", "7e966e2639dbec6596aa0bac3b8761137d2c40ca8cb4aca30df7ca10043c6e33"),
    "silver": ("dlssnr.bin", "2b41c888cf4155b8958c665ba64018ab0bd25c85fc71a2b6db86d0d04d1f7fbd"),
}
PAIR = ("renodx_il_sade.spv", "renodx_il_sade_ga.spv")
PAIRS = {
    "v3": ("v3", "9ecd609fc2ba1fd06f8493d9cf26c4a6bbeb75ae5aaa8f8eadfe6f066fd03aea",
           "78e55fef997a982fb842a45b918936c5079236b29384e2043649476e4c159e71"),
    "spar": ("spar36/spar", "a1b40afbe40ccbbce083376870699ade47a960959443f8e96e1f339c5fce8e81",
             "3d9b74f4a00295ec5f8eb2cb367756178ae3d7f498ec3d67ffd8664b2b595513"),
    "keel38": ("keel38/keel38", "9102629039d07f28ac0e37226e2b3811359e321a0b99d57f7fde5ade03aef23d",
               "f3802a1e2114bb12343c08d117d576b4baaa703c006040255d8535225c5b1717"),
    "sill": ("sill39/sill", "6a5d94a89e0d1a55b4746a50a50ce6512b68955dd28920d798543a53d92c0e2f",
             "28b9716d350baf5cf223e74ec831e8772c4a3fe48447d411c3b76084f668efab"),
}


def check(ok, message):
    if not ok:
        raise ValueError(message)


def sha(path):
    with path.open("rb") as f:
        h = hashlib.sha256()
        for chunk in iter(lambda: f.read(2**20), b""):
            h.update(chunk)
    return h.hexdigest()


def directory_files(directory):
    check(directory.is_dir() and not directory.is_symlink(), f"Bad directory: {directory}")
    items = {}
    for f in sorted(directory.iterdir()):
        check(f.is_file() and not f.is_symlink(), f"Bad file: {f}")
        items[f.name] = sha(f)
    return items


def archive_files(archive):
    check(sha(archive) == ZIP_SHA, f"Unexpected installer: {archive}")
    prefix = "dlssnr-amd/shaders/renodx/"
    with zipfile.ZipFile(archive) as z:
        return {entry.filename[len(prefix):]: hashlib.sha256(z.read(entry)).hexdigest()
                for entry in z.infolist() if entry.filename.startswith(prefix) and not entry.is_dir()}


def stage(out, assets, pairs, *, verify=False):
    """Create immutable copies. Use the archive inventory as the source of truth."""
    stock = archive_files(assets / ARCHIVE)
    check(all(stock.get(n) == h for n, h in zip(PAIR, PAIRS["v3"][1:])), "V3 differs from archive")
    for model, (name, pin) in MODEL.items():
        data = assets / model / "dlssnr-amd"
        weight = data / name
        check(not weight.is_symlink() and sha(weight) == pin, f"Incorrect model: {weight}")
        check(directory_files(data / "shaders/renodx") == stock, f"Altered RenoDX: {model}")
    source = assets / "small/dlssnr-amd/shaders/renodx"
    result = {}
    for method, (path, *pins) in PAIRS.items():
        pair = pairs / path
        target = out / "renodx" / method
        expected = dict(stock, **dict(zip(PAIR, pins)))
        for name in PAIR:
            check(sha(pair / name) == expected[name], f"Unexpected SPIR-V: {pair / name}")
            subprocess.run(["spirv-val", "--target-env", "vulkan1.3", pair / name], check=True)
        if not verify and not target.exists():
            target.parent.mkdir(parents=True, exist_ok=True)
            with tempfile.TemporaryDirectory(dir=target.parent) as tmp:
                staged = Path(tmp) / method
                staged.mkdir()
                for name in expected:
                    shutil.copyfile((pair if name in PAIR else source) / name, staged / name)
                check(directory_files(staged) == expected, f"Copy mismatch: {method}")
                staged.rename(target)
        check(directory_files(target) == expected, f"Altered overlay: {method}")
        result[method] = {"directory": str(target), "shaders": expected}
    return result


SOURCES = (REAL / "trained.cpp", CORE / "nr_runtime.cpp", CORE / "nr_native_plan.cpp",
           CORE / "nr_renodx.cpp")
SHADERS = (CORE / "stage_stats.comp", CORE / "seq_scrub.comp", REAL / "wave32.comp")
HEADERS = tuple(p.stem + ".h" for p in SHADERS)
PRODUCTS = HEADERS + ("trained",)


def defines(text):
    rows = re.findall(r'^set "NR_DEFINES=(.*)"\r?$', text, re.M)
    check(len(rows) == 1, "Expected exactly one NR_DEFINES")
    fields = rows[0].split()
    check(fields and all(re.fullmatch(r"/DNR_\w+=\d+", f) for f in fields), "Unexpected NR_DEFINES")
    check(len(set(f.split("=")[0] for f in fields)) == len(fields), "Duplicate macro")
    return ["-DNR_INT4=1", *["-D" + f[2:] for f in fields]]


def compile_args(out):
    args = [os.environ.get("CXX", "g++"), "-std=c++20", "-O0", *defines(RUNTIME.read_text())]
    includes = [REPO / "tests", CORE, out]
    if os.environ.get("LEMMYLEVNI_VULKAN_HEADERS"):
        includes.append(os.environ["LEMMYLEVNI_VULKAN_HEADERS"])
    return args + ["-I" + str(f) for f in includes] + list(map(str, SOURCES))


def inspect_host(out):
    binary = out / "trained"
    check(os.access(binary, os.X_OK), "Host is not executable")
    host = binary.read_bytes()
    check(host.startswith(b"\x7fELF") and b"--probe" in host and b"shuffle-mask=%08x" in host,
          "Missing probe entry")
    hashes = {}
    for header in HEADERS:
        words = [int(x, 16) for x in re.findall(r"0x[0-9a-fA-F]+", (out / header).read_text())]
        spv = struct.pack(f"<{len(words)}I", *words)
        check(words and spv in host, f"{header} differs from embedded SPIR-V")
        subprocess.run(["spirv-val", "--target-env", "vulkan1.3", "-"], input=spv, check=True)
        if header == "wave32.h":
            asm = subprocess.check_output(["spirv-dis", "-"], input=spv).decode()
            check(" LocalSize 32 1 1\n" in asm and " OpGroupNonUniformShuffle " in asm,
                  "Probe must dispatch 32 lanes and shuffle")
        hashes[header] = hashlib.sha256(spv).hexdigest()
    return hashes


def build_host(out, glslang):
    """Publish only checked files. Existing host may be in use, so never replace it."""
    with tempfile.TemporaryDirectory(dir=out) as tmp:
        staging = Path(tmp)
        env = dict(os.environ, TMPDIR=tmp)
        for shader in SHADERS:
            subprocess.run([glslang, "--target-env", "vulkan1.3", "--vn", "mz_" + shader.stem,
                            "-o", staging / (shader.stem + ".h"), shader], check=True, env=env)
        subprocess.run(compile_args(staging) + ["-pthread", "-ldl", "-l:libvulkan.so.1",
                                               "-o", staging / "trained"], check=True, env=env)
        inspect_host(staging)
        for file in PRODUCTS:
            previous = out / file
            if previous.exists():
                check(sha(previous) == sha(staging / file), f"{file} differs, choose another --out")
        for file in PRODUCTS:
            if not (out / file).exists():
                os.link(staging / file, out / file)


def source_files(out):
    """Resolve active includes with the same defines and paths used by the compiler."""
    deps = subprocess.check_output(compile_args(out) + ["-MM"], text=True)
    inputs = {RUNTIME, *SHADERS, *SOURCES, Path(__file__).resolve()}
    for row in deps.replace("\\\n", " ").splitlines():
        for dep in row.split(":", 1)[1].split():
            file = Path(dep).resolve()
            if file.parent != out:
                inputs.add(file)
    return {str(file): sha(file) for file in sorted(inputs)}


def record(out, glslang):
    return {
        "toolchain": {str(tool): subprocess.check_output([tool, "--version"], text=True).splitlines()[0]
                      for tool in (compile_args(out)[0], glslang, "spirv-val", "spirv-dis")},
        "sources": source_files(out), "compiler": compile_args(out),
        "files": {name: sha(out / name) for name in PRODUCTS},
        "embedded_spirv": inspect_host(out),
    }


def commands(out, assets, overlays, frames):
    check(4 <= frames <= 10000, "Expected 4..10000 frames")
    return [{"model": model, "method": method, "env": {"SADE_STRENGTH": "3"},
             "argv": [str(out / "trained"), str(assets / model), row["directory"], model, str(frames)]}
            for model in MODEL for method, row in overlays.items()]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=DEFAULT / "build")
    parser.add_argument("--assets", type=Path, default=DEFAULT / "assets")
    parser.add_argument("--pairs", type=Path, default=Path("/workspace/scratch"))
    parser.add_argument("--glslang", type=Path, default=GLSLANG)
    parser.add_argument("--host-only", action="store_true", help="omit weights and RenoDX assets")
    parser.add_argument("--verify", action="store_true", help="read-only verification of a prior build")
    args = parser.parse_args()
    out, assets = args.out.resolve(), args.assets.resolve()
    check(not out.is_relative_to(REPO), "Use an --out outside this checkout")
    if not args.verify:
        out.mkdir(parents=True, exist_ok=True)
        build_host(out, args.glslang)
    host = record(out, args.glslang)
    print(f"{out}/trained --probe", host["files"]["trained"], flush=True)
    manifest = out / ("host.json" if args.host_only else "build.json")
    if not args.host_only:
        overlays = stage(out, assets, args.pairs.resolve(), verify=args.verify)
        host.update(archive_sha256=ZIP_SHA, models=MODEL, renodx=overlays,
                    smoke_commands=commands(out, assets, overlays, 4))
    content = json.dumps(host, indent=2, sort_keys=True) + "\n"
    if args.verify or manifest.exists():
        check(content == manifest.read_text(), f"Mismatch: {manifest}")
    else:
        with manifest.open("x") as f:
            f.write(content)
    print("Verified build inputs and artifacts, no GPU execution:", manifest, sha(manifest))


if __name__ == "__main__":
    main()
