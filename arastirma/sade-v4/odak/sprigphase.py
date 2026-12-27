"""Common/16, three half-strength scalar terms, and a blue-phase readout. No refit."""
from pathlib import Path
import sys
import numpy as np
import sprigjoint as joint
from summary import D,read,sha,write

carry,st = joint.sc,joint.st
sc,cell,bank = carry.sc,carry.cell,carry.bank
NAMES = ("common","blue","phase")
BLUE = [3,12,14]
STAGES = carry.STAGES
EPS = 1.e-10


def sources():
    names = ("sprigphase.py","test_sprigphase.py","sprigscreen.py","stylepair.py","lockfit.py",
             "lockops.py","rgbprojection.py","tonalfit.py","calibration.py","sparsegrey.py",
             "gladefit.py","groveplan.py","../koruma/pins.json","evidence/sprigjoint.json",
             "evidence/sprigscreen.json","evidence/stylepair.json")
    return {**joint.pins(),**{k:sha(D/k) for k in names}}


def weights():
    base = read("sprigjoint")["trials"]["common/16"][-1]
    assert base["passed"] and len(base["weights"])==22
    w = np.array(base["weights"])
    u = w.copy()
    u[BLUE] *= .5
    return w,u,w


def phase(q,e,y):
    # Change only the secondary RGB reference of the joint integer choice.
    # The target, legal interval and subsequent carrier still use the original y.
    h = sc.code(q,e,"sum")
    bias = .5*(h[:,2:3]-(255.*q+255.*e)[:,2:3])
    lo,hi = cell.bounds(q)
    a,b = q+lo,q+hi
    k = cell.joint(255.*y-bias,cell.encode(a),cell.encode(b),cell.opp(h))
    active = (y!=q).any(-1,keepdims=True)
    k = np.where(active,k,cell.encode(q))
    left = np.maximum(-.4375,(255.*a-k).max(-1,keepdims=True))
    right = np.minimum(.4375,(255.*b-k).min(-1,keepdims=True))
    c = np.clip((255.*y-k).mean(-1,keepdims=True),left,right)
    z = np.where(active&(left<=right),np.clip((k+c)/255.,a,b),cell.carry(y,k,a,b))
    assert np.all((a<=z)&(z<=b)) and np.array_equal(cell.encode(z),k)
    return z


def response(x,p,q,m,w,name):
    e,d,y = sc.outputs(m,x,p,q,"signed",w)
    t = phase(q,e,y) if name=="phase" else carry.carry(q,e,y,"common")
    return t,d,y,sc.code(q,e,"sum")


def limits(scores,ref):
    cost = np.array([st.targets(scores[k],ref,"no_loss") for k in STAGES])
    pooled = np.sqrt(np.square(np.array([scores[k] for k in STAGES])).mean(1))
    return dict(measures=scores,pooled=pooled.tolist(),costs=cost.tolist(),passed=bool(cost.max()<0.),
                failed=np.argwhere(cost>=0.).tolist())


def training(folder,ws):
    ref = read("stylepair")["reference"]
    scores = {key:{k:[] for k in STAGES} for key in NAMES}
    for style,(m,r) in zip(st.STYLES,sc.gf.data(folder),strict=True):
        x,p,q,n1,n3 = r
        np.testing.assert_allclose(st.reference(folder,style,r),ref[st.STYLES.index(style)],atol=EPS,rtol=0.)
        for name,w in zip(NAMES,ws,strict=True):
            t,d,_,_ = response(x,p,q,m,w,name)
            series = list(carry.stages(q,t-q))
            series[0] = q+d
            np.testing.assert_array_equal(series[5],cell.encode(t)/255.)
            for k,v in zip(STAGES,series,strict=True):
                scores[name][k].append(carry.stats(v,x,q,n1,n3).tolist())
    return {k:limits(v,ref) for k,v in scores.items()}


