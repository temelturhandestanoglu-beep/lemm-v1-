"""Verify the full candidate SODB independently of its application-supplied keys."""
from collections import Counter, defaultdict
from itertools import product

from compare import rows


def verify_states(path):
    # SDK 621 serializes some default opaque blends as a NULL reference.
    # Use named SQLite fields and foreign keys, never decode an opaque key.
    records = rows(path, """
        SELECT p.ByteCode_VS, p.ByteCode_PS, p.RootSignature, p.InputLayout,
               fmt.RTFormat0, p.SampleDesc_Count, COALESCE(rt.BlendEnable, 0),
               p.DSVFormat, ds.DepthEnable, ds.DepthWriteMask
          FROM pipeline_states p
          JOIN render_target_formats fmt ON fmt.Key = p.RenderTargetFormats
          JOIN depth_stencil_descs ds ON ds.Key = p.DepthStencilDesc
          LEFT JOIN blend_descs b ON b.Key = p.BlendDesc
          LEFT JOIN render_target_blend_descs rt ON rt.Key = b.RenderTarget0
         WHERE p.ByteCode_CS IS NULL AND p.ByteCode_VS IS NOT NULL AND p.ByteCode_PS IS NOT NULL
           AND fmt.NumRenderTargets = 1 AND p.SampleDesc_Quality = 0 AND ds.StencilEnable = 0
    """)
    if len(records) != 128 or rows(path, "SELECT count(*) FROM pipeline_states") != [(128,)]:
        raise ValueError("Expected exactly 128 single-target graphics PSOs")

    # DXGI_FORMAT values for RGBA8_UNORM / RGBA16_FLOAT and UNKNOWN / D32_FLOAT.
    expected = set(product((28, 10), (1, 4), (0, 1), (0, 40)))
    axes, fixed = defaultdict(Counter), defaultdict(set)
    for vs, ps, root, layout, fmt, samples, blend, dsv, depth, write in records:
        if not root or not layout or (depth, write) != ((1, 1) if dsv == 40 else (0, 0)):
            raise ValueError("Invalid signature, layout or depth state")
        fixed[vs, ps].add((root, layout))
        axes[vs, ps][fmt, samples, blend, dsv] += 1
    if (len(axes) != 8 or len({v for v, _ in axes}) != 8 or len({p for _, p in axes}) != 8
            or any(len(s) != 1 for s in fixed.values()) or len({r[2] for r in records}) != 4):
        raise ValueError("Expected 8 VS/PS pairs, 4 roots and fixed signature/layout per pair")
    if any(group != Counter(expected) for group in axes.values()):
        raise ValueError("Missing or repeated format/sample/blend/depth combination")
    print("STATE ORACLE", path, "pairs=8 roots=4 fixed_layout_per_pair=1 states_per_pair=16 total=128")
