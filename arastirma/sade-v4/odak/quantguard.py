"""Can an unchanged chromatic direction bound a one-code transition after FP16 storage?"""
import sys
import numpy as np
from summary import D,sha,read,write
import supportmodel as model
import rgbprojection as rgb
import nullprobe as ref

NAMES=('mica','bin','direction','both')
def ideal(x):
    # Fractional comparison avoids moving nextafter(0.5,0) across the boundary.
    k=np.floor(x)
    return k+((x-k)>=.5)

def guard(z,lower,upper):
    code=ideal(z)
    return np.clip(np.clip(z,code-.4375,code+.4375),lower,upper)

def evaluate(a,slot):
    x,p,q=a[:, :,1,1].transpose(1,0,2)
    return observe(x,p,q,slot,.5)

def observe(x,p,q,slot,gap):
    y=model.pic(x,p,q,slot=slot,age=0.,gap=gap,usable=False)['mica']
    # Keep the full X,Q colour response, taking only the common component
    # of the requested motion from the reconstructed pair. Test both stages.
    d=model.centre(x,p,q)
    shared=(y-q-d).mean(-1,keepdims=True)
    v=q+rgb.protect(q,d+shared)
    lo,hi=((q+k)*255. for k in rgb.bounds(q))
    def pack(t):
        z=t*255.
        assert np.all((lo-1.e-10<=z)&(z<=hi+1.e-10))
        out=guard(z,lo,hi)
        assert abs(out-z).max()<.062500001
        return out/255.
    return np.stack((y,pack(y),v,pack(v)),axis=1)

def sources():
    return {**ref.sources(),**{f:sha(D/f)for f in ('quantguard.py','supportmodel.py','supportplan.py',
        'evidence/supportfit.json','rgbprojection.py','evidence/supportprobe.json')}}

def run():
    bank=ref.bank
    patches=bank.samples()
    assert bank.digest(patches)==bank.PIN
    patches=patches.astype(float)/1020.
    first=ref.v3(patches)
    base=[evaluate(patches,s)for s in range(2)]
    dark=np.tile(patches[:,0,1,1]@[.25,.5,.25]<=.105,6)
    old=read('supportprobe')
    before=old['ordinary']['results']
    j=old['names'].index('mica')
    result={}
    for name,moves in zip(bank.CASES,bank.MOVES,strict=True):
        chunks=[[],[]]
        invalid=np.zeros((2,2),dtype=np.int64)
        steps=np.zeros((2,4),dtype=np.int64)
        for move in moves:
            a=patches.copy()
            a[:,1:,1,1]=(patches[:,1:,1,1]*1020.+move)/1020.
            second=ref.v3(a)
            for s in (0,1):
                v=evaluate(a,s)
                measured=ref.measure(first,second,base[s],v)
                chunks[s].append(measured)
                steps[s]+=(measured[3]>1).sum(0)
                invalid[s]+=(ref.quant(v[:,1::2])!=ideal(v[:,::2]*255.)).sum((0,2))
        out=result[name]={}
        for s in (0,1):
            stat=ref.tally(chunks[s],dark)
            for zone,row in stat.items():
                prev=before[name]['50'][str(s)][zone]
                for k,val in row.items():
                    if isinstance(val,list):assert val[0]==prev[k][j],(k,val[0],prev[k][j])
                    else:assert val==prev[k]
            out[str(s)]=dict(stat=stat,any_step=steps[s].tolist(),blocked=invalid[s].tolist())
            if name=='P':assert stat['all']['raw_peak'][2]<1.e-10
    return dict(inputs=sources(),names=list(NAMES),seed=bank.SEED,centres=bank.N,
                trust=.5,strength=3.,results=result)

if __name__=='__main__':
    if not __debug__:raise RuntimeError('Assertions required')
    doc=run()
    if '--record' in sys.argv:write('quantguard',doc)
    else:assert doc==read('quantguard')
    for tag,slots in doc['results'].items():
        for s,v in slots.items():print(tag,s,v['stat']['all']['new'],v['any_step'],v['blocked'])
