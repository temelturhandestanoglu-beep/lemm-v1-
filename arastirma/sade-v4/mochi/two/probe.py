"""A synthetic, deterministic test of 2.00 display arithmetic. No model assets or traces."""
import argparse
import hashlib
import json
import numpy as np
from two import HERE, PLAN, require, sha

N, T = 512, 8
CASES = ('still', 'ramp', 'flash', 'uncover', 'invalid', 'alias', 'unseen', 'tainted')
METHODS = ('hold', 'rota', 'aralik')
F = np.float32


def norm2(a):
    return ((a[...,0]**2 + a[...,1]**2) + a[...,2]**2)


def half(x):
    return x.astype(np.float16).astype(F)


def codes(x):
    return np.rint(half(x).astype(np.float64)*255.)


def estimate(method, x, fresh, own, other, trust, mv):
    """[centres,9,RGB], normalized. Fabricated addresses lie at (16.5,16.5) in 32²."""
    require(method in METHODS, 'method')
    n = half(fresh)
    t = half(np.clip(trust,0,1))
    xy = F(16.5) + mv
    ok = (np.isfinite(mv) & (abs(mv)<=64) & (xy>=0) & (xy<32)).all(-1)
    t[:,0] = np.where(ok,t[:,0],F(0))
    active = (t>0)
    # Inactive history must not affect even a later reduction.
    o = np.where(active[...,None], own, F(0))
    g = np.where(active[...,None], other, F(0))
    delta = n-o
    sigma = F(3/255**2) + norm2(n)*F(1/16)
    c = t*t*(sigma/(sigma+norm2(delta)))
    h = g if method!='aralik' else g+F(.5)*delta
    pred = fresh[:,0]
    if method=='hold':
        return np.where(active[:,0,None],g[:,0],pred)
    if method=='aralik':
        residual = h-n
        mass = np.ones((len(n),1),F)
        total = np.zeros_like(pred)
        spread = F(3/255**2)+norm2(n[:,0])
        dx = F(255/8)*(x-x[:,:1])
        dn = F(255/4)*(n-n[:,:1])
        s = F(1)+norm2(dx)+norm2(dn)
        w = (c/(s*s))*(spread[:,None]/(spread[:,None]+norm2(residual)))
        for j in range(1,9):
            mass += w[:,j,None]
            total += w[:,j,None]*residual[:,j]
        pred = pred+total/mass
    a = c[:,0,None]
    return np.where(a==1,h[:,0],a*h[:,0]+(1-a)*pred)


def compose(x, f, g, slot):
    # Standard grade, both intensities 1.0. The shader clamps once at Answer.
    a,b = (f,g) if slot==0 else (g,f)
    return np.clip((x+a)+b,0,1)


