"""Yalnız faz 0. İki renk doğrultusunun kesişimi ve yönü koruyan RGB kutusu."""
import os
import sys
for key in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS','BLIS_NUM_THREADS'):
    os.environ[key]='1'
sys.dont_write_bytecode=True
import json
from pathlib import Path
import numpy as np
import crownfit as c
import calibration as cal
import rgbprojection as rgb
from summary import D,read,sha,write
from lockfit import STAGES,margin,tighten,safety

LEVELS=(7.46,7.38)
METHODS=('peak','opp','rgb','joint')
EPS=1.e-9
PREVIOUS='d7692cde53ad18c44cff0ccc1d068fbb5852d7e4df0ee943d4967d15aa944339'


def pins():
    files=('wedgefit.py','test_wedgefit.py','crownfit.py','calibration.py','groveplan.py',
           'sparsegrey.py','bandbasis.py','lockfit.py','lockops.py','rgbprojection.py','tonalfit.py',
           'tonalbound.py','frontier.py','../koruma/pins.json','evidence/crownfit.json','evidence/sparsegrey.json')
    source={p:sha(D/p)for p in files}
    assert source['evidence/crownfit.json']==PREVIOUS
    return source


def opp(a):
    return np.column_stack((a[:,0]-a[:,1],a[:,2]-a[:,1]))


def dot(a,b):
    return np.einsum('ij,ij->i',a,b)


def direction(x,q,method):
    u=c.sg.centre(q-x)
    if method=='peak':return u
    t,v=opp(q),opp(q-x)
    d=dot(t,v)
    if method=='opp':
        # İki renk farkında en yakın nokta. Gri Q'da kısıt kendiliğinden sağlanır.
        k=np.divide(np.minimum(d,0.),dot(t,t),out=np.zeros_like(d),where=d<0.)
        z=v-k[:,None]*t
        g=-(z[:,0]+z[:,1])/3.
        return np.column_stack((g+z[:,0],g,g+z[:,1]))
    if method not in ('rgb','joint'):raise ValueError(method)
    # RGB metriğinde ilk sınırın normali Opp^T t. İkinci sınır aşılırsa köşe 0.
    normal=np.column_stack((t[:,0],-t[:,0]-t[:,1],t[:,1]))
    k=np.divide(np.minimum(d,0.),dot(normal,normal),out=np.zeros_like(d),where=d<0.)
    w=u-k[:,None]*normal
    w[dot(opp(w),v)<0.]=0.
    return w


def box(g,h,lo,hi):
    # Önce en büyük ortak renk katsayısı, sonra istenene en yakın gri kayma.
    factor=np.ones(len(g))
    for i in range(3):
        for j in range(3):
            if i==j:continue
            step=h[:,j]-h[:,i]
            width=hi[:,j]-lo[:,i]
            bad=step>width
            factor[bad]=np.minimum(factor[bad],width[bad]/step[bad])
    hue=factor[:,None]*h
    left=(lo-hue).max(1)
    right=(hi-hue).min(1)
    assert (left<=right+1.e-14).all()
    change=hue+np.clip(g,left,right)[:,None]
    # En fazla aritmetik yuvarlama kadar kalan aralık ihlalini temizle.
    safe=np.clip(change,lo,hi)
    assert np.max(abs(safe-change))<1.e-14
    return safe,factor


def joint_box(g,h,lo,hi):
    # λ boyunca en yakın ortak kayma parçalı doğrusaldır. Yalnız taşan pikselleri çöz.
    out=g[:,None]+h
    r=np.ones(len(g))
    ids=np.flatnonzero(((out<lo)|(out>hi)).any(1))
    if not len(ids):return out,r
    a,b,H,G=lo[ids],hi[ids],h[ids],g[ids]
    y,cap=box(G,H,a,b)
    norm=dot(H,H)
    y0=out[ids].copy()
    best=dot(y-y0,y-y0)
    scale=cap.copy()
    def consider(k):
        f=np.clip(k,0.,cap)
        hue=f[:,None]*H
        value=hue+np.clip(G,(a-hue).max(1),(b-hue).min(1))[:,None]
        delta=value-y0
        d=dot(delta,delta)
        take=d<best
        best[take],y[take],scale[take]=d[take],value[take],f[take]
    consider(np.zeros(len(G)))
    for edge in (a,b):
        for j in range(3):
            # m = edge_j − λ H_j. Bu parçadaki türevin tek kökü.
            den=norm+3.*H[:,j]**2
            consider(np.divide(norm+3.*H[:,j]*(edge[:,j]-G),den,out=np.ones_like(den),where=den>0.))
            for i in range(j):
                # İki alt veya iki üst doğrunun kesişimi.
                div=H[:,j]-H[:,i]
                consider(np.divide(edge[:,j]-edge[:,i],div,out=np.ones_like(div),where=div!=0.))
    out[ids],r[ids]=np.clip(y,a,b),scale
    assert np.max(abs(out[ids]-y))<1.e-14
    return out,r


def block(mat,z,ref,w):
    x,p,q,n1,n3=ref
    v=np.stack((n1-q,n3-q,x-q,p-q),axis=-1)
    a=mat.T@v.mean(1)
    b=z.T@np.einsum('ij,ijk->ik',w,v)/3.
    h=z.T@(z*(w*w).mean(1,keepdims=True))
    f=v.reshape(-1,4)
    zero=np.zeros((16,5))
    assert np.max(abs(w.mean(1)))<1.e-14
    return np.block([[mat.T@mat,zero,a],[zero.T,h,b],[a.T,b.T,f.T@f/3.]])*(255.**2/len(q))


