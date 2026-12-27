"""3,00 için yalnız faz 0'da iki artımı ayrı ölçen doğrusal özellik tanısı."""
from pathlib import Path
import json,os,sys
sys.dont_write_bytecode=True
for k in ("OPENBLAS_NUM_THREADS","OMP_NUM_THREADS","BLIS_NUM_THREADS","MKL_NUM_THREADS"):
    os.environ[k]="1"
if hasattr(os,"sched_getaffinity"):
    os.sched_setaffinity(0,{min(os.sched_getaffinity(0))})
import numpy as np
import calibration as c,lockfit as fit
from tonalbound import projection
from tonalfit import stats
from frontier import SIGNS
from summary import D,sha,read,write

GOAL=np.array([7.38,14.03,1.94])
COLUMNS=["N1","X","Q","N3"]
SLICE=16384


def bank(folder):
    assert c.SITES==[(i,j)for i in range(8)for j in range(16)if (2*i+j)%4==0]
    pin=json.loads((D.parent/"koruma/pins.json").read_text())
    for style in c.STYLES:
        ref=tuple(np.stack(c.read(folder,style,pin))/255.)
        assert all(y.shape==(32*108**2,3)for y in ref)
        yield ref


def centre(x):return x-x.mean(1,keepdims=True)
def dot(x,y):return np.sum(x*y,axis=1)
def peak(x):return np.max(np.abs(x),axis=1)
def ramp(r,k):return 1.-k/np.maximum(k,r)


def features(x,p,q):
    # Formüller kod biriminde. Hiçbir özelliğe görüntü kimliği, N1 veya N3 girmez.
    a,b=255.*(p-x),255.*(q-p)
    x=255.*x
    u,v=centre(a),centre(b)
    l,r=a.mean(1),b.mean(1)
    pa,pb=peak(a),peak(b)
    aa,bb,uu,vv=dot(a,a),dot(b,b),dot(u,u),dot(v,v)
    common=dot(a,b)/(12.+aa+bb)
    colour=dot(u,v)/(12.+uu+vv)
    agree=np.sign(a)*np.maximum(0.,np.minimum(abs(a),abs(b))*np.sign(a*b))
    same=np.sign(l)*np.minimum(abs(l),abs(r))*(l*r>0.)
    density=x.mean(1)
    dx=centre(x)
    sat=dot(dx,dx)
    contrast=(aa-bb)/(12.+aa+bb)
    light=dict(a=l,b=r,same=same,shared=agree.mean(1),overlap=(a*abs(b)/(2.+abs(a)+abs(b))).mean(1),
        cross=(b*abs(a)/(2.+abs(a)+abs(b))).mean(1),coherent=((a*b)/(4.+abs(a)+abs(b))).mean(1))
    for key,t,other,h,z,amp in (("a",a,b,l,u,pa),("b",b,a,r,v,pb)):
        # Asimetrik tepkiler, tek adımın güç ve renk güvenilirliği.
        energy=dot(t,t)
        grey=dot(z,z)
        scalar=dict(power=energy/(energy+144.),colour=grey/(grey+36.),angle=common,
           compare=contrast,opponent=colour,mix=grey/(energy+12.),xalign=dot(z,dx)/(64.+grey+sat),
           dark=32./(density+32.),saturation=sat/(sat+324.),present=amp/(amp+4.),
           stable=common*common,slope=24./(24.+abs(h)),shared=(abs(l-r)/(4.+abs(l)+abs(r))))
        for label,w in scalar.items():light[key+"_"+label]=h*w
        light[key+"_floor"]=t.min(1)
        light[key+"_top"]=t.max(1)
        light[key+"_median"]=3.*h-t.min(1)-t.max(1)
        light[key+"_soft"]=np.mean(t/(1.+abs(t)/12.),axis=1)
        light[key+"_bend"]=np.mean(t*abs(t)/(8.+x+abs(t)),axis=1)
        light[key+"_inv"]=np.mean(t/(1.+x/32.),axis=1)
        light[key+"_root"]=np.mean(t/np.sqrt(1.+(t/64.)**2),axis=1)
        light[key+"_agreement"]=np.mean(t*(t*other)/(4.+t*t+other*other),axis=1)
        for j,k in enumerate("rgb"):
            w=t[:,j]
            light[key+k]=w
            light[key+k+"_inv"]=w/(1.+x[:,j]/32.)
            light[key+k+"_bend"]=w*abs(w)/(8.+x[:,j]+abs(w))
            light[key+k+"_soft"]=w/(1.+abs(w)/12.)
            light[key+k+"_op"]=z[:,j]*grey/(12.+grey)
            light[key+k+"_axis"]=z[:,j]*h/(4.+abs(h)+abs(z[:,j]))
            light[key+k+"_common"]=w*common
    light.update(a_min=abs(a).min(1),b_min=abs(b).min(1),low=np.minimum(pa,pb),diff=abs(l-r),
                 xstep=np.mean((b-a)*abs(b-a)/(8.+x+abs(b-a)),axis=1))
    # A ve B adımları farklı güvenlerle taşınır. Sabit (R-B), (2G-R-B)
    # eksenlerinin iç çarpımı sıfırdır. Her vektörün kanal toplamı sıfır.
    vectors={}
    for key,t,mag,zz in (("a",u,pa,uu),("b",v,pb,vv)):
        g=ramp(mag,3.)
        w=zz/(zz+36.)
        vectors[key+"_pass"]=t*g[:,None]
        vectors[key+"_power"]=t*(g*w)[:,None]
        vectors[key+"_angle"]=t*(g*colour)[:,None]
        red=t*np.array([1.,0.,-1.])
        rb=red.sum(1,keepdims=True)*np.array([.5,0.,-.5])
        green=t-rb
        for ch,d in (("rb",rb),("green",green)):
            vectors[key+"_"+ch]=d*g[:,None]
            vectors[key+"_"+ch+"_snr"]=d*(g*w)[:,None]
            vectors[key+"_"+ch+"_angle"]=d*(g*colour)[:,None]
        both=ramp(np.minimum(pa,pb),2.)
        vectors[key+"_both"]=t*both[:,None]
        vectors[key+"_both_snr"]=t*(both*w)[:,None]
        vectors[key+"_both_angle"]=t*(both*colour)[:,None]
        # Dördüncü aile. İki adımdan gelen renk uyuşmazlığı, diğer adımın
        # gücü ve giriş rengi her bir karşıt eksende ayrı değerlendirilir.
        guard=ramp(np.minimum(pa,pb),3.)
        for ch,d in (("rb",rb),("green",green)):
            for label,coef in (("base",1.),("angle",colour),("snr",w),
                              ("opposing",dot(u-v,u-v)/(12.+uu+vv)),("contrast",contrast),
                              ("spread",sat/(sat+324.)),("agree",common)):
                vectors[key+"_"+ch+"_gate_"+label]=d*(guard*coef)[:,None]
    return light,vectors


