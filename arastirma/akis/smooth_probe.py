"""Check the embedded Smooth blob against a runtime recompile and reproduce the 2.0.2 control."""
import hashlib
import os
import json
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import numpy as np

sys.path.insert(0,str(Path(__file__).resolve().parent))
import f5_probe as f


def expanded():
    chunks={}
    pattern=r'R"HLSL\((.*?)\)HLSL"|F5LOW_[A-Z_]+_HLSL'
    for label,file in [('F5LOW_CAMERA_FUSION_HLSL','CameraFusion'),('F5LOW_CAMERA_MODEL_HLSL','CameraModel'),
                       ('F5LOW_LUMA_HLSL','Luma')]:
        raw=(f.FLOW/(file+'_Hlsl.h')).read_text(encoding='utf-8-sig')
        chunks[label]=re.search(r'R"HLSL\((.*?)\)HLSL"',raw,re.S)[1]
    body=(f.FLOW/'OpticalFlow_Hlsl.h').read_text(encoding='utf-8-sig').split('kSource = ',1)[1]
    source=''.join(m[1] if m[1] is not None else chunks[m[0]] for m in re.finditer(pattern,body,re.S))
    receipt=json.loads((f.FLOW.parent/'native/F5SmoothShader.json').read_text())
    assert hashlib.sha256(source.encode()).hexdigest()==receipt['expanded_source_sha256']
    return source


def repl_line(body,fragment,replacement):
    assert body.count(fragment)==1
    start=body.index(fragment)
    return body[:start]+replacement+body[body.index(';',start)+1:]


def variant(source,axis):
    header,body=source.split('void Smooth(',1)
    if axis in ('compact','eight','four'):
        size=4 if axis=='four' else 8
        header=header.replace('numthreads(16, 16, 1)',f'numthreads({size}, {size}, 1)')
        header=header.replace('(p>>4)*16-4',f'(p/{size})*{size}-4')
        body=body.replace('int2(group.xy) * 16',f'int2(group.xy) * {size}')
        body=body.replace('local.y * 16',f'local.y * {size}').replace('e += 256u', f'e += {size*size}u')
        if axis=='compact':
            import re
            segment,shared=header.split('groupshared float4 gTile',1)
            shrink=lambda txt: re.sub(r'\b24\b','16',txt.replace('576','256'))
            header=segment+'groupshared float4 gTile'+shrink(shared)
            end,rest=body.split('OutFlow[id.xy]=float4(filtered,centre.z,support);',1)
            body=shrink(end)+'OutFlow[id.xy]=float4(filtered,centre.z,support);'+rest
    elif axis=='no_fusion':
        body=repl_line(body,'filtered=CameraFuse(', '')
    elif axis=='no_region':
        body=repl_line(body,'float4 regional=SmoothRegion(', 'float4 regional=float4(0,0,0,0);')
    elif axis=='identity':
        a=body.index('    // Off:')
        b=body.index('OutFlow[id.xy]=float4(filtered,centre.z,support);')
        body=body[:a]+'    if (any(id.xy>=size)) return;\n    OutFlow[id.xy]=FlowIn.Load(int3(id.xy,0));'+body[b+len('OutFlow[id.xy]=float4(filtered,centre.z,support);'):]
    elif axis=='load':
        body=body.replace('[loop] for (uint e = t;','[unroll(3)] for (uint e = t;')
    elif axis=='after':
        start=body.index('    // Off:')
        end=body.index('    int2 hi = int2(size) - 1;')
        sync='GroupMemoryBarrierWithGroupSync();'
        assert body.split("float4 regional=SmoothRegion")[0].count(sync)==1
        off=body[body.index('    if (radius == 0)',start):end]
        body=(body[:start]+body[end:]).replace(sync,sync+'\n'+off,1)
    elif axis=='early':
        # With the default nonzero radius remove the uniform pre-barrier fast exit.
        body=body[:body.index('    // Off:')]+body[body.index('    int2 hi = int2(size) - 1;'):]
    elif axis not in ('','j','i','ji'):
        raise ValueError(axis)
    for v in (axis if axis in ('j','i','ji') else ''):
        start='[unroll] for (int '+v+' = -4;'
        assert body.count(start)==1
        body=body.replace(start,start.replace('[unroll]','[loop]'))
    return header+'void Smooth('+body


