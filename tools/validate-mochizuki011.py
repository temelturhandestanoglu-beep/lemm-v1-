#!/usr/bin/env python3
"""Audit the upstream Windows build; not a test of Lemmylevni host integration."""
import argparse
from collections import Counter
from hashlib import sha256
import re
import struct
import tempfile
from pathlib import Path, PurePosixPath
from zipfile import ZipFile

FRAME = "dlssnr-amd/shaders/frame-reuse/"
UNI = (
    "uni_field", "uni_context", "uni_edit", "uni_carry", "uni_fill",
    "uni_shown", "uni_shown16u", "uni_quant", "uni_screen", "uni_join",
    "uni_display", "uni_display16u",
)
FRAME_SHADERS = UNI + (
    "guides", "compose", "compose16u", "context", "display", "display10",
    "speed", "decide", "history_copy", "frame_copy", "history_weight",
    "frame_copy10", "scrgb_encode", "scrgb_decode", "display16u", "display16f",
    "display11f", "frame_copy16u", "frame_copy16f", "frame_copy11f",
)
assert len(FRAME_SHADERS) == len(set(FRAME_SHADERS)) == 32
DXVK_COMMIT = b"104cf5c72298db77b12e86bb5159b1b6c077c1dc"
COMMON = (
    "compat.json", "install.ps1", "install.bat", "model-tools/gpu-ids.txt",
    "dlssnr-amd/aco/rdna4/shell-aliases.txt", "model-tools/dlssnr-int4-weights.exe",
    "model-tools/dlssnr_extract_model.exe", "dxvk/d3d9.dll", "dxvk/dxgi.dll",
    "dxvk/LICENSE.txt", "dxvk/version.txt", "vulkan/vulkan-1.dll",
    "vulkan/Vulkan-Loader-LICENSE.txt", "reshade/ReShade-LICENSE.md",
    "reshade/reshade-shaders/Shaders/DLSS5_Feed.fx",
    "ini/dlssnr-amd-addon.ini", "dlssnr-amd/lang/English.txt",
    "dlssnr-amd/shaders/renodx/RenoDX-LICENSE.txt",
    "dlssnr-amd/shaders/wilsjo2/FidelityFX-FSR1-LICENSE.txt",
)
MODEL = re.compile(
    r"(?i)^(?:(?:_?nvngx|nvapi|nvidia|sl\.)[^/]*\.dll|neuralhub[^/]*\.(?:dll|exe)|[^/]*\.nrb|"
    r"CC_(?:SMALL_FP8|SILVER_AARDWOLD)[^/]*\.bin|dlssnr[^/]*\.bin)$"
)
SMALL = "CC_SMALL_FP8_OPTIMIZED"
SILVER = "CC_SILVER_AARDWOLD_OPTIMIZED"
ROOT = "dlssnr-amd/"
RDNA3 = "aco/rdna3/"
RDNA4 = "aco/rdna4/"

# v0.1.2-alpha-hotfix, windows/build/{assemble_product_data,build_package}.sh, NR_INT4=1.
# Count the actual files, including both grade variants and the motion passes.
SPV = {
    "shaders": 56, "shaders/temporal": 7, "shaders/runtime": 3,
    "shaders/renodx": 54, "shaders/wilsjo2": 33, "shaders/frame-reuse": 32,
    RDNA4 + "shaders": 54, RDNA4 + "shaders/temporal": 14, RDNA4 + "shaders/runtime": 3,
    SMALL + "/shaders": 40, SMALL + "/shaders/temporal": 14,
    SILVER + "/shaders": 58, SILVER + "/shaders/temporal": 14,
    RDNA3 + "shells": 54, RDNA3 + "shells/temporal": 9,
}
for level, count in (("", 53), (SMALL, 55), (SMALL + "-performance", 56), (SMALL + "-ultra", 66),
                     (SILVER, 57), (SILVER + "-balanced", 69), (SILVER + "-performance", 71),
                     (SILVER + "-ultra", 72)):
    folder = RDNA3 + (level + "/" if level else "") + "shaders"
    SPV[folder] = count
    SPV[folder + "/temporal"] = 11
NRP = {RDNA4 + "records": 144, RDNA3 + "records": 111, RDNA3 + "int4/records": 111}

