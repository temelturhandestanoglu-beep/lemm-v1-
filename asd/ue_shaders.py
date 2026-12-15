"""Build eight original SM 6.0 pairs for the synthetic UE v28 state tests."""
import os
from pathlib import Path
from tempfile import gettempdir

from extended import VARYINGS
from packages import kits
from shaders import GFX_ROOT, OUT, chunks, run


def vertex(i):
    # StableTest.cs: slot 0 holds position and UV. Slot 1 holds per-instance
    # UNORM8 tint (converted by the input assembler) and float2 translation.
    return VARYINGS + f"""
{GFX_ROOT}
Varyings main(float3 position : ATTRIBUTE0, float2 uv : ATTRIBUTE1,
              float4 tint : ATTRIBUTE2, float2 translation : ATTRIBUTE3) {{
    Varyings o;
    o.pos = float4(position.xy * {0.40 + i * 0.03:.2f} + translation, position.z, 1.0);
    o.col = tint;
    o.uv = uv;
    return o;
}}
"""


def pixel(i):
    return VARYINGS + f"""
{GFX_ROOT}
float4 main(Varyings v) : SV_Target0 {{
    float weight = saturate(dot(v.uv, float2({0.12 + i * 0.06:.2f}, 0.25)));
    return float4(v.col.rgb * (0.25 + weight), v.col.a);
}}
"""


def main():
    temp = Path(os.environ.get("RUNNER_TEMP") or gettempdir()).resolve()
    if not OUT.resolve().is_relative_to(temp):
        raise ValueError("Run the UE shader build from the temporary lab directory")
    dxc, _ = kits()
    OUT.mkdir(exist_ok=True)
    programs, roots = set(), set()
    for i in range(8):
        signature = OUT / f"d{i}.rs"
        for stage, source in (("vs", vertex), ("ps", pixel)):
            src = OUT / f"d-{stage}{i}.hlsl"
            blob = src.with_suffix(".bin")
            src.write_text(source(i), encoding="ascii")
            run(dxc, ["/nologo", "/T", f"{stage}_6_0", "/E", "main"], src, blob)
            parts = chunks(blob)
            if not parts.get(b"DXIL") or parts[b"DXIL"] in programs:
                raise ValueError(f"Missing or repeated DXIL: {blob}")
            programs.add(parts[b"DXIL"])
            if stage == "vs":
                run(dxc, ["/dumpbin", "/extractrootsignature"], blob, signature)
            if not parts.get(b"RTS0") or parts[b"RTS0"] != chunks(signature).get(b"RTS0"):
                raise ValueError(f"Root signature mismatch: {blob}")
            roots.add(parts[b"RTS0"])
    if len(programs) != 16 or len(roots) != 1:
        raise ValueError("Expected 16 distinct programs sharing one root signature")
    print("UE v28 synthetic vs=8 ps=8 distinctDXIL=16 distinctRoots=1 extractedRoots=8")


if __name__ == "__main__":
    main()