def sets(light,vectors):
    m=len(light)
    names=[*vectors]
    def ids(parts):return [m+j for j,key in enumerate(names)if key[2:] in parts]
    return dict(steps=ids(("pass","power","angle")),
                axes=ids(("rb","rb_snr","rb_angle","green","green_snr","green_angle")),
                both=ids(("both","both_snr","both_angle")),
                gate=[m+j for j,n in enumerate(names)if "_gate_"in n])


def moment(ref,cache=None):
    x,p,q,n1,n3=ref
    light,vectors=features(x,p,q)
    row=np.stack([t for t in light.values()],1)
    mat=np.stack([*vectors.values(),*((z-q)*255. for z in (n1,n3,x,p))],-1)
    if cache is not None:
        cache[0][:]=row
        cache[1][:]=mat[:,:,:-4]
    flat=mat.reshape(-1,mat.shape[-1])
    off=row.T@mat.mean(1)
    return np.block([[row.T@row,off],[off.T,flat.T@flat/3.]])


def blocks(data,shape):
    forms=[]
    cache=[]
    for ref in data:
        n=len(ref[0])
        m,k=shape
        l=np.empty((n,m))
        v=np.empty((n,3,k))
        gram=0.
        for i in range(0,n,SLICE):
            sl=slice(i,i+SLICE)
            gram=gram+moment(tuple(z[sl]for z in ref),(l[sl],v[sl]))
        forms.append(gram/n)
        cache.append((l,v,ref))
    return np.stack(forms),cache


def stable(g,ids):
    chosen=[]
    for j in ids:
        v=g[j,chosen]
        score=g[j,j]-v@np.linalg.solve(g[np.ix_(chosen,chosen)],v)
        if score>1.e-6:chosen.append(j)
    return chosen


