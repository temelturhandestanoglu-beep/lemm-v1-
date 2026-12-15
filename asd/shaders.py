"""Build the lab's original shaders. Arguments: path to dxc.exe, path to fxc.exe."""
from hashlib import sha256
from pathlib import Path
import struct
import subprocess
import sys
import time


OUT = Path("shaders")
CS_ROOT = '[RootSignature("UAV(u0)")]'
GFX_ROOT = '[RootSignature("RootFlags(ALLOW_INPUT_ASSEMBLER_INPUT_LAYOUT)")]'


def compute(i, signature=True):
    return f"""RWStructuredBuffer<uint> dataOut : register(u0);
{CS_ROOT if signature else ""}
[numthreads(64, 1, 1)]
void main(uint3 tid : SV_DispatchThreadID) {{
    uint v = (tid.x ^ {12345 + 37 * i}u) * {1009 + 2 * i}u;
    dataOut[tid.x] = v ^ (v >> {3 + i % 13});
}}
"""


def vertex(i):
    # Attribute layout must agree with make_case() in cases.h.
    extra = ", float4 tint : COLOR0" if i % 2 else ""
    color = "tint" if i % 2 else "float4(abs(p), 1.0)"
    return f"""struct Varyings {{ float4 pos : SV_Position; float4 col : COLOR0; }};
{GFX_ROOT}
Varyings main(float3 p : POSITION{extra}) {{
    Varyings result;
    result.pos = float4(p * {0.50 + 0.01 * i:.2f}, 1.0);
    result.col = {color};
    return result;
}}
"""


def pixel(i):
    return f"""{GFX_ROOT}
float4 main(float4 pos : SV_Position, float4 col : COLOR0) : SV_Target0 {{
    return float4(col.rgb * {0.60 + 0.01 * i:.2f}, col.a * 0.75);
}}
"""


def chunks(file):
    """Read the chunk directory shared by DXIL and legacy DXBC containers."""
    data = file.read_bytes()
    size, count = struct.unpack_from("<II", data, 24)
    if data[:4] != b"DXBC" or size != len(data) or count > (size - 32) // 4:
        raise ValueError(f"Invalid container: {file}")
    parts = {}
    for offset in struct.unpack_from(f"<{count}I", data, 32):
        tag, length = struct.unpack_from("<4sI", data, offset)
        if offset + 8 + length > size:
            raise ValueError(f"Truncated {tag!r}: {file}")
        parts[tag] = data[offset + 8:offset + 8 + length]
    return parts


def run(compiler, options, src, dest):
    dest.unlink(missing_ok=True)
    cmd = [str(compiler), *options, "/Fo", str(dest), str(src)]
    print("$", subprocess.list2cmdline(cmd), flush=True)
    start = time.perf_counter()
    subprocess.run(cmd, check=True)
    print(f"rc=0 seconds={time.perf_counter() - start:.4f} bytes={dest.stat().st_size} "
          f"sha256={sha256(dest.read_bytes()).hexdigest()}", flush=True)


def build(compiler, model, ncompute, ngraphics):
    # Verify distinct shader programs, independently of file names or debug data.
    for stage, source, count in (("cs", compute, ncompute), ("vs", vertex, ngraphics),
                                 ("ps", pixel, ngraphics)):
        programs = set()
        signature = OUT / f"{'cs' if stage == 'cs' else 'gfx'}{model}.rs"
        for i in range(count):
            blob = compile_shader(compiler, model, stage, str(i), source(i))
            parts = chunks(blob)
            code = parts.get(b"DXIL") if model == 6 else parts.get(b"SHEX", parts.get(b"SHDR"))
            if not code or code in programs:
                raise ValueError(f"Missing or repeated program: {blob}")
            programs.add(code)
            if i == 0 and stage != "ps":
                run(compiler, ["/dumpbin", "/extractrootsignature"], blob, signature)
            if not parts.get(b"RTS0") or parts[b"RTS0"] != chunks(signature).get(b"RTS0"):
                raise ValueError(f"Missing or inconsistent root signature: {blob}")
        print(f"{stage}_{model}_0 distinct={len(programs)} embeddedRoots={count}")


def compile_shader(compiler, model, stage, name, code):
    src = OUT / f"{stage}{model}_{name}.hlsl"
    blob = src.with_suffix(".bin")
    src.write_text(code, encoding="ascii")
    run(compiler, ["/nologo", "/T", f"{stage}_{model}_0", "/E", "main"], src, blob)
    return blob


if __name__ == "__main__":
    from packages import kits
    dxc, fxc = kits() if len(sys.argv) == 1 else sys.argv[1:]
    OUT.mkdir(exist_ok=True)
    build(dxc, 6, 50, 20)
    build(fxc, 5, 1, 1)
    negative = chunks(compile_shader(dxc, 6, "cs", "missing", compute(0, signature=False)))
    if b"RTS0" in negative or not negative.get(b"DXIL"):
        raise ValueError("Invalid A5 missing-root control")
    print("A5 cs_6_0 missing-root control: DXIL present, RTS0 absent")
