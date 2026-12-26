"""One shared coefficient per RGB vector, trained on non-scoring regions of all three styles."""
import os
os.environ['OPENBLAS_NUM_THREADS']='1'
from pathlib import Path
import json,sys,numpy as np
import fit,methods as m
def render(x,p,coef):
    v=fit.feat(x,p,coef['dim'])
    return np.clip((v.reshape(*v.shape[:2],-1,3)*np.asarray(coef['w'])[None,None,:,None]).sum(2),-2.,2.)/255.
def learn(data):
    import anchor as lab
    train={k:[] for k in range(4)};test={k:[] for k in range(4)}
    for style in ('standard','natural','cinematic'):
        x,A,B,n1,n3=lab.st.read(data,style)
        target=(n3-B-lab.st.boost(x,A,B))*255
        y=lab.tile(target,[0,1]).ravel();t=lab.tile(target,[2]).ravel()
        f=fit.feat(x.astype('f'),(A-x).astype('f'),3)
        for dim,sz in enumerate([2,4,6,9]):
            v=f[:,:,:3*sz]
            fields=lambda keys: lab.tile(v,keys).reshape(-1,sz,3).swapaxes(1,2).reshape(-1,sz)
            X=fields([0,1]).astype(float)
            train[dim].append((X.T@X,X.T@y,len(y)))
            test[dim].append((fields([2]),t))
            del X
        del f
    choices=[]
    for dim in range(4):
        xx,xy,n=(sum(g) for g in zip(*train[dim]))
        for reg in (.001,.01,.1,1.):
            w=np.linalg.solve(xx+n*reg*np.eye(xx.shape[0]),xy)
            rates=[]
            for v,t in test[dim]:
                loss=t-np.clip(v@w,-2.,2.)
                rates.append(float(np.sqrt(np.mean(loss**2)/np.mean(t**2))))
            choices.append(dict(risk=max(rates),dim=dim,w=w.tolist(),source=rates,reg=reg))
    return min(choices,key=lambda z:z['risk'])
def calculate(args,learned,correct):
    x,A,B,u,s,other,own,*rest=args
    p=(A-x) if not s else other
    extra=fit.predict(x,p,one) if learned else render(x,p,common)
    if correct and s:
        q=B-A
        w=m.smooth(.20/255.,2./255.,m.peak(q-own))*m.smooth(2/255.,8/255.,m.peak(q-p))
        extra=extra*(1-w[...,None])+m.clipc(.28*(q-p))*w[...,None]
    return np.clip(B+u+extra,0,1)
def single(*t):return calculate(t,True,False)
def shared(*t):return calculate(t,False,False)
def guarded(*t):return calculate(t,False,True)
if __name__=='__main__':
    import anchor as lab
    data=Path(sys.argv[1])
    co=learn(data);print('choice',co,flush=True)
    out=dict(fit=co)
    for style in ('standard','natural','cinematic'):
        x,A,B,n1,n3=lab.st.read(data,style)
        u=lab.st.boost(x,A,B)
        z=B+u
        r=out[style]=dict(V3=lab.st.score(z,n1,n3,z),raw=lab.st.score(lab.st.cross(x,A,B,u),n1,n3,z))
        lab.score(r,'shared',np.clip(z+render(x,A-x,co),0,1),n1,n3,z)
        print(style,r['shared'],flush=True)
    Path('shared.json').write_text(json.dumps(out,indent=2,allow_nan=False)+'\n')
else:
    root=Path(__file__).resolve().parent
    one=json.loads((root/'fit.json').read_text())['fit']
    common=json.loads((root/'shared.json').read_text())['fit']
