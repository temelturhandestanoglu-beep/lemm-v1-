"""Z. Compile Microsoft's pinned MIT sample HLSL, never its C++ or MSBuild project."""
from hashlib import sha256
from http.client import IncompleteRead
import os
from pathlib import Path
import re
import time
from urllib.error import HTTPError, URLError
from urllib.request import build_opener
from xml.etree import ElementTree

from packages import kits
from shaders import chunks, run
from stable_test import NoRedirect

COMMIT = 'f07dd946f12850a735847a3eff51e1245a2327aa'
BASE = f'https://raw.githubusercontent.com/microsoft/DirectX-Graphics-Samples/{COMMIT}/'
SRC = 'Samples/Desktop/D3D12PipelineStateCache/src/'
PROJECT = 'D3D12PipelineStateCache.vcxproj'
# Raw Git bytes, including the project BOM and the legacy encoding of PSOLibrary.cpp.
FILES = {
    'LICENSE': (1077, 'cf248820bf1178370bb4f1670a59f8748d46bc96d0f64080cd631511c6046409'),
    'BlitPixelShader.hlsl': (610, '7fdfad8b29a8c13309e487fd9dddaa82820dae5c8f213fbaf87d65dc817f8de8'),
    'BlurPixelShader.hlsl': (1617, 'd664927d2e452453d92d5cbcb27d68e3c216051bcde5f41beacbd1c3320a1596'),
    'D3D12PipelineStateCache.cpp': (27721, '75e064e60c0cb7b13898c550d51b114bcdf527140ccbddf07aa25a5166c59772'),
    'D3D12PipelineStateCache.h': (3502, '033e9fcaa95aa7142c14fa1a438386d1d91654be993a7f9a20a3bf9c0d1101d8'),
    'D3D12PipelineStateCache.vcxproj': (50453, '5d946b7809da7260d7b2e2faff2a02fc1b5eda5edeabd89e147a13ed94b9c0ba'),
    'DistortPixelShader.hlsl': (966, 'a0c52381991dd0fc9eabc56e135f9cdb6c7a3e7b9cd55e111b8ef7b72804162a'),
    'EdgeDetectPixelShader.hlsl': (1710, '57c14a68961d2e8e74f670429803dc96775a44c5108251ce413b29c7c6262621'),
    'GrayScalePixelShader.hlsl': (776, 'a57df75f9963f79f8d402abbbcb0aee2e59353b7045f84675923717706e08ec6'),
    'InvertPixelShader.hlsl': (659, 'd695dca1eeb5a0616dea5d936a2a65d0d4243d1fd479aa7997b0a086ff3ca8d5'),
    'PSOLibrary.cpp': (12994, 'b55b73d1d4d6d5fe1cac9a538e78376601b4237e800c1c69e2408d7a67d8c107'),
    'PSOLibrary.h': (8340, 'f55dd1886afe149b2e831679925adf322c24be9d1bf8da27cc08b3fa35c7e390'),
    'PixelatePixelShader.hlsl': (724, '5c59af74c2081828073c4c7f85f891904739664ccaf2ee37c4ebc33b67ebb41a'),
    'QuadVertexShader.hlsl': (838, '88a87f840169501aecb8085a6e048176387ed252ac85e9ed2d4571da617fe8e1'),
    'SimplePixelShader.hlsl': (600, '1539c091dde419fbba6d0df6dfbc2367fd849125c902aa503540dafac81e62ca'),
    'SimpleVertexShader.hlsl': (839, 'e9f911b53bb67f3a0b6921e46f96986353b87ac082708b6f1494eb0521b129f4'),
    'UberPixelShader.hlsl': (1933, '0a139d51def2f69c6b7c927b4cc5cc36012052c8f1003fa46ae612c13433abaf'),
    'WarpPixelShader.hlsl': (749, 'b0018c391bc98bdad6648b595ce41e5e84b11f951905fbe32350e467f5dbe253'),
    'WavePixelShader.hlsl': (821, '987189f9ce1b8107b8f87a4e0d3018efea844669cc5d0aa90f6870d603c048cd'),
}


