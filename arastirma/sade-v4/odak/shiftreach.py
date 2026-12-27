"""SHIFTBAND ikinci tohumunda tamsayı renk hedeflerinin birlikte erişilebilirliği."""
import os,sys
for var in ("OPENBLAS_NUM_THREADS","MKL_NUM_THREADS","OMP_NUM_THREADS","BLIS_NUM_THREADS"):
    os.environ[var]="1"
if hasattr(os,"sched_getaffinity"):
    os.sched_setaffinity(0,{min(os.sched_getaffinity(0))})
sys.dont_write_bytecode=True
import numpy as np
import shiftband as sb
import cell
from summary import D,read,write,sha

METHODS=("16/0","16/2500","hazel")
SEED=776802
N=8192
EPS=1.e-10
PINS={"shiftband.py":"802c761d4e518c11e4ebcc9511aa35ef3cdc14f15219c75731886f3ec7b21fb5",
      "evidence/shiftband.json":"75ecf46e29457611d4fcdda5a59cdf155e9393777f15923053e2946e82439ded"}


def interval(c,lo,hi):
    """Hedefin bütün kanal farklarını koruyan tam sayı eklemeleri."""
    return (lo-c).max(-1),(hi-c).min(-1)


def joint(left,right):
    """İki renk hedefi ve tüm RGB hareketleri için gerekli ve yeterli tamsayı aralıkları."""
    c,a,b=left
    d,u,v=right
    l,h=interval(c,a,b)
    j,k=interval(d,u,v)
    delta=d-c
    low=np.maximum(j-h,-1-delta.min(-1))
    high=np.minimum(k-l,1-delta.max(-1))
    both=(l<=h)&(j<=k)
    ok=both&(low<=high)
    # Somut tanık. İzin verilen değişimler arasından sıfıra en yakınını kullan.
    step=np.clip(0,low,high)
    start=np.maximum(l,j-step)
    return both,ok,c+start[...,None],d+(start+step)[...,None]


def nearest(c,lo,hi):
    """Her tamsayı yeşil için en iyi R ve B tektir. Tüm eşitlikler dahil."""
    target=cell.opp(c)
    width=int((hi[:,1]-lo[:,1]).max())+1
    green=np.minimum(lo[:,1,None]+np.arange(width),hi[:,1,None])
    def channel(i,j):
        return np.clip(green+target[:,j,None],lo[:,i,None],hi[:,i,None])-green
    r,b=channel(0,0),channel(2,1)
    costs=np.square(r-target[:,0,None])+np.square(b-target[:,1,None])
    minimum=costs.min(1)
    pick=costs==minimum[:,None]
    u=pick.argmax(1)
    v=width-1-pick[:,::-1].argmax(1)
    ids=np.arange(len(u))
    def code(idx):
        return np.stack((r[ids,idx],np.zeros(len(u),dtype=int),b[ids,idx]),axis=-1)
    # Tepe ve dip adaylarının dışında eşit maliyetli ayrı bir renk kaçmadığını denetle.
    one,two=code(u),code(v)
    same=lambda z:(r==z[:,0,None])&(b==z[:,2,None])
    assert not np.any(pick&~same(one)&~same(two))
    return one,two,minimum


def endpoint(x,p,q):
    e=sb.j.m.signed(p-x,sb.colour)
    c=cell.nearest(255.*(q+e))
    np.testing.assert_array_equal(c,sb.sc.sc.code(q,e,"sum"))
    a,b=cell.bounds(q)
    lo,hi=cell.encode(q+a),cell.encode(q+b)
    assert np.all(lo<=hi)
    one,two,err=nearest(c,lo,hi)
    return dict(c=c,lo=lo,hi=hi,first=one,last=two,err=err,minimum=q+a,maximum=q+b)


