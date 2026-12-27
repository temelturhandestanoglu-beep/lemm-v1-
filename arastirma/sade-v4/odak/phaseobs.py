"""Conditional ambiguity and input mismatch in paired, held-out-of-the-renderer captures."""
import json,sys
from pathlib import Path
import numpy as np
from summary import D,sha,read,write
import phasecapture as p
from wallcontrast import check_files

KEYS=('X','XN','XNI','XNIO','XNIO+cross','XNIO+cross+R')
CROSS=((-1,0),(1,0),(0,-1),(0,1))
REFS=('V3','aspen','plum','variance')


def lower(keys,z):
    # Equality of packed words, not a proxy based on a distance or a hash collision.
    n=len(keys)
    a=np.ascontiguousarray(keys)
    assert n==len(z)and n and a.dtype==np.uint16 and z.shape==(n,3)
    flat=a.view(np.dtype((np.void,a.itemsize*a.shape[1]))).ravel()
    _,inv,count=np.unique(flat,return_inverse=True,return_counts=True)
    inv=inv.reshape(-1)
    first=np.r_[0,count.cumsum()[:-1]]
    z=z.astype(np.int64)
    lo=first+(count-1)//2
    conflicts=np.zeros(len(count),bool)
    maxgap=-1
    l1=sse=0
    real=0.
    witness=None
    for c in range(3):
        y=z[:,c]
        order=np.lexsort((y,inv))
        group=y[order]
        ends=first+count-1
        delta=group[ends]-group[first]
        conflicts|=delta>0
        j=int(delta.argmax())
        if delta[j]>maxgap:
            maxgap=int(delta[j])
            if maxgap:witness=[int(order[first[j]]),int(order[ends[j]])]
        l1+=int(np.abs(y-group[lo][inv]).sum())
        avg=np.add.reduceat(group,first)/count
        real+=float(np.sum((y-avg[inv])**2))
        sse+=int(np.sum((y-np.rint(avg)[inv])**2))
    return dict(n=n,distinct=len(count),singletons=int((count==1).sum()),conflicts=int(conflicts.sum()),
                affected=int(count[conflicts].sum()),mae_sum=l1,sse_real=real,sse_byte=sse,peak=maxgap,pair=witness)


def sources():
    return {**p.sources(),**{k:sha(D/k)for k in ('phaseobs.py','test_phaseobs.py','wallcontrast.py',
             'evidence/surface_orchard.json')}}


def display(values,mask,slot):
    x,n,o,i,r=(values[k][:,mask] for k in p.FIELDS)
    event=values['variance'][:,mask].astype(int)
    assert (x[0]==x[1]).all()
    same=lambda a,b:np.all(a==b,axis=1)
    mov=lambda a:int((~same(*a)).sum())
    wrong=same(i[0],x[0])&~same(i[1],x[1])
    residual=abs(event[0]-event[1])
    rows={}
    for key,idx in (('entered_X',wrong),('same_I',same(*i)),('same_IR',same(*i)&same(*r)),
                    ('same_INO',same(*i)&same(*n)&same(*o)),('same_N',same(*n))):
        rows[key]=dict(n=int(idx.sum()),absolute=int(residual[idx].sum()),
                       changed=int(np.any(residual[idx]!=0,axis=1).sum()))
    return dict(n=int(mask.sum()),slot=slot,inputs=mov(i),response=mov(r),current=mov(n),other=mov(o),
                absolute=int(residual.sum()),changed=mov(event),groups=rows)


def paired(obs,case):
    xyz=p.a.coordinates(case)
    x,y,first=xyz.T
    t=first[None,:]+np.arange(2)[:,None]
    val={k:p.centres(v,xyz)[:,:2] for k,v in obs.items()}
    bits=val['flags'][0,...,0]
    slot=(bits>>5)&1
    assert (slot==t%2).all()
    table=[display(val,(slot==s)&(np.arange(2)[:,None]==age),s)for age in range(2)for s in range(2)]
    key=slot.reshape(-1,1).astype(np.uint16)
    target=val['variance'][1].reshape(-1,3)
    def col(z):return np.ascontiguousarray(z.reshape(-1,3)).view('<u2')
    tests={}
    for name,token in zip(KEYS,('X','N','I','O','cross','R'),strict=True):
        if token=='cross':
            more=[col(obs['X'][0,t,y[None,:]+dy,x[None,:]+dx])for dx,dy in CROSS]
        else:more=[col(val[token][0])]
        key=np.column_stack((key,*more))
        summary=tests[name]=lower(key,target)
        if summary['pair'] is not None:
            u,v=summary['pair']
            assert (key[u]==key[v]).all()and np.any(target[u]!=target[v])
            summary['witness']=[dict(x=int(x[j%len(x)]),y=int(y[j%len(y)]),frame=int(t.ravel()[j]),
                                     target=target[j].tolist())for j in (u,v)]
            summary['words']=key[u].tolist()
    return dict(ages=table,keys=tests)


