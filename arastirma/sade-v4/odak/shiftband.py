"""A fixed signed colour component makes the integer-step phase constraint convex in grey."""
import numpy as np
import sys
from pathlib import Path
from summary import D,sha,read,write
import boughfit as b
import boughjac as j
import sprigcarry as sc

colour=np.asarray(j.m.W['short'][-6:])
SEEDS=(776801,776802)
TYPES={'P':(1,0),'Q':(0,1),'opposite':(1,-1)}
WEIGHTS=(0,25,250,2500)
def draw(seed,n):
    gen=np.random.default_rng(seed)
    x=gen.uniform(.012,.955,(n,3))
    x[::2]*=.18
    rng=gen.uniform(3.,72.,(n,1))/255.
    p=np.clip(x+gen.normal(size=x.shape)*rng,2./255.,253./255.)
    q=np.clip(p+gen.normal(size=x.shape)*rng,2./255.,253./255.)
    return x,p,q

def columns(width):
    return b.read('boughfit')['paths']['slope'][width-1]['active']

def interval(d):
    return np.maximum(-1.,-1.-d),np.minimum(1.,1.-d)

def cost(z,m,offset,lo,hi):
    u=m@z+offset
    err=u-np.clip(u,lo,hi)
    return err@err/len(err),err@m*(2./len(err))

def gram(ids):
    n=len(ids)
    v=np.zeros((n+7,n+1))
    v[:n,:n]=np.eye(n)
    v[n:,-1]=np.r_[colour,1.]
    cols=ids+list(range(130,137))
    return v.T@b.M[:,cols][:,:,cols]@v

def basis(ids,x,p,q):
    m=b.sf.features(x,p,q)[1][:,ids]
    e=j.m.signed(p-x,colour)
    return m,e,sc.cell.nearest(255.*(q+e))

def probes(ids,x,p,q):
    m,_,c=basis(ids,x,p,q)
    result={}
    for tag,(r,t) in TYPES.items():
        rows=[]
        for z in np.eye(3)/255.:
            a,_,i=basis(ids,x,p+r*z,q+t*z)
            diff=i-c
            assert np.all(abs(diff).sum(1)<=1)
            d=diff.sum(1)
            rows.append((255.*(a-m),(t-d)/3.,d))
        result[tag]=tuple(map(np.concatenate,zip(*rows)))
    return result

def solve(mat,probes,alpha):
    n=len(mat[0])-1
    u=np.eye(n+1)
    u[:n,:n]=np.linalg.inv(np.linalg.cholesky(mat[0,:n,:n]).T)
    forms=u.T@mat@u
    a,offset,d=map(np.concatenate,zip(*probes.values()))
    m=a@u[:n,:n]
    lo,hi=interval(d)
    def fun(z):
        val,der=cost(z[:-1],m,offset,lo,hi)
        return z[-1]+alpha*val,np.r_[alpha*der,1.]
    def con(z):
        v=np.r_[z[:-1],1.]
        return z[-1]-forms@v@v
    def jac(z):
        return np.column_stack((-2.*(forms@np.r_[z[:-1],1.])[:,:-1],np.ones(len(forms))))
    z=np.zeros(n+1)
    result=b.st.minimize(fun,z,method='SLSQP',jac=True,constraints=dict(type='ineq',fun=con,jac=jac),
                         options=dict(ftol=1.e-10,maxiter=250))
    w=np.rint(u[:n,:n]@result.x[:-1]*8192.)/8192.
    return w,dict(obj=float(result.fun),success=bool(result.success),status=int(result.status),
                  penalty=float(cost(w,a,offset,lo,hi)[0]))

def display(m,e,q,w):
    d=(m@w)[:,None]+(e-e.mean(1,keepdims=True))
    y=q+j.m.ops['protect'](q,d)
    common=sc.carry(q,e,y,'common')
    return q+d,y,common

def trainrows(folder):
    ids=columns(16)
    rows=[]
    for _,r in sc.sc.gf.data(folder):
        m,e,_=basis(ids,*r[:3])
        rows.append((m.copy(),e,r))
    return rows

def assess(rows,w):
    scores={k:[] for k in sc.STAGES}
    for m,e,(x,p,q,n1,n3) in rows:
        raw,y,common=display(m[:,:len(w)],e,q,w)
        states=list(sc.stages(q,common-q))
        states[0]=raw
        np.testing.assert_array_equal(states[5],sc.cell.encode(common)/255.)
        for k,v in zip(sc.STAGES,states,strict=True):
            scores[k].append(sc.stats(v,x,q,n1,n3).tolist())
    return scores

