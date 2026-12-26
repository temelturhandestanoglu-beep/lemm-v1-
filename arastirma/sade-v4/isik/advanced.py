"""Re-use the CPU streams. Full support, no acquisition or wall reconstruction."""
from reduced import *
import long as l
import light
q=l.q
NAMES=['v3','hybrid','xgate','weave','agree','resolve']
def display(t):
    x,A,B,u,s,other,own,trust,age,mv=t
    f=B-A if s else A-x
    p,q=(other,f) if s else (f,other)
    a,n,b,z=mix.parts(p,q)
    base=B+u
    l=(x@np.array([.25,.5,.25]))[...,None]
    k=smooth(.12,.24,l)
    h=.25*sum(m.star(x))
    sharp=np.max(abs(x-h),-1,keepdims=True)
    sat=np.ptp(x,-1,keepdims=True)
    detail=smooth(2./255.,10./255.,np.maximum(2.*sharp,sat))
    w=k+(1-k)*detail
    dark=.10*a+.48*b+1.4*(z-b)+.25*(n-a)
    normal=.25*a+.1875*b+(z-b)+.125*(n-a)
    strong=-.125*a+.72*b+1.5*(z-b)
    weave=dark+k*(normal-dark)
    same=f-own
    dy=f-other
    agree=np.sign(same)*np.clip(np.sign(same)*dy,0.,abs(same))
    shift=smooth(1/255.,5/255.,m.peak(same))[...,None]
    resolve=dark+k*(strong-dark)+.5*shift*agree
    hybrid=m.clipc(.125*(n+a)+z-b+.1875*b)
    extras=np.stack([hybrid,smooth(.06,.22,l)*hybrid,w*m.clipc(weave),w*m.clipc(weave+.5*agree),w*m.clipc(resolve)])
    y=np.concatenate([base[None],np.clip(base+extras,0.,1.)])
    assert np.all(np.isfinite(y)) and abs(y[1:]-y[0]).max()<=2/255.+1e-11
    return y
def check(t,y):
    np.testing.assert_allclose(y[1],mix.hybrid(*t),atol=1e-12,rtol=0)
    np.testing.assert_array_equal(y[0],t[2]+t[3])
def main():
    light.q=q; light.mix=mix; light.methods=NAMES; light.display=display
    train={s:{op:light.series(s,op) for op in q.MODELS} for s in light.SCENES}
    hist={s:{f'{op}/{dx}':light.history(s,op,dx) for op in q.MODELS for dx in (0.,.375)} for s in light.LEVELS}
    out={'methods':NAMES}
    control=json.loads(Path('light.json').read_text())
    for label,records in [('mean_series',train),('mean_history',hist)]:
        means=out[label]={}
        for scene,scores in records.items():
            means[scene]={}
            for k in next(iter(scores.values())):
                a=np.mean([v[k]['rms'] for v in scores.values()],axis=0)
                np.testing.assert_allclose(a[:3],control[label][scene][k][:3],atol=1e-11,rtol=0)
                means[scene][k]=a.tolist()
                if k in ('temporal','six'):print(scene,k,np.round(a,5),flush=True)
    for scene in ('dark','middle','lit','pan1'):
        # pan1 uses edge padding. Centre-only temporal correction cannot import
        # the displaced border into the measurement area.
        assert max(out['mean_series'][scene]['temporal'])<1e-9
    out['full']={'series':train,'history':hist}
    Path('advance.json').write_text(json.dumps(out,allow_nan=False)+'\n')
    e=l.e
    e.N=4096
    e.prior.scene=l.scene
    e.validate=check
    e.all_methods=display
    data={f'{op}/{phase}':e.stream(op,phase) for op in q.MODELS for phase in (0,1)}
    avg={k:np.mean([v[k]['rms'] for v in data.values()],axis=0).tolist() for k in next(iter(data.values()))}
    prior=json.loads(Path('long.json').read_text())
    for k,v in avg.items():
        np.testing.assert_allclose(v[:2],prior['mean'][k][:2],atol=1e-11,rtol=0)
        print(k,np.round(v,5))
    Path('advance-long.json').write_text(json.dumps(dict(length=e.N,methods=NAMES,mean=avg,results=data),indent=2,allow_nan=False)+'\n')
if __name__=='__main__':main()
