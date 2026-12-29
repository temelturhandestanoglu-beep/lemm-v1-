"""Test-only #503 kernels. Preserve the 1x1 source verbatim."""
import hashlib
from pathlib import Path

HERE = Path(__file__).resolve().parent
SOURCE = HERE.parents[2]/'OptiScaler/dlssnr/amd/Ghost503.h'
SHA = '40eee3fb593f176a2bd3d32cdcef9682697a72570e14cd41caf15ce83b2ba386'


def memory(w, h, k):
    """Two uint2 guides and one full-resolution half4 destination, no alignment."""
    return 8*w*h + 16*((w+k-1)//k)*((h+k-1)//k)


def make(k):
    if k not in (1, 2, 4):
        raise ValueError('Only the production shader and 2x2, 4x4 are defined')
    source = SOURCE.read_text(encoding='utf8')
    if hashlib.sha256(source.encode()).hexdigest() != SHA:
        raise ValueError('Unreviewed Ghost503.h')
    code = source.split('GhostShader503[] = R"(', 1)[1].split(')";', 1)[0]
    if k == 1:
        return code
    common, _ = code.split('[numthreads(8,8,1)]')
    for p in ('q', 'p'):
        old = f'Previous.Load(int3({p},0))'
        if common.count(old) != 1:
            raise ValueError(old)
        common = common.replace(old, f'Previous.Load(int3({p}/BLOCK,0))')
    return f'#define BLOCK {k}\n' + common + (HERE/'cells.hlsl').read_text(encoding='utf8')
