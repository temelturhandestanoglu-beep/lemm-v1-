"""After fit. Integer paths from zero to full scale, with X,P and two Q channels fixed."""
import sys
import numpy as np
import crossroom as model
import glademodel
from crossstep import carrier,cell
from summary import D,read,sha,write
SEED=72154531
N=64

def samples():
    rng=np.random.default_rng(SEED)
    x=rng.integers(0,256,(N,3))
    x[:N//2]//=6
    p=np.clip(x+rng.integers(-24,25,x.shape),0,255)
    q=np.clip(p+rng.integers(-24,25,x.shape),0,255)
    return x/255.,p/255.,q/255.

def inspect(y):
    assert y.shape[1]==256 and (y[:,0]==0).all()and(y[:,-1]==255).all()
    y=y.astype(np.int64)
    d=y-np.arange(256)
    step=np.diff(y,axis=1)
    pos=np.maximum(step-1,0).sum(1)
    neg=np.maximum(1-step,0).sum(1)
    assert (pos==neg).all()and (pos>=np.ptp(d,axis=1)).all()
    assert np.array_equal((step>1).any(1),(d!=0).any(1))
    i,j=np.unravel_index(step.argmax(),step.shape)
    return dict(paths=len(y),changed=int((pos>0).sum()),steps=int((step>1).sum()),
        deficit=int(neg.sum()),excess=int(pos.sum()),minimum=int(np.ptp(d,axis=1).sum()),
        peak=int(step[i,j]),at=[int(i//N),int(i%N),int(j),int(y[i,j]),int(y[i,j+1])])

def run():
    keys=('V3','ash','beech','common/16',*model.KEYS)
    laws=read('crossroom')['trials']
    legacy=np.array(read('sprigjoint')['trials']['common/16'][-1]['weights'])
    ys=[]
    for i in range(3):
        x,p,q=[np.repeat(v,256,axis=0)for v in samples()]
        q[:,i]=np.tile(np.arange(256),N)/255.
        base=glademodel.pic(x,p,q,slot=0,age=0.,gap=0.,change=0.)
        m=carrier.matrix(x,p,q)
        e,d,y=carrier.sc.outputs(m,x,p,q,'signed',legacy)
        out=[base['ash'],base['beech'],carrier.carry(q,e,y,'common')]
        mat=model.design(x,p)
        for name in model.KEYS:
            w=np.asarray(laws[name]['history'][-1]['weights'])
            assert model.legal(w)
            d=(mat@w[:69])[:,None]+model.chroma(x,p,q,name)@w[69:]
            np.testing.assert_allclose(np.diff(d[:,i].reshape(N,256)),0.,atol=1.e-12,rtol=0.)
            out.append(q+carrier.protect(q,d))
        padded=np.broadcast_to(np.stack((x,p,q),axis=1)[:,:,None,None,:],(len(x),3,3,3,3)).copy()
        # Only the control sees the V3 implementation.
        v=carrier.v3(padded)
        raw=np.stack([v,*out],axis=0)
        assert np.isfinite(raw).all() and raw.min()>=0. and raw.max()<=1.
        ys.append(cell.encode(raw).reshape(len(keys),N,256,3))
    rgb=np.concatenate(ys,axis=1)
    ref=np.diff(rgb[0],axis=1)
    stable=(ref==0).all(-1)
    stable_colour=(cell.opp(ref)==0).all(-1)
    rows={}
    for j,k in enumerate(keys):
        own=np.concatenate([v[j,:,:,i]for i,v in enumerate(ys)])
        row=inspect(own)
        d=np.diff(rgb[j],axis=1)
        row.update(new=int(((abs(d).max(-1)>1)&stable).sum()),
                   hue=int(((abs(cell.opp(d)).max(-1)>1)&stable_colour).sum()))
        rows[k]=row
    pins={**model.pins(),**{k:sha(D/k)for k in ('codewalk.py','test_codewalk.py','evidence/crossroom.json',
       'glademodel.py','sprigcarry.py','sprigcell.py','cell.py','evidence/sprigjoint.json','nullprobe.py',
       '../koruma/quiet/quiet.py','crossstep.py')}}
    return dict(pins=pins,seed=SEED,conditions=N,paths=3*N,steps=N*3*255,stable=int(stable.sum()),
       colour=int(stable_colour.sum()),rows=rows)

if __name__=='__main__':
    if not __debug__:raise RuntimeError('Assertions required')
    d=run()
    if '--measure'in sys.argv:write('codewalk',d)
    else:assert d==read('codewalk')
    print(d['steps'],d['stable'],d['colour'])
    for k,r in d['rows'].items():print(k,*r.values())