def train(rows,record):
    trials={}
    for n in (12,16):
        ids=columns(n)
        mat=gram(ids)
        p=probes(ids,*draw(SEEDS[0],4096))
        for alpha in WEIGHTS:
            key=f'{n}/{alpha}'
            history=trials[key]=[]
            adjust=np.zeros(len(mat))
            for t in range(4):
                H=mat.copy()
                H[:,-1,-1]+=adjust
                w,diag=solve(H,p,alpha)
                scores=assess(rows,w)if record is None else record[key][t]['scores']
                assert list(scores)==list(sc.STAGES)
                a=np.array([b.st.targets(v,b.ref,'no_loss')for v in scores.values()])
                v=np.r_[w,1.]
                np.testing.assert_allclose(mat@v@v,a[0],atol=1.e-8,rtol=0.)
                r=dict(weights=w.tolist(),scores=scores,failed=int((a>=0.).sum()),worst=float(a.max()),
                       success=diag['success'] and bool(a.max()<0.),solver=diag,adjust=adjust.tolist())
                history.append(r)
                if record is None:print(key,t,r['worst'],r['failed'],diag,flush=True)
                if r['success']:break
                adjust=b.penalty(a)
    return trials

def stages(x,p,q,ids):
    m,e,c=basis(ids,x,p,q)
    def fn(w):
        raw,y,t=display(m,e,q,w)
        def half(a):return a.astype(np.float16).astype(float)*255.
        h=(255.*raw-c).mean(-1)
        return dict(raw=255.*raw,box=255.*y,base_half=half(y),base_byte=sc.cell.encode(y),
                    common=255.*t,half=half(t),byte=sc.cell.encode(t),ideal=c+j.nearest(h)[:,None])
    return fn

def screen(trials):
    x,p,q=draw(SEEDS[1],8192)
    rows={}
    for n in (12,16):
        ids=columns(n)
        methods={k:np.asarray(v[-1]['weights'])for k,v in trials.items() if k.startswith(str(n)+'/')}
        if n==12:methods['hazel']=np.asarray(j.m.W['short'][:-6])
        base=stages(x,p,q,ids)
        vals={k:base(w) for k,w in methods.items()}
        prob=probes(ids,x,p,q)
        for tag,(r,t) in TYPES.items():
            rows.setdefault(tag,{})
            log={k:[]for k in methods}
            for v in np.eye(3)/255.:
                nxt=stages(x,p+r*v,q+t*v,ids)
                for k,w in methods.items():log[k].append(nxt(w))
            for k,w in methods.items():
                m,off,d=prob[tag]
                u=m@w+off
                lo,hi=interval(d)
                z=rows[tag][k]=dict(unsafe=int(((u<lo-1.e-10)|(u>hi+1.e-10)).sum()),
                                    penalty=float(cost(w,m,off,lo,hi)[0]))
                masks={}
                for key,a in vals[k].items():
                    diff=np.vstack([b[key].astype(float)-a for b in log[k]])
                    rgb=np.abs(diff).max(-1)
                    colour_change=abs(j.opp(diff)).max(-1)
                    masks[key]=rgb>1.+1.e-10
                    z[key]=dict(over=int(masks[key].sum()),peak=float(rgb.max()),index=int(rgb.argmax()),
                                colour=int((colour_change>1.+1.e-10).sum()),max_colour=float(colour_change.max()))
                assert z['ideal']['colour']==z['raw']['colour']==0
                assert not np.any(masks['ideal'] & (u>lo+1.e-10)&(u<hi-1.e-10))
                z['incoming']=int((masks['byte']&~masks['base_byte']).sum())
                z['outgoing']=int((~masks['byte']&masks['base_byte']).sum())
                assert z['byte']['over']-z['base_byte']['over']==z['incoming']-z['outgoing']
    return rows

def record(trials):
    files=['SHIFTBAND-PLAN.md','shiftband.py','test_shiftband.py','boughfit.py','boughjac.py','boughmodel.py',
           'boughplan.py','evidence/boughfit.json','sprigcarry.py','sprigcell.py','cell.py','rgbprojection.py','lockfit.py']
    return dict(pins={**b.pins(),**{k:sha(D/k)for k in files}},seeds=list(SEEDS),training=4096,test=8192,
                phase=0,tiles=96,colour=colour.tolist(),trials=trials,screen=screen(trials))

def verify(d):
    assert d==record(train(None,d['trials']))

if __name__=='__main__':
    if not __debug__:raise RuntimeError('Assertions required')
    if len(sys.argv)>1:
        d=record(train(trainrows(Path(sys.argv[1])),None))
        verify(d)
        write('shiftband',d)
    else:
        d=read('shiftband')
        verify(d)
    for k in d['screen']['P']:
        print(k,d['trials'][k][-1]['failed']if k!='hazel'else '-',[
            (t[k]['unsafe'],t[k]['byte']['over'],t[k]['byte']['colour'])for t in d['screen'].values()])