def run(old,tmp):
    record=json.loads((tmp/'record.json').read_text())
    assert record['sources']==p.sources() and sha(tmp/'surface')==record['host']
    check_files(old,read('surface_orchard')['capture'])
    check_files(tmp,record)
    prior=read('weightstats')
    for k,text in p.laws((old/'plum/v.comp').read_text()).items():
        assert (tmp/k/'v.comp').read_text()==text
    assert (tmp/'surface.cpp').read_text()==p.harness((old/'surface.cpp').read_text())
    out={}
    digests={}
    for net in p.NETS:
        path=tmp/(net+'.bin')
        digests[net]=p.verify_file(path,old/(net+'.bin'),net)
        for case,b in zip(p.CASES,p.blocks(path),strict=True):
            label=net+'/'+case
            row=out[label]=paired(p.decode(b),case)
            scores=prior['records'][label]['scores']
            row['absolute']={n:sum(scores[n]['all']['absolute'][:2])for n in REFS}
            print(label,row['absolute'],[(k,v['conflicts'],v['affected'],v['mae_sum'])for k,v in row['keys'].items()],flush=True)
    return dict(sources=sources(),capture=record,fields=digests,results=out,frames=2304)


def verify(d):
    assert d['sources']==sources()and d['frames']==2*2*12*len(p.NAMES)*len(p.CASES)
    cap=d['capture']
    assert cap['sources']==p.sources()and cap['device']==p.a.DEVICE
    prior=read('weightstats')
    assert tuple(d['results'])==tuple(prior['records'])
    for k,r in d['results'].items():
        net,case=k.split('/',1)
        assert set(d['fields'][net][case])==set(p.FIELDS)|{'flags','variance'}
        assert r['absolute']=={n:sum(prior['records'][k]['scores'][n]['all']['absolute'][:2])for n in REFS}
        assert len(r['ages'])==4 and [a['slot']for a in r['ages']]==[0,1,0,1]
        n=prior['records'][k]['n']
        assert sum(t['absolute']for t in r['ages'])==r['absolute']['variance']
        for age in (0,1):
            bins=r['ages'][2*age:2*age+2]
            assert sum(t['n']for t in bins)==n
            for a in bins:
                g=a['groups']
                assert 0<=g['entered_X']['n']<=a['inputs']<=a['n']
                assert g['same_IR']['n']<=g['same_I']['n']==a['n']-a['inputs']
                assert g['same_INO']['n']<=g['same_N']['n']==a['n']-a['current']
        assert tuple(r['keys'])==KEYS
        m=0
        l2=l1=1.e30
        for v in r['keys'].values():
            assert v['n']==2*n and m<=v['distinct']<=2*n
            assert 0<=v['singletons']<=v['distinct'] and v['conflicts']*2<=v['affected']<=2*n
            assert 0<=v['mae_sum']<=l1 and 0<=v['sse_real']<=v['sse_byte']<=l2
            assert bool(v['conflicts'])==bool(v['peak'])==(v['pair']is not None)
            if v['pair'] is not None:
                a,b=v['witness']
                assert a['frame']%2==b['frame']%2
                assert max(abs(x-y)for x,y in zip(a['target'],b['target'],strict=True))==v['peak']
            m,l1,l2=v['distinct'],v['mae_sum'],v['sse_byte']
    return True


if __name__=='__main__':
    if not __debug__:raise RuntimeError('Assertions required')
    if len(sys.argv)==3:
        data=run(*map(Path,sys.argv[1:]))
        assert verify(data)
        write('phaseobs',data)
    elif len(sys.argv)>1:raise SystemExit('Two captures required')
    assert verify(read('phaseobs'))