def build(tmp):
    src=(f.FLOW/'OpticalFlow_Dx12.cpp').read_text(encoding='utf-8-sig')
    hook='        pso.CS = { code->GetBufferPointer(), code->GetBufferSize() };'
    assert hook in src
    custom=hook+'''
        Microsoft::WRL::ComPtr<ID3DBlob> alt, warnings;
        if (entry.target == &_smooth)
        {
            std::ifstream in("probe.hlsl", std::ios::binary);
            if (in)
            {
                std::string s((std::istreambuf_iterator<char>(in)), std::istreambuf_iterator<char>());
                if (FAILED(D3DCompile(s.data(),s.size(),nullptr,nullptr,nullptr,"Smooth","cs_5_0",
                                      D3DCOMPILE_OPTIMIZATION_LEVEL3,0,&alt,&warnings)))
                {
                    if (warnings) std::fprintf(stderr,"Compile failed %s", (char*)warnings->GetBufferPointer());
                    return false;
                }
                bool same=pso.CS.BytecodeLength==alt->GetBufferSize() &&
                          !std::memcmp(pso.CS.pShaderBytecode,alt->GetBufferPointer(),alt->GetBufferSize());
                std::fprintf(stderr,"Smooth bytes=%zu identical=%d\\n",alt->GetBufferSize(),int(same));
                pso.CS={alt->GetBufferPointer(),alt->GetBufferSize()};
            }
        }
'''
    assert src.count('pso == _smooth ? 16u : 8u')==1
    src=src.replace('pso == _smooth ? 16u : 8u',
                    'pso == _smooth ? unsigned(std::atoi(std::getenv("PROBE_GROUP"))) : 8u')
    src=src.replace('std::clamp(_settings.smoothRadius, 0, 4)',
                    'std::clamp(std::atoi(std::getenv("PROBE_RADIUS")), 0, 4)')
    assert src.count('PROBE_RADIUS')==1
    path=tmp/'OpticalFlow_Dx12.cpp'
    path.write_text('#include <d3dcompiler.h>\n#include <fstream>\n#include <wrl/client.h>\n'+
                    src.replace(hook,custom,1),encoding='utf8')
    exe=tmp/'smooth.exe'
    units=[f.AMD/'F5Flow.cpp',path,f.FLOW/'SceneCut_Dx12.cpp',f.FLOW/'TrustMask_Dx12.cpp']
    subprocess.run(['cl','/nologo','/O2','/MD','/D_WINDOWS','/DNDEBUG','/std:c++20','/EHsc','/bigobj',
                    '/utf-8','/DNOMINMAX','/I'+str(f.FLOW),f.HERE/'f5_probe.cpp',*units,'/Fe:'+str(exe),
                    '/link','dxguid.lib'],cwd=tmp,check=True)
    return exe


