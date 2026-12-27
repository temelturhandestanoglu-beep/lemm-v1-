"""Quantization counterfactuals evaluated only by the observer of the original line battery."""
import sys,runpy
from types import FunctionType
import numpy as np
from summary import D,sha,read,write
import celllines as c

NAMES=['V3','shield','elm','cedar','pine','spruce']
MODES=('raw','half','direct','fp16_rgb8')

def delta(z):
    return np.diff(z[...,[0,2]]-z[...,1:2],axis=0).transpose(0,2,1,3)

def half(z):
    return (z/255.).astype(np.float16).astype(float)*255.

def flags(bits):
    return sum(int(v)<<i for i,v in enumerate(bits))

def signals(data,i,f):
    out=c.signals(data,i,f)
    for code,convert in (('half',half),('direct',np.rint)):
        clean,a,b=[convert(t[:,:,i])for t in data[:3]]
        out[code]=dict(hue=delta(a-b),empty=delta(np.concatenate((a-clean,b-clean),axis=2)))
    return out

def pins(lines):
    assert read('lines_crown')['sha256']==lines.provenance(D/'crownmodel.py')
    return {k:sha(D/k)for k in ('roundpaths.py','test_roundpaths.py','celllines.py','crownsteps.py',
        'evidence/crownsteps.json','evidence/lines_crown.json','crownmodel.py','crownplan.py','rgbprojection.py')}

def describe(rows):
    archive={}
    for ref in c.REFS:
        counts=np.zeros((4,len(NAMES),3),dtype=np.int64)
        bins=np.zeros((len(NAMES),16,16),dtype=np.int64)
        facts=[]
        for key,(_,s,(x,y,at))in rows.items():
            v=np.stack([s[k][ref]for k in MODES])
            w=abs(v).max(-1)
            assert np.isfinite(v).all()
            ok=w[...,0:1]<c.EPS
            up=w>1.+c.EPS
            for j,t in enumerate((np.broadcast_to(ok,w.shape),up,up&ok)):
                counts[:,:,j]+=t.sum((1,2))
            code=np.array([1,2,4,8])[:,None,None,None]
            stable=(ok*code).sum(0)
            event=(up*code).sum(0)
            for i in range(len(NAMES)):
                np.add.at(bins[i],(stable[...,0],event[...,i]),1)
            for t,j in np.argwhere(ok[-1,...,0]&up[-1,...,2:].any(-1)):
                pt=j%len(x)
                facts.append(dict(case=key,kind='hue' if ref=='hue' else ('hot' if j<len(x) else 'cold'),
                    x=int(x[pt]),y=int(y[pt]),frame=int(at[pt]+t-3),age=int(t-3),
                    **{k:v[l,t,j].tolist()for l,k in enumerate(MODES)}))
        archive[ref]=dict(counts=counts.tolist(),bins=bins.tolist(),facts=facts)
    return archive

def verify(doc):
    base=read('crownsteps')
    assert doc['names']==NAMES and doc['cases']==base['cases']
    assert doc['inputs']=={k:sha(D/k)for k in doc['inputs']}
    for ref,item in doc['pairs'].items():
        masks=np.asarray(item['bins'])
        counts=np.asarray(item['counts'])
        assert counts.shape==(4,6,3) and masks.shape==(6,16,16)
        assert np.all(masks>=0)and np.all(masks.sum((1,2))==(18432 if ref=='hue' else 36864))
        for i,k in enumerate(MODES):
            bit=1<<i
            filt=(np.arange(16)&bit)>0
            for j,sub in enumerate((masks[:,filt,:],masks[:,:,filt],masks[:,filt,:][:,:,filt])):
                np.testing.assert_array_equal(sub.sum((1,2)),counts[i,:,j])
            if k in c.CODES:
                assert counts[i,:,2].tolist()==doc['groups']['normal'][k][ref]['new_over1']
        def key(r):return tuple(r[k]for k in ('case','kind','x','y','frame','age'))
        old={key(v):v for v in base['pairs'][ref]}
        assert len(item['facts'])==len({key(v)for v in item['facts']})
        tally=np.zeros_like(masks)
        for event in item['facts']:
            previous=old[key(event)]
            for k,b in [('raw','raw'),('fp16_rgb8','display')]:
                np.testing.assert_array_equal(event[k],[previous[b][base['names'].index(n)]for n in NAMES])
            p=abs(np.array([event[k]for k in MODES])).max(-1)
            a=flags(p[:,0]<c.EPS)
            assert a&8
            for j in range(2,len(NAMES)):tally[j,a,flags(p[:,j]>1.+c.EPS)]+=1
        np.testing.assert_array_equal(tally[2:,8:,8:],masks[2:,8:,8:])
        for i in (2,4):
            t=masks[i]
            for stable,b in [('direct',4),('stored',8)]:
                cohort=(np.arange(16)&b)>0
                values=t[cohort].sum(0)[cohort].sum()
                assert values==counts[MODES.index('fp16_rgb8'if b==8 else stable),i,2]
            print(ref,NAMES[i],counts[:,i,2].tolist(),t[8:,8:].sum(0).tolist(),flush=True)

def run():
    m=runpy.run_path(str(D/'crownmodel.py'))
    def batch(t,lines,*args):
        return {'shield':lines.axis.batch(t)['shield'],**m['batch'](t)}
    env=dict(c.run.__globals__,NAMES=NAMES,batch=batch,sources=pins,signals=signals,describe=describe,check_original=verify)
    return FunctionType(c.run.__code__,env)()

if __name__=='__main__':
    if not __debug__:raise RuntimeError('Assertions required')
    if '--rerun'in sys.argv:write('roundpaths',run())
    else:verify(read('roundpaths'))
