"""A/B the shipped Smooth blob against the same HLSL with loop control changes, in a temporary build."""
import hashlib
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


def variant(source,axis):
    header,body=source.split('void Smooth(',1)
    for v in axis:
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
    src=expanded()
    exe=build(tmp)
    images=np.asarray(f.scenes.small('fast'))
    frames=np.concatenate([np.repeat(images[:1],6,axis=0),images])
    shader=tmp/'probe.hlsl'
    def use(axis):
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
    original=attempt('stock',frames)
    passed=[]
    for axis in ('','j','i','ji'):
        out=attempt(axis,frames)
        compare(original,out)
        if axis and out is not None: passed.append(axis)
    if not passed: raise SystemExit('No loop control completed')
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
    print('Control completed',candidate,'stock available',original is not None,flush=True)


if __name__=='__main__':
    with tempfile.TemporaryDirectory() as root:
        run(Path(root))
