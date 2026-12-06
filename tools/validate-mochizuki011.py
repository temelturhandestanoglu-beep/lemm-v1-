#!/usr/bin/env python3
"""Audit the upstream Windows build; not a test of Lemmylevni host integration."""
import argparse
import io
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
COMMON = (
    "compat.json", "install.ps1", "install.bat",
    "model-tools/dlssnr_extract_model.exe", "dxvk/d3d9.dll", "dxvk/dxgi.dll",
    "dxvk/LICENSE.txt", "dxvk/version.txt", "vulkan/vulkan-1.dll",
    "vulkan/Vulkan-Loader-LICENSE.txt", "reshade/ReShade-LICENSE.md",
    "reshade/reshade-shaders/Shaders/DLSS5_Feed.fx",
    "ini/dlssnr-amd-addon.ini", "dlssnr-amd/lang/English.txt",
    "dlssnr-amd/shaders/renodx/RenoDX-LICENSE.txt",
    "dlssnr-amd/shaders/wilsjo2/FidelityFX-FSR1-LICENSE.txt",
)
MODEL = re.compile(
    r"(?i)^(?:nvngx_dlssnr[^/]*\.dll|neuralhub_host\.dll|"
    r"CC_(?:SMALL_FP8|SILVER_AARDWOLD)(?:_[A-Z0-9]+)*\.bin|"
    r"dlssnr(?:-small)?\.bin)$"
)


def need(bits):
    required = set(COMMON) | {FRAME + x + ".spv" for x in FRAME_SHADERS}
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


def validate(path, bits):
    expected, binaries = need(bits)
    with ZipFile(path) as z:
        entries = z.infolist()
        seen = set()
        files = set()
        for entry in entries:
            n = entry.filename
            parts = PurePosixPath(n).parts
            if not parts or n.startswith("/") or "\\" in n or ".." in parts or ":" in n:
                raise ValueError("unsafe archive entry: " + n)
            folded = n.rstrip("/").casefold()
            if folded in seen:
                raise ValueError("duplicate archive entry: " + n)
            seen.add(folded)
            if entry.is_dir():
                continue
            files.add(n)
            if MODEL.fullmatch(PurePosixPath(n).name):
                raise ValueError("proprietary model in upstream package: " + n)
        missing = sorted(expected - files)
        if missing:
            raise ValueError("missing required files: " + ", ".join(missing))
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
        for n in FRAME_SHADERS:
            info = z.getinfo(FRAME + n + ".spv")
            with z.open(info) as f:
                if info.file_size < 20 or info.file_size % 4 or f.read(4) != b"\x03\x02\x23\x07":
                    raise ValueError("invalid SPIR-V header: " + n)
        broken = z.testzip()
        if broken:
            raise ValueError("CRC failure: " + broken)
        return len(files)


def fixture(bits):
    """Synthetic archive for the auditor, never used as a product test."""
    required, binaries = need(bits)
    values = {n: b"fixture" for n in required}
    head = bytearray(64)
    head[:2] = b"MZ"
    struct.pack_into("<I", head, 60, 64)
    for n in binaries:
        values[n] = bytes(head) + b"PE\0\0" + struct.pack("<H", 0x8664 if bits == 64 else 0x14c)
    for n in FRAME_SHADERS:
        values[FRAME + n + ".spv"] = b"\x03\x02\x23\x07" + bytes(16)
    for n in ("rdna3", "rdna4"):
        values["dlssnr-amd/aco/" + n + "/records/fixture.nrp"] = b"fixture"
    for n in ("renodx", "wilsjo2"):
        values["dlssnr-amd/shaders/" + n + "/fixture.spv"] = b"fixture"
    return values


def self_test():
    with tempfile.TemporaryDirectory() as d:
        p = Path(d) / "fixture.zip"
        def run(values, bits, error=None):
            with ZipFile(p, "w") as z:
                for n, b in values.items():
                    z.writestr(n, b)
            try:
                validate(p, bits)
            except ValueError as exc:
                if error is None or error not in str(exc):
                    raise
            else:
                if error is not None:
                    raise AssertionError("validator accepted: " + error)
        for bits in (32, 64):
            good = fixture(bits)
            run(good, bits)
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
    print("143 package auditor fixture checks passed (32 shader variants per architecture)")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--self-test", action="store_true")
    parser.add_argument("package", nargs="?", type=Path)
    parser.add_argument("bits", nargs="?", type=int, choices=(32, 64))
    args = parser.parse_args()
    if args.self_test:
        self_test()
    elif args.package is not None and args.bits is not None:
        print(f"{args.bits}-bit upstream candidate: {validate(args.package, args.bits)} files verified")
    else:
        parser.error("provide --self-test or PACKAGE BITS")
