"""Paired non-identifiability witnesses. Only the past input varies across labels."""
import sys,hashlib
import numpy as np
from summary import read,write,sha,D
N=4096
SEED=802271
NOISE=.75

def draw():
    rng=np.random.default_rng(SEED)
    shape=(N,1,3)
    base=rng.uniform(12.,95.,shape)
    step=rng.uniform(7.,80.,(N,1,1))*rng.choice([-1.,1.],(N,1,1))
    x=np.broadcast_to(base,(N,5,3))
    texture=rng.uniform(-5.,5.,x.shape)
    z=x+texture
    gain=rng.uniform(1.2,2.3,(N,1,1))
    pairs={}
    for k,a,b in [('flat',x,x+abs(step)),('micro',z,z+abs(step)),('gain',z,z*gain),
                  ('tint',z,z+rng.uniform(4.,78.,shape))]:
        swap=step<0.
        u,v=np.where(swap,a,b),np.where(swap,b,a)
        pairs[k]=tuple(np.rint(t)for t in (u,v))
        assert all(t.min()>=0. and t.max()<=255. for t in pairs[k])
    return pairs

def dot(a,b):
    return (a*b).sum((1,2))

def turn(t,u,v):
    d,e=u-t,v-u
    return np.clip(-2.*dot(d,e)/(dot(d,d)+dot(e,e)+30.*NOISE**2),0.,1.)

def gates(u,v):
    d=v-u
    s=np.clip((abs(d[:,0]).max(-1)-.75)/1.75,0.,1.)
    centre=s*s*(3.-2.*s)
    total=d.sum(1)
    ok=((d[:,1:]*d[:,:1]).sum(2)>0.).all(1)
    energy=dot(d,d)
    B=centre*ok*np.clip(((total*total).sum(1)-energy)/(4.*(energy+15.*NOISE**2)),0.,1.)
    x,y=(a-a.mean(1,keepdims=True) for a in (u,v))
    a,b,c=dot(x,x),dot(y,y),dot(x,y)
    n=12.*NOISE**2
    D=B*np.clip(np.maximum(c,0.)**2/((a+n)*(b+n)),0.,1.)
    E=B*np.clip(1.-(a+b-2.*c)/(a+b+2.*n),0.,1.)
    return B,D,E

def summary(light,wall,flash):
    # Flash returns to the initial colour as a real illumination event.
    err=np.stack((1.-light,wall))
    assert np.isfinite(err).all() and err.min()>=0. and err.max()<=1.
    k,j=np.unravel_index(err.argmax(),err.shape)
    return dict(mean=float(err.mean()),mse=float(np.mean(err**2)),peak=float(err.max()),
                at=[int(k),int(j)],light=float(err[0].mean()),wall=float(err[1].mean()),
                flash=float((1.-flash).mean()),flash_peak=float((1.-flash).max()),
                flash_at=int(flash.argmin()),three=float((err.sum()+np.sum(1.-flash))/(3.*len(flash))))

def run():
    files=('prelight.py','test_prelight.py','PRELIGHT-PLAN.md','LIGHTCOHERENCE-PLAN.md','EXPOSUREPAIR-PLAN.md')
    pins={k:sha(D/k) for k in files}
    assert pins['PRELIGHT-PLAN.md']=='02a9eb6b8dd89cfef89bd37f018bc9e4cbe55816e5bab2e477afeae91147198f'
    rng=np.random.default_rng(SEED+1)
    result={}
    for key,(u,v) in draw().items():
        digest=hashlib.sha256(np.stack((u,v)).astype('u1').tobytes()).hexdigest()
        rows={}
        b,d,e=gates(u,v)
        for lab,y in zip(('B','D','E'),(b,d,e)):
            r=rows[lab]=summary(y,y,y)
            assert abs(r['mean']-.5)<1.e-12 and r['mse']>=.25-1.e-12
        noise=rng.standard_normal(u.shape)
        for level in (0,1,4,16,None):
            def value(t):
                old=(np.roll(t,1,axis=0)if level is None else np.clip(np.rint(t+level*noise),0.,255.))
                return b*(1.-turn(old,u,v))
            light,wall,flash=value(u),value(v),value(v)
            np.testing.assert_array_equal(wall,flash)
            r=rows['other' if level is None else 't'+str(level)]=summary(light,wall,flash)
            assert abs(r['wall']+r['flash']-1.)<1.e-12
        result[key]=dict(inputs=digest,records=rows)
    return dict(centres=N,seed=SEED,pins=pins,groups=result)

def verify(d):
    assert d==run()

if __name__=='__main__':
    if not __debug__:raise RuntimeError('Assertions required')
    data=run()
    if '--write'in sys.argv:write('prelight',data)
    verify(read('prelight'))
    for g,v in data['groups'].items():
        print(g,*[(k,round(r['mean'],5),round(r['flash'],5)) for k,r in v['records'].items()])
