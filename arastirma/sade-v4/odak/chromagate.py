"""Phase-zero experiment: admit the input chroma only in response to nonzero net change."""
from pathlib import Path
import sys,json
import numpy as np
from summary import D,sha,read,write
import sparsegrey as sg,groveplan as plan,lockfit as fit
from tonalfit import stats

SCALES=(2,8,16)
MODES=('unit','free')
LEVELS=(7.46,7.38)

def pins():
    return {**sg.pins(),**{p:sha(D/p)for p in
        ('chromagate.py','test_chromagate.py','groveplan.py','sparsegrey.py','evidence/sparsegrey.json')}}

def directions(x,q):
    s=q-x
    h=sg.centre(x)
    e=(s*s).sum(1,keepdims=True)
    v=abs(s).max(1,keepdims=True)
    dirs={'s':sg.centre(s)}
    for k in SCALES:
        dirs['energy'+str(k)]=h*(e/(e+(k/255.)**2))
        dirs['peak'+str(k)]=h*np.minimum(1.,v*(255./k))
    return dirs

def inputs(x,p,q):
    all_terms=sg.scalar(x,p,q)
    return np.column_stack([all_terms[k]for k in plan.ACTIVE]),directions(x,q)

def block(m,a,x,p,q,n1,n3):
    rest=np.stack((*a.values(),n1-q,n3-q,x-q,p-q),axis=-1)
    f=rest.reshape(-1,rest.shape[-1])
    corr=m.T@rest.mean(1)
    b=np.block([[m.T@m,corr],[corr.T,f.T@f/3.]])*(255.**2/len(q))
    return b,(x,q,n1,n3)

def pool(b,keys,mode,level):
    out={}
    for j,key in enumerate(keys[1:],17):
        ids=[*range(16)]+([16]if mode=='free' else [])+[j]
        try:out[key]=sg.projection(b,ids,[level,14.03,1.94])
        except ValueError as exc:out[key]=dict(error=str(exc),indices=ids)
    return out

def select(solutions):
    return min((k for k,r in solutions.items() if 'N3'in r),key=lambda k:solutions[k]['N3'])

def trial(data,b,mode,key,ids,level):
    goal=np.array([level,14.03,1.94])
    limits=goal.copy()
    hist=[]
    for _ in range(12):
        try:sol=sg.projection(b,ids,limits)
        except ValueError as exc:
            hist.append(dict(error=str(exc),levels=limits.tolist(),passed=False))
            break
        w=np.rint(8192.*np.array(sol['weights']))/8192.
        ms={k:[] for k in fit.STAGES}
        current=[]
        for m,a,refs in data:
            x,q,n1,n3=refs
            r=(m@w[:16])[:,None]+w[-1]*a[key]
            if mode=='free':r+=w[-2]*a['s']
            states=fit.stages(q,r)
            for k,t in zip(ms,states,strict=True):
                ms[k].append(stats(t,*refs).tolist())
            # The chroma term uses no P. Quantify chromatic disturbance
            # when a valid green code is moved one step closer to midrange.
            qq=q.copy()
            qq[:,1]+=np.where(q[:,1]<.5,1.,-1.)/255.
            delta=directions(x,qq)
            step=qq-q+w[-1]*(delta[key]-a[key])
            if mode=='free':step+=w[-2]*(delta['s']-a['s'])
            mag=255.*abs(step[:,[0,2]]-step[:,1:2]).max(1)
            current.append(dict(count=len(q),over=int((mag>1.+1.e-10).sum()),peak=float(mag.max())))
        slack=fit.margin(ms,goal[None,:])[0]
        ok=bool(slack.min()>=0.)
        hist.append(dict(solution=sol,weights=w.tolist(),measures=ms,slack=slack.tolist(),passed=ok,
                         green_step=current))
        if ok:break
        limits=fit.tighten(limits,slack)
    return hist

def run(folder):
    source=pins()
    paths=json.loads((D.parent/'koruma/pins.json').read_text())
    mats=[]
    data=[]
    for style in sg.calibration.STYLES:
        x,p,q,n1,n3=np.stack(sg.calibration.read(folder,style,paths))/255.
        assert len(x)==373248
        m,a=inputs(x,p,q)
        gram,refs=block(m,a,x,p,q,n1,n3)
        mats.append(gram)
        data.append((m,a,refs))
    keys=list(a)
    b=np.mean(mats,axis=0)
    exp={}
    for mode in MODES:
        for level in LEVELS:
            solutions=pool(b,keys,mode,level)
            key=select(solutions)
            h=trial(data,b,mode,key,solutions[key]['indices'],level)
            last=h[-1]
            exp[f'{mode}/{level}']=dict(all=solutions,selected=key,history=h)
            print(mode,level,key,len(h),last['passed'],np.round(h[0].get('slack',[]),6),
                  np.round(np.sqrt(np.mean(np.square(last['measures']['projected']),axis=0)),6)
                  if 'measures'in last else last.get('error'),flush=True)
    return dict(source=source,phase=0,tiles=96,gram=b.tolist(),directions=keys,experiments=exp)

def verify(doc):
    assert doc['source']==pins() and doc['phase']==0 and doc['tiles']==96
    keys=doc['directions']
    assert keys==['s',*[a+str(k) for k in SCALES for a in ('energy','peak')]]
    b=np.asarray(doc['gram'])
    old=read('sparsegrey')
    idx=[old['features'].index(k) for k in plan.ACTIVE]+list(range(-5,0))
    act=[*range(17),-4,-3,-2,-1]
    np.testing.assert_allclose(b[np.ix_(act,act)],np.array(old['block'])[np.ix_(idx,idx)],atol=1.e-8,rtol=0.)
    for mode in MODES:
        for level in LEVELS:
            row=doc['experiments'][f'{mode}/{level}']
            pool0=pool(b,keys,mode,level)
            assert row['all']==pool0 and row['selected']==select(pool0)
            ids=pool0[row['selected']]['indices']
            goal=np.array([level,14.03,1.94])
            lim=goal.copy()
            h=row['history']
            assert 1<=len(h)<=12
            for i,t in enumerate(h):
                try:sol=sg.projection(b,ids,lim)
                except ValueError as exc:
                    assert i+1==len(h) and t==dict(error=str(exc),levels=lim.tolist(),passed=False)
                    break
                assert t['solution']==sol
                w=np.rint(np.array(sol['weights'])*8192.)/8192.
                np.testing.assert_array_equal(t['weights'],w)
                slack=fit.margin(t['measures'],goal[None,:])[0]
                assert slack.tolist()==t['slack'] and t['passed']==bool(slack.min()>=0.)
                assert not t['passed'] or i+1==len(h)
                assert len(t['green_step'])==3 and all(0<=a['over']<=a['count']==373248 for a in t['green_step'])
                lim=fit.tighten(lim,slack)
            assert h[-1]['passed']or 'error'in h[-1]or len(h)==12

if __name__=='__main__':
    if not __debug__:raise RuntimeError('Assertions required')
    if len(sys.argv)==2:
        doc=run(Path(sys.argv[1]))
        verify(doc)
        write('chromagate',doc)
    else:verify(read('chromagate'))
