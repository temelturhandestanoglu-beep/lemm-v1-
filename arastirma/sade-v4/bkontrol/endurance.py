"""Paired, continuous movement and read faults in all six methods. No production state is written."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'koruma/quiet'))
import quiet as q,longtest as prior
import methods as m,mix
import numpy as np,json
N=2048
METHODS=['V3','raw','blend','spatial','balanced','anchor','ac','hybrid']
def all_methods(args):
    x,a,b,u,s,other,own,tr,age,mv=args
    fresh=a-x if not s else b-a
    p,q2=(fresh,other) if not s else (other,fresh)
    ap,n,bq,nb=mix.parts(p,q2)
    r=q2-.8*p;d=r-.25*sum(m.star(r))
    support=1.-m.smooth(6/255.,18/255.,m.peak(p-.25*sum(m.star(p))))
    local=m.smooth(3/255.,9/255.,m.peak(d))*support
    full=m.smooth(6/255.,12/255.,m.peak(r))
    e=fresh-own;mag=m.peak(e)
    v=m.smooth(1./255,5./255,m.largest(mag))[...,None]
    sgn=np.sign(u)
    raw=m.clipc(.84*sgn*np.clip(sgn*nb,0,1.5*np.abs(u))-.46*u)
    blend=raw*(1-v)+m.clipc(.38*u)*v
    w=local[...,None];fix=m.clipc(-.35*d)
    spatial=(1-w)*blend+w*fix
    adj=m.clipc(blend+(.25 if s else .50)*(1.-m.smooth(2/255.,6/255.,mag))[...,None]*e)
    w=np.maximum(full,local)[...,None]
    guarded=(1-w)*adj+w*((1-full[...,None])*fix+full[...,None]*m.clipc(-.22*r))
    anchor=.25*(ap+np.sign(ap)*np.clip(np.sign(ap)*n,0,1.5*abs(ap)))
    ac=.375*n+.125*ap+nb-bq
    hybrid=.125*(n+ap)+nb-bq+.1875*bq
    extra=m.clipc(np.stack((raw,blend,spatial,guarded,anchor,ac,hybrid)))
    out=np.concatenate(((b+u)[None],q.sat(b+u+extra)))
    assert np.isfinite(out).all() and abs(out[1:]-out[0]).max()<=2/255+1e-12
    return out
def validate(args,y):
    for j,fn in enumerate([m.raw,m.blend,m.spatial,m.balanced,mix.anchor,mix.ac,mix.hybrid],1):
        np.testing.assert_allclose(y[j],fn(*args),atol=2e-14,rtol=0)
def stream(op,phase):
    last=None;off=0.;series={};stats={};peaks={};nchecks=0
    core=(q.C>18)&(q.C<q.W-19)&(q.R>4)&(q.R<q.H-5)
    area=core&(q.C>=29)&(q.C<55)
    halo=core&((q.C==28)|(q.C==55))
    def rms(key,e):
        err=255*e
        stats.setdefault(key,[]).append(np.mean(err*err,axis=(1,2)))
        peaks.setdefault(key,[]).append(abs(err).max((1,2)))
    for t in range(N):
        block=t//128;u=t%128
        speed=(.125,.375,.5,.625,.75,1.,.875,.25)[block%8]
        dx=(1 if 16<=u<29 else -1 if 40<=u<53 else 0)*speed
        off+=dx
        source=prior.scene(t,off,dx)
        x=source[0];a=q.model(x,op);b=q.model(a,op);goal=q.model(b,op)
        args,last=q.observed((*source,a,b,goal),t,phase,op,'long',last)
        check=(t%211==0 or t in (68,69,84,85))
        if 68<=u<=73 or 82<=u<=87:
            z=all_methods(args)
            x,A,B,bump,s,other,own,tr,age,mv=args
            def corrupt(tensor):return np.where(area[...,None],q.shift(tensor,5),tensor)
            hit='B' if u<80 else 'A'
            if (hit=='B' and s==0) or (hit=='A' and s==1):
                other=corrupt(other)
                if s==0:B=q.sat(A+other)
                else:A=q.sat(x+other);B=q.model(A,op)
            else:own=corrupt(own)
            args=(x,A,B,q.boost(x,A,B),s,other,own,tr,age,mv)
        else:hit=''
        y=all_methods(args)
        if check:validate(args,y);nchecks+=1
        if hit:
            rms(hit+'_affected',(y-z)[:,area])
            rms(hit+'_halo',(y-z)[:,halo])
            # When B is fresh the read of the old B is a witness only and must not affect V3.
            if (hit=='B' and s==1) or (hit=='A' and s==0):np.testing.assert_array_equal(y[0],z[0])
        err=y-goal
        if t>=3:
            d=err-(np.array([q.shift(v,dx) for v in prev]) if dx else prev)
            event=('moving' if dx else 'brake' if u in (29,30,53,54) else 'stale_B' if 68<=u<=75 else 'stale_A' if 82<=u<=89 else 'flash' if 94<=u<=99 else 'rest')
            rms(event,d[:,core])
        prev=err
    assert sum(len(v) for k,v in stats.items() if k not in ('A_affected','B_affected','A_halo','B_halo'))==N-3
    result={k:dict(n=len(v),rms=np.sqrt(np.mean(v,0)).tolist(),max_frame=np.sqrt(np.max(v,0)).tolist(),peak=np.max(peaks[k],0).tolist()) for k,v in stats.items()}
    print(op,phase,nchecks,'validated',flush=True);return result
if __name__=='__main__':
    data={f'{op}/{phase}':stream(op,phase) for op in q.MODELS for phase in (0,1)}
    avg={k:np.mean([v[k]['rms'] for v in data.values()],axis=0).tolist() for k in next(iter(data.values()))}
    for k,v in avg.items():print(k,[round(z,4) for z in v])
    Path('endurance.json').write_text(json.dumps(dict(length=N,methods=METHODS,mean=avg,results=data),indent=2,allow_nan=False)+'\n')
