"""Learn one common brightness and a nonnegative colour response on phase zero only."""
import sys,json,itertools
from pathlib import Path
import numpy as np
from summary import D,sha,read,write
import sparsegrey as sg, lockfit as fit, groveplan
from tonalfit import stats
from frontier import SIGNS

GROUPS=('peak','spread','align','signed','light')
KNOTS=(3.,9.,24.,56.)
LEVELS=(7.46,7.38)
def pins():
    return {**sg.pins(),**{f:sha(D/f)for f in ('test_crownfit.py','crownfit.py','groveplan.py',
        'evidence/sparsegrey.json','evidence/component.json','evidence/sectorprobe.json')}}

def factors(x,q,key):
    s=q-x
    if key in ('peak','spread'):
        r=(abs(s).max(1) if key=='peak' else np.ptp(s,axis=1))*255.
        # Positive slopes of a continuous piecewise linear curve through the origin.
        den=np.maximum(r,1.e-8)
        prev=np.zeros_like(r)
        cells=[]
        for k in KNOTS:
            end=np.minimum(k,r)
            cells.append((end-prev)/den)
            prev=end
        cells.append((r-prev)/den)
        z=np.column_stack(cells)
        z[r<1.e-8,0]=1.
        return z
    u=sg.centre(s)
    v=sg.centre(x)
    s2=(u*u).sum(1)
    x2=(v*v).sum(1)
    grey=s2/(s2+(8./255.)**2)
    if key=='align':
        h=.5+(u*v).sum(1)/(s2+x2+(6./255.)**2)
    elif key=='signed':
        h=.5+.5*(u*v).sum(1)/np.sqrt((s2+(4./255.)**2)*(x2+(8./255.)**2))
    elif key=='light':
        d=x.mean(1)
        h=d/(d+48./255.)
    else:raise ValueError(key)
    return np.stack(((1.-grey)*(1.-h),(1.-grey)*h,grey*(1.-h),grey*h),axis=1)

def block(m,z,ref):
    x,p,q,n1,n3=ref
    u=sg.centre(q-x)
    v=np.stack((n1-q,n3-q,x-q,p-q),axis=-1)
    main=m.T@m
    a=m.T@v.mean(1)
    b=z.T@np.einsum('ij,ijk->ik',u,v)/3.
    c=z.T@(z*(u*u).mean(1,keepdims=True))
    f=v.reshape(-1,4)
    zero=np.zeros((m.shape[1],z.shape[1]))
    return np.block([[main,zero,a],[zero.T,c,b],[a.T,b.T,f.T@f/3.]])*(255.**2/len(q))

def cone(m,limits):
    n=len(m)-4
    allids=list(range(16,n))
    for width in range(n-16,-1,-1):
        for face in itertools.combinations(allids,width):
            ids=list(range(16))+list(face)
            try:sol=sg.projection(m,ids,limits)
            except ValueError:continue
            w=np.zeros(n)
            w[ids]=sol['weights']
            if w[16:].min()<-1.e-10:continue
            h=SIGNS*np.array(sol['multipliers'])
            v=np.r_[1.,h]/(1.+h.sum())
            grad=m[:n,:n]@w-m[:n,[-3,-4,-2]]@v[:3]
            if grad[16:].min()<-1.e-8:continue
            assert abs(grad[ids]).max()<1.e-8
            return dict(solution=sol,full=w.tolist(),gradient=grad[16:].tolist())
    raise ValueError('No certified nonnegative face')

