"""Decompose held-out error at the actual interval, not at first unocclusion."""
import sys
from pathlib import Path
import numpy as np
from summary import D,sha,read
from audit26 import save
import harborrun29 as h
from matrix26 import require
from phaseveilscore import digest
from wirejump27 import events

PIN='532a5caa9861817ecf7bdafa8eeb4ecd17c947b4b5e64d19d04f4e11c56e4b94'
RECORD='637c77db1361982db95ac1774121e738ed347bfde8712dc0b04f34a8160ac192'

def motion(view):
    d=np.diff(np.asarray(view,dtype=np.int32))
    pre=np.r_[0,d[:-1]]
    stopped=d==0
    out={'forward':(d>0)&(d>=pre),'braking':(d>0)&(d<pre),'reverse':d<0,
         'stop':stopped&(pre!=0),'hold':stopped&(pre==0)}
    require(np.all(sum(x.astype(int)for x in out.values())==1))
    return out

def diff(y):
    x=y.astype('i4')
    return np.max(abs(np.diff(x[...,::2]-x[...,1,None],axis=0)),axis=-1)

def energy(y):
    return (np.diff(y[0].astype('i4')-y[1],axis=0)**2).sum(-1)

def classify(case):
    s,e=h.B.parts(case)
    x,y,t=h.B.coordinates(case).T
    f=t[None,:]+np.arange(5)[:,None]
    v=[h.B.camera(e,i)for i in range(h.B.LENGTH)]
    m={k:x[f] for k,x in motion(v).items()}
    q=h.B.groups(case)
    a={k:np.broadcast_to(q[k],f.shape)for k in ('dark','grain','line')}
    # Exact local RGB including saturation, not simply the phase of a light.
    levels=np.stack([h.B.wall(s,h.B.tick(e,i))[y,x]for i in range(h.B.LENGTH)])
    lit=(np.diff(levels.astype('i4'),axis=0)!=0).any(-1)[f,np.arange(len(t))]
    return m,a,{'changed':lit,'unchanged':~lit}

def count(mask,columns):
    return dict(n=int(mask.sum()),**{k:int(x[mask].sum())for k,x in columns.items()})

def analyze(case,p,expected):
    v,sh,te=p['V3'],p['shuttle'],p['tenon']
    for n,a in p.items():require(digest(a)==expected['sha'][n])
    base=diff(v[0])==0
    jump=events(v,sh)
    prior=events(v,te)
    clean=diff(sh[1])>1
    exact=np.all(sh[0]==sh[1],axis=-1)
    cols=dict(stable=base,jump=jump,also_clean=jump&clean,identical=jump&exact[1:]&exact[:-1],
              added=jump&~prior,gone=prior&~jump,v3=energy(v),shuttle=energy(sh))
    require(np.array_equal(jump.sum(1),expected['jumps']['shuttle']['scene']['colour']['new']))
    for n,a in (('V3',v),('shuttle',sh)):
        require(np.array_equal(energy(a).sum(1),expected['scores'][n]['all']['movement']))
    total=count(np.ones_like(base),cols)
    out={'total':total}
    axes=classify(case)
    for group,masks in zip(('motion','surface','input'),axes,strict=True):
        z=out[group]={k:count(mask,cols) for k,mask in masks.items()}
        require(all(sum(r[k]for r in z.values())==a for k,a in total.items()))
    out['cross']={'/'.join((i,j,k)):count(x&y&z,cols) for i,x in axes[0].items()
                   for j,y in axes[1].items()for k,z in axes[2].items()}
    require(all(sum(r[k]for r in out['cross'].values())==a for k,a in total.items()))
    return out

def collect(root):
    src=read('harbor28_score')
    require(sha(D/'evidence/harbor28_score.json')==PIN and sha(D/'evidence/harbor28_record.json')==RECORD)
    require(src['record_sha256']==RECORD and tuple(src['names'])==h.PRIOR)
    rows={}
    for net in h.R.NETS:
        path=root/(net+'.bin')
        require(sha(path)==src['files'][net]['trace'])
        for case,arr in h.B.blocks(path,src['names']):
            tag=net+'/'+case
            rows[tag]=analyze(case,dict(zip(src['names'],arr,strict=True)),src['records'][tag])
    require(tuple(rows)==tuple(src['records']))
    def combine(values):
        return {k:sum(v[k]for v in values)for k in values[0]}
    first=next(iter(rows.values()))
    totals={axis:{key:combine([v[axis][key]for v in rows.values()])for key in first[axis]}
            for axis in ('motion','surface','input','cross')}
    totals['total']=combine([v['total']for v in rows.values()])
    require(totals['total']['jump']==read('harbor28_review')['totals']['shuttle']['new']['scene_colour'])
    return dict(record=RECORD,score=PIN,sources={k:sha(D/k)for k in ('harborphase30.py','test_harborphase30.py',
        'harborrun29.py','harbor28fix.py','harbor28.py','evidence/harbor28_review.json','wirejump27.py')},
        totals=totals,records=rows)

if __name__=='__main__':
    if not __debug__:raise RuntimeError('enable assertions')
    save(D/'evidence/harborphase30.json',collect(Path(sys.argv[1])))