def greed(g,ids,available,stop):
    ids=ids.copy()
    hist=[]
    while len(ids)<stop:
        opt=projection(g,ids,GOAL)
        other=[i for i in available if i not in ids]
        a=g[np.ix_(other,ids)]
        diag=g.diagonal()[other]-np.sum(a*np.linalg.solve(g[np.ix_(ids,ids)],a.T).T,1)
        v=np.r_[1.,np.array(opt["multipliers"])*SIGNS]
        w=g[np.ix_(other,[-3,-4,-2])]@v[:3]/v.sum()-a@opt["weights"]
        merit=np.where(diag>1.e-6,w*w/np.maximum(diag,1.e-6),-1.)
        k=int(np.argmax(merit))
        if merit[k]<=1.e-8:break
        ids.append(other[k])
        hist.append([other[k],float(merit[k])])
    return sorted(ids),hist


def design(g,l,v):
    m=len(l)
    full=stable(g,list(range(m)))
    out={}
    for name,dirs in sets(l,v).items():
        pool=full+dirs
        optimum=projection(g,pool,GOAL)
        ids,trace=greed(g,[0,1,*dirs],range(m),len(dirs)+24)
        rec=projection(g,ids,GOAL)
        print(name,"raw full",optimum["N3"],"raw 24",rec["N3"],flush=True)
        out[name]=dict(pool=pool,full=optimum,trace=trace,ids=ids,selected=rec)
    return out


def metric(z):
    return np.sqrt(np.mean(np.square(z),axis=0))


def colour(y,q,n3):
    opp=lambda a:np.hypot(a[:,0]-a[:,1],a[:,2]-a[:,1])*255.
    reduced=opp(y)<opp(q)-1.e-9
    exact=np.all(q==n3,axis=1)
    err=255.*(y-n3)
    mean=err.mean(1)
    return dict(exact=int(exact.sum()),lost_exact=int((reduced&exact).sum()),reduced=int(reduced.sum()),
                light=float(np.mean(mean**2)),colour=float(np.mean((err-mean[:,None])**2)))


def compact(cache,ids):
    for l,v,ref in cache:
        count=l.shape[1]
        li=[j for j in ids if j<count]
        vi=[j-count for j in ids if j>=count]
        yield l[:,li].copy(),np.ascontiguousarray(v[:,:,vi]),ref


def measure(rows,w):
    score={k:[] for k in fit.STAGES}
    details=[]
    for m,v,(x,p,q,n1,n3) in rows:
        k=m.shape[1]
        delta=((m@w[:k])[:,None]+np.einsum("ijk,k->ij",v,w[k:]))/255.
        preds=fit.stages(q,delta)
        for name,y in zip(fit.STAGES,preds,strict=True):
            score[name].append(stats(y,x,q,n1,n3).tolist())
        details.append(colour(preds[1],q,n3))
    return score,details


def trial(g,ids,cache):
    rows=list(compact(cache,ids))
    lim=GOAL.copy()
    hist=[]
    for _ in range(12):
        try:sol=projection(g,ids,lim)
        except ValueError as exc:
            hist.append(dict(passed=False,reason=str(exc),levels=lim.tolist()))
            break
        w=np.rint(np.array(sol["weights"])*8192.)/8192.
        score,diag=measure(rows,w)
        slack=fit.margin(score,GOAL[None,:])[0]
        ok=bool(slack.min()>=0.)
        hist.append(dict(solution=sol,weights=w.tolist(),measures=score,diag=diag,slack=slack.tolist(),passed=ok))
        print("iter",len(hist),ok,metric(score["projected"]).round(6),slack.round(6),
              sum(d["reduced"]for d in diag),sum(d["lost_exact"]for d in diag),flush=True)
        if ok:break
        lim=fit.tighten(lim,slack)
    return hist


def compare(record):
    r=record["history"][-1]
    if "measures" not in r:return dict(passed=False)
    counts={k:sum(d[k]for d in r["diag"])for k in ("exact","lost_exact","reduced")}
    return dict(passed=r["passed"],projected=metric(r["measures"]["projected"]).tolist(),
                stored=metric(r["measures"]["stored"]).tolist(),**counts)


def pins():
    kinds=("forkfit.py","test_forkfit.py","lockfit.py","lockops.py","rgbprojection.py","tonalbound.py",
           "tonalfit.py","frontier.py","evidence/crownfit.json","crownfit.py")
    return {**c.sources(),**{k:sha(D/k)for k in kinds}}


def united(g):
    size=len(g)-4
    ids=stable(g,list(range(size)))
    base=g[np.ix_(ids,ids)]
    cross=g[:size,ids]
    residual=g[:size,:size]-cross@np.linalg.solve(base,cross.T)
    err=float(abs(residual).max())
    assert err<1.e-8
    return dict(solution=projection(g,ids,GOAL),max_residual=err)