def split(h,k,y,bad):
    # Before/after pairs at the same RGB-stable addresses. Separate the
    # single-channel desired code step from the shared integer step.
    h,k,y = (v[bad] for v in (h,k,y))
    dh,dk = (v[:,1]-v[:,0] for v in (h,k))
    c = (k-h)[...,1]
    exact = ((k-h)==c[...,None]).all((1,2))
    dc = c[:,1]-c[:,0]
    mean = (255.*y-h).mean(-1)
    larger = (abs(mean-c)>.5+EPS).any(-1)
    mixed = exact&(abs(dc)==1)&(abs(dh).sum(-1)==1)&(dc==dh.sum(-1))
    same = exact&(abs(dc)==2)&(dh==0).all(-1)
    assert np.array_equal(dk[exact],(dh+dc[:,None])[exact])
    return dict(total=len(h),matched=int(exact.sum()),outside_nearest=int(larger.sum()),
                mixed=int(mixed.sum()),by_channel=(dh[mixed]!=0).sum(0).tolist(),
                pure=int(same.sum()),other=int((~(mixed|same)).sum()),
                negative=[int((m&(dc<0)).sum()) for m in (mixed,same)],
                directions=np.bincount(np.flatnonzero(bad)//bank.N,minlength=6).tolist())


def motion(ws):
    def sample(raw):
        z = raw/1020.
        x,p,q = z[:,:,1,1].transpose(1,0,2)
        m = carry.matrix(x,p,q)
        a = [response(x,p,q,m,w,key) for key,w in zip(NAMES,ws,strict=True)]
        return np.stack([z[0] for z in a],1),a[0][2],a[0][3],cell.encode(carry.v3(z))
    raw = bank.samples()
    assert bank.digest(raw)==bank.PIN
    base = sample(raw)
    old,y,h,ref = (np.concatenate([a]*6) for a in base)
    prev = cell.encode(old)
    results = {}
    for label,moves in zip(bank.CASES,bank.MOVES,strict=True):
        items = []
        for move in moves:
            u = raw.copy()
            u[:,1:,1,1] += move
            items.append(sample(u))
        new,t,j,v = map(np.concatenate,zip(*items,strict=True))
        code = cell.encode(new)
        stable = carry.delta(ref,v)==0
        fixed = (ref==v).all(-1)
        row = results[label] = {}
        for key,mask,value in (("raw",stable,255.*carry.delta(old,new)),("colour",stable,carry.delta(prev,code)),
                               ("rgb",fixed,abs(prev-code).max(-1))):
            bad = value>1.+EPS
            select = bad&mask[:,None]
            row[key] = dict(stable=int(mask.sum()),over=select.sum(0).tolist(),
                    added=(select&~select[:,:1]).sum(0).tolist(),gone=(~select&select[:,:1]).sum(0).tolist(),
                    peak=value[mask].max(0).tolist(),all=bad.sum(0).tolist(),
                    same_colour=(select&(carry.delta(prev,code)==0)).sum(0).tolist())
        if label=="P":
            keys = [np.stack(pair,1) for pair in ((h,j),(prev[:,0],code[:,0]),(y,t))]
            rgb = fixed&(abs(prev[:,0]-code[:,0]).max(-1)>1)
            row["split"] = split(*keys,rgb)
            assert row["split"]["total"]==row["rgb"]["over"][0]
    return dict(results=results,bank=bank.PIN,centres=bank.N,
                rms=np.sqrt(np.mean((255.*(base[0]-base[0][:,:1]))**2,axis=(0,2))).tolist())


def run(folder):
    pins = sources()
    ws = weights()
    doc = dict(inputs=pins,tiles=96,phase=0,methods=list(NAMES),columns=list(st.COLUMNS),
        styles=list(st.STYLES),stages=list(STAGES),goals=st.GOAL.tolist(),ref=read("stylepair")["reference"],
        weights=[w.tolist() for w in ws],training=training(folder,ws),motion=motion(ws))
    assert pins==sources()
    return doc


def verify(doc):
    assert doc["inputs"]==sources() and (doc["tiles"],doc["phase"])==(96,0)
    assert doc["methods"]==list(NAMES) and doc["columns"]==list(st.COLUMNS)
    assert doc["styles"]==list(st.STYLES) and doc["stages"]==list(STAGES)
    assert doc["ref"]==read("stylepair")["reference"] and doc["goals"]==st.GOAL.tolist()
    assert doc["weights"]==[w.tolist() for w in weights()]
    assert tuple(doc["training"])==NAMES
    assert doc["motion"]["bank"]==bank.PIN and doc["motion"]["centres"]==bank.N
    old = read("sprigjoint")["trials"]["common/16"][-1]
    for k,row in doc["training"].items():
        assert tuple(row["measures"])==STAGES
        assert limits(row["measures"],doc["ref"])==row
        if k=="common":
            np.testing.assert_allclose(row["costs"],old["costs"],rtol=0.,atol=EPS)
            for stage in STAGES:
                np.testing.assert_allclose(row["measures"][stage],old["measures"][stage],rtol=0.,atol=EPS)
    prior = read("sprigscreen")
    idx = prior["names"].index("common/16")
    for tag,rows in prior["results"].items():
        for key,x in rows.items():
            y = doc["motion"]["results"][tag][key]
            assert y["stable"]==x["stable"] and y["over"][0]==x["over"][idx]
            assert abs(y["peak"][0]-x["peak"][idx])<EPS
            np.testing.assert_array_equal(np.subtract(y["over"],y["over"][0]),np.subtract(y["added"],y["gone"]))


if __name__=="__main__":
    if not __debug__:
        raise RuntimeError("Denetimler açık olmalı")
    if len(sys.argv)>1:
        record = run(Path(sys.argv[1]))
        verify(record)
        if "--write" in sys.argv:
            write("sprigphase",record)
        else:
            assert read("sprigphase")==record
    else:
        record = read("sprigphase")
        verify(record)
        assert motion(weights())==record["motion"]
    for k,r in record["training"].items():
        print(k,r["passed"],r["failed"])
    print(record["motion"]["results"]["P"]["split"])
