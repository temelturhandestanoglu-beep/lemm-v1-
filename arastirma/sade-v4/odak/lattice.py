"""Replay a new 2-D lattice against analytic third-step targets, in RGB8 and raw codes."""
import json
from pathlib import Path
import sys
import numpy as np
from summary import D,E,read,sha,write
import unseen
import flowmodel
import lattice_scene as scene

NAMES=['V3','shield','track','settle','combined','relief','ochre','drift','traverse','axial','margin']
PIN='fe184895ab7928d5e941f1e172bc0cfaf3163d4afc210e4697b35616b61cf8fb'


def inputs():
    return {**unseen.pins(),**{'odak/'+s:sha(D/s)for s in ('lattice_scene.py','lattice.py','unseen.py',
             'flowmodel.py','evidence/agreementfit.json','transportfit.py','agreementfit.py')}}


def sequence(frames,mode,start):
    state=None
    rgb=[]
    for i,(x,flow,_) in enumerate(frames):
        slot=(i+start)%2
        f=lambda a:scene.transfer(a,mode)
        a=f(x)
        b=f(a)
        target=f(b)
        saved=[a-x,b-a] if state is None else [scene.warp(v,flow)for v in state]
        other,past=saved[1-slot],saved[slot]
        p=np.clip(x+other,0.,1.) if slot else a
        q=f(p) if slot else np.clip(a+other,0.,1.)
        saved[slot]=q-p if slot else p-x
        state=saved
        trust=np.ones_like(scene.X)
        t=(x,p,q,None,slot,other,past,trust,np.zeros_like(trust),flow)
        for v in t:
            if isinstance(v,np.ndarray):v.flags.writeable=False
        values={**unseen.candidates(t),**flowmodel.batch(t)}
        control=unseen.v3_batch(t)
        if i==0:
            assert np.allclose(q,b,rtol=0.,atol=1e-12)
            z=flowmodel.batch((*t[:3],control,*t[4:]))
            for k in z:np.testing.assert_array_equal(values[k],z[k])
        y=np.stack([target,control,*[values[n] for n in NAMES[1:]]],axis=-2)
        assert np.isfinite(y).all() and y.min()>=0. and y.max()<=1.
        rgb.append(y)
    return np.stack(rgb)


def worst(v):
    i,j,k,_=v.shape
    m=v.reshape(-1,v.shape[-1])
    a=m.argmax(0)
    frame,y,x=np.unravel_index(a,(i,j,k))
    return [[float(z),int(t),int(col),int(row)] for z,t,col,row in zip(m.max(0),frame,x,y,strict=True)]


def score(rgb,frames):
    diff=rgb[...,1:,:]-rgb[...,:1,:]
    err=abs(diff).mean(-1)
    change=abs(np.diff(diff,axis=0)).mean(-1)
    color=rgb[...,1:,[0,2]]-rgb[...,1:,1:2]
    step=np.max(abs(np.diff(color,axis=0)),axis=-1)
    stable=np.all(np.diff(np.stack([x for x,_,_ in frames]),axis=0)==0.,axis=-1)
    stable=stable&(step[...,0]<=1.e-10)
    result={}
    for name in frames[0][2]:
        mask=np.stack([m[name]for _,_,m in frames])
        mask[:4]=False
        start=mask[1:]
        same=start&stable
        result[name]=dict(n=int(mask.sum()),stable=int(same.sum()),mae=err[mask].mean(0).tolist(),
                          dt=change[start].mean(0).tolist(),new=(step[same]>1.+1.e-10).sum(0).tolist())
    mask=np.stack([m['all'] for _,_,m in frames])
    mask[:4]=False
    pooled=np.lib.stride_tricks.sliding_window_view(err,(5,5),axis=(1,2)).mean((-1,-2))
    dense=np.zeros_like(err)
    dense[:,2:-2,2:-2]=pooled
    result['all']['pixel']=worst(np.where(mask[...,None],abs(diff).max(-1),-1.))
    result['all']['patch']=worst(np.where(mask[...,None],dense,-1.))
    result['all']['patch_loss']=worst(np.where(mask[...,None],dense-dense[...,:1],-1.e4))
    return result


def aggregate(cases):
    out={}
    for code in ('raw','fp16_rgb8'):
        for stage in ('all','open','thin','stop','light','cut','end'):
            rows=[v[code][stage]for v in cases.values()]
            n=sum(r['n']for r in rows)
            assert n and all(r['n']>0 for r in rows)
            result=out[code+'/'+stage]=dict(n=n,stable=sum(r['stable']for r in rows))
            for k in ('mae','dt'):
                z=np.array([r[k]for r in rows])
                result[k]=np.average(z,axis=0,weights=[r['n']for r in rows]).tolist()
                result[k+'_losses']=(z>z[:,:1]+1.e-10).sum(0).tolist()
                result[k+'_worst']=[list(cases)[i] for i in np.argmax(z-z[:,:1],axis=0)]
            result['new']=np.sum([r['new']for r in rows],axis=0).tolist()
            assert result['new'][0]==0
            if stage=='all':
                for k in ('pixel','patch','patch_loss'):
                    result[k]=[max([[r[k][j][0],key,*r[k][j][1:]]for key,r in zip(cases,rows,strict=True)],
                                   key=lambda t:t[0])for j in range(len(NAMES))]
    return out


def verify(doc):
    assert doc['sha256']==inputs() and doc['bank']==PIN
    assert doc['names']==NAMES and len(doc['cases'])==72 and doc['frames']==5112
    assert doc['groups']==aggregate(doc['cases'])
    for r in doc['cases'].values():
        for k in ('raw','fp16_rgb8'):
            assert all(row['new'][0]==0 for row in r[k].values())
            assert all(scene.CORE[y,x] and 4<=t<r['frames'] for v,t,x,y in r[k]['all']['patch_loss'])


def run():
    before=inputs()
    assert scene.check()==PIN
    cases={}
    for hz in scene.RATES:
        for guide in scene.GUIDES:
            frames=scene.sequence(hz,guide)
            for mode in scene.PROFILES:
                for phase in (0,1):
                    key=f'{hz}/{guide}/{mode}/{phase}'
                    rgb=sequence(frames,mode,phase)
                    cases[key]=dict(frames=len(frames),raw=score(255.*rgb,frames),
                        fp16_rgb8=score(np.rint(255.*rgb.astype(np.float16).astype(float)),frames))
            print(hz,guide,len(cases),flush=True)
    doc=dict(sha256=before,bank=PIN,names=NAMES,cases=cases,groups=aggregate(cases),
             frames=sum(v['frames']for v in cases.values()))
    verify(doc)
    write('lattice',doc)


if __name__=='__main__':
    if not __debug__:raise RuntimeError('Assertions required')
    if '--run' in sys.argv:run()
    data=read('lattice')
    verify(data)
    row=data['groups']['fp16_rgb8/all']
    for i,n in enumerate(NAMES):print(n,round(row['mae'][i],5),row['mae_losses'][i],
        round(row['dt'][i],5),row['dt_losses'][i],row['new'][i])
