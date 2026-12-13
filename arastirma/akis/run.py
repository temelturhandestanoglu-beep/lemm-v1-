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


def run(exe,tmp,out,name):
    print('Rendering',name,flush=True)
    frames = np.array(list(scenes.render(name)) if name in scenes.NEW else scenes.small(name))
    count,h,w = frames.shape
    with (tmp/'input.bin').open('wb') as f:
        for frame in frames:
            rgba = np.repeat(frame[...,None],4,axis=2)
            rgba[...,3] = 255
            rgba.tofile(f)
    for mode in ('ffx','f5'):
        result = subprocess.run([exe,tmp,str(w),str(h),str(count),mode],text=True,stdout=subprocess.PIPE,
                                timeout=420,check=True)
        print(result.stdout,flush=True)
        cuts = np.array([int(s.split('cut=')[1]) for s in result.stdout.splitlines() if s.startswith(mode+' ')])
        flow = np.fromfile(tmp/'motion.bin','<f2').reshape(count,h,w,2)
        assert cuts.size==count and np.isfinite(flow).all() and flow[1:].any()
        np.savez_compressed(out/(mode+'-'+name+'.npz'), flow=flow, cuts=cuts,
                            sha256=hashlib.sha256(frames.tobytes()).hexdigest())
        print('Raw',mode,name,flow.shape,'cut flags',cuts.sum(),flush=True)


if __name__=='__main__':
    folder=Path(sys.argv[1]).resolve()
    folder.mkdir(exist_ok=True,parents=True)
    with TemporaryDirectory() as root:
        tmp = Path(root)
        exe = build.build(tmp)
        for scene in ('fast',*scenes.NEW,*scenes.SMALL[1:]):
            run(exe,tmp,folder,scene)
