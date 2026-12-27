"""Training only. Tangential directions in the R-G, B-G plane, projected as a unit."""
import json,sys
from pathlib import Path
import numpy as np
from summary import D,read,write,sha
import chromagate as c
from chromagate import fit,sg,stats
from lockops import safety
from cell import opp

def pins():
    return {**c.pins(),**{f:sha(D/f)for f in ('tangentfit.py','test_tangentfit.py','cell.py','evidence/chromagate.json')}}

def vectors(x,p,q):
    rg,bg=opp(q).T
    u=np.stack((-bg,rg),1)
    axis=np.column_stack((-bg,np.zeros_like(rg),rg))
    axis-=axis.mean(1,keepdims=True)
    n=(u*u).sum(1,keepdims=True)
    out={}
    for k in (4,16):
        for key,t in (('s',q-x),('t',(q-p)-(p-x))):
            z=opp(t)
            out[key+str(k)]=axis*((z*u).sum(1,keepdims=True)/(n+(k/255.)**2))
            out['turn'+key+str(k)]=axis*((z*opp(q)).sum(1,keepdims=True)/(n+(k/255.)**2))
    return out

def admit(q,g,v):
    # Maximal lambda in [0,1] with a nonempty interval of common shifts.
    lo,hi=fit.rgb.bounds(q)
    scale=np.ones_like(q[:,0])
    for i in range(3):
        for j in range(3):
            if i==j:continue
            den=v[:,j]-v[:,i]
            val=np.divide(hi[:,j]-lo[:,i],den,out=np.ones_like(den),where=den>0.)
            scale=np.minimum(scale,val)
    h=scale[:,None]*v
    shift=np.clip(g,(lo-h).max(-1,keepdims=True),(hi-h).min(-1,keepdims=True))
    return np.clip(h+shift,lo,hi)

def stages(q,g,v):
    d=admit(q,g,v)
    h=safety(q,d)
    y=q+d
    assert ((y>=0.)&(y<=1.)).all()
    a,b=(z.astype(np.float16).astype(float)for z in (y,q+h))
    return q+(g+v),y,q+h,a,b,np.rint(a*255.)/255.,np.rint(b*255.)/255.

def trial(rows,m,ids,level):
    goal=np.array([level,14.03,1.94])
    limits=goal.copy()
    hist=[]
    for _ in range(12):
        try:sol=sg.projection(m,ids,limits)
        except ValueError as exc:
            hist.append(dict(error=str(exc),passed=False,levels=limits.tolist()))
            break
        w=np.rint(8192.*np.array(sol['weights']))/8192.
        ms={key:[] for key in fit.STAGES}
        reductions={key:[] for key in fit.STAGES}
        for a,z,refs in rows:
            x,q,n1,n3=refs
            g=(a@w[:16])[:,None]
            v=sum(k*z[j-16]for k,j in zip(w[16:],ids[16:],strict=True))
            norm=np.linalg.norm(opp(q),axis=1)
            for key,t in zip(ms,stages(q,g,v),strict=True):
                ms[key].append(stats(t,*refs).tolist())
                loss=255.*(norm-np.linalg.norm(opp(t),axis=1))
                reductions[key].append([int((loss>1.e-9).sum()),int((loss>1.+1.e-9).sum()),float(max(0.,loss.max()))])
        slack=fit.margin(ms,goal[None,:])[0]
        ok=bool(slack.min()>=0.)
        hist.append(dict(solution=sol,passed=ok,weights=w.tolist(),measures=ms,slack=slack.tolist(),reduced=reductions))
        if ok:break
        limits=fit.tighten(limits,slack)
    return hist

def run(folder):
    source=pins()
    paths=json.loads((D.parent/'koruma/pins.json').read_text())
    rows=[]
    grams=[]
    for style in sg.calibration.STYLES:
        x,p,q,n1,n3=np.stack(sg.calibration.read(folder,style,paths))/255.
        assert x.shape==(373248,3)
        a,_=c.inputs(x,p,q)
        vec=vectors(x,p,q)
        m,refs=c.block(a,vec,x,p,q,n1,n3)
        rows.append((a,list(vec.values()),refs))
        grams.append(m)
    m=np.mean(grams,axis=0)
    exp={}
    for key,size in (('net',1),('pair',2),('four',4),('all',8)):
        ids=list(range(16+size))
        for level in c.LEVELS:
            path=trial(rows,m,ids,level)
            exp[key+'/'+str(level)]=dict(ids=ids,history=path)
            print(key,level,len(path),path[-1]['passed'],path[0].get('slack',path[0].get('error')),
                  path[-1].get('slack',path[-1].get('error')),flush=True)
    return dict(pins=source,phase=0,tiles=96,gram=m.tolist(),directions=list(vec),experiments=exp)

def verify(doc):
    assert doc['pins']==pins() and doc['phase']==0 and doc['tiles']==96
    assert len(doc['directions'])==8 and len(doc['experiments'])==8
    mat=np.array(doc['gram'])
    assert mat.shape==(28,28)
    for key,z in doc['experiments'].items():
        target=np.array([float(key.split('/')[1]),14.03,1.94])
        limits=target.copy()
        for i,t in enumerate(z['history']):
            try:sol=sg.projection(mat,z['ids'],limits)
            except ValueError as exc:
                assert t['error']==str(exc) and not t['passed'] and limits.tolist()==t['levels']
                assert i==len(z['history'])-1
                break
            assert sol==t['solution']
            assert t['weights']==(np.rint(8192.*np.asarray(sol['weights']))/8192.).tolist()
            slack=fit.margin(t['measures'],target[None,:])[0]
            assert slack.tolist()==t['slack'] and t['passed']==bool(slack.min()>=0.)
            if t['passed']:assert i==len(z['history'])-1
            for k in ('raw','projected'):
                assert not any(row[0]for row in t['reduced'][k])
            limits=fit.tighten(limits,slack)

if __name__=='__main__':
    if not __debug__:raise RuntimeError('Assertions required')
    if len(sys.argv)==2:
        doc=run(Path(sys.argv[1]))
        verify(doc)
        write('tangentfit',doc)
    else:verify(read('tangentfit'))
