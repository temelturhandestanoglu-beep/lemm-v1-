"""Build or check the embedded Smooth shader. Only the approved 2.0.2 branch relocation is allowed."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]
FLOW = ROOT / "OptiScaler/legacy_motion/motion"
NATIVE = FLOW.parent / "native"
HEADER = NATIVE / "F5LowShaderBytecode.h"
HLSL = FLOW / "OpticalFlow_Hlsl.h"
BASE = "35870e5c0978133f2f28b30faeb0baf8c87dbac2"
DRIVER = r"""
#include <d3dcompiler.h>
#include <fstream>
#include <iterator>
#include <cstdio>
#include <string>
int main(int argc, char** argv) {
    if (argc != 4) return 1;
    std::ifstream in(argv[1], std::ios::binary);
    std::string s((std::istreambuf_iterator<char>(in)), {});
    ID3DBlob *code = nullptr, *errors = nullptr;
    HRESULT hr = D3DCompile(s.data(), s.size(), nullptr, nullptr, nullptr, argv[2], "cs_5_0",
                            D3DCOMPILE_OPTIMIZATION_LEVEL3, 0, &code, &errors);
    if (errors) {
        std::fwrite(errors->GetBufferPointer(), 1, errors->GetBufferSize(), stderr);
        errors->Release();
    }
    if (FAILED(hr)) return 2;
    std::ofstream out(argv[3], std::ios::binary);
    out.write(static_cast<const char*>(code->GetBufferPointer()), code->GetBufferSize());
    code->Release();
    return out.flush() ? 0 : 3;
}
"""


def sha(data):
    return hashlib.sha256(data).hexdigest()


def original(p):
    return subprocess.check_output(["git", "show", BASE + ":" + p.relative_to(ROOT).as_posix()], cwd=ROOT)


def fixed(old):
    header, body = old.split(b"void Smooth(")
    start = body.index(b"    // Off:")
    end = body.index(b"    int2 hi = int2(size) - 1;")
    sync = b"    GroupMemoryBarrierWithGroupSync();\n"
    off = body[body.index(b"    if (radius == 0)", start):end]
    body = body[:start] + body[end:]
    assert body.count(sync) == 1
    # No return before the group barrier, even with a uniform radius (WARP 26100).
    comment = b"    // Keep the uniform radius-zero exit after the barrier for WARP 26100.\n"
    return header + b"void Smooth(" + body.replace(sync + b"\n", sync + b"\n" + comment + off, 1)


def expand(sources):
    chunks = {}
    for file, label in [("CameraFusion", "CAMERA_FUSION"), ("CameraModel", "CAMERA_MODEL"), ("Luma", "LUMA")]:
        raw = sources[FLOW / (file + "_Hlsl.h")].decode("utf-8-sig")
        chunks["F5LOW_" + label + "_HLSL"] = re.search(r'R"HLSL\((.*?)\)HLSL"', raw, re.S)[1]
    text = sources[HLSL].decode("utf-8-sig").split("kSource = ", 1)[1]
    pattern = r'R"HLSL\((.*?)\)HLSL"|F5LOW_[A-Z_]+_HLSL'
    return "".join(m[1] if m[1] is not None else chunks[m[0]] for m in re.finditer(pattern, text, re.S)).encode()


def region(data, name):
    start = data.index(b"unsigned char OpticalFlow_" + name.encode() + b"[] = {")
    start = data.index(b"\n", start) + 1
    return start, data.index(b"\n};", start)


def blob(data, name):
    a, b = region(data, name)
    return bytes.fromhex(data[a:b].replace(b"0x", b"").replace(b",", b"").decode())


def compile_pair(tmp, old, new, header):
    (tmp / "driver.cpp").write_bytes(DRIVER.encode())
    subprocess.run(["cl", "/nologo", "/O2", "/EHsc", "driver.cpp", "/link", "d3dcompiler.lib"], cwd=tmp, check=True)
    compiler = dict(api="D3DCompile", driver_sha256=sha((tmp / "driver.exe").read_bytes()),
                    driver_source_sha256=sha(DRIVER.encode()),
                    d3dcompiler_47_sha256=sha((Path(os.environ["SystemRoot"]) / "System32/d3dcompiler_47.dll").read_bytes()))
    results = {}
    for code in [old, new]:
        (tmp / "flow.hlsl").write_bytes(code)
        for name in ["Match", "Smooth"]:
            subprocess.run([tmp / "driver.exe", "flow.hlsl", name, "shader.bin"], cwd=tmp, check=True)
            value = (tmp / "shader.bin").read_bytes()
            assert value.startswith(b"DXBC")
            if code == old or name == "Match":
                assert blob(header, name) == value, "Original shader or Match mismatch"
            else:
                assert blob(header, name) != value
            results[name] = value
            print(sha(code), name, len(value), sha(value))
    return compiler, results


def embed(header, code):
    a, b = region(header, "Smooth")
    lines = [", ".join(f"0x{v:02x}" for v in code[i:i+19]) + "," for i in range(0, len(code), 19)]
    return header[:a] + ("    " + "\n    ".join(lines)).encode() + header[b:]


def main():
    args = argparse.ArgumentParser()
    args.add_argument("--export", type=Path, help="Create a candidate in a separate directory, using Windows MSVC")
    args.add_argument("--recompile", action="store_true")
    sel = args.parse_args()
    if not __debug__:
        raise SystemExit("Assertions must be enabled")
    old_header = original(HEADER)
    paths = [FLOW / (name + "_Hlsl.h") for name in ("CameraFusion", "CameraModel", "Luma", "OpticalFlow")]
    before = {p: original(p) for p in paths}
    after = dict(before)
    after[HLSL] = fixed(before[HLSL])
    assert after[HLSL].index(b"    if (radius == 0)", after[HLSL].index(b"void Smooth(")) > after[HLSL].index(
        b"GroupMemoryBarrierWithGroupSync()", after[HLSL].index(b"void Smooth("))
    old, new = expand(before), expand(after)
    if sel.export or sel.recompile:
        with tempfile.TemporaryDirectory() as td:
            compiler, values = compile_pair(Path(td), old, new, old_header)
    else:
        values = {name: blob(HEADER.read_bytes(), name) for name in ("Match", "Smooth")}
    assert values["Match"] == blob(old_header, "Match")
    assert sha(values["Smooth"]) == "cbd7fefce3a871e224b1cf6b4a9e96b207b92ffb24cee9722254137eefbb24f7"
    files = {HLSL: after[HLSL], HEADER: embed(old_header, values["Smooth"])}
    for name, code in values.items():
        receipt = NATIVE / ("F5" + name + "Shader.json")
        info = json.loads(original(receipt))
        assert info["expanded_source_sha256"] == sha(old)
        assert info["bytecode_sha256"] == sha(blob(old_header, name))
        for row in info["sources"]:
            data = after[ROOT / row["path"]]
            row.update(bytes=len(data), sha256=sha(data))
        info.update(expanded_source_sha256=sha(new), bytecode_sha256=sha(code), bytes=len(code))
        if sel.export:
            info["compiler"] = compiler
        else:
            info["compiler"] = json.loads(receipt.read_bytes())["compiler"]
            assert info["compiler"]["driver_source_sha256"] == sha(DRIVER.encode())
        files[receipt] = (json.dumps(info, indent=2) + "\n").encode()
    if sel.export:
        sel.export.mkdir(parents=True, exist_ok=True)
    for p, data in files.items():
        if sel.export:
            (sel.export / p.name).write_bytes(data)
        else:
            assert p.read_bytes().replace(b"\r\n", b"\n") == data, p
        print(p.name, len(data), sha(data))
    print("Smooth only, Match and all other embedded programs preserved")


if __name__ == "__main__":
    main()
