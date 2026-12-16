"""AB. Build pinned MiniEngine compute shaders in a fresh Windows CI directory only."""
from hashlib import sha256
from http.client import IncompleteRead
import os
from pathlib import Path
import time
from urllib.error import HTTPError, URLError
from urllib.request import build_opener

from packages import kits
from shaders import chunks, run
from stable_test import NoRedirect

COMMIT = 'f07dd946f12850a735847a3eff51e1245a2327aa'
BASE = f'https://raw.githubusercontent.com/microsoft/DirectX-Graphics-Samples/{COMMIT}/'
SRC = 'MiniEngine/Core/Shaders/'
# Raw Git bytes. Includes all transitive dependencies, including the 32-bit
# sort source that also implements its 64-bit variant via a preprocessor flag.
FILES = {
    'LICENSE': (1077, 'cf248820bf1178370bb4f1670a59f8748d46bc96d0f64080cd631511c6046409'),
    'AoPrepareDepthBuffers1CS.hlsl': (1880, '1829d3ce9ffb0c4e91ab9f60458a3b14b75e6b986cc031afebbd5d92ab11defa'),
    'AoPrepareDepthBuffers2CS.hlsl': (1306, 'd38288592dc5004be151eeb35db2666a6c71a3bbc71650d70328e0042d1f5687'),
    'Bitonic32InnerSortCS.hlsl': (3470, '84adabeb532ef7fe06c0b0c92ee28c92dd180dd11efb3ddc3c5bed44907b31e6'),
    'Bitonic32OuterSortCS.hlsl': (1464, '9ba30889320ccd372404640e145f7d5c286614e32272023105ce772ec3c34362'),
    'Bitonic32PreSortCS.hlsl': (3932, '720f8fc17349baae5ffc9aaff19ada6d93ad46518078c1fce5654799e3104797'),
    'Bitonic64OuterSortCS.hlsl': (439, '6ef22b58f90f760fcd440d48368f16feed4112e2c9e0b60bb6f03f20a3a8d29e'),
    'BitonicIndirectArgsCS.hlsl': (1795, '885a2db75cdffde706fe9f73dcb83c3315d8d94edef089d5246a6ef0fafe2424'),
    'BitonicSortCommon.hlsli': (1974, '5d9958ef0fbcc648a398a59a7ebe0325150182a91f2176612a8d22b7d6f74fb1'),
    'BlurCS.hlsl': (4616, '5d4b0b0f9a5f90746554e1bcedd9f4661a24cfb9037ae4bf134403db25f01d5a'),
    'BoundNeighborhoodCS.hlsl': (3882, '7f2893eddf89271e960adced2775d7813699f29955eecca012d75670a36d6041'),
    'CameraVelocityCS.hlsl': (1591, 'be09a10f62ce34ad46c673fa300a5ec5e77e900e4cd5a4f76f66fb86e26eba2c'),
    'CommonRS.hlsli': (1374, 'e60a1dc4e052bd77be8868a6c41fa73de14a277cbb7846059f2e7674e15e9ce7'),
    'DebugDrawHistogramCS.hlsl': (2657, 'b6718ea60bfbfa1de633961d923b6cffa397cba2276fe47500c52d613bcb7351'),
    'DebugSSAOCS.hlsl': (648, '4f8256d43be7edcd533e4ddc6333298efc1c5941b29c4263990be9f98c8b5658'),
    'DownsampleBloomAllCS.hlsl': (2211, '793a62317db019163a1ce31a1adedc832ab88a33b6fcd0f3b0e94fc056e44286'),
    'DownsampleBloomCS.hlsl': (1902, 'd191d537fcda6f5445d8dbaa8d2d10e2ae5543e5114457ae0081f616d3f70d56'),
    'GenerateHistogramCS.hlsl': (1533, 'c6b3f94391722b31c1fe831a1eeb8600fba696fc33a388b50351977f0509bd94'),
    'GenerateMipsCS.hlsli': (5990, '28942bf7a79ca2683de9818fa0752139b49200e36b59402cb9e61902376e8f84'),
    'GenerateMipsGammaCS.hlsl': (432, '96015e3ab63de625c3f179eb0ad94d94bee48ff0f6ca2d2696c6b64c34063908'),
    'GenerateMipsLinearCS.hlsl': (408, 'e04666b6bb4da245093b83c37bd2aad3b08657ab05990d72bb80ec8a75c08651'),
    'LinearizeDepthCS.hlsl': (823, 'c6a00a57255cfb17e54cf7c69de3c0a25fb72daf9f3424d7e00bc4e508ff23ab'),
    'MotionBlurFinalPassCS.hlsl': (3156, 'e1fcc82ad85fc98b2c63738bc782587b44dfef37a5207f938732710170fad315'),
    'PixelPacking_Velocity.hlsli': (2839, '933b2ce322d77c814ceed2c9cfcf2c263969ee9802e553bab5e453e3695840dd'),
    'PostEffectsRS.hlsli': (1096, '3e469ae20f56cedf833e2d12df6897f5a8e9d7e74b42040bb380999e32e53776'),
    'SSAORS.hlsli': (1090, 'af4451fa7d17f871f39aab19a18cfa778fc73a516afce62a45633bf2af04af65'),
    'UpsampleAndBlurCS.hlsl': (5908, '04597e203a5c0b5af38b36b9b6415ea7710c70623cbdd6c9092803286ea894a7'),
}


