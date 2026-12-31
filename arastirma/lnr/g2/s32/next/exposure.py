"""Countercheck for the dark-surface result using held-fixed networks under an exposure sweep."""
import numpy as np
import torch
from temporal import evaluate as e
from vault import HERE,sha
import radiance as r
import gzip,json,sys
from pathlib import Path

# Exposure of the background only. Keep the foreground radiance and true motion unchanged.
SCALES=(.0625,.125,.25,.5,1.,2.,4.,8.)
def case(scale,mode,flipped):
    src=e.episode(5,'fp32',flipped)
    bg=e.transfer(src['x0']*scale,mode)
    fg=src['id']==7
    image=e.transfer(np.where(fg[...,None],src['x'],bg),mode)
    return e.labels(src['uv'],src['mv'],fg,bg,image,np.zeros_like(bg))
def check(path):
    net=r.load(path)
    rows=[]
    for mode in e.MODES:
        for v in SCALES:
            def response(x):return e.transfer(r.infer(net,x),mode)
            y0=response(case(v,mode,False)['x0'])
            for inv in (False,True):
                d=case(v,mode,inv)
                y=response(d['x'])
                z=e.measure(d,y,y0)
                row={k:z[k] for k in ('ghost1','ghost2','reverse1','reverse2','ghost7p','reverse7p',
                   'rgb_delta1','peak1','peak2','any_last_visible','any_present_at_end','any_unresolved','surface_jump23')}
                keep=~(d['id']==7)
                rows.append(dict(mode=mode,scale=v,flipped=inv,mae=float(abs(y-d['t'])[keep].mean()),
                         effect_without_occluder=float(abs(y0-d['t0']).mean()),**row))
    return dict(sha256=sha(path),rows=rows)
def run(dest):
    info=dict(source=sha(__file__),family='dark',target='identity',split='dev',independent_families=1,
              rate_hz=e.CLOCK,reference_illumination=1.,trials={})
    for name in ('r32','r39','r42'):
        q=check(HERE/'models'/(name+'.lnr'))
        info['trials'][name]=q
        print(name,sorted({x['scale'] for x in q['rows'] if x['any_unresolved']}),flush=True)
    with dest.open('xb') as f:f.write(gzip.compress(json.dumps(info,allow_nan=False).encode(),mtime=0))
if __name__=='__main__':run(Path(sys.argv[1]))