# SHA-256 of sorted "sha256sum ./relative/path" lines. These include the marker files.
# Linux build_network.py supplies the Windows ACO shaders. Do not substitute the LLPC set.
# The only .bin payloads are 585 INT4 calibration tables for RDNA 3.
# Pin their full layout and content, including all sidecar files.
TABLES = {
    ROOT + SILVER + "-balanced/": "366fa6b7dbd01c3bae2614976d43dca89c03fb4a6e2ec8a337d94b1128534fae",
    ROOT + SILVER + "-performance/": "366fa6b7dbd01c3bae2614976d43dca89c03fb4a6e2ec8a337d94b1128534fae",
    ROOT + SILVER + "-ultra/": "c2418363c09501695c09ff32ca82c12eb8041ed065204102f791012863f513e6",
    ROOT + SMALL + "-ultra/": "68c9419cdf4b771aee25ef19d5948a8d3ea2869788c4d8d7d8c6c13035701489",
}
TREES = {
    **TABLES,
    ROOT + SMALL + "/shaders/": "002b80893b7d8bf44160f673b154fc9970bb97857288589c35f5d2bce2c6f4e7",
    ROOT + SILVER + "/shaders/": "a1cb97a8d8751fe30c9ee4e42c470d633d2f0bd335a692cb0300cb3bd6566d21",
    ROOT + RDNA4: "1820942df4e2fb386d8cd963fbf7b02a104ed2794b0583444e5c9d0646e2c58a",
    ROOT + RDNA3: "1d35be4def61a5fefc96d0e40ea04fe137b7252d41f433dc0551e7814883b491",
    SMALL + "/": "78919855a69dfd2619272376c59102e9a7e2474d18957835f86751f99a7368d1",
    SILVER + "/": "bce71f3d16a1de756776e62fd7dfe04eea884c84de2bae6fce14648f46209626",
    FRAME: "fa47b1e703d7fa657309180a424489150ce80ab2f15d1dbf1345f43b19150a88",
}


def tree_hash(files, read, prefix):
    digest = sha256()
    for name in sorted(n for n in files if n.startswith(prefix)):
        digest.update(f"{sha256(read(name)).hexdigest()}  ./{name[len(prefix):]}\n".encode())
    return digest.hexdigest()


def check_groups(files, suffix, expected):
    actual = Counter(n.rpartition("/")[0] for n in files if n.lower().endswith(suffix))
    counts = {ROOT + name: count for name, count in expected.items()}
    for group in sorted(set(actual) | set(counts)):
        if actual[group] != counts.get(group, 0):
            raise ValueError(f"{suffix} count in {group}: {actual[group]}, expected {counts.get(group, 0)}")


def check_staged(z, files, staged):
    paths = {p.relative_to(staged).as_posix() for p in staged.rglob("*") if p.is_file()}
    if files != paths:
        raise ValueError("archive/staging file list mismatch: " + min(files ^ paths))
    for n in files:
        with z.open(n) as src, (staged / n).open("rb") as dst:
            while chunk := src.read(1 << 20):
                if chunk != dst.read(len(chunk)):
                    raise ValueError("archive/staging bytes differ: " + n)
            if dst.read(1):
                raise ValueError("archive/staging bytes differ: " + n)


def need(bits):
    required = set(COMMON) | {FRAME + x + ".spv" for x in FRAME_SHADERS}
    for name in (SMALL, SILVER):
        for folder in ("", "rdna3/"):
            required.update(name + "/" + folder + name + ext for ext in (".delta", ".bin.sha256"))
    binaries = {"dxvk/d3d9.dll", "dxvk/dxgi.dll", "vulkan/vulkan-1.dll"}
    if bits == 64:
        binaries.update({"optiscaler/asi/dlssnr-amd.asi", "reshade/ReShade64.dll",
                         "reshade/dlssnr_amd.addon64"})
        required.update({"optiscaler/asi/Inter-LICENSE.txt",
                         "optiscaler/asi/DearImGui-LICENSE.txt",
                         "ini/dlssnr-amd-optiscaler.ini",
                         "ini/dlssnr-amd-optiscaler-renodx.ini"})
    elif bits == 32:
        binaries.update({"reshade/ReShade32.dll", "reshade/dlssnr_amd.addon32"})
    else:
        raise ValueError("unsupported package architecture")
    return required | binaries, binaries


