"""Synthetic SM 6.0 interfaces. The prediction path never receives fixture indices."""
import os
from pathlib import Path
from tempfile import gettempdir

from packages import kits
from shaders import GFX_ROOT, OUT, chunks, run


EXTRA_ROOT = ('[RootSignature("RootFlags(ALLOW_INPUT_ASSEMBLER_INPUT_LAYOUT),'
              'RootConstants(num32BitConstants=1,b0)")]')


def interface(i):
    uv = "float2 uv : TEXCOORD0;" if i & 1 else ""
    return f"""struct Varyings {{
    float4 pos : SV_Position;
    float4 col : COLOR{(i >> 1) & 1};
    {uv}
}};
{EXTRA_ROOT if i >> 2 else GFX_ROOT}
"""


def vertex(i):
    # Keep both UV components active even when the PS does not receive them.
    return interface(i) + f"""
Varyings main(float3 position : ATTRIBUTE0, float2 uv : ATTRIBUTE1,
              float4 tint : ATTRIBUTE2, float2 translation : ATTRIBUTE3) {{
    Varyings o;
    o.pos = float4(position.xy * {0.44 + i * 0.03:.2f} + translation, position.z, 1.0);
    o.col = tint * (0.5 + dot(uv, float2(0.25, 0.125)));
    {"o.uv = uv;" if i & 1 else ""}
    return o;
}}
"""


def pixel(i):
    extra = " + dot(v.uv, float2(0.25, 0.125))" if i & 1 else ""
    return interface(i) + f"""
float4 main(Varyings v) : SV_Target0 {{
    float weight = {0.52 + i * 0.04:.2f}{extra};
    return v.col * weight + v.pos * 0.00001;
}}
"""


def build():
    temp = Path(os.environ.get("RUNNER_TEMP") or gettempdir()).resolve()
    if not OUT.resolve().is_relative_to(temp):
        raise ValueError("Run O in the temporary lab directory")
    dxc, _ = kits()
    OUT.mkdir(exist_ok=True)
    programs, roots = set(), {}
    for i in range(8):
        signature = OUT / f"o{i}.rs"
        for stage, source in (("vs", vertex), ("ps", pixel)):
            src = OUT / f"o-{stage}{i}.hlsl"
            blob = src.with_suffix(".bin")
            src.write_text(source(i), encoding="ascii")
            run(dxc, ["/nologo", "/T", f"{stage}_6_0", "/E", "main",
                      "/Qstrip_debug", "/Qstrip_reflect"], src, blob)
            parts = chunks(blob)
            if any(tag in parts for tag in (b"STAT", b"ILDB", b"SDBG")):
                raise ValueError(f"O retained reflection or debug payload: {blob}")
            if not parts.get(b"DXIL") or parts[b"DXIL"] in programs:
                raise ValueError(f"O missing or repeated DXIL: {blob}")
            programs.add(parts[b"DXIL"])
            if stage == "vs":
                run(dxc, ["/dumpbin", "/extractrootsignature"], blob, signature)
            root = parts.get(b"RTS0")
            if not root or root != chunks(signature).get(b"RTS0") or roots.setdefault(i >> 2, root) != root:
                raise ValueError(f"O embedded or extracted root mismatch: {blob}")
    if len(programs) != 16 or len(set(roots.values())) != 2:
        raise ValueError("O expected 16 distinct DXIL programs and two embedded roots")
    print("O FIXTURE vs=8 ps=8 distinctDXIL=16 distinctRoots=2 extractedRoots=8 STAT=0 ILDB=0 SDBG=0")


def expected(i, j):
    """After sealing only. The VS can export UVs which the PS does not read."""
    if not (0 <= i < 8 and 0 <= j < 8):
        raise ValueError("O bad fixture index")
    if i >> 2 != j >> 2:
        return "root"
    if (i ^ j) & 2 or (j & 1 and not i & 1):
        return "varying"
    return "link"
