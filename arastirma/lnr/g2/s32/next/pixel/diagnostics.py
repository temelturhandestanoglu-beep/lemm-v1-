"""Replayable held-out mixed-material and light vs decoy interventions."""
import json,sys,torch
import numpy as np
import gallery
from field import probe,stage
from pbank import tag,sha,expert
from pnet import HERE,WORK,features,r,load
from game.proof import codes,floats
from benefit import base

OPS=('normal','mean','shuffle','zero','one','nores','center','near','far','nosupport','noshadow')
def average(a):
    return float(np.mean(a,dtype='d'))
def compare(y,t,x,truth,mask):
    y=y.clip(0,1)
    raw=abs(y-t).mean(-1)
    e=abs(floats(codes(y))-t).mean(-1)
    return dict(mae=average(raw[mask]),screen=average(e[mask]),raw_delta=average(abs(y-truth)[mask]),
                count=int(mask.sum()),changed=int((np.any(codes(y)!=codes(truth),-1)&mask).sum()),
                gain=average((abs(x-t).mean(-1)-raw)[mask]))

def interventions(m,f,x,t,d):
    base=(x+m.parts(f)['delta'].numpy()).clip(0,1)
    stable=d['stable']
    rows={}
    for op in OPS:
        parts=m.parts(f,op)
        raw=x+parts['delta'].numpy()
        y=raw.clip(0,1)
        u=compare(raw[0],t[0],x[0],base[0],stable)
        u.update(twin=average(abs(y[0]-y[1])[stable]),clipped=int((raw!=y).sum()),
          raw_change=average(abs(raw-(x+m.parts(f)['delta'].numpy()))),weight=float(parts['gate'].mean()),
          spread=float(parts['gate'].std()),free=float(parts['free'].abs().mean()))
        u['material']={k:average(abs(y[0]-t[0])[stable&(d['mat']==i)]) for i,k in enumerate(gallery.LABELS)}
        rows[op]=u
    return rows

@torch.no_grad()
def run(paths,dest):
    torch.set_num_threads(1)
    nets={k:load(p) for k,p in paths.items()}
    lights={}
    mixed={}
    for i in range(8):
        for kind in probe.KINDS:
            d=probe.pair('dev',i,kind)
            x,t,mask=d['x'],d['t'],d['mask']
            f=features(r.tensor(x)).permute(0,2,3,1)
            assert np.array_equal(x[0,42:47,42:47],x[1,42:47,42:47])
            v=average(abs(t[1]-t[0])[mask])
            stats=dict(input=sha(x.tobytes()),target=sha(t.tobytes()),change=v,lower_bound=v*.5 if np.array_equal(x[0],x[1]) else 0.)
            for k,m in nets.items():
                y=(x+m.parts(f)['delta'].numpy()).clip(0,1)
                stats[k]=dict(response=average(abs(y[1]-y[0])[mask]),mae=average(abs(y-t)[:,mask]),
                    signed_error=average(abs((y[1]-y[0])-(t[1]-t[0]))[mask]))
            lights.setdefault(kind,[]).append(stats)
        for j in (0,5,6,9):
            d=gallery.panel('dev',i,k=j)
            x=np.stack([d['x'],d['x0']]);t=np.stack([d['t'],d['t0']])
            f=features(r.tensor(x)).permute(0,2,3,1)
            rec=dict(x=sha(x.tobytes()),t=sha(t.tobytes()),step=j,group=d['family'])
            for k,m in nets.items():rec[k]=interventions(m,f,x,t,d)
            mixed[d['family']+str(j)]=rec
    for shadow in (False,True):
        d=stage.neutral(shadow)
        x,t=d['x'],d['t']
        f=features(r.tensor(x[None])).permute(0,2,3,1)
        stats={}
        for k,m in nets.items():
            y=(x+m.parts(f)['delta'].numpy()[0]).clip(0,1)
            stats[k]=dict(max_abs=float(abs(y-t).max()),mae=average(abs(y-t)),
                channel=float(np.ptp(y,axis=-1).max()),noise=float(abs(y-t)[~d['shadow']].max()))
        lights['gray_cast' if shadow else 'gray_identity']=stats
    summary={}
    for k in nets:
        summary[k]={op:{q:average([entry[k][op][q] for entry in mixed.values()])
                         for q in ('mae','gain','twin','raw_change','changed','spread','screen')} for op in OPS}
    result=dict(sha={k:tag(p) for k,p in paths.items()},code=tag(HERE/'diagnostics.py'),
                gallery=tag(HERE/'gallery.py'),summary=summary,lights=lights,mixed=mixed,split='dev')
    if dest.exists():raise FileExistsError(dest.name)
    base.save(dest,result)
    for k in nets:print(k,*(round(summary[k][op]['mae'],6) for op in OPS),flush=True)
if __name__=='__main__':run({k:WORK/'runs'/k/'model.lnr' for k in sys.argv[2:]},WORK/(sys.argv[1]+'.json.gz'))