def stages(q,g,h,method,lo,hi):
    raw=g[:,None]+h
    if method=='peak':
        return c.fit.stages(q,raw),None
    d,factor=(joint_box if method=='joint' else box)(g,h,lo,hi)
    guard=safety(q,d)
    a,b=q+d,q+guard
    assert a.min()>=0. and a.max()<=1. and b.min()>=0. and b.max()<=1.
    ha,hb=(t.astype(np.float16).astype(float)for t in (a,b))
    return (q+raw,a,b,ha,hb,np.rint(ha*255.)/255.,np.rint(hb*255.)/255.),factor


def setup(folder):
    paths=json.loads((D.parent/'koruma/pins.json').read_text())
    assert tuple(cal.SITES)==tuple((i,j)for i in range(8)for j in range(16)if(2*i+j)%4==0)
    data=[]
    for style in cal.STYLES:
        ref=np.stack(cal.read(folder,style,paths))/255.
        assert ref.shape==(5,373248,3)
        x,p,q,n1,n3=ref
        mat=np.empty((len(q),16))
        for i in range(0,len(q),32768):
            s=slice(i,i+32768)
            basis=c.sg.scalar(x[s],p[s],q[s])
            mat[s]=np.column_stack([basis[name]for name in c.groveplan.ACTIVE])
            del basis
        z=c.factors(x,q,'peak')
        t,v=opp(q)*255.,opp(q-x)*255.
        exact=np.all(q==n3,axis=1)
        data.append((mat,z,ref,rgb.bounds(q),(t,v,np.sqrt(dot(t,t)),exact)))
    return data


def diagnostic(y,inputs):
    t,v,norm,exact=inputs
    value=opp(y)*255.
    decr=norm-np.sqrt(dot(value,value))
    delta=value-t
    dt,dv=dot(delta,t),dot(delta,v)
    return dict(loss=int((decr>EPS).sum()),loss_exact=int((decr[exact]>EPS).sum()),
                peak_exact=float(decr[exact].max(initial=0.)),negative_q=int((dt < -EPS).sum()),
                negative_u=int((dv < -EPS).sum()),min_q=float(dt.min()),min_u=float(dv.min()))


def trial(method,rows,level,prior):
    gram=np.mean([block(m,z,ref,w)for m,z,ref,_,_,w in rows],axis=0)
    goal=np.array([level,14.03,1.94])
    limits=goal.copy()
    history=[]
    for step in range(12):
        try:
            rec=c.cone(gram,limits)
        except ValueError as exc:
            history.append(dict(error=str(exc),limits=limits.tolist(),passed=False))
            break
        weights=np.rint(8192.*np.asarray(rec['full']))/8192.
        assert weights[16:].min()>=0.
        ms={k:[]for k in STAGES}
        live=[]
        for m,z,ref,(lo,hi),inputs,w in rows:
            x,p,q,n1,n3=ref
            common=m@weights[:16]
            hue=(z@weights[16:])[:,None]*w
            outputs,factor=stages(q,common,hue,method,lo,hi)
            live.append((outputs,inputs,factor,common,hue,q))
            for k,y in zip(STAGES,outputs,strict=True):
                ms[k].append(c.stats(y,x,q,n1,n3).tolist())
        slack=margin(ms,goal[None,:])[0]
        passed=bool(slack.min()>=0.)
        history.append(dict(**rec,weights=weights.tolist(),measures=ms,slack=slack.tolist(),passed=passed))
        print(method,level,step+1,passed,'slack',slack.round(6),'stored',pool(ms['stored']).round(6),flush=True)
        if method=='peak':
            check=prior['history'][step]
            assert check['weights']==weights.tolist()
            np.testing.assert_allclose(gram,prior['gram'],rtol=0.,atol=1.e-10)
            for k in STAGES:np.testing.assert_allclose(ms[k],check['measures'][k],rtol=0.,atol=1.e-11)
        diag=[]
        for outputs,inputs,factor,g,h,q in live:
            result={k:diagnostic(y,inputs)for k,y in zip(STAGES,outputs,strict=True)}
            other=diagnostic(q+rgb.protect(q,g[:,None]+h),inputs)
            diag.append(dict(stages=result,original_box=other,exact=int(inputs[-1].sum()),
                             scaled=None if factor is None else int((factor<1.-1.e-12).sum()),
                             blocked=None if factor is None else int((factor==0.).sum())))
        history[-1]['diagnostics']=diag
        print('  Q=N3', [sum(t['stages'][k]['loss_exact']for t in diag)for k in STAGES],flush=True)
        if passed:break
        del live
        limits=tighten(limits,slack)
    return dict(gram=gram.tolist(),history=history)


def pool(ms):
    return np.sqrt(np.square(ms).mean(0))


def run(folder):
    source=pins()
    previous=read('crownfit')
    assert previous['phase']==0 and previous['tiles']==96 and previous['terms']==c.groveplan.ACTIVE
    data=setup(folder)
    results={}
    for method in METHODS:
        rows=[(*sample,direction(sample[2][0],sample[2][2],method))for sample in data]
        for level in LEVELS:
            results[f'{method}/{level}']=trial(method,rows,level,previous['experiments'][f'peak/{level}'])
    assert source==pins()
    return dict(phase=0,tiles=96,pixels=96*108**2,numpy=np.__version__,pillow=cal.pillow,epsilon=EPS,
                sources=source,styles=list(cal.STYLES),sites=[list(t)for t in cal.SITES],terms=c.groveplan.ACTIVE,
                knots=list(c.KNOTS),columns=['N1','X','Q','N3'],stages=list(STAGES),results=results)


if __name__=='__main__':
    if not __debug__:raise RuntimeError('Denetimler etkin olmalı')
    if len(sys.argv)!=2:raise SystemExit('wedgefit.py DATA')
    doc=run(Path(sys.argv[1]))
    write('wedgefit',doc)
