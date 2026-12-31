"""Check independent C++ against model on unseen random geometric inputs."""
import tempfile, subprocess as sp
from pathlib import Path
import numpy as np
import torch
from game.proof import codes
import gmnet, dnative

def check(path):
    model=gmnet.load(path)
    src=dnative.sources(path,'Pair')
    rng=np.random.default_rng(412)
    h,w=65,123
    x=rng.random((2,h,w,3),dtype='f')
    d=rng.random((2,h,w),dtype='f')+1
    v=rng.random((2,h,w,2),dtype='f')*6-3
    prev=d[:,::-1].copy()
    z=d.copy()
    # No historical sample in first frame.
    z[0]=0
    v[0]=np.nan
    packed=np.concatenate([d[...,None],np.nan_to_num(v),z[...,None]],-1)
    old=np.zeros_like(packed)
    old[...,0]=prev
    data=b''.join(a.tobytes() for tup in zip(x,packed,old) for a in tup)
    with tempfile.TemporaryDirectory(dir=gmnet.WORK) as destination:
        root=Path(destination)
        for file in ('cpu.cpp','model.h'):(root/file).write_text(src['runtime/'+file])
        sp.run(['c++','-std=c++17','-O2','-ffp-contract=off','cpu.cpp','-o','cpu'],cwd=root,check=True)
        buf=sp.check_output([root/'cpu',Path(path).resolve(),str(w),str(h)],input=data)
        y=np.frombuffer(buf,dtype='f').reshape(x.shape)
    y0=gmnet.infer(model,x,d,v,prev,z)
    e=abs(y-y0)
    p99=float(np.quantile(e,.99))
    peak=float(e.max())
    code=int(np.max(abs(codes(y).astype(int)-codes(y0).astype(int))))
    return dict(model=gmnet.sha(path),n=e.size,peak=peak,p99=p99,code=code,passed=p99<=1e-5 and peak<=5e-5 and code<=1)
if __name__=='__main__':
    import sys
    print(check(sys.argv[1]))
