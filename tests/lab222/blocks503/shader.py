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
        common = common.replace(old, f'Previous.Load(int3(uint2({p})/BLOCK,0))')
    return f'#define BLOCK {k}\n' + common + (HERE/'cells.hlsl').read_text(encoding='utf8')


def exact(k):
    if k not in (2,4):
        raise ValueError('invalid experiment')
    code = make(1)
    common, body = code.split('[numthreads(8,8,1)]')
    extra = (HERE/'exact.hlsl').read_text(encoding='utf8')
    for p in ('q','p'):
        common = common.replace(f'Previous.Load(int3({p},0))', f'readExact({p})')
    common = common.replace('uint age503(', extra+'\nuint age503(')
    # Partial tiles participate in barriers. The unmodified pixel rule still
    # calculates the exact packed guide and FP16 result for each valid lane.
    body = body.replace('uint3 id:SV_DispatchThreadID)', 'uint3 id:SV_DispatchThreadID,uint lane:SV_GroupIndex)')
    body = body.replace('if (id.x>=ow || id.y>=oh) return;', 'bool live=id.x<ow && id.y<oh;')
    body = body.replace('    float4 value=Answer.Load(int3(p,0));',
                        '    uint2 packedGuide=uint2(0,0);\n    float4 value=0;\n    if(live) value=Answer.Load(int3(p,0));')
    body = body.replace('        uint2 packedGuide=uint2(0,0);','')
    body = body.replace('        NextGuide[p]=packedGuide;', '')
    body = body.replace('    Output[p]=value;', '''
    if(live) Output[p]=value;
    copyGuide[lane]=packedGuide;
    GroupMemoryBarrierWithGroupSync();
    uint slot=lane%8/BLOCK+(lane/8/BLOCK)*(8/BLOCK);
    bool leader=all(uint2(p)%BLOCK==0);
    if(leader)
    {
        bool same=all(uint2(p)+BLOCK<=size);
        [unroll] for(uint y=0;y<BLOCK;y++)
        [unroll] for(uint x=0;x<BLOCK;x++)
            same=same && all(copyGuide[lane+x+y*8]==packedGuide);
        uniformCell[slot]=same ? 1u : 0u;
    }
    GroupMemoryBarrierWithGroupSync();
    if(inside503(p))
    {
        if(uniformCell[slot]==0) NextGuide[p]=packedGuide;
        else if(leader) NextGuide[p]=uint2(packedGuide.x|0x80000000u,packedGuide.y);
    }''')
    if body.count('GroupMemoryBarrierWithGroupSync')!=2 or body.count('packedGuide=uint2(0,0)')!=1:
        raise ValueError('unexpected code')
    return f'#define BLOCK {k}\n'+common+'[numthreads(8,8,1)]'+body
