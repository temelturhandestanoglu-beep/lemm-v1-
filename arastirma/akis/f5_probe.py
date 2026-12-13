"""F5-only probe. Compile original translation units and a temporary per-pass trace."""
from pathlib import Path
import hashlib
import subprocess
import sys
import tempfile
import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
AMD = ROOT/'OptiScaler/dlssnr/amd'
FLOW = ROOT/'OptiScaler/legacy_motion/motion'
sys.path.insert(0,str(HERE))
import scenes


def instrument(src, out):
    tags = {
        'OpticalFlow_Dx12': 'pso==_match?"Match":pso==_median?"Median":pso==_smooth?"Smooth":pso==_down?"Down":pso==_cameraModel?"Camera":pso==_global?"Global":"Luma",dst.width,dst.height',
        'SceneCut_Dx12': '"SceneCut",groupsX,groupsY',
        'TrustMask_Dx12': 'pso==_depthProxy?"Depth":pso==_clearCounter?"Counter":pso==_trust?"Trust":pso==_copyFlow?"CopyFlow":pso==_guideMotionPso?"Guide":pso==_uncoverPso?"Uncover":"GuideDepth",groupsX,groupsY',
        'F5Flow': '"Final",width,height'
    }
    code=src.read_text(encoding='utf-8-sig')
    assert code.count('list->Dispatch(')==1
    pos=code.index(';',code.index('list->Dispatch('))+1
    out.write_text('extern void probeBoundary(const char*,unsigned,unsigned);\n'+code[:pos]+
                   '\n    ::probeBoundary('+tags[src.stem]+');'+code[pos:],encoding='utf8')


def build(tmp, name):
    units=[AMD/'F5Flow.cpp']+[FLOW/(n+'_Dx12.cpp') for n in ('OpticalFlow','SceneCut','TrustMask')]
    if name=='trace':
        for src in units:
            instrument(src,tmp/src.name)
        units=[tmp/p.name for p in units]
    exe=tmp/(name+'.exe')
    cmd=['cl','/nologo','/O2','/MD','/D_WINDOWS','/DNDEBUG','/std:c++20','/EHsc','/bigobj','/utf-8','/DNOMINMAX',
         '/I'+str(AMD),'/I'+str(FLOW),HERE/'f5_probe.cpp',*units,'/Fe:'+str(exe),'/link','dxguid.lib']
    subprocess.run(cmd,cwd=tmp,check=True)
    return exe


def probe(tmp, exe, mode, frames, flags=15):
    src=tmp/'input.rgba'
    with src.open('wb') as f:
        for im in frames:
            rgba=np.repeat(im[...,None],4,axis=2)
            rgba[...,3]=255
            rgba.tofile(f)
    n,h,w=frames.shape
    run=subprocess.run([exe,src,str(w),str(h),str(n),str(flags),mode],cwd=tmp,timeout=180)
    code=run.returncode & 0xffffffff
    print(f'probe {exe.stem} {mode} {w}x{h} n={n} flags={flags} status=0x{code:08x}',flush=True)
    if code: return code
    fields=np.fromfile(str(src)+'.out','<f2').reshape(n-1,h,w,2)
    assert np.isfinite(fields).all()
    print('probe nonzero',np.count_nonzero(fields,axis=(1,2,3)).tolist(),'sha256',hashlib.sha256(fields.tobytes()).hexdigest(),flush=True)
    return 0


if __name__=='__main__':
    with tempfile.TemporaryDirectory() as directory:
        tmp=Path(directory)
        images=np.asarray(scenes.small('fast'))
        frames=np.concatenate([np.repeat(images[:1],6,axis=0),images])
        original=build(tmp,'original')
        result=probe(tmp,original,'base',frames)
        probe(tmp,original,'debug',frames[:9])
        traced=build(tmp,'trace')
        probe(tmp,traced,'trace',frames[:3])
        if result:
            for setting in (0,11,14,7,13):
                probe(tmp,original,'base',frames[:9],setting)
        for w,h in [(512,288),(1280,720),(2560,1440)]:
            base=np.random.default_rng(2038).integers(20,240,(h,w),dtype='u1')
            seq=np.array([base,base,np.roll(base,-7,1),np.roll(base,4,1)])
            probe(tmp,original,'base',seq)
        if result: raise SystemExit('Unmodified F5 failed the isolated control')