def geometry():
    r = np.random.default_rng(20270220)
    pair = np.arange(N)//2
    x = r.integers(10,37,(N//2,1,3))[pair]
    x += np.where(pair%4==2,87,np.where(pair%4==3,201,0))[:,None,None]
    x = np.broadcast_to(x,(N,9,3)).copy()
    # Each odd centre is the coloured line adjacent to the even centre.
    x[1::2,0] += [20,-6,12]
    x[1::2,5:7] += [20,-6,12]
    x[:,1:] += r.integers(-2,3,(N,8,3))
    x[:,7:] = 255-x[:,7:]
    return half(np.clip(x,0,255).astype(F)/F(255))


def stimuli(kind, law, first):
    x = geometry()
    # Re-use the same spatial field for both initial slots and both hypotheses.
    rng = np.random.default_rng(93071)
    f0 = (rng.integers(-28,29,(N//2,1,3))[np.arange(N)//2]/4).astype(F)
    f0 = f0+F(4)*(x-x[:,:1])
    f0[1::2,0] += F([2,-2,1])
    if law=='axis':
        f1 = f0*F([1.25,.75,1.])
    elif law=='opponent':
        f1 = F(.75)*f0 + F(.375)*(f0[...,[2,0,1]]-f0[...,[1,2,0]]) + F([1,-.5,0])
    else:
        raise ValueError(law)
    velocity = rng.integers(-3,4,(N,1,3)).astype(F)/F(4)
    stale = rng.integers(-16,17,(N,9,3)).astype(F)
    bias = np.where(stale>=0, F(9),F(-9))
    def response(s,t):
        v = (f0,f1)[s]
        if kind=='ramp':
            v = v + t*velocity
        if kind=='flash' and 0<=t<2:
            v = v + F([5,7,-4])
        return half(v/F(255))
    for t in range(T):
        slot = (first+t)%2
        f = response(slot,t)
        ref = compose(x[:,0],f[:,0],response(1-slot,t)[:,0],slot)
        own,other = response(slot,t-2),response(1-slot,t-1)
        trust = np.ones((N,9),F)
        mv = np.zeros((N,2),F)
        if kind=='uncover' and t<3:
            trust[:,:5] = (0,.5,.75)[t]
            own[:,:5] = half((stale[:,:5]+bias[:,:5])/255)
            other[:,:5] = half(stale[:,:5]/255)
        if kind=='invalid':
            trust[:,1:]=0
            mv[0::4,0]=np.nan
            mv[1::4,1]=np.inf
            mv[2::4,0]=F(-17)
            mv[3::4,1]=F(1e5)
            # Even a spuriously trusted centre must be rejected.
            own = half(stale/255)
            other = half(bias/255)
        if kind in ('alias','unseen','tainted') and t<3:
            if kind!='unseen':
                own[:,0] = half(own[:,0]+bias[:,0]/255)
            other[:,0] = half(other[:,0]+bias[:,0]/255)
            if kind=='tainted' and slot==1:
                f[:,0] = half(f[:,0]+F(.5)*bias[:,0]/255)
        yield (x,f,own,other,trust,mv),slot,ref


def rms(x):
    return float(np.sqrt(np.mean(x*x,dtype=np.float64)))


def opp(x):
    return x[...,[0,2]]-x[...,1,None]


def measure(x, ref, pred):
    # [law,initial slot,time,centre,channel]. No cross-trajectory differences.
    rgb = codes(pred)
    target = codes(ref)
    err = rgb-target
    raw = (pred.astype(np.float64)-ref.astype(np.float64))*255
    shadow = (x*255).max(-1)<=48
    temporal = np.diff(err,axis=2)
    new = (np.diff(target,axis=2)==0).all(-1) & (abs(temporal).max(-1)>1)
    slope = rgb[...,1::2,:]-rgb[...,0::2,:]
    expected = target[...,1::2,:]-target[...,0::2,:]
    maximum = np.unravel_index(abs(err).argmax(),err.shape)
    return dict(raw_rms=rms(raw), raw_peak=float(abs(raw).max()),
                first_mae=float(abs(err[:,:,0]).mean()), later_mae=float(abs(err[:,:,1:]).mean()),
                mae=float(abs(err).mean()), peak=int(abs(err).max()), worst=list(map(int,maximum)),
                shadow_mae=float(abs(err[...,shadow,:]).mean()),
                colour_rms=rms(opp(err)), gradient_rms=rms(slope-expected),
                vanished=int(((slope==0).all(-1)&(expected!=0).any(-1)).sum()),
                reversed=int(((slope*expected).sum(-1)<0).sum()),
                clipped=int((((rgb==0)|(rgb==255))&((target>0)&(target<255))).sum()),
                effect_rms=rms(rgb-codes(x)), reference_effect_rms=rms(target-codes(x)),
                temporal_rms=rms(temporal), colour_temporal_rms=rms(opp(temporal)),
                reference_stable=int((np.diff(target,axis=2)==0).all(-1).sum()), new_over1=int(new.sum()),
                over1=int((abs(err).max(-1)>1).sum()))


def run():
    require(sha(HERE/'PLAN.md')==PLAN,'plan')
    paths=('PLAN.md','probe.py','two.py','display.glsl','shader.json','test_two.py')
    result=dict(sources={f:sha(HERE/f) for f in paths}, numpy=np.__version__, kind='synthetic',
                shape=[2,2,T,N,3], strength=2, laws=['axis','opponent'], primary='aralik', cases={})
    for case in CASES:
        bank = hashlib.sha256()
        data = np.empty((1+len(METHODS),*result['shape']),F)
        for li,law in enumerate(result['laws']):
            for first in (0,1):
                for t,(args,slot,ref) in enumerate(stimuli(case,law,first)):
                    x,f = args[:2]
                    for a in (*args,ref):
                        bank.update(np.asarray(a,dtype='<f4').tobytes())
                    bank.update(bytes([slot]))
                    data[0,li,first,t]=ref
                    for mi,key in enumerate(METHODS,1):
                        y = estimate(key,*args)
                        data[mi,li,first,t]=compose(x[:,0],f[:,0],y,slot)
        require(np.isfinite(data).all(),'nonfinite')
        metrics={k:measure(x[:,0],data[0],data[i]) for i,k in enumerate(METHODS,1)}
        result['cases'][case]=dict(input_sha=bank.hexdigest(),results=metrics)
    return result


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--verify',action='store_true')
    args=p.parse_args()
    result=run()
    content=json.dumps(result,sort_keys=True,ensure_ascii=False,allow_nan=False,indent=2)+'\n'
    report=HERE/'probe.json'
    if args.verify:
        require(report.read_text()==content,'probe mismatch')
    else:
        report.write_text(content)
    print(sha(report))
