"""Ablation of brightness and chromatic corrections on the same training pixels."""
import sys,json
from pathlib import Path
import numpy as np
from cell import opp,encode
import rgbprojection as rgb
import sectorprobe as prior
from summary import D,sha,read,write
from tonalfit import stats

def pins():
    return {**prior.inputs(),**{k:sha(D/k)for k in ('component.py','test_component.py','cell.py','evidence/sectorprobe.json')}}

def axes(y,q):
    v=y-q
    g=v.mean(1,keepdims=True)
    return g,v-g

def combine(q,g,h):
    lo,hi=rgb.bounds(q)
    l=(lo-h).max(1,keepdims=True)
    u=(hi-h).min(1,keepdims=True)
    assert (l<=u+5.e-16).all()
    return q+np.clip(h+np.clip(g,l,u),lo,hi)

def run(folder):
    source=pins()
    files=json.loads((D.parent/'koruma/pins.json').read_text())
    results={}
    for tag in prior.c.STYLES:
        x,p,q,n1,n3=prior.c.read(folder,tag,files)
        pics={n:y/255. for n,y in prior.images(x,p,q)}
        x,q,n1,n3=[z/255. for z in (x,q,n1,n3)]
        out=results[tag]={}
        for n,(g,_) in ((k,axes(y,q))for k,y in pics.items()):
            for ref,b in {**pics,'q':q}.items():
                _,h=axes(b,q)
                y=combine(q,g,h)
                np.testing.assert_allclose(opp(y),opp(b),rtol=0.,atol=6.e-16)
                if ref==n:np.testing.assert_allclose(y,b,rtol=0.,atol=4.e-16)
                stored=encode(y)/255.
                error=255.*(y-n3)
                mean=error.mean(1)
                pieces=[float((mean**2).mean()),float(((error-mean[:,None])**2).mean())]
                out[n+'/'+ref]=dict(rms=stats(y,x,q,n1,n3).tolist(),stored=stats(stored,x,q,n1,n3).tolist(),
                   parts=pieces,limited=int((abs(axes(y,q)[0]-g)>1.e-10).sum()),
                   changed=int((abs(opp(stored)-opp(encode(b)/255.)).max(1)>1.e-10).sum()),
                   tiles=(error**2).reshape(32,-1).mean(1).tolist())
        print(tag,len(out),flush=True)
    return dict(pins=source,phase=0,tiles=96,styles=results)

def check(doc):
    assert doc['phase']==0 and doc['tiles']==96 and doc['pins']==pins()
    styles=doc['styles']
    assert tuple(styles)==tuple(prior.c.STYLES)
    keys={k+'/'+n for k in prior.MODELS for n in (*prior.MODELS,'q')}
    for group in styles.values():
        assert set(group)==keys
        for key,a in group.items():
            n,b=key.split('/')
            if n==b:assert a['limited']==0 and a['changed']==0
            assert abs(a['rms'][-1]**2-sum(a['parts']))<1.e-9
            assert abs(a['rms'][-1]**2-np.mean(a['tiles']))<1.e-9
            assert abs(a['parts'][1]-group['sector/'+b]['parts'][1])<1.e-9
    for key in next(iter(styles.values())):
        a=[v[key] for v in styles.values()]
        x=np.array([v['rms'] for v in a])
        z=np.sqrt(np.mean(x*x,0))
        print(key,*[round(float(k),6)for k in z],sum(v['limited']for v in a),sum(v['changed']for v in a))

if __name__=='__main__':
    if not __debug__:raise RuntimeError('Assertions required')
    if len(sys.argv)==2:
        d=run(Path(sys.argv[1]))
        check(d)
        write('component',d)
    else:check(read('component'))