def pe_machine(stream):
    head = stream.read(64)
    if len(head) != 64 or head[:2] != b"MZ":
        raise ValueError("not a DOS/PE image")
    offset = struct.unpack_from("<I", head, 60)[0]
    if offset < 64 or offset > 1024 * 1024:
        raise ValueError("invalid PE offset")
    stream.seek(offset)
    coff = stream.read(6)
    if len(coff) != 6 or coff[:4] != b"PE\0\0":
        raise ValueError("missing PE signature")
    return struct.unpack_from("<H", coff, 4)[0]


def validate(path, bits, staged=None, *, trees=TREES):
    expected, binaries = need(bits)
    with ZipFile(path) as z:
        entries = z.infolist()
        seen = set()
        files = set()
        for entry in entries:
            n = entry.filename
            parts = PurePosixPath(n).parts
            if not parts or n.rstrip("/") != "/".join(parts) or n.startswith("/") or "\\" in n or ".." in parts or ":" in n:
                raise ValueError("unsafe archive entry: " + n)
            folded = n.rstrip("/").casefold()
            if folded in seen:
                raise ValueError("duplicate archive entry: " + n)
            seen.add(folded)
            if entry.is_dir():
                continue
            files.add(n)
            if MODEL.fullmatch(parts[-1].rstrip(". ")) or (
                    folded.rstrip(". ").endswith(".bin") and not n.startswith(tuple(TABLES))):
                raise ValueError("proprietary model or unexpected binary in upstream package: " + n)
        missing = sorted(expected - files)
        if missing:
            raise ValueError("missing required files: " + ", ".join(missing))
        if z.read("dxvk/version.txt").split()[:1] != [DXVK_COMMIT]:
            raise ValueError("wrong DXVK source revision in the upstream D3D9 package")
        if bits == 32 and any(n.startswith("optiscaler/") for n in files):
            raise ValueError("64-bit OptiScaler must not be in the i686 package")
        if bits == 64 and ("reshade/ReShade32.dll" in files or
                           "reshade/dlssnr_amd.addon32" in files):
            raise ValueError("32-bit ReShade in x64 package")
        if bits == 32 and ("reshade/ReShade64.dll" in files or
                           "reshade/dlssnr_amd.addon64" in files):
            raise ValueError("64-bit ReShade in x86 package")
        for arch in ("rdna3", "rdna4"):
            prefix = "dlssnr-amd/aco/" + arch + "/"
            if not any(n.startswith(prefix) and n.endswith(".nrp") for n in files):
                raise ValueError("ACO records absent: " + arch)
        for name in ("renodx", "wilsjo2"):
            prefix = "dlssnr-amd/shaders/" + name + "/"
            if not any(n.startswith(prefix) and n.endswith(".spv") for n in files):
                raise ValueError("shader group absent: " + name)
        for n in binaries:
            with z.open(n) as f:
                if pe_machine(f) != (0x8664 if bits == 64 else 0x14c):
                    raise ValueError("wrong PE machine: " + n)
        check_groups(files, ".spv", SPV)
        check_groups(files, ".nrp", NRP)
        for n in files:
            if n.lower().endswith(".spv"):
                info = z.getinfo(n)
                with z.open(info) as f:
                    if info.file_size < 20 or info.file_size % 4 or f.read(4) != b"\x03\x02\x23\x07":
                        raise ValueError("invalid SPIR-V header: " + n)
        for prefix, digest in trees.items():
            if tree_hash(files, z.read, prefix) != digest:
                raise ValueError("SHA-256 mismatch: " + prefix)
        if staged is not None:
            check_staged(z, files, staged)
        broken = z.testzip()
        if broken:
            raise ValueError("CRC failure: " + broken)
        return len(files)


def fixture(bits):
    """Synthetic archive for the auditor, never used as a product test."""
    required, binaries = need(bits)
    values = {n: b"fixture" for n in required}
    values["dxvk/version.txt"] = DXVK_COMMIT + b" v3.2.1-11-g104cf5c72\n"
    head = bytearray(64)
    head[:2] = b"MZ"
    struct.pack_into("<I", head, 60, 64)
    for n in binaries:
        values[n] = bytes(head) + b"PE\0\0" + struct.pack("<H", 0x8664 if bits == 64 else 0x14c)
    for group, count in SPV.items():
        names = FRAME_SHADERS if ROOT + group + "/" == FRAME else range(count)
        for key in names:
            values[f"{ROOT}{group}/{key}.spv"] = b"\x03\x02\x23\x07" + bytes(16)
    for group, count in NRP.items():
        for key in range(count):
            values[f"{ROOT}{group}/{key}.nrp"] = b"fixture"
    return values


