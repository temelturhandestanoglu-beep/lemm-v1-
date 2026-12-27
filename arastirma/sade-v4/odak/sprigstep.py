"""Track violations across the RGB box and both precision changes for all three moves."""
import numpy as np
import sys
import sprigfit as s
from summary import D,sha,read,write
from arborstep import matrix,bank,v3,protect
from nullprobe import quant,delta

def outputs(x,p,q,m,mode,w):
    d=(m@w[:,:16].T)[...,None]+np.einsum('nck,jk->njc',s.features(x,p,mode),w[:,16:])
    y=q[:,None]+protect(q[:,None],d)
    return q[:,None]+d,y,y.astype(np.float16).astype(float),quant(y)/255.

def compare(a,b,select):
    return np.stack([delta(x[select],y[select])*255. for x,y in zip(a,b,strict=True)],-1)

def run():
    data=read('sprigfit')
    s.verify(data)
    models={k:{name:v[-1]['weights']for name,v in r['trials'].items()if v[-1]['passed']}
            for k,r in data['experiments'].items()}
    choices=[f'{k}/{name}'for k,z in models.items() for name in z]
    def evaluate(pts):
        x,p,q=pts[:,:,1,1].transpose(1,0,2)
        m=matrix(x,p,q)
        out=[outputs(x,p,q,m,k,np.array(list(v.values())))for k,v in models.items() if v]
        return quant(v3(pts)),[np.concatenate(row,1)for row in zip(*out,strict=True)]
    patches=bank.samples()
    assert bank.digest(patches)==bank.PIN
    first,base=evaluate(patches/1020.)
    results={}
    for tag,moves in zip(bank.CASES,bank.MOVES,strict=True):
        parts=[]
        for step in moves:
            u=patches.copy()
            u[:,1:,1,1]+=step
            y,z=evaluate(u/1020.)
            mask=delta(first,y)==0
            parts.append(compare(base,z,mask))
            assert np.all(delta(base[0],z[0])*255.<=1.+1.e-10)
        rows=np.concatenate(parts)
        bad=rows>1.+1.e-10
        results[tag]=dict(n=len(rows),over=bad.sum(0).tolist(),peak=rows.max(0).tolist(),
                          with_event=(bad&bad[:,:,-1:]).sum(0).tolist())
    return dict(inputs={p:sha(D/p)for p in ('sprigstep.py','test_sprigstep.py','sprigfit.py','evidence/sprigfit.json',
        'arborstep.py','test_nullprobe.py','nullprobe.py','../koruma/quiet/quiet.py','rgbprojection.py','evidence/gladeprobe.json')},
        choices=choices,results=results)

def verify(doc):
    assert doc==run()
    prior=read('gladeprobe')['ordinary']['results']
    for k,r in doc['results'].items():
        assert r['n']==prior[k]['100']['0']['all']['stable']
        assert not np.any(np.array(r['over'])[:,0])

if __name__=='__main__':
    if not __debug__:raise RuntimeError('Assertions required')
    doc=run()if '--rerun'in sys.argv else read('sprigstep')
    verify(doc)
    if '--rerun'in sys.argv:write('sprigstep',doc)
    for i,n in enumerate(doc['choices']):
        print(n,*[z['over'][i]for z in doc['results'].values()])
