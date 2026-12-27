"""Development-only stress test of the continuous P bound and final RGB8 response."""
import sys
import numpy as np
import arborfit as a
from summary import D,read,sha,write
from nullprobe import v3,measure,tally,bank
from rgbprojection import protect

def predict(x,p,q,law,weights,design=None):
    if design is None:design=matrix(x,p,q)
    w=np.array(weights)
    chroma=a.features(x,p,q,law)
    grey=(design@w[:,:16].T)[...,None]
    raw=grey+np.einsum('nck,jk->njc',chroma,w[:,16:])
    return q[:,None]+protect(q[:,None],raw)

def matrix(x,p,q):
    s=a.gf.scalar(x,p,q)
    return np.column_stack([s[k]for k in a.gf.c.groveplan.ACTIVE])

def run():
    fit=read('arborfit')
    a.verify(fit)
    choices=[(f'{law}/{key}',law,t[-1]['weights'])for law,d in fit['experiments'].items()
            for key,t in d['trials'].items()if t[-1]['passed']]
    def evaluate(pts):
        x,p,q=pts[:,:,1,1].transpose(1,0,2)
        m=matrix(x,p,q)
        out=np.concatenate([predict(x,p,q,k,[w for name,l,w in choices if l==k],m)
                           for k in a.MODES if any(l==k for _,l,_ in choices)],axis=1)
        return v3(pts),out
    pts=bank.samples()
    assert bank.digest(pts)==bank.PIN
    first,base=evaluate(pts/1020.)
    dark=np.tile(((pts[:,0,1,1]/1020.)@[.25,.5,.25])<=.105,6)
    data={}
    for label,moves in zip(bank.CASES,bank.MOVES,strict=True):
        samples=[]
        for step in moves:
            u=pts.copy()
            u[:,1:,1,1]+=step
            y,z=evaluate(u/1020.)
            samples.append(measure(first,y,base,z))
        rows=tally(samples,dark)
        all_raw=np.concatenate([item[2] for item in samples])
        data[label]=dict(rows=rows,maximum=all_raw.max(0).tolist(),n=len(all_raw))
    return dict(inputs={p:sha(D/p)for p in ('arborstep.py','test_arborstep.py','arborfit.py','evidence/arborfit.json',
            'test_nullprobe.py','nullprobe.py','../koruma/quiet/quiet.py','rgbprojection.py','evidence/gladeprobe.json')},
            choices=[dict(key=label,beta=w[-1],upper=4.*abs(w[-1])/np.sqrt(3.))for label,l,w in choices],data=data)

def verify(doc):
    assert doc==run()
    prior=read('gladeprobe')['ordinary']['results']
    for k,d in doc['data'].items():
        assert d['n']==6*bank.N
        for label,t in d['rows'].items():
            base=prior[k]['100']['0'][label]
            for f in ('n','stable','rgb_stable'):assert t[f]==base[f]
            if k=='P':assert not any(t['raw_over'])and t['rounding_required']==t['new']
    for j,x in enumerate(doc['choices']):
        assert doc['data']['P']['maximum'][j]<=x['upper']+1.e-10<1.

if __name__=='__main__':
    if not __debug__:raise RuntimeError('Assertions required')
    d=run()if '--rerun'in sys.argv else read('arborstep')
    verify(d)
    if '--rerun'in sys.argv:write('arborstep',d)
    for j,r in enumerate(d['choices']):
        print(r['key'],r['beta'],round(d['data']['P']['maximum'][j],6),*[v['rows']['all']['new'][j]for v in d['data'].values()])
