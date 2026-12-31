"""Post-exam feasibility bound. Only scores supported code intervals, never renders a prediction."""
import argparse
import gzip
import hashlib
import json
from pathlib import Path

import numpy as np
import game_deps
from game.proof import floats, codes

LUT=floats(np.arange(256,dtype='u1')).astype('d')
MID=(LUT[1:]+LUT[:-1])*.5


def errors(x,y,t,mean):
    # Model sees x and its neighbours. The bound alone has access to t.
    u,v=LUT[x],LUT[y]
    end=codes(mean)
    lo=np.minimum(x,end).astype('i2')
    hi=np.maximum(x,end).astype('i2')
    a,b=(lo-1).clip(0,255),(hi+1).clip(0,255)
    if ((y<a)|(y>b)).any():raise ValueError('out of range output')
    index=np.searchsorted(MID,t)
    theoretical=abs(LUT[np.clip(index,lo,hi)]-t)
    generous=abs(LUT[np.clip(index,a,b)]-t)
    if np.any(generous>abs(v-t)+1e-10):raise ValueError('lower bound')
    diff=t-u
    offset=mean-u
    opposite=(diff*offset<0)
    beyond=(diff*offset>0)&(abs(diff)>abs(offset))
    stationary=(offset==0)&(diff!=0)
    return dict(n=x.size,opposite=int(opposite.sum()),beyond=int(beyond.sum()),stationary=int(stationary.sum()),
        raw=float(abs(u-t).sum()),live=float(abs(v-t).sum()),ideal=float(theoretical.sum()),
        relaxed=float(generous.sum()),quantized=float(abs(LUT[index]-t).sum()))


def summarize(records):
    totals={k:sum(r[k] for r in records) for k in records[0]}
    n=totals['n']
    return dict(n=n,**{k:v/n for k,v in totals.items() if k!='n'})


def frame(folder,f):
    w,h=f['size']
    if not f['valid'] or f['expected_max']>1 or any(f['rgb8_max'].values()):
        raise ValueError('invalid reference')
    def image(s):
        path=folder/(str(f['frame'])+s+'.rgba')
        with path.open('rb') as stream:
            if hashlib.file_digest(stream,'sha256').hexdigest()!=f['hashes'][s]:raise ValueError('changed capture')
        size=2 if s=='T' else 1
        return np.memmap(path,'u1','r',shape=(size*h,size*w,4))[::-1,:,:3]
    src,y,t=[image(s) for s in 'XYT']
    records=[]
    for j in range(0,h,48):
        end=min(j+48,h)
        x=src[j:end]
        r=np.arange(j,end)
        v=LUT[x].astype('f')
        p=np.pad(v,((0,0),(1,1),(0,0)),mode='edge')
        mean=.25*(p[:,:-2]+p[:,2:]+LUT[src[(r-1).clip(0,h-1)]].astype('f')+
                  LUT[src[(r+1).clip(0,h-1)]].astype('f'))
        goal=LUT[t[j*2:end*2]].astype('f').reshape(end-j,2,w,2,3).mean((1,3))
        records.append(errors(x,y[j:end],goal.astype('d'),mean))
    row=summarize(records)
    if abs(row['raw']-f['raw'])>1e-7 or abs(row['live']-f['trained'])>1e-7:raise ValueError('unmatched')
    return row


def run(root,w):
    evidence=game_deps.G2/'evidence'
    name='exam-game.json.gz' if w==320 else f'resolution-{w}.json.gz'
    with gzip.open(evidence/name) as stream:ref=json.load(stream)
    if w==320:items=list(ref['levels'].items())
    else:items=[(r['level'],r['frames'] if r['valid'] else []) for r in ref['levels']]
    per_level={}
    for i,(name,observations) in enumerate(items):
        if len(observations)!=3:continue
        rows=[frame(root/f'L{i}',f) for f in observations]
        per_level[name]={k:float(np.mean([r[k] for r in rows])) for k in rows[0] if k!='n'}
        per_level[name]['n']=sum(r['n'] for r in rows)
        print(name,flush=True)
    if len(per_level)!=8:
        # An excluded scene must never be replaced by the separate repeat.
        return dict(width=w,summary=None,levels=per_level,reason='insufficient support')
    s={k:float(np.mean([v[k] for v in per_level.values()])) for k in next(iter(per_level.values()))}
    s['n']=sum(v['n'] for v in per_level.values())
    for key in ('live','ideal','relaxed','quantized'):
        diff=[v['raw']-v[key] for v in per_level.values()]
        vals=np.random.default_rng(2027).choice(diff,(4000,len(diff))).mean(1)
        s[key+'_gain95']=np.percentile(vals,[2.5,97.5]).tolist()
    return dict(width=w,summary=s,levels=per_level)


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('width',type=int,choices=(320,1920,2560))
    p.add_argument('root',type=Path)
    p.add_argument('out',type=Path)
    a=p.parse_args()
    r=run(game_deps.private(a.root),a.width)
    with game_deps.private(a.out).open('x') as fp:json.dump(r,fp,allow_nan=False,indent=2)