def self_test():
    with tempfile.TemporaryDirectory() as d:
        p = Path(d) / "fixture.zip"
        checked = 0
        def run(values, bits, error=None, staged=None):
            nonlocal checked
            checked += 1
            with ZipFile(p, "w") as z:
                for n, b in values.items():
                    z.writestr(n, b)
            try:
                validate(p, bits, staged, trees=trees)
            except ValueError as exc:
                if error is None or error not in str(exc):
                    raise
            else:
                if error is not None:
                    raise AssertionError("validator accepted: " + error)
        for bits in (32, 64):
            good = fixture(bits)
            trees = {prefix: tree_hash(good, good.__getitem__, prefix) for prefix in TREES}
            run(good, bits)
            for wrong in (b"", b"167f9de16", DXVK_COMMIT[:-1] + b"0", DXVK_COMMIT + b"bad"):
                run({**good, "dxvk/version.txt": wrong}, bits, "wrong DXVK")
            for name in ("aco-cache/r4-small.nrb", "optiscaler/release/nvngx_dlssg.dll",
                         "OptiScaler/sl.dlss.dll", "unknown.bin",
                         "CC_SILVER_AARDWOLD_OPTIMIZED.bin", "dlssnr_on_amd_weights.bin"):
                run({**good, name: b"x"}, bits, "proprietary model")
            run({**good, ROOT + SMALL + "-ultra/renamed.bin": b"x"}, bits, "SHA-256 mismatch")
            for name in (SMALL, SILVER):
                shader = ROOT + name + "/shaders/0.spv"
                run({n:b for n,b in good.items() if n != shader}, bits, ".spv count")
                run({**good, shader: good[shader][:-1] + b"x"}, bits, "SHA-256 mismatch")
                run({**good, name + "/" + name + ".delta": b"x"}, bits, "SHA-256 mismatch")
            record = ROOT + RDNA4 + "records/0.nrp"
            run({**good, record: b"fixturf"}, bits, "SHA-256 mismatch")
            run({n:b for n,b in good.items() if n != record}, bits, ".nrp count")
            run({**good, FRAME + "extra.spv": good[shader]}, bits, ".spv count")
            stage = Path(d) / str(bits)
            for n, data in good.items():
                (stage / n).parent.mkdir(parents=True, exist_ok=True)
                (stage / n).write_bytes(data)
            run(good, bits, staged=stage)
            (stage / record).write_bytes(b"bad")
            run(good, bits, "archive/staging bytes differ", staged=stage)
            for shader in FRAME_SHADERS:
                name = FRAME + shader + ".spv"
                run({n:b for n,b in good.items() if n != name}, bits, "missing required files")
                run({**good, name: b"broken"}, bits, "invalid SPIR-V")
            run({**good, "dlssnr-amd/CC_SMALL_FP8.bin": b"x"}, bits, "proprietary model")
            run({**good, "../escape": b"x"}, bits, "unsafe archive entry")
            run({**good, "DXVK/D3D9.DLL": b"x"}, bits, "duplicate archive entry")
            run({**good, "dxvk/d3d9.dll": fixture(96-bits)["dxvk/d3d9.dll"]},
                bits, "wrong PE machine")
            run({**good, FRAME + "uni_edit.spv": b"broken"}, bits, "invalid SPIR-V")
            run({n:b for n,b in good.items() if not n.startswith("dlssnr-amd/aco/rdna3/")},
                bits, "ACO records absent")
        run({**fixture(32), "optiscaler/OptiScaler.dll": b"x"}, 32, "64-bit OptiScaler")
    print(f"{checked} package auditor fixture checks passed (32 Frame Reuse variants per architecture)")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--self-test", action="store_true")
    parser.add_argument("--staged", type=Path, help="compare every file with the build tree")
    parser.add_argument("package", nargs="?", type=Path)
    parser.add_argument("bits", nargs="?", type=int, choices=(32, 64))
    args = parser.parse_args()
    if args.self_test:
        self_test()
    elif args.package is not None and args.bits is not None:
        count = validate(args.package, args.bits, args.staged)
        print(f"{args.bits}-bit upstream candidate: {count} files, {sum(SPV.values())} SPIR-V, "
              f"{sum(NRP.values())} ACO records verified")
    else:
        parser.error("provide --self-test or PACKAGE BITS")
