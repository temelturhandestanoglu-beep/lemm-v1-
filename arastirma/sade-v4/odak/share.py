"""17. seri. Ara değerlerde pay korumayı doğrudan ölç. Sadece eğitim fazı."""
from pathlib import Path
import sys
import numpy as np
from summary import D,read,write,sha
import gapfit
STYLES=gapfit.STYLES
LEVELS=(0.,.125,.25,.5,.75,.875,1.)
NAMES=('unchanged','repeat','repair')

def fake(x,a,b,slot,g):
    # An ideal history H. Only the missing fraction is replaced by 0.6 times the fresh measurement.
    p=np.clip(x+((1.-g)*a+(.6*g)*b if slot else a),0.,1.)
    q=np.clip(p+(b if slot else (1.-g)*b+(.6*g)*a),0.,1.)
    return p,q

def repeat(x,p,q,slot,g):
    f=q-p if slot else p-x
    first=np.clip(x+f,0.,1.)
    return (1.-g)*p+g*first,(1.-g)*q+g*np.clip(first+f,0.,1.)

def repair(x,p,q,slot,g):
    if slot:
        raw=(.4*g)*(q-p)
        d=np.clip(raw,np.maximum(-p,-q),np.minimum(1.-p,1.-q))
        return p+d,q+d
    return p,np.clip(q+(.4*g)*(p-x),0.,1.)

def sources():
    return {f:sha(D/f)for f in ('share.py','test_share.py','gapfit.py','../koruma/pins.json',
             'spectrummodel.py','../bagimsiz/make.py','../../../third_party/mochizuki/windows/shaders/renodx-fast/il.comp')}

def measure(x,p,q,slot,g):
    damaged=fake(x,p-x,q-p,slot,g)
    f=damaged[1]-damaged[0] if slot else damaged[0]-x
    methods=(damaged,repeat(x,*damaged,slot,g),repair(x,*damaged,slot,g))
    data={}
    for name,(u,v)in zip(NAMES,methods,strict=True):
        observed=v-u if slot else u-x
        change=255.*abs(observed-f)
        a,b=255.*(u-p),255.*(v-q)
        chroma=b[:,(0,2)]-b[:,1:2]
        def tile(z):return np.mean(z.reshape(32,-1)**2,axis=1).tolist()
        assert u.min()>=0 and v.min()>=0 and u.max()<=1 and v.max()<=1
        if name=='repair':assert change.max()<1.e-10
        data[name]=dict(p=tile(a),q=tile(b),colour=tile(chroma),changed=int((change>1.e-10).sum()),
                        peak=float(abs(b).max()),max_change=float(change.max()))
    return data

def pool(by):
    result={}
    for s in ('0','1'):
        slot=result[s]={}
        for g in map(str,LEVELS):
            joined=slot[g]={}
            for n in NAMES:
                records=[by[t][s][g][n] for t in STYLES]
                out=joined[n]={}
                for k in ('p','q','colour'):
                    z=np.array([v[k] for v in records])
                    assert z.shape==(3,32) and np.isfinite(z).all() and z.min()>=0.
                    comp=np.array([by[t][s][g]['repeat'][k]for t in STYLES])
                    out[k]=dict(rms=float(np.sqrt(z.mean())),worst=float(np.sqrt(z.max())),
                                better=int((z<comp-1.e-10).sum()),worse=int((z>comp+1.e-10).sum()))
                out['changed']=sum(r['changed']for r in records)
                for k in ('peak','max_change'):out[k]=max(r[k]for r in records)
                if n!='repeat':assert out['changed']==0 and out['max_change']<1.e-10
                if g=='0.0':assert out['q']['rms']<1.e-10 and out['p']['rms']<1.e-10
    return result

def run(folder):
    by={}
    for s in STYLES:
        x,p,q=gapfit.read(folder,s)
        assert len(x)==32*108**2
        by[s]={str(slot):{str(g):measure(x,p,q,slot,g)for g in LEVELS} for slot in (0,1)}
    return dict(inputs=sources(),phase=0,tiles=96,styles=list(STYLES),levels=list(LEVELS),
                pixels=96*108**2,by_style=by,total=pool(by))

def check(doc):
    assert doc['inputs']==sources() and doc['phase']==0 and doc['tiles']==96
    assert doc['pixels']==96*108**2 and doc['styles']==list(STYLES) and doc['levels']==list(LEVELS)
    assert doc['total']==pool(doc['by_style'])
    for s,slot in doc['total'].items():
        for g,a in slot.items():
            print(s,g,*[round(r['q']['rms'],5)for r in a.values()],a['repeat']['changed'],
                  a['repair']['q']['better'],a['repair']['q']['worse'])

if __name__=='__main__':
    if not __debug__:raise RuntimeError('Assertions required')
    if len(sys.argv)==2:
        doc=run(Path(sys.argv[1]))
        check(doc)
        write('share',doc)
    else:check(read('share'))