def possible(s,t):
    def box(row,k):return row[k],row["lo"],row["hi"]
    both,ok,u,v=joint(box(s,"c"),box(t,"c"))
    np.testing.assert_array_equal(both,(s["err"]==0)&(t["err"]==0))
    # Tamsayı renk farklarını hiç sınırlamadan, kanal başına iki aralığın uzaklığı.
    any_rgb=((s["lo"]<=t["hi"]+1)&(t["lo"]<=s["hi"]+1)).all(1)
    # Her uçta bağımsız en düşük renk hatasıyla birlikte hareket mümkün mü?
    near=np.zeros(len(ok),bool)
    for x in ("first","last"):
        for y in ("first","last"):
            reachable,paired,_,_=joint(box(s,x),box(t,y))
            assert reachable.all()
            near|=paired
    assert np.all(~ok|near) and np.all(~near|any_rgb)
    assert np.all(abs(v[ok]-u[ok])<=1)
    for row,w in ((s,u),(t,v)):
        assert np.all((row["lo"][ok]<=w[ok])&(w[ok]<=row["hi"][ok]))
        np.testing.assert_array_equal(cell.opp(w[ok]),cell.opp(row["c"][ok]))
        real=np.clip(w[ok]/255.,row["minimum"][ok],row["maximum"][ok])
        np.testing.assert_array_equal(cell.encode(real),w[ok])
    return dict(both=both,ok=ok,any_rgb=any_rgb,near=near,start=u,end=v)


def classify(s,t,a,b,can):
    def actual(row,z):
        k=z["byte"]
        assert np.all((row["lo"]<=k)&(k<=row["hi"]))
        loss=np.square(cell.opp(k)-cell.opp(row["c"])).sum(1)
        np.testing.assert_array_equal(loss,row["err"])
        return k,row["lo"],row["hi"]
    reachable,same,u,v=joint(actual(s,a),actual(t,b))
    assert reachable.all() and np.all(~same|can["near"])
    assert np.all(~can["ok"]|same)
    ideal=(abs(b["ideal"]-a["ideal"])>1).any(1)
    byte=(abs(b["byte"]-a["byte"])>1).any(1)
    assert np.all(byte|same)
    # İlk gösterilmiş kod artık değiştirilemiyorsa tam hedefler hâlâ mümkün mü?
    _,fixed,w0,w1=joint((s["c"],a["byte"],a["byte"]),(t["c"],t["lo"],t["hi"]))
    assert np.all(~fixed|can["ok"])
    np.testing.assert_array_equal(w0[fixed],a["byte"][fixed])
    cases=dict(exact_safe=can["ok"],exact_conflict=can["both"]&~can["ok"],
               target_lost_same=~can["both"]&same,
               target_lost_tie=~can["both"]&~same&can["near"],
               target_lost_forced=~can["both"]&~can["near"])
    np.testing.assert_array_equal(sum(v.astype(int)for v in cases.values()),1)
    witness={}
    for name,mask in cases.items():
        ids=np.flatnonzero(byte&mask)
        if not len(ids):continue
        chosen=ids[~ideal[ids]]
        i=int(chosen[0]if len(chosen)else ids[0])
        def entry(r,z):
            return {k:w[i].tolist()for k,w in dict(c=r["c"],lo=r["lo"],hi=r["hi"],
                ideal=z["ideal"],actual=z["byte"]).items()}
        ex=witness[name]=dict(index=i,before=entry(s,a),after=entry(t,b))
        if fixed[i]:
            ex["alternative"]=[w0[i].tolist(),w1[i].tolist()]
        elif can["ok"][i]:
            ex["alternative"]=[can[k][i].tolist()for k in ("start","end")]
        elif same[i]:
            ex["alternative"]=[u[i].tolist(),v[i].tolist()]
        elif can["near"][i]:
            for key in ("first","last"):
                for k in ("first","last"):
                    _,good,l,h=joint((s[key][i],s["lo"][i],s["hi"][i]),(t[k][i],t["lo"][i],t["hi"][i]))
                    if good:ex["alternative"]=[l.tolist(),h.tolist()]
            assert "alternative"in ex
    return dict(ideal=ideal,byte=byte,any_rgb=can["any_rgb"],fixed=fixed,witness=witness,cases=cases)


def metrics(a,others):
    m={}
    for key,base in a.items():
        delta=np.vstack([x[key].astype(float)-base for x in others])
        last=abs(delta).max(1)
        colour=abs(cell.opp(delta)).max(1)
        m[key]=dict(over=int((last>1.+EPS).sum()),peak=float(last.max()),index=int(last.argmax()),
                    colour=int((colour>1.+EPS).sum()),max_colour=float(colour.max()))
    return m