def trial(m,rows,level):
    goal=np.array([level,14.03,1.94])
    limits=goal.copy()
    history=[]
    for _ in range(12):
        try:rec=cone(m,limits)
        except ValueError as exc:
            history.append(dict(passed=False,error=str(exc),limits=limits.tolist()))
            break
        w=np.rint(8192.*np.array(rec['full']))/8192.
        assert w[16:].min()>=0.
        ms={k:[]for k in fit.STAGES}
        diag=[]
        for mat,z,ref in rows:
            x,p,q,n1,n3=ref
            scale=(z@w[16:])[:,None]
            hue=scale*sg.centre(q-x)
            edit=(mat@w[:16])[:,None]+hue
            states=fit.stages(q,edit)
            for key,y in zip(ms,states,strict=True):
                ms[key].append(stats(y,x,q,n1,n3).tolist())
            y=states[1]
            err=(y-n3)*255.
            lum=err.mean(1)
            opp=lambda a:a[:,[0,2]]-a[:,1:2]
            norm=lambda a:np.linalg.norm(opp(a),axis=1)*255.
            reduced=norm(y)<norm(q)-1.e-9
            exact=(q==n3).all(1)
            diag.append(dict(low=float(scale.min()),high=float(scale.max()),reduced=int(reduced.sum()),
              exact=int(exact.sum()),lost_exact=int((exact&reduced).sum()),light=float((lum**2).mean()),
              colour=float(((err-lum[:,None])**2).mean())))
        slack=fit.margin(ms,goal[None,:])[0]
        ok=bool(slack.min()>=0.)
        history.append(dict(**rec,measures=ms,slack=slack.tolist(),weights=w.tolist(),passed=ok,diag=diag))
        if ok:break
        limits=fit.tighten(limits,slack)
    return history

def run(folder):
    source=pins()
    paths=json.loads((D.parent/'koruma/pins.json').read_text())
    banks=[]
    for style in sg.calibration.STYLES:
        ref=tuple(np.stack(sg.calibration.read(folder,style,paths))/255.)
        assert ref[0].shape==(373248,3)
        basis=sg.scalar(*ref[:3])
        mat=np.column_stack([basis[k]for k in groveplan.ACTIVE])
        banks.append((mat,ref))
    exp={}
    for key in GROUPS:
        rows=[(m,factors(r[0],r[2],key),r) for m,r in banks]
        gram=np.mean([block(*v)for v in rows],axis=0)
        for level in LEVELS:
            hist=trial(gram,rows,level)
            last=hist[-1]
            exp[key+'/'+str(level)]=dict(gram=gram.tolist(),history=hist)
            out='' if 'error'in last else np.sqrt(np.mean(np.square(last['measures']['projected']),0)).round(6)
            print(key,level,len(hist),last['passed'],out,np.round(last.get('weights',[])[16:],5),flush=True)
    assert source==pins()
    return dict(pins=source,phase=0,tiles=96,columns=['N1','X','Q','N3'],terms=groveplan.ACTIVE,experiments=exp)

def verify(d):
    assert d['pins']==pins() and d['phase']==0 and d['tiles']==96
    assert d['terms']==groveplan.ACTIVE and len(d['experiments'])==len(GROUPS)*len(LEVELS)
    for name,r in d['experiments'].items():
        group,level=name.split('/')
        assert group in GROUPS and float(level)in LEVELS
        g=np.asarray(r['gram'])
        target=np.array([float(level),14.03,1.94])
        lim=target.copy()
        for i,t in enumerate(r['history']):
            try:q=cone(g,lim)
            except ValueError as exc:
                assert t==dict(passed=False,error=str(exc),limits=lim.tolist())and i==len(r['history'])-1
                break
            for k in q:assert q[k]==t[k]
            assert t['weights']==(np.rint(8192.*np.asarray(q['full']))/8192.).tolist()
            slack=fit.margin(t['measures'],target[None,:])[0]
            assert t['slack']==slack.tolist() and t['passed']==bool(slack.min()>=0.)
            if t['passed']:assert i==len(r['history'])-1
            for a,b in zip(t['diag'],t['measures']['projected'],strict=True):
                assert 0<=a['low']<=a['high'] and 0<=a['lost_exact']<=a['exact']<=373248
                assert abs(a['light']+a['colour']-b[-1]**2)<1.e-9
            lim=fit.tighten(lim,slack)

if __name__=='__main__':
    if not __debug__:raise RuntimeError('Assertions required')
    if len(sys.argv)==2:
        d=run(Path(sys.argv[1]))
        verify(d)
        write('crownfit',d)
    else:verify(read('crownfit'))
