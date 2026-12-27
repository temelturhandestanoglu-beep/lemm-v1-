"""Factor the symmetric range restriction out of a CPU measurement. No product changes."""
from pathlib import Path
import hashlib,json
import numpy as np
from summary import D,E,sha,read
from splitprobe import sample,rgb,chroma
from invariantmodel import pic,basis,W

def event(v):
    a=chroma(rgb(v))
    return np.max(abs(a[0]-a[1]),-1)
def run():
    src=read('splitprobe')
    output={'inputs':{p:sha(D/p)for p in ['limiter.py','splitprobe.py','invariantmodel.py','invarianttrain.py',
        'evidence/invariantweights.json','evidence/splitprobe.json','echomodel.py']},'cases':{}}
    rows=sample()
    assert hashlib.sha256(rows.tobytes()).hexdigest()==src['bank']
    bank=rows[[0,3]]
    x,p,q=(bank[:,:,i,:3]for i in range(3))
    np.testing.assert_array_equal(rgb(q[0]),rgb(q[1]))
    ref=pic(x,p,q)
    inputs=basis(x,q)
    for name,w in W.items():
        d=sum(c*f for c,f in zip(w,inputs,strict=True)if c)
        room=np.maximum(np.where(d>0.,1.-q,q)-.6/255.,0.)
        y=np.sign(d)*np.minimum(abs(d),np.minimum(room,14./255.))
        reach=np.minimum(q,1.-q)
        t=q+np.clip(y,-reach,reach)
        np.testing.assert_array_equal(t,ref[name])
        direct=event(q+y)
        full=event(t)
        neg=(abs(y)>reach).any(axis=(0,2))
        np.testing.assert_array_equal(direct[~neg],full[~neg])
        def measure(mask):
            active=mask&neg
            up=mask&(direct<=1)&(full>1)
            down=mask&(direct>1)&(full<=1)
            assert not ((up|down)&~active).any()
            a=dict(n=int(mask.sum()),clamped=int(active.sum()),without=int((mask&(direct>1)).sum()),
                   with_reach=int((mask&(full>1)).sum()),added=int(up.sum()),removed=int(down.sum()),
                   remaining_without_clamp=int((mask&~neg&(full>1)).sum()),
                   peak_before=int(direct[mask].max()),peak_after=int(full[mask].max()))
            assert a['without']+a['added']-a['removed']==a['with_reach']
            return a
        j=src['results'][name]['same_code']['row']
        sample_v=src['results'][name]['same_code']['worst']
        assert rgb(t[:,j]).tolist()==sample_v['out']
        record=dict(all=measure(np.ones(len(full),bool)),low=measure(np.arange(len(full))<len(full)//2),
                    gpu_count=src['results'][name]['same_code']['new'],
                    example=dict(index=j,q=(q[:,j]*255.).tolist(),raw_extra=(d[:,j]*255.).tolist(),
                         direct=rgb(q[:,j]+y[:,j]).tolist(),limited=rgb(t[:,j]).tolist()))
        output['cases'][name]=record
    return output
if __name__=='__main__':
    if not __debug__:raise RuntimeError('Assertions required')
    result=run()
    for n,r in result['cases'].items():print(n,r['all'],r['gpu_count'])
    print(result['cases']['netgain']['example'])
    (E/'limiter.json').write_text(json.dumps(result,indent=1,allow_nan=False)+'\n')
