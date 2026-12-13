"""Synthetic input only. Save both unmodified engine fields with identical pre-roll."""
import hashlib
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import numpy as np

sys.path.insert(0,str(Path(__file__).resolve().parent))
import build
import scenes


def run(exe,tmp,out,name,gpu,engines):
    print('Rendering',name,flush=True)
    frames = np.array(list(scenes.render(name)) if name in scenes.NEW else scenes.small(name))
    count,h,w = frames.shape
    with (tmp/'input.bin').open('wb') as f:
        for frame in frames:
            rgba = np.repeat(frame[...,None],4,axis=2)
            rgba[...,3] = 255
            rgba.tofile(f)
    for mode in engines:
        result = subprocess.run([exe,tmp,str(w),str(h),str(count),mode]+(['--gpu'] if gpu else []),text=True,stdout=subprocess.PIPE,
                                timeout=420)
        print(result.stdout,flush=True)
        result.check_returncode()
        cuts = np.array([int(s.split('cut=')[1]) for s in result.stdout.splitlines() if s.startswith(mode+' ')])
        flow = np.fromfile(tmp/'motion.bin','<f2').reshape(count,h,w,2)
        print('Check',name,mode,cuts.size,count,'finite',np.isfinite(flow).all(),
              'motion per frame',np.count_nonzero(flow,axis=(1,2,3)).tolist(),flush=True)
        assert cuts.size==count and np.isfinite(flow).all(), name
        assert flow[1:].any(), (name,mode,'inactive motion')
        extra = {}
        if gpu:
            models = np.fromfile(tmp/'model.bin','<f4').reshape(count,11)
            guide = np.fromfile(tmp/'guide.bin','<f2').reshape(flow.shape)
            assert np.isfinite(models).all() and np.isfinite(guide).all()
            t,y,x = np.nonzero(np.any(guide!=flow,axis=3))
            sx,sy=x+flow[t,y,x,0],y+flow[t,y,x,1]
            assert np.all((sx<0)|(sx>w-1)|(sy<0)|(sy>h-1))
            assert np.all(t>0) and not cuts[t].any()
            assert np.all(models[t,10]>=.55)
            extra=dict(models=models,index=((t*h+y)*w+x).astype('u4'),replacement=guide[t,y,x])
            print('GPU',mode,name,len(t),'changed',flush=True)
        np.savez_compressed(out/(mode+'-'+name+'.npz'), flow=flow, cuts=cuts,
                            sha256=hashlib.sha256(frames.tobytes()).hexdigest(),**extra)
        print('Raw',mode,name,flow.shape,'cut flags',cuts.sum(),flush=True)


if __name__=='__main__':
    folder=Path(sys.argv[1]).resolve()
    folder.mkdir(exist_ok=True,parents=True)
    with TemporaryDirectory() as root:
        tmp = Path(root)
        exe = build.build(tmp)
        import traceback
        successful = []
        for mode in ('ffx','f5'):
            for gpu in (False,True):
                try:
                    print('Probe',mode,gpu,flush=True)
                    run(exe,tmp,folder,'fast',gpu,[mode])
                    if gpu:
                        successful.append(mode)
                except (AssertionError,subprocess.CalledProcessError):
                    traceback.print_exc()
        if successful:
            for scene in (*scenes.NEW,*scenes.SMALL[1:]):
                run(exe,tmp,folder,scene,True,successful)
        if len(successful)!=2:
            raise RuntimeError('Missing required engine or GPU output')
