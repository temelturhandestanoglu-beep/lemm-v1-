"""Single positive radial predictor plus zero to four tangent terms."""
from pathlib import Path
import sys,json
import numpy as np
import tangentfit as t
from summary import D,read,write,sha

def pins():
    return {**t.pins(),**{k:sha(D/k)for k in ('radialfit.py','test_radialfit.py','evidence/tangentfit.json')}}

def radials(x,p,q):
    out={}
    u=t.opp(q)
    c=t.sg.centre(q)
    for tag,z in (('s',q-x),('b',q-p),('t',(q-p)-(p-x))):
        dot=(u*t.opp(z)).sum(1,keepdims=True)
        for k in (4,16):
            v=c/((u*u).sum(1,keepdims=True)+(k/255.)**2)
            for sign,d in (('up',dot),('down',-dot)):
                out[tag+str(k)+sign]=v*np.maximum(d,0.)
    return out

def choices(gram,level,width):
    attempts={}
    for j in range(20,32):
        ids=[*range(16+width),j]
        try:r=t.sg.projection(gram,ids,[level,14.03,1.94])
        except ValueError as exc:r=dict(error=str(exc),indices=ids)
        attempts[str(j)]=r
    pos=[r for r in attempts.values()if 'N3'in r and r['weights'][-1]>0.]
    return attempts,min(pos,key=lambda r:r['N3']) if pos else None

def run(folder):
    source=pins()
    paths=json.loads((D.parent/'koruma/pins.json').read_text())
    rows=[]
    grams=[]
    for style in t.sg.calibration.STYLES:
        x,p,q,n1,n3=np.stack(t.sg.calibration.read(folder,style,paths))/255.
        assert x.shape==(373248,3)
        a,_=t.c.inputs(x,p,q)
        vec=dict(list(t.vectors(x,p,q).items())[:4])
        vec.update(radials(x,p,q))
        m,refs=t.c.block(a,vec,x,p,q,n1,n3)
        rows.append((a,list(vec.values()),refs))
        grams.append(m)
    m=np.mean(grams,axis=0)
    exp={}
    for w in (0,1,4):
        for level in t.c.LEVELS:
            trials,base=choices(m,level,w)
            h=t.trial(rows,m,base['indices'],level) if base else []
            valid=bool(h and h[-1]['passed'] and h[-1]['weights'][-1]>=0.)
            exp[str(w)+'/'+str(level)]=dict(pool=trials,history=h,feasible=valid)
            print(w,level,list(vec)[base['indices'][-1]-16]if base else 'none',len(h),valid,
                  np.round(h[0]['slack'],6) if h else '',
                  np.round(np.sqrt(np.mean(np.square(h[-1]['measures']['projected']),axis=0)),6) if valid else '',flush=True)
    return dict(pins=source,phase=0,tiles=96,gram=m.tolist(),directions=list(vec),experiments=exp)

def verify(doc):
    assert doc['pins']==pins() and doc['phase']==0 and doc['tiles']==96
    assert len(doc['directions'])==16 and len(doc['experiments'])==6
    mat=np.array(doc['gram'])
    assert mat.shape==(36,36)
    prior=np.array(read('tangentfit')['gram'])
    both=list(range(20))+[-4,-3,-2,-1]
    np.testing.assert_allclose(mat[np.ix_(both,both)],prior[np.ix_(both,both)],rtol=0.,atol=1.e-10)
    for key,z in doc['experiments'].items():
        width,level=key.split('/')
        target=np.array([float(level),14.03,1.94])
        pool,first=choices(mat,float(level),int(width))
        assert z['pool']==pool and bool(first)==bool(z['history'])
        h=z['history']
        assert z['feasible']==bool(h and h[-1]['passed'] and h[-1]['weights'][-1]>=0.)
        limits=target.copy()
        for i,r in enumerate(h):
            try:sol=t.sg.projection(mat,first['indices'],limits)
            except ValueError as exc:
                assert r['error']==str(exc) and not r['passed'] and limits.tolist()==r['levels'] and i==len(h)-1
                break
            assert sol==r['solution']
            assert (np.rint(8192.*np.array(sol['weights']))/8192.).tolist()==r['weights']
            slack=t.fit.margin(r['measures'],target[None,:])[0]
            assert slack.tolist()==r['slack'] and r['passed']==bool(slack.min()>=0.)
            if r['weights'][-1]>=0.:
                assert not any(row[0]for k in ('raw','projected')for row in r['reduced'][k])
            limits=t.fit.tighten(limits,slack)

if __name__=='__main__':
    if not __debug__:raise RuntimeError('Assertions required')
    if len(sys.argv)==2:
        doc=run(Path(sys.argv[1]))
        verify(doc)
        write('radialfit',doc)
    else:verify(read('radialfit'))
