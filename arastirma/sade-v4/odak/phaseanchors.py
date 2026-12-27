"""Test whether settled sample pairs at existing shader addresses would have identified both increments."""
import sys
from pathlib import Path
import numpy as np
from summary import D,sha,read,write
import phasecapture as p

PLACES=np.array([(-4,-4),(4,-4),(-4,4),(4,4),(9,0),(-9,0),(0,9),(0,-9)])
def same(a,b):return (a==b).all(-1)
def match(x,n,cols,now,other,valid):
    keep=valid&same(x[:,None],cols)
    both=keep&same(n[:,None],now)
    swapped=keep&same(n[:,None],other)
    idx=keep.argmax(1)
    def eq(z):return same(z,z[np.arange(len(z)),idx][:,None])
    agree=(~keep|(eq(now)&eq(other))).all(1)
    return dict(source=keep,both=both,swapped=swapped,consensus=keep&agree[:,None])

def cohort(obs,xyz,step,slot):
    x,y,t=xyz.T
    t=t+step
    mask=t%2==slot
    x,y,t=x[mask],y[mask],t[mask]
    get=lambda k:obs[k][:,t,y,x]
    f=get('flags')[0,:,0]
    gate=(f&13)==5
    e=np.abs(np.subtract(*get('variance'),dtype=np.int16)).sum(-1)
    X,N,O=map(get,('X','N','O'))
    rows=dict(n=len(x),early=int(gate.sum()),total=int(e.sum()),error=int(e[gate].sum()))
    if not len(x):return rows
    j,i=(np.stack((x,y),1)[:,None,:]+PLACES).clip([0,0],[383,215]).transpose(2,0,1)
    take=lambda k:obs[k][0,t[:,None],i,j]
    flags=take('flags')
    ok=((flags[...,0]&192)==192)&(flags[...,2]==0)
    xn,nn,on=map(take,('X','N','O'))
    def cross(x0,y0):
        return np.concatenate([obs['X'][0,t[:,None],np.clip(y0+dy,0,215),np.clip(x0+dx,0,383)]
                               for dx,dy in ((1,0),(-1,0),(0,1),(0,-1))],-1)
    sets=match(X[0],N[0],xn,nn,on,ok)
    sets['stencil']=sets['source']&same(cross(x[:,None],y[:,None]),cross(j,i))
    clean=same(N[1,None].transpose(1,0,2),nn)&same(O[1,:,None],on)
    tests={}
    for label,z in sets.items():
        g=gate&z.any(1)
        first=g&clean[np.arange(len(x)),z.argmax(1)]
        anyok=g&(z&clean).any(1)
        tests[label]=dict(count=int(g.sum()),first=int(first.sum()),any=int(anyok.sum()),
                          covered=int(e[g].sum()),correct=int(e[first].sum()))
    for label,mask in [('centre',same(*N)&same(*O)),('trusted',(f&64)!=0)]:
        tests[label]=dict(count=int((gate&mask).sum()),covered=int(e[gate&mask].sum()))
    return dict(**rows,tests=tests)

def sources():return {f:sha(D/f) for f in ('phaseanchors.py','test_phaseanchors.py','evidence/phaseobs.json')}
def run(path):
    cap=read('phaseobs')['capture']
    out={}
    for net in p.NETS:
        fn=path/(net+'.bin')
        assert sha(fn)==cap['files'][net]['trace']
        for case,b in zip(p.CASES,p.blocks(fn),strict=True):
            obs=p.decode(b)
            xyz=p.a.coordinates(case)
            rows=out[net+'/'+case]=[cohort(obs,xyz,k,s) for k in (0,1) for s in (0,1)]
            print(net,case,[(a['error'],[(x['covered'],x.get('correct')) for x in a['tests'].values()])for a in rows if a['n']],flush=True)
    return dict(sources=sources(),results=out)
def verify(doc):
    assert doc['sources']==sources()
    ref=read('phaseobs')['results']
    assert tuple(doc['results'])==tuple(ref)
    for k,rows in doc['results'].items():
        for v,t in zip(rows,ref[k]['ages'],strict=True):
            assert v['n']==t['n']>=v['early'] and v['total']==t['absolute']>=v['error']
            if not v['n']:continue
            groups=v['tests']
            for name,q in groups.items():
                assert 0<=q['count']<=v['early'] and 0<=q['covered']<=v['error']
                if name in ('centre','trusted'):continue
                assert q['count']<=groups['source']['count']
                assert 0<=q['first']<=q['any']<=q['count'] and 0<=q['correct']<=q['covered']
                if name=='consensus':assert q['first']==q['any']
    return True
if __name__=='__main__':
    if not __debug__:raise RuntimeError('Assertions required')
    if len(sys.argv)==2:
        doc=run(Path(sys.argv[1]))
        assert verify(doc)
        write('phaseanchors',doc)
    assert verify(read('phaseanchors'))
