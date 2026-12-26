"""Long run for shared RGB correction and the B witness, with exact reuse of the stream."""
import endurance as t,numpy as np,json
from pathlib import Path
# quiet is already a module from the original continuous probe.
import shared
def modes(args):
    x,A,B,u,s,other,own,tr,age,mv=args
    p=(A-x) if s==0 else other
    d=shared.render(x,p,shared.common)
    orig=np.clip(B+u+d,0.,1.)
    guard=orig
    if s:
        q=B-A
        w=t.m.smooth(.20/255.,2/255.,t.m.peak(q-own))*t.m.smooth(2/255.,8/255.,t.m.peak(q-p))
        guard=np.clip(B+u+d*(1-w[...,None])+t.m.clipc(.28*(q-p))*w[...,None],0.,1.)
    return np.stack([B+u,orig,guard])
def validate(args,y):
    assert np.isfinite(y).all() and abs(y[1:]-y[0]).max()<=2/255.+1e-12
    np.testing.assert_allclose(shared.shared(*args),y[1],atol=1e-14,rtol=0)
    np.testing.assert_allclose(shared.guarded(*args),y[2],atol=1e-14,rtol=0)
if __name__=='__main__':
    t.all_methods=modes;t.validate=validate
    data={f'{op}/{phase}':t.stream(op,phase) for op in t.q.MODELS for phase in (0,1)}
    avg={k:np.mean([v[k]['rms'] for v in data.values()],axis=0).tolist() for k in next(iter(data.values()))}
    baseline=json.loads(Path('endurance.json').read_text())
    for k,v in avg.items():
        np.testing.assert_allclose(v[0],baseline['mean'][k][0],atol=1e-10,rtol=0)
        print(k,[round(x,6) for x in v])
    Path('last.json').write_text(json.dumps(dict(length=t.N,methods=['V3','shared','guarded'],mean=avg,results=data),indent=2,allow_nan=False)+'\n')
