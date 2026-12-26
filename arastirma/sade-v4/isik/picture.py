"""Compare only the visible RGB formulas, using the previously frozen single-scene regions."""
import os,sys,json
from pathlib import Path
os.environ['OPENBLAS_NUM_THREADS']='1'
here=Path(__file__).resolve().parent
sys.path.insert(0,str(here.parent/'bkontrol'))
import mix,settled as st
import numpy as np
m=mix.m
smooth=m.smooth
def prep(data,s):
    x,a,b,n1,n3=st.read(data,s)
    base=b+st.boost(x,a,b)
    # halo from full input before cropping
    p,n,q,z=[st.region(v) for v in mix.parts(a-x,b-a)]
    h=st.region(.25*sum(m.star(x)))
    x,a,b,n1,n3,base=[st.region(v) for v in [x,a,b,n1,n3,base]]
    return x,h,a,b,p,n,q,z,n1,n3,base
def formula(t):
    x,h,a,b,p,n,q,z,n1,n3,base=t
    l=x@np.array([.25,.5,.25])
    light=smooth(.105,.205,l)[...,None]
    edge=np.max(abs(x-h),-1)
    k=smooth(2/255.,16/255.,edge)[...,None]
    dc=.25*p+.1875*q
    hi=.125*(n-p)+(z-q)
    raw=.125*(n+p)+z-q+.1875*q
    assert np.allclose(raw,dc+hi)
    res=dict(V3=0.,hybrid=m.clipc(raw),shade=light*m.clipc(raw),join=light*m.clipc(dc+hi),ridge=light*m.clipc(dc+k*hi))
    return l,res
def score(t,s,more=None):
    *_,n1,n3,base=t
    l,res=formula(t)
    if more:res.update(more(t))
    def ms(x):return np.mean(((x-n3)*255)**2,axis=(1,2,3))
    bins={'dark':l<=.105,'transition':(l>.105)&(l<.205),'lit':l>=.205}
    v=ms(base)
    result={}
    for name,d in res.items():
        assert np.max(abs(d))<=2/255.+1e-11
        y=np.clip(base+d,0.,1.)
        a=ms(y)
        r=result[name]=dict(N3=float(np.sqrt(np.mean(a))),N1=float(np.sqrt(np.mean(((y-n1)*255)**2))),worse=int((a>v+1e-10).sum()),worst=float(max(np.sqrt(a)-np.sqrt(v))))
        for band,mask in bins.items():r[band]={'pixels':int(mask.sum()),'rms':float(np.mean(((y[mask]-n3[mask])*255)**2)**.5)}
        if name=='hybrid':
            ref=json.loads((here.parent/'bkontrol/band.json').read_text())[s]['0.1875']
            for col in ['N3','N1','worse']:assert abs(r[col]-ref[col])<1e-8
        r['retain']=0. if name=='V3' else 100*(result['V3']['N3']-r['N3'])/(result['V3']['N3']-result['hybrid']['N3'])
        print(s,name,*(round(r[k],5) for k in ['N3','retain','N1','worse']),flush=True)
    return result
def main(data,extra=None):
    results={}
    for s in ('standard','natural','cinematic'):
        t=prep(data,s)
        results[s]=score(t,s,extra)
    return results
if __name__=='__main__':
    out=main(Path(sys.argv[1]))
    Path('picture.json').write_text(json.dumps(out,indent=2,allow_nan=False)+'\n')
