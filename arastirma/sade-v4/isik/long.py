"""Continuous streams: first half prior fixture; second half dark, moving exposure and local chroma."""
from reduced import *
import endurance as e
from quiet import quiet as q
e.q=e.prior.q=q
prior=e.prior.scene
def scene(t,off,dx):
    x,tr,ag,mv,dx=prior(t,off,dx)
    if t>=2048:
        u=t%128
        # Same content at varying exposures. None of these event labels reach the candidate.
        wave=np.sin(.154*(q.C+off)+.09*q.R+t*.0625)
        k=np.clip(.22+.165*wave+.075*np.cos(t*.25),.055,.52)
        if u in (94,95):k=np.where(q.C>q.W//3,.93,k)
        y=x@q.L
        chroma=.27+.23*np.cos(t*.12)
        x=q.sat((y[...,None]+chroma*(x-y[...,None]))*k[...,None])
    return x,tr,ag,mv,dx
def validate(args,y):
    np.testing.assert_allclose(y[1],mix.hybrid(*args),atol=1e-12,rtol=0)
    np.testing.assert_allclose(y[1],y[3],atol=1e-12,rtol=0)
    np.testing.assert_array_equal(y[0],args[2]+args[3])
def run():
    e.N=4096
    e.prior.scene=scene
    e.validate=validate
    e.all_methods=all_y
    data={f'{op}/{phase}':e.stream(op,phase) for op in q.MODELS for phase in (0,1)}
    avg={k:np.mean([v[k]['rms'] for v in data.values()],axis=0).tolist() for k in next(iter(data.values()))}
    for k,v in avg.items():print(k,[round(z,5) for z in v])
    methods=['V3','hybrid','shade','repair','chroma','lean']
    Path('long.json').write_text(json.dumps(dict(length=e.N,methods=methods,mean=avg,results=data),indent=2,allow_nan=False)+'\n')
if __name__=='__main__':run()
