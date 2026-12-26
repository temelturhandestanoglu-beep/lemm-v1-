"""Repeat the long challenge with the A-recovery controls. No changes to scene generators."""
from pathlib import Path
import endurance as test, numpy as np,json
import witness
def modes(args):
    x,A,B,u=args[:4]
    data=[B+u]
    for n in test.METHODS[1:]:data.append(getattr(witness,n)(*args))
    return np.stack(data)
def valid(args,y):
    assert np.isfinite(y).all() and np.max(abs(y[1:]-y[0]))<=2/255.+1e-12
    if args[4]==0:
        for j in [3,4]:np.testing.assert_array_equal(y[j],y[1])
        for j in [5,6]:np.testing.assert_array_equal(y[j],y[2])
if __name__=='__main__':
    prev=json.loads(Path('endurance.json').read_text())
    test.METHODS=['V3','ac','hybrid','corrected','reduced','tuned','muted']
    test.all_methods=modes;test.validate=valid
    data={f'{op}/{phase}':test.stream(op,phase) for op in test.q.MODELS for phase in (0,1)}
    avg={k:np.mean([v[k]['rms'] for v in data.values()],axis=0).tolist() for k in next(iter(data.values()))}
    for k,v in avg.items():
        np.testing.assert_allclose(v[:3],np.array(prev['mean'][k])[[0,6,7]],atol=1e-10,rtol=0)
        print(k,[round(x,5) for x in v],flush=True)
    Path('later.json').write_text(json.dumps(dict(length=test.N,methods=test.METHODS,mean=avg,results=data),indent=2,allow_nan=False)+'\n')
