"""Apply separate byte-phase carriers to a single, pre-fitted monotone colour curve."""
import sys
from pathlib import Path
import numpy as np
from summary import D,read,write,sha
import sprigcell as sc
import stylepair as st
from arborstep import matrix,bank,v3,protect
from nullprobe import delta
import cell
from lockfit import stages,stats,STAGES

MODES=('base','minimum','common','local')
def pins():
    return {**sc.sources(),**{p:sha(D/p)for p in ('sprigcarry.py','test_sprigcarry.py','evidence/sprigcell.json',
                'stylepair.py','evidence/stylepair.json')}}
def carry(q,e,y,kind):
    if kind=='base':return y
    u,k,target=sc.store(q,e,y,'sum')
    if kind=='minimum':return u
    if kind=='local':return np.clip(u,y-.5/255.,y+.5/255.)
    if kind!='common':raise KeyError(kind)
    lo,hi=cell.bounds(q)
    a,b=q+lo,q+hi
    left=np.maximum(-.4375,(255.*a-k).max(-1,keepdims=True))
    right=np.minimum(.4375,(255.*b-k).min(-1,keepdims=True))
    c=np.clip((255.*y-k).mean(-1,keepdims=True),left,right)
    ok=(left<=right)&np.any(y!=q,axis=1,keepdims=True)
    z=np.where(ok,np.clip((k+c)/255.,a,b),u)
    assert np.array_equal(cell.encode(z),k)
    return z

def weight():
    t=read('stylepair')['trials']['signed']['no_loss'][-1]
    assert t['passed'] and len(t['weights'])==22
    return np.array(t['weights'])
def outputs(m,x,p,q,w):
    e,z,y=sc.outputs(m,x,p,q,'signed',w)
    return z,{kind:carry(q,e,y,kind)for kind in MODES}

def events(w):
    p=bank.samples()
    assert bank.digest(p)==bank.PIN
    def evaluate(pts):
        a=pts/1020.
        x,p,q=a[:,:,1,1].transpose(1,0,2)
        _,y=outputs(matrix(x,p,q),x,p,q,w)
        v=np.stack(list(y.values()),axis=1)
        return cell.encode(v3(a)),v,cell.encode(v)
    first,raw,codes=evaluate(p)
    data={}
    for tag,moves in zip(bank.CASES,bank.MOVES,strict=True):
        samples=[]
        for move in moves:
            u=p.copy()
            u[:,1:,1,1]+=move
            other,y,z=evaluate(u)
            samples.append((delta(first,other)==0,(first==other).all(-1),
                 delta(raw,y)*255.,delta(codes,z),abs(codes-z).max(-1)))
        rows={}
        a,b,v,c,r=[np.concatenate(z)for z in zip(*samples,strict=True)]
        for k,mask,arr in (('raw',a,v),('colour',a,c),('rgb',b,r)):
            val=arr[mask]
            bad=val>1.+1.e-10
            rows[k]=dict(stable=len(val),over=bad.sum(0).tolist(),peak=val.max(0).tolist(),
                added=(bad&~bad[:,:1]).sum(0).tolist(),gone=(~bad&bad[:,:1]).sum(0).tolist())
        data[tag]=rows
    return data

def run(folder):
    w=weight()
    d=read('stylepair')
    scores={k:{n:[]for n in STAGES}for k in MODES}
    for m,ref in sc.gf.data(folder):
        x,p,q,n1,n3=ref
        z,results=outputs(m,x,p,q,w)
        for kind,y in results.items():
            states=list(stages(q,y-q))
            states[0]=q+z
            np.testing.assert_array_equal(states[5],cell.encode(y)/255.)
            for label,v in zip(STAGES,states,strict=True):scores[kind][label].append(stats(v,x,q,n1,n3).tolist())
    limits={}
    for k,t in scores.items():
        costs=np.array([st.targets(v,d['reference'],'no_loss') for v in t.values()])
        i,j=np.unravel_index(costs.argmax(),costs.shape)
        limits[k]=dict(worst=float(costs.max()),stage=STAGES[i],reason=d['trials']['signed']['no_loss'][-1]['labels'][j],
                       passed=bool(costs.max()<0.),values=costs.tolist())
    return dict(pins=pins(),phase=0,tiles=96,scores=scores,limits=limits,events=events(w))

def verify(doc):
    assert doc['pins']==pins()and doc['phase']==0 and doc['tiles']==96
    assert doc['events']==events(weight())
    prior=read('stylepair')
    ref=prior['trials']['signed']['no_loss'][-1]
    assert list(doc['scores'])==list(MODES)
    for k,scored in doc['scores'].items():
        if k=='base':
            for l,v in scored.items():np.testing.assert_allclose(v,ref['measures'][l],rtol=0.,atol=1.e-10)
        cost=np.array([st.targets(v,prior['reference'],'no_loss')for v in scored.values()])
        i,j=np.unravel_index(cost.argmax(),cost.shape)
        t=doc['limits'][k]
        np.testing.assert_allclose(cost,t['values'],atol=1.e-10,rtol=0.)
        assert t['passed']==bool(cost.max()<0.)and abs(t['worst']-cost.max())<1.e-10
        assert (t['stage'],t['reason'])==(STAGES[i],ref['labels'][j])
    for r in doc['events'].values():
        for v in r.values():np.testing.assert_array_equal(np.array(v['over'])-v['over'][0],np.array(v['added'])-v['gone'])

if __name__=='__main__':
    if not __debug__:raise RuntimeError('Assertions required')
    doc=run(Path(sys.argv[1]))if len(sys.argv)>1 else read('sprigcarry')
    verify(doc)
    if len(sys.argv)>1:write('sprigcarry',doc)
    for k,t in doc['limits'].items():print(k,t['passed'],t['reason'],t['stage'],t['worst'])
    for k,r in doc['events'].items():
        for v,t in r.items():print(k,v,t['over'],np.round(t['peak'],4))
