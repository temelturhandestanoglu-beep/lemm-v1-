"""SM 6.0 binding fixtures for root reconstruction. No embedded signatures."""
import os
from pathlib import Path
from struct import unpack_from
from tempfile import gettempdir

from extended import VARYINGS
from packages import kits
from shaders import OUT, chunks, run


# Each triple gives SRV, sampler and CBV counts. Both stages use space 0.
# Zero bindings in one or both stages are intentional controls.
GRAPHICS = (
    ((0, 0, 0), (0, 0, 0)), ((0, 0, 1), (0, 0, 0)),
    ((0, 0, 0), (1, 1, 0)), ((1, 1, 0), (0, 0, 1)),
    ((1, 0, 0), (2, 0, 0)), ((0, 0, 2), (0, 0, 3)),
    ((2, 1, 1), (1, 2, 2)), ((1, 2, 2), (2, 1, 1)),
    ((1, 3, 1), (3, 1, 0)), ((3, 1, 0), (1, 3, 1)),
    ((3, 0, 2), (2, 2, 3)), ((2, 2, 3), (3, 0, 2)),
    ((2, 3, 0), (3, 2, 2)), ((3, 2, 2), (2, 3, 0)),
    ((3, 3, 3), (0, 0, 0)), ((3, 3, 3), (3, 3, 3)),
)


def constants(n):
    return [f"cbuffer Parameters{j} : register(b{j}) {{ float4 param{j}; }};" for j in range(n)]


def graphics(stage, i, counts):
    t, s, _, b = counts
    lines = [VARYINGS, *constants(b)]
    lines += [f"Texture2D<float4> tex{j} : register(t{j});" for j in range(t)]
    lines += [f"SamplerState samp{j} : register(s{j});" for j in range(s)]
    if stage == "vs":
        lines += ["""Varyings main(float3 position : ATTRIBUTE0, float2 uv : ATTRIBUTE1,
              float4 tint : ATTRIBUTE2, float2 translation : ATTRIBUTE3) {
    Varyings o;
    o.pos = float4(position.xy + translation, position.z, 1.0);
    o.uv = uv;""",
                  f"    float4 color = tint * {0.31 + i * 0.02:.2f};"]
    else:
        lines += ["float4 main(Varyings v) : SV_Target0 {", "    float2 uv = v.uv;",
                  f"    float4 color = v.col * ({0.41 + i * 0.02:.2f} + dot(uv, float2(0.1, 0.3)));"]
    lines += [f"    color += param{j};" for j in range(b)]
    if s:
        # Exercise every sampler and texture, even when their counts differ.
        for j in range(max(t, s)):
            lines.append(f"    color += tex{j % t}.SampleLevel(samp{j % s}, uv, 0.0);")
    else:
        lines += [f"    color += tex{j}.Load(int3(int2(uv * 32.0), 0));" for j in range(t)]
    if stage == "vs":
        lines += ["    o.col = color;", "    return o;"]
    else:
        lines.append("    return color;")
    return "\n".join(lines + ["}", ""])


def compute(i, counts, space=0, first=0):
    t, _, u, b = counts
    lines = constants(b)
    lines += [f"StructuredBuffer<float4> src{j} : register(t{first+j}, space{space});"
              for j in range(t)]
    lines += [f"RWStructuredBuffer<float4> dst{j} : register(u{j});" for j in range(u)]
    lines += ["[numthreads(32, 1, 1)]", "void main(uint3 id : SV_DispatchThreadID) {",
              f"    float4 value = float4(float(id.x), {i + 1}.0, 0.5, 1.0);"]
    lines += [f"    value += param{j};" for j in range(b)]
    lines += [f"    value += src{j}[id.x];" for j in range(t)]
    lines += [f"    dst{j}[id.x] = value * {j + 1}.0;" for j in range(u)]
    return "\n".join(lines + ["}", ""])


def active_slots(psv):
    """Check the optimized DXIL resource table independently of source counts."""
    table = 4 + unpack_from("<I", psv)[0]
    n, = unpack_from("<I", psv, table)
    if not n:
        return []
    stride, = unpack_from("<I", psv, table + 4)
    if stride < 16 or table + 8 + stride * n > len(psv):
        raise ValueError("Malformed PSV0 resource table")
    slots = []
    for j in range(n):
        kind, space, lo, hi = unpack_from("<4I", psv, table + 8 + j * stride)
        if not (1 <= kind <= 9 and lo <= hi <= 3):
            raise ValueError(f"Unexpected resource descriptor {kind, space, lo, hi}")
        letter = "-sbtttuuuu"[kind]
        slots.extend((letter, space, slot) for slot in range(lo, hi + 1))
    return sorted(slots)


def main():
    temp = Path(os.environ.get("RUNNER_TEMP") or gettempdir()).resolve()
    if not Path.cwd().is_relative_to(temp) or not OUT.resolve().is_relative_to(temp):
        raise ValueError("Run from the temporary lab directory")
    dxc, _ = kits()
    OUT.mkdir(exist_ok=True)
    programs = set()
    rows = []

    def build(stage, name, source, counts, negative=None):
        src = OUT / f"e-{name}.hlsl"
        blob = src.with_suffix(".bin")
        src.write_text(source, encoding="ascii")
        run(dxc, ["/nologo", "/T", f"{stage}_6_0", "/E", "main"], src, blob)
        parts = chunks(blob)
        if b"RTS0" in parts or not parts.get(b"DXIL") or parts[b"DXIL"] in programs:
            raise ValueError(f"Embedded root or missing/repeated program: {blob}")
        programs.add(parts[b"DXIL"])
        expected = negative or [(k, 0, j) for k, count in zip("tsub", counts) for j in range(count)]
        actual = active_slots(parts[b"PSV0"])
        if actual != sorted(expected):
            raise ValueError(f"{blob} expected {sorted(expected)}, saw {actual}")
        print(f"{blob} active={actual}")

    for i, pair in enumerate(GRAPHICS):
        row = [i]
        for stage, (t, s, b) in zip(("vs", "ps"), pair):
            counts = (t, s, 0, b)
            build(stage, f"{stage}{i}", graphics(stage, i, counts), counts)
            row.extend((stage.upper(), *counts))
        rows.append(row)
    for i in range(16):
        t, b = i % 4, i // 4
        counts = (t, 0, 1 + (t + 2 * b) % 3, b)
        build("cs", f"cs{i}", compute(i, counts), counts)
        rows.append([16 + i, "CS", *counts])

    # Valid HLSL, outside the supported binding policy. Keep out of the oracle.
    counts = (1, 0, 1, 0)
    build("cs", "invalid", compute(16, counts, space=2), counts, [("u", 0, 0), ("t", 2, 0)])
    build("cs", "hole", compute(17, counts, first=2), counts, [("u", 0, 0), ("t", 0, 2)])
    manifest = "".join(" ".join(map(str, row)) + "\n" for row in rows)
    Path("e-bindings.txt").write_text(manifest, encoding="ascii", newline="\n")
    print(manifest, end="")
    print(f"E shaders distinctDXIL={len(programs)} vs=16 ps=16 cs=16 negative=2 embeddedRoots=0")


if __name__ == "__main__":
    main()