def _fetch(opener, name, files=FILES, src=SRC):
    size, expected = files[name]
    url = BASE + ('' if name == 'LICENSE' else src) + name
    for attempt in range(3):
        print('AB GET', url, 'attempt', attempt + 1)
        try:
            with opener.open(url, timeout=30) as response:
                raw = response.read(size + 1)
            break
        except (URLError, TimeoutError, ConnectionError, IncompleteRead) as exc:
            if attempt == 2 or (isinstance(exc, HTTPError) and exc.code not in (429, 500, 502, 503, 504)):
                raise
            time.sleep(2 ** attempt)
    digest = sha256(raw).hexdigest()
    print('AB source', name, 'bytes', len(raw), 'SHA256', digest)
    if len(raw) != size or digest != expected:
        raise ValueError(f'AB source mismatch: {name}')
    return raw


def compile_stage(dxc: Path, src: Path, stage: str, *, desktop=False) -> tuple[bytes, bytes, bytes, bytes]:
    """Return DXIL and RTS0 payloads followed by the two complete containers."""
    kind = {'ps': 0, 'vs': 1, 'cs': 5}[stage]
    blob = src.with_suffix('.bin')
    signature = src.with_suffix('.rs')
    # GenerateMipsCS.hlsli uses HLSL 2021 vector select().
    profile = '_6_2' if desktop else '_6_0'
    defines = ['/D', '_GAMING_DESKTOP=1'] if desktop else []
    run(dxc, ['/nologo', '/T', stage + profile, *defines, '/E', 'main', '/HV', '2021', '/I', str(src.parent)], src, blob)
    parts = chunks(blob)
    code = parts.get(b'DXIL', b'')
    # DXIL ProgramVersion: stage in high word, SM 6.0 or 6.2 in low byte.
    if len(code) < 24 or int.from_bytes(code[:4], 'little') != (kind << 16 | (0x62 if desktop else 0x60)):
        raise ValueError(f'AB unexpected {stage} DXIL: {src.name}')
    embedded = parts.get(b'RTS0')
    if not embedded:
        raise ValueError(f'AB missing embedded root: {src.name}')
    run(dxc, ['/dumpbin', '/extractrootsignature'], blob, signature)
    if chunks(signature) != {b'RTS0': embedded}:
        raise ValueError(f'AB extracted root mismatch: {src.name}')
    shader, root = blob.read_bytes(), signature.read_bytes()
    print('AB compiled', src.name, stage, 'shaderSHA256', sha256(shader).hexdigest(),
          'rootSHA256', sha256(root).hexdigest())
    return code, embedded, shader, root


def init_folder(name: str) -> Path:
    """Create one new scratch directory for the CI-only AB samples."""
    if (os.name != 'nt' or os.environ.get('GITHUB_ACTIONS') != 'true' or
            os.environ.get('GITHUB_REF') != 'refs/heads/arastirma/asd' or
            Path.cwd() != Path(os.environ['RUNNER_TEMP']) / 'asd'):
        raise RuntimeError('AB research job only')
    if not name or name == '..' or Path(name).name != name:
        raise ValueError('AB invalid scratch name')
    root = Path.cwd() / name
    root.mkdir()
    print('AB MIT Copyright (c) 2015 Microsoft', COMMIT)
    return root


def prepare() -> list[tuple[str, bytes, bytes]]:
    """Return ordered (source label, full DXIL container, extracted root container) tuples."""
    root = init_folder('ab-sample')
    opener = build_opener(NoRedirect())
    for name in FILES:
        (root / name).write_bytes(_fetch(opener, name))
    dxc, _ = kits()
    print('AB Windows SDK DXC', dxc, 'SHA256', sha256(dxc.read_bytes()).hexdigest())
    programs, roots = set(), set()
    rows = []
    for name in sorted(n for n in FILES if n.endswith('.hlsl')):
        code, embedded, shader, signature = compile_stage(dxc, root / name, 'cs')
        if code in programs:
            raise ValueError(f'AB duplicate compute DXIL: {name}')
        programs.add(code)
        roots.add(embedded)
        rows.append((name, shader, signature))
    if len(programs) != 20 or len(roots) != 4:
        raise ValueError(f'AB unexpected inventory: shaders={len(programs)} roots={len(roots)}')
    print(f'AB source PASS files={len(FILES)} distinctCS={len(programs)} distinctRoots={len(roots)} SM=6.0')
    return rows
