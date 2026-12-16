"""AB. Compile the pinned MiniEngine presentation shaders, without its C++ PSO definitions."""
from hashlib import sha256
from urllib.request import build_opener

import ab_source
from packages import kits
from stable_test import NoRedirect

# Same MiniEngine/Core/Shaders/ revision as the compute set. Keep the original
# transitive includes. ColorSpaceUtility.hlsli uses vector select() in HLSL 2021.
FILES = {
    'LICENSE': ab_source.FILES['LICENSE'],
    'ScreenQuadPresentVS.hlsl': (1058, '81ebdb6f261060ff7abf327a5147857812b2fe532917a669a9f15116aa2648e9'),
    'BufferCopyPS.hlsl': (794, '42c37633e81f7d0562fa86ff14ccd2111cb4a7f7c9f30e52a47ea6db7eba99c5'),
    'PresentRS.hlsli': (1063, '06ad7511de8f87016c89cb412d4c6c957d408d7369656e773038cc80ce1ee6ed'),
    'BlendUIHDRPS.hlsl': (929, '472e4bc9e58ff2bed7b7397c4120cbd89698daadbc64ba21f7fa21a59d70f76b'),
    'ColorSpaceUtility.hlsli': (5971, '5fc3f5f2ebb21f6d812af6596ffb4502d54150ae4921b7ce851928db6fca6d9a'),
    'PresentSDRPS.hlsl': (691, '992b550902fb075daaaf7346258eac952831ae6e8ae6213f9fec49b3d3aa485f'),
    'MagnifyPixelsPS.hlsl': (814, '2ff91620e4e1a7d9e156e37fab75d81fb2980c9a474878cf03c99b2b23666750'),
    'ShaderUtility.hlsli': (4071, '33ffdabe7b5e52ade264967a255d97f5b8d53e67a286a4cb5224cadf6f055ca8'),
    'PixelPacking.hlsli': (621, 'd1d026eb6ccaf0df9beac9e929e4b19ed182d2253f5e097ffd70604c89c463e9'),
    'PixelPacking_RGBE.hlsli': (3324, '0d65fe2bddc9e8e5d3c8791ad8ae73d0cfb388a87f952f9621880872a288bf60'),
    'PixelPacking_RGBM.hlsli': (1388, 'f2046ec894543644380c6f8506c0745f35178221263c5bc4e151d8bddbe42ec6'),
    'PixelPacking_R11G11B10.hlsli': (5384, '677e2813188b2ae69bc9772d6c8b3e3f811682bc9de58fec02a5902146e156d0'),
}


def prepare() -> list[tuple[str, bytes, bytes]]:
    """Return one VS then four PS as (source label, full DXIL, full extracted root)."""
    root = ab_source.init_folder('ab-graphics')
    opener = build_opener(NoRedirect())
    for name in FILES:
        (root / name).write_bytes(ab_source._fetch(opener, name, FILES))
    dxc, _ = kits()
    print('AB Windows SDK DXC', dxc, 'SHA256', sha256(dxc.read_bytes()).hexdigest())
    programs, roots = set(), set()
    rows = []
    names = [name for name in FILES if name.endswith('.hlsl')]
    stages = [name.removesuffix('.hlsl')[-2:].lower() for name in names]
    if stages != ['vs', 'ps', 'ps', 'ps', 'ps']:
        raise ValueError('AB unexpected graphics stages')
    for name, stage in zip(names, stages):
        code, embedded, blob, signature = ab_source.compile_stage(dxc, root / name, stage)
        programs.add(code)
        roots.add(embedded)
        rows.append((name, blob, signature))
    if len(programs) != 5 or len(roots) != 1:
        raise ValueError(f'AB unexpected graphics inventory: shaders={len(programs)} roots={len(roots)}')
    print(f'AB graphics source PASS files={len(FILES)} VS=1 PS=4 distinct={len(programs)} roots=1 SM=6.0')
    return rows