def merge(rows):
    def flat(k):return np.concatenate([r[k]for r in rows])
    old,new=flat("ideal"),flat("byte")
    masks=dict(all=np.ones(len(old),bool),actual=new,incoming=new&~old,retained=new&old,saved=old&~new)
    cases={k:np.concatenate([r["cases"][k]for r in rows])for k in rows[0]["cases"]}
    log={}
    for key,pick in masks.items():
        z=log[key]={k:int((pick&v).sum())for k,v in cases.items()}
        assert sum(z.values())==int(pick.sum())
        z["count"]=int(pick.sum())
        z["fixed_exact"]=int((pick&flat("fixed")).sum())
        assert z["fixed_exact"]<=z["exact_safe"]
        z["rgb_only_conflict"]=int((pick&~flat("any_rgb")).sum())
    witnesses={}
    for axis,r in enumerate(rows):
        for name,w in r["witness"].items():
            witnesses.setdefault(name,dict(w,axis=axis))
    return dict(ideal=int(old.sum()),breakdown=log,examples=witnesses)


def pins():
    files=("shiftreach.py","test_shiftreach.py")
    return {**PINS,**{k:sha(D/k)for k in files}}


def run():
    np.testing.assert_array_equal(cell.encode(np.arange(256)/255.),np.arange(256))
    for key,h in PINS.items():assert sha(D/key)==h
    old=read("shiftband")
    for k,h in old["pins"].items():assert sha(D/k)==h,k
    assert old["test"]==N and old["seeds"][1]==sb.SEEDS[1]==SEED
    assert old["colour"]==sb.colour.tolist()
    x,p,q=sb.draw(SEED,N)
    weights={n:np.asarray(old["trials"][n][-1]["weights"] if n!="hazel"else sb.j.m.W["short"][:-6])for n in METHODS}
    def evaluate(u,v):
        return {k:sb.stages(x,u,v,sb.columns(len(w)))(w)for k,w in weights.items()}
    s=endpoint(x,p,q)
    values=evaluate(p,q)
    results={}
    for label,(dp,dq) in sb.TYPES.items():
        out=results[label]={}
        logs={k:[]for k in METHODS}
        moved=[]
        for z in np.eye(3)/255.:
            u,v=p+dp*z,q+dq*z
            t=endpoint(x,u,v)
            assert (abs(t["c"]-s["c"]).sum(1)<=1).all()
            can=possible(s,t)
            second=evaluate(u,v)
            moved.append(second)
            for name in METHODS:
                logs[name].append(classify(s,t,values[name],second[name],can))
        for name in METHODS:
            prior=old["screen"][label][name]
            r=metrics(values[name],[v[name]for v in moved])
            for stage,stats in r.items():assert stats==prior[stage],(name,label,stage)
            result=out[name]=merge(logs[name])
            assert r["ideal"]["over"]==result["ideal"] and r["byte"]["over"]==result["breakdown"]["actual"]["count"]
            split=result["breakdown"]
            assert split["all"]["count"]==3*N
            assert split["actual"]["count"]==split["incoming"]["count"]+split["retained"]["count"]
            assert result["ideal"]==split["saved"]["count"]+split["retained"]["count"]
            for key in ("exact_safe","exact_conflict","target_lost_forced","rgb_only_conflict"):
                assert split["all"][key]==out[METHODS[0]]["breakdown"]["all"][key]
    return dict(pins=pins(),seed=SEED,centres=N,moves=3*N,methods=list(METHODS),
                training={k:old["trials"][k][-1]["success"]for k in METHODS if k!="hazel"},results=results)


def verify(d):
    assert d==run()


if __name__=="__main__":
    if not __debug__:raise RuntimeError("Denetimler açık olmalı")
    if sys.argv[1:]==["--write"]:
        d=run()
        write("shiftreach",d)
    elif len(sys.argv)==1:
        d=read("shiftreach")
        verify(d)
    else:raise SystemExit("Yalnız --write ile kayıt üretilir")
    for tag,data in d["results"].items():
        for name,r in data.items():print(tag,name,r["ideal"],r["breakdown"]["actual"])
