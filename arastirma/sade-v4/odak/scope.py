"""Two equal observations with different same-frame targets, 3.00 CPU only."""
import sys,json,hashlib
from pathlib import Path
import numpy as np
import blind,recoverymodel
D=Path(__file__).resolve().parent
SEED=316227
def response(x,ring,op):
    # Only for this known, synthetic operator. Explicit response of the refreshed
    # second stage at one location, computed from the current first-stage ring.
    if op=='wide':
        z=x+.31*x*(1.-x)*np.tanh(4.*(ring@blind.q.L-.37))+.09*(x-ring)+[.004,-.003,-.007]
    else:
        z=x+.21*(x-ring)+x*(1.-x)*([-.16,.18,.13]+.39*(ring[[2,0,1]]-.5))
    return np.clip(z,0.,1.)
def pair(rng,op,radius):
    h=10
    centre=(h,h)
    y,x=np.indices((21,21))-h
    distance=abs(x)+abs(y)
    quads=(abs(x)==4)&(abs(y)==4)
    shade=rng.uniform(.01,.18,(1,1,3))
    low=np.clip(shade+rng.normal(0,.01,(21,21,3)),.001,.25)
    high=low.copy()
    high[distance==radius]=rng.uniform(.2,1,(4*radius,3))
    op1=lambda v:blind.q.model(v,op)
    first=op1(low)
    old=[first-low,op1(first)-first]
    def ring(image):
        return .25*(image[h-1,h]+image[h+1,h]+image[h,h-1]+image[h,h+1])
    obs=[]
    for img in [low,high]:
        p=op1(img);a=p-img
        q=np.clip(p+old[1],0.,1.)
        actual=op1(p)
        third=op1(actual)
        field=(a-old[0])[quads]
        observed=np.concatenate([img[centre],p[centre],q[centre],old[0][centre],field.ravel()])
        calc=response(p[centre],ring(p),op)
        np.testing.assert_allclose(calc,actual[centre],atol=1.e-14,rtol=0.)
        obs.append((observed,ring(a),actual[centre],third[centre],(q+blind.q.boost(img,p,q))[centre]))
    before,after=obs
    np.testing.assert_array_equal(before[0],after[0])
    np.testing.assert_array_equal(before[4],after[4])
    if radius==3:
        np.testing.assert_array_equal(before[1],after[1])
        np.testing.assert_array_equal(before[2],after[2])
    def codes(a):return np.rint(a.astype(np.float16).astype(float)*255.)
    m,b,t=(v for v in [(after[i]-before[i])*255 for i in range(1,4)])
    return dict(observed=before[0][:12].tolist(),adjacent=float(abs(m).max()),b=float(abs(b).max()),
                target=float(abs(t).max()),integer=int(abs(codes(after[3])-codes(before[3])).max()),
                low=before[3].tolist(),high=after[3].tolist())

def main():
    rng=np.random.default_rng(SEED)
    groups={}
    for kind in blind.q.MODELS:
        for radius in (2,3):
            rows=[pair(rng,kind,radius)for _ in range(256)]
            packed=np.array([z['observed']for z in rows])
            outputs=recoverymodel.pic(*np.split(packed[:,:9],3,-1),past=packed[:,9:])
            assert all(np.isfinite(v).all()for v in outputs.values())
            targets=np.array([[r['low'],r['high']]for r in rows])
            stats={}
            for name,v in outputs.items():
                err=abs(targets-v[:,None]).max((1,2))*255.
                bound=abs(targets[:,1]-targets[:,0]).max(1)*127.5
                assert np.all(err+1.e-10>=bound)
                stats[name]=float(err.mean())
            summary={key:dict(changed=sum(r[key]>1.e-10 for r in rows),peak=max(r[key]for r in rows),
                         mean=float(np.mean([r[key]for r in rows])))for key in ('adjacent','b','target','integer')}
            assert summary['target']['changed']>0
            print(kind,radius,summary,flush=True)
            groups[f'{kind}/{radius}']=dict(n=len(rows),worst=max(rows,key=lambda r:r['target']),
                measurements=summary,max_error_mean=stats)
    paths=['scope.py','blind.py','../koruma/quiet/quiet.py','recoverymodel.py','residualmodel.py',
           'echomodel.py','evidence/gradweights.json','evidence/weights.json']
    (D/'evidence/scope.json').write_text(json.dumps(dict(seed=SEED,groups=groups,
         inputs={p:hashlib.sha256((D/p).read_bytes()).hexdigest()for p in paths}),indent=1,allow_nan=False)+'\n')
if __name__=='__main__':
    if not __debug__:raise RuntimeError('Assertions required')
    main()