def run(tmp):
    os.environ["PROBE_RADIUS"]="4"
    src=expanded()
    verify='--verify' in sys.argv
    if verify:
        # Also exercise the real, uninstrumented engine before the parameter sweep.
        raw=f.build(tmp,'original')
        assert 'GroupMemoryBarrierWithGroupSync' in src.split('void Smooth(',1)[1].split('if (radius == 0)',1)[0]
    elif '--after' in sys.argv and '    // Off:' not in src.split('void Smooth(',1)[1]:
        raise SystemExit('The embedded shader has the fix. Use --verify, or run --after at commit 75001b7.')
    exe=build(tmp)
    images=np.asarray(f.scenes.small('fast'))
    frames=np.concatenate([np.repeat(images[:1],6,axis=0),images])
    shader=tmp/'probe.hlsl'
    def use(axis):
        os.environ['PROBE_GROUP']=str({'compact':8,'eight':8,'four':4}.get(axis,16))
        if axis=='stock':
            shader.unlink(missing_ok=True)
        else:
            shader.write_bytes(variant(src,axis).encode())
    def attempt(axis,seq,mode='base'):
        use(axis)
        print('CASE',axis or 'recompile',flush=True)
        status=f.probe(tmp,exe,mode,seq)
        if status not in (0,0xc0000005):
            raise RuntimeError(f'Unexpected outcome {status:x}')
        if status: return None
        return np.fromfile(tmp/'input.rgba.out',dtype='<f2')
    def compare(a,b):
        if a is not None and b is not None:
            diff=np.abs(a.astype('f')-b.astype('f'))
            print('Paired scalars',a.size,'different',np.count_nonzero(diff),'max',diff.max(),flush=True)
    if verify:
        if f.probe(tmp,raw,'base',frames):
            raise RuntimeError('Embedded shader failed')
        expected=(tmp/'input.rgba.out').read_bytes()
        cases=[(frames,4)]
        for w,h in [(512,288),(1280,720),(2560,1440)]:
            base=np.random.default_rng(2038).integers(20,240,(h,w),dtype='u1')
            cases.append((np.array([base,base,np.roll(base,-7,1),np.roll(base,4,1)]),4))
        cases.extend((frames[:10],r) for r in range(4))
        total=0
        for i,(seq,r) in enumerate(cases):
            os.environ['PROBE_RADIUS']=str(r)
            a=attempt('stock',seq)
            b=attempt('',seq)
            if a is None or b is None or not a.any() or a.tobytes()!=b.tobytes():
                raise RuntimeError(f'Smooth mismatch, case {i}, radius {r}')
            if not i and a.tobytes()!=expected:
                raise RuntimeError('Instrumented output differs from the original')
            total+=a.size
        os.environ['PROBE_RADIUS']='4'
        if attempt('stock',frames,'debug') is None:
            raise RuntimeError('Debug validation failed')
        print('Embedded Smooth verified',len(cases),'cases',total,'FP16 components',flush=True)
        return
    original=attempt('stock',frames)
    passed=[]
    axes=('after',) if '--after' in sys.argv else ('','j','i','ji') if '--loops' in sys.argv else ('compact','eight','four','early','load','no_fusion','no_region','identity')
    for axis in axes:
        out=attempt(axis,frames)
        compare(original,out)
        if axis not in ('','identity','no_fusion','no_region') and out is not None: passed.append(axis)
    if not passed: raise SystemExit('No full control completed')
    candidate=passed[0]
    if attempt(candidate,frames,'debug') is None:
        raise SystemExit('Debug validation failed')
    for w,h in [(512,288),(1280,720),(2560,1440)]:
        base=np.random.default_rng(2038).integers(20,240,(h,w),dtype='u1')
        seq=np.array([base,base,np.roll(base,-7,1),np.roll(base,4,1)])
        ref=attempt('stock',seq)
        alt=attempt(candidate,seq)
        if alt is None or not alt.any(): raise SystemExit('No valid field')
        compare(ref,alt)
    if candidate=='after':
        for radius in (0,1,2,3):
            os.environ['PROBE_RADIUS']=str(radius)
            print('Radius',radius,flush=True)
            ref=attempt('stock',frames[:10])
            alt=attempt(candidate,frames[:10])
            if alt is None or not alt.any(): raise SystemExit('No radius control')
            compare(ref,alt)
    print('Control completed',candidate,'stock available',original is not None,flush=True)


if __name__=='__main__':
    with tempfile.TemporaryDirectory() as root:
        run(Path(root))
