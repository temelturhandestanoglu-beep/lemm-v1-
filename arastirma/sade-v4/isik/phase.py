"""CPU follow-up only. Limit dynamic correction by agreement of two temporal differences."""
from reduced import *
def adaptive(t):
    x,A,B,u,s,other,own,trust,age,mv=t
    f=A-x if not s else B-A
    p,q=(f,other) if not s else (other,f)
    a,n,b,z=mix.parts(p,q)
    base=B+u
    original=parts(x,a,n,b,z)['chroma']
    h=f-own
    g=f-other
    # Same-sign evidence, per channel. Do not boost tiny disagreements.
    c=np.sign(h)*np.minimum(abs(h),np.maximum(0.,np.sign(h)*g))
    near=.25*sum(m.star(c))
    dc=-.125*a+.72*b
    change=smooth(.5/255.,4./255.,m.peak(h))[...,None]
    support=smooth(.5/255.,5./255.,m.peak(c))[...,None]
    # Negative control: the point response without a temporal witness.
    deltas=[original,original+.5*c,original+.625*near,
            original*(1-support)+support*c*.625,
            original*(1-change)+change*m.clipc(dc+.5*near),
            original*(1-change)+change*m.clipc(.5*near),
            original*(1-change)+change*m.clipc(.35*g)]
    out=np.clip(base+m.clipc(np.stack(deltas)),0.,1.)
    assert np.isfinite(out).all() and abs(out-base).max()<2/255.+1e-12
    return out
if __name__=='__main__':
    import light as l
    # Same CPU controls as light.py, same measured trajectories. No g_used/g_new in these experiments.
    from quiet import quiet as ref
    l.q=ref;l.mix=mix
    names=['v3','hybrid','xgate','chroma','center','near','vote','dc','off','distance']
    l.methods=names
    def display(t):
        x,A,B,u,s,other=t[:6]
        p,q=(A-x,other) if not s else (other,B-A)
        a,n,b,z=mix.parts(p,q)
        d=m.clipc(.125*(a+n)+z-b+.1875*b)
        w=smooth(.06,.22,x@l.L)[...,None]
        base=B+u
        return np.stack([base,ref.sat(base+d),ref.sat(base+w*d),*adaptive(t)])
    l.display=display
    data={s:{op:l.series(s,op) for op in l.q.MODELS} for s in l.SCENES}
    hist={s:{f'{op}/{dx}':l.history(s,op,dx) for op in l.q.MODELS for dx in (0.,.375)} for s in l.LEVELS}
    prev=json.loads(Path('light.json').read_text())
    out=dict(methods=names)
    for group,runs in [('mean_series',data),('mean_history',hist)]:
        out[group]={}
        for key,cases in runs.items():
            out[group][key]={}
            for field in next(iter(cases.values())):
                values=np.mean([v[field]['rms'] for v in cases.values()],axis=0)
                np.testing.assert_allclose(values[:4],np.array(prev[group][key][field])[[0,1,2,4]],rtol=0,atol=1e-10)
                out[group][key][field]=values.tolist()
                if field in ('temporal','six'):print(key,field,*[round(z,4) for z in values])
    Path('phase.json').write_text(json.dumps(out,indent=2,allow_nan=False)+'\n')