def _fetch(opener, name):
    size, expected = FILES[name]
    url = BASE + ('' if name == 'LICENSE' else SRC) + name
    for attempt in range(3):
        print('Z GET', url, 'attempt', attempt + 1)
        try:
            with opener.open(url, timeout=30) as response:
                raw = response.read(size + 1)
            break
        except (URLError, TimeoutError, ConnectionError, IncompleteRead) as exc:
            if attempt == 2 or (isinstance(exc, HTTPError) and exc.code not in (429, 500, 502, 503, 504)):
                raise
            time.sleep(2 ** attempt)
    digest = sha256(raw).hexdigest()
    print('Z source', name, 'bytes', len(raw), 'SHA256', digest)
    if len(raw) != size or digest != expected:
        raise ValueError(f'Z source mismatch: {name}')
    return raw


def _targets(project):
    # Read only three properties from the verified Release|x64 rows. Ignore
    # targets, imports, paths and command lines. The two Simple shaders use main.
    condition = "'$(Configuration)|$(Platform)'=='Release|x64'"
    targets = {}
    for item in ElementTree.fromstring(project).findall('./{*}ItemGroup/{*}FxCompile'):
        name = item.get('Include')
        if name not in FILES or not name.endswith('.hlsl') or name in targets:
            raise ValueError(f'Z unexpected shader: {name}')
        props = {field.tag.split('}')[-1]: field.text for field in item if field.get('Condition') == condition}
        stage = {'Vertex': 'vs', 'Pixel': 'ps'}[props['ShaderType']]
        entry = props.get('EntryPointName', 'main')
        if props['ShaderModel'] != '6.0' or not re.fullmatch('main[A-Za-z]*', entry):
            raise ValueError(f'Z shader settings: {name}')
        targets[name] = (stage, entry)
    if (targets.keys() != {name for name in FILES if name.endswith('.hlsl')} or
            sum(stage == 'vs' for stage, _ in targets.values()) != 2 or len(targets) != 13):
        raise ValueError('Z incomplete shader inventory')
    return targets


def prepare() -> Path:
    """Return the fresh CI workspace containing verified sources and <stem>.bin files."""
    if (os.name != 'nt' or os.environ.get('GITHUB_ACTIONS') != 'true' or
            os.environ.get('GITHUB_REF') != 'refs/heads/arastirma/asd' or
            Path.cwd() != Path(os.environ['RUNNER_TEMP']) / 'asd'):
        raise RuntimeError('Z research job only')
    root = Path.cwd() / 'z-sample'
    root.mkdir()
    print('Z MIT Copyright (c) 2015 Microsoft', COMMIT)
    opener = build_opener(NoRedirect())
    for name in FILES:
        (root / name).write_bytes(_fetch(opener, name))
    targets = _targets((root / PROJECT).read_bytes())
    dxc, _ = kits()
    print('Z Windows SDK DXC', dxc, 'SHA256', sha256(dxc.read_bytes()).hexdigest())
    programs = set()
    for name, (stage, entry) in targets.items():
        src = root / name
        out = src.with_suffix('.bin')
        run(dxc, ['/nologo', '/T', stage + '_6_0', '/E', entry, '/I', str(root)], src, out)
        code = chunks(out).get(b'DXIL', b'')
        # ProgramVersion encodes shader kind in the high word and SM in the low byte.
        version = (0x10000 if stage == 'vs' else 0) | 0x60
        if len(code) < 24 or int.from_bytes(code[:4], 'little') != version or code in programs:
            raise ValueError(f'Z unexpected or duplicate DXIL: {name}')
        programs.add(code)
    print(f'Z source PASS files={len(FILES)} VS=2 PS=11 distinct={len(programs)} SM=6.0')
    return root
