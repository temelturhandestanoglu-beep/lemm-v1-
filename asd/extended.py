"""Original SM 6.0 cases with four root signatures per pipeline kind."""
from contextlib import redirect_stdout
from hashlib import sha256
import time

from packages import kits
from shaders import OUT, chunks, compile_shader, run


def header(i, compute):
    r = i % 4
    binding = ("RootConstants(num32BitConstants=4,b0)", "CBV(b1)",
               "DescriptorTable(CBV(b2))", "RootConstants(num32BitConstants=4,b3)")[r]
    if compute:
        access = f"UAV(u{r + 1})"
        if r >= 2:
            access = f"DescriptorTable({access})"
        resources = f"RWStructuredBuffer<uint> result : register(u{r + 1});"
    else:
        access = "RootFlags(ALLOW_INPUT_ASSEMBLER_INPUT_LAYOUT)"
        resources = ""
    kind = "uint4" if compute else "float4"
    return f"""{resources}
cbuffer Parameters : register(b{r}) {{ {kind} factors; }};
#define LAB_ROOT "{access}, {binding}"
"""


def compute(i):
    return header(i, True) + f"""
[RootSignature(LAB_ROOT)]
[numthreads({8 << ((i // 4) % 4)}, 1, 1)]
void main(uint3 id : SV_DispatchThreadID) {{
    uint value = (id.x + factors.x) ^ {71021 + 29 * i}u;
    result[id.x] = (value * {251 + 2 * i}u) + factors.y;
}}
"""


VARYINGS = """
struct Varyings {
    float4 pos : SV_Position;
    float4 col : COLOR0;
    float2 uv : TEXCOORD0;
};
"""


def vertex(i):
    return header(i, False) + VARYINGS + f"""
[RootSignature(LAB_ROOT)]
Varyings main(float3 p : POSITION, float2 uv : TEXCOORD1,
              float4 tint : COLOR0, float2 offset : TEXCOORD3) {{
    Varyings o;
    o.pos = float4(p.xy * {0.201 + 0.003 * i:.3f} + offset, p.z, 1.0);
    o.col = tint * factors;
    o.uv = uv;
    return o;
}}
"""


def pixel(i):
    # Bit 4 sets the second render target, matching make_extended().
    field = "float4 aux : SV_Target1;" if i & 16 else ""
    write = "o.aux = float4(v.uv, v.pos.z, 1.0);" if i & 16 else ""
    return header(i, False) + VARYINGS + f"""
struct Targets {{ float4 color : SV_Target0; {field} }};
[RootSignature(LAB_ROOT)]
Targets main(Varyings v) {{
    Targets o;
    o.color = v.col * {0.501 + 0.005 * i:.3f} + factors * v.uv.x;
    {write}
    return o;
}}
"""


def main():
    dxc, _ = kits()
    OUT.mkdir(exist_ok=True)
    log = OUT / "extended.log"
    roots = set()
    programs = set()
    print(f"DXC={dxc} commands and SHA-256 per file in {log}")
    with log.open("w", encoding="utf-8") as trace:
        for stage, source in (("cs", compute), ("vs", vertex), ("ps", pixel)):
            start = time.perf_counter()
            manifest = sha256()
            group = "cs" if stage == "cs" else "gfx"
            print(f"/nologo /T {stage}_6_0 /E main /Fo shaders/{stage}6_extN.bin "
                  f"shaders/{stage}6_extN.hlsl (N=0..63)")
            if stage != "ps":
                print(f"/dumpbin /extractrootsignature /Fo shaders/{group}6_extN.rs "
                      f"shaders/{stage}6_extN.bin (N=0..3)")
            for i in range(64):
                signature = OUT / f"{group}6_ext{i % 4}.rs"
                with redirect_stdout(trace):
                    blob = compile_shader(dxc, 6, stage, f"ext{i}", source(i))
                    if stage != "ps" and i < 4:
                        run(dxc, ["/dumpbin", "/extractrootsignature"], blob, signature)
                parts = chunks(blob)
                if not parts.get(b"DXIL") or parts[b"DXIL"] in programs:
                    raise ValueError(f"Missing or repeated DXIL: {blob}")
                programs.add(parts[b"DXIL"])
                if not parts.get(b"RTS0") or parts[b"RTS0"] != chunks(signature).get(b"RTS0"):
                    raise ValueError(f"Root mismatch: {blob}")
                roots.add(parts[b"RTS0"])
                manifest.update(sha256(blob.read_bytes()).digest())
            print(f"{stage}_6_0 count=64 seconds={time.perf_counter()-start:.4f} "
                  f"sha256_of_ordered_digests={manifest.hexdigest()}")
    print(log.read_text(encoding="utf-8"), end="")
    print(f"extended distinctDXIL={len(programs)} distinctRoots={len(roots)}")
    if len(roots) != 8 or len(programs) != 192:
        raise ValueError("Unexpected extended shader coverage")


if __name__ == "__main__":
    main()