def run(folder):
    inputs=pins()
    data=list(bank(folder))
    l,v=features(*(y[:6]for y in data[0][:3]))
    forms,cache=blocks(data,(len(l),len(v)))
    g=forms.mean(0)
    exp=design(g,l,v)
    for key,d in exp.items():
        print(key,flush=True)
        d["history"]=trial(g,d["ids"],cache)
        d["summary"]=compare(d)
    previous=read("crownfit")
    assert previous["phase"]==0 and previous["tiles"]==96
    controls={k:compare(previous["experiments"][k])for k in ("peak/7.46","peak/7.38")}
    assert inputs==pins()
    return dict(phase=0,tiles=96,styles=list(c.STYLES),columns=COLUMNS,stages=list(fit.STAGES),
       goal=GOAL.tolist(),pins=inputs,light=list(l),directions=list(v),grams=forms.tolist(),
       controls=controls,experiments=exp,combined=united(g))


def raw(g,ids,w):
    score=w@g[np.ix_(ids,ids)]@w-2.*w@g[ids,-4:]+g.diagonal()[-4:]
    return np.sqrt([score[0],score[2],w@g[np.ix_(ids,ids)]@w,score[1]])


def verify(d):
    assert d["phase"]==0 and d["tiles"]==96 and d["styles"]==list(c.STYLES)
    assert d["columns"]==COLUMNS and d["stages"]==list(fit.STAGES)
    assert d["goal"]==GOAL.tolist() and d["pins"]==pins()
    l,v=features(*(np.ones((1,3)),)*3)
    assert (d["light"],d["directions"])==(list(l),list(v))
    forms=np.array(d["grams"])
    width=len(l)+len(v)+4
    assert forms.shape==(3,width,width)
    assert np.isfinite(forms).all() and np.max(abs(forms-forms.transpose(0,2,1)))<1.e-8
    assert np.linalg.eigvalsh(forms).min()>-1.e-8
    g=forms.mean(0)
    assert d["combined"]==united(g)
    ref=read("crownfit")
    assert ref["phase"]==0 and ref["tiles"]==96 and ref["columns"]==COLUMNS
    assert d["controls"]=={k:compare(ref["experiments"][k])for k in ("peak/7.46","peak/7.38")}
    expected=design(g,l,v)
    assert tuple(d["experiments"])==tuple(expected)
    for key,r in d["experiments"].items():
        assert r["summary"]==compare(r)
        for field,val in expected[key].items():assert r[field]==val
        assert r["selected"]["N3"]>=r["full"]["N3"]-1.e-9
        assert r["full"]["N3"]>=d["combined"]["solution"]["N3"]-1.e-9
        lim=GOAL.copy()
        assert 1<=len(r["history"])<=12
        for j,t in enumerate(r["history"]):
            try:sol=projection(g,r["ids"],lim)
            except ValueError as exc:
                assert j==len(r["history"])-1 and t==dict(reason=str(exc),levels=lim.tolist(),passed=False)
                break
            w=np.rint(8192.*np.asarray(sol["weights"]))/8192.
            assert sol==t["solution"] and w.tolist()==t["weights"]
            np.testing.assert_allclose(t["measures"]["raw"],[raw(b,r["ids"],w)for b in forms],atol=1.e-9,rtol=0.)
            slack=fit.margin(t["measures"],GOAL[None,:])[0]
            assert t["slack"]==slack.tolist() and t["passed"]==bool(slack.min()>=0.)
            if t["passed"]:assert j==len(r["history"])-1
            lim=fit.tighten(lim,slack)
            for m,z,ctrl in zip(t["measures"]["projected"],t["diag"],
                      ref["experiments"]["peak/7.38"]["history"][-1]["diag"],strict=True):
                assert 0<=z["lost_exact"]<=z["exact"]==ctrl["exact"]
                assert z["lost_exact"]<=z["reduced"]<=373248
                assert min(z["colour"],z["light"])>=0.
                assert abs(m[-1]**2-z["colour"]-z["light"])<1.e-9


if __name__=="__main__":
    if not __debug__:raise RuntimeError("Denetimler açık olmalı")
    if len(sys.argv)==2:
        doc=run(Path(sys.argv[1]))
        verify(doc)
        write("forkfit",doc)
    else:verify(read("forkfit"))
