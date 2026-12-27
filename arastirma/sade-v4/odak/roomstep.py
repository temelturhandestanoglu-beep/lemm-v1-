"""Crossroom final-iterate comparison at the frozen Crossstep addresses."""
import sys
from types import FunctionType
import numpy as np
import crossroom as room
import crossstep as prior
from summary import D,read,sha,write

BASE = ("common/16","ash","b/many/free","t/many/free")
NEW = tuple(room.KEYS)
NAMES = (*BASE,*NEW)
STAGES,bank,EPS = prior.STAGES,prior.bank,prior.EPS
# Keep the original four readouts, without recomputing unrelated trials.
controls = FunctionType(prior.evaluate.__code__,dict(vars(prior),MODELS=BASE[2:]))


def sources():
    files = ("roomstep.py","test_roomstep.py","evidence/crossroom.json","evidence/crossstep.json")
    return {**prior.sources(),**room.pins(),**{k:sha(D/k) for k in files}}


def final():
    doc = read("crossroom")
    assert doc["pins"]==room.pins() and doc["tiles"]==96 and doc["phase"]==0
    assert tuple(doc["trials"])==NEW
    ref = read("stylepair")["reference"]
    weights,_ = prior.final()
    meta = {}
    for key,row in doc["trials"].items():
        last = row["history"][-1]
        w = weights[key] = np.asarray(last["weights"])
        assert room.legal(w)
        scores = last["scores"]
        assert tuple(scores)==room.STAGES
        cost = np.array([room.st.targets(scores[t],ref,"no_loss") for t in scores])
        assert bool(cost.max()<0.)==last["passed"] and int((cost>=0.).sum())==last["miss"]
        meta[key] = dict(iteration=len(row["history"])-1,passed=last["passed"],miss=last["miss"],
                         max_sum=float(w[-30:].reshape(6,5).sum(1).max()))
    return weights,meta


def evaluate(raw,w):
    old,ref = controls(raw,w)
    x,p,q = (raw[:,:,1,1]/1020.).transpose(1,0,2)
    m = room.design(x,p)
    out = []
    for key in NEW:
        a = w[key]
        delta = (m@a[:69])[:,None]+room.chroma(x,p,q,key)@a[69:]
        y = q+prior.leaf.sc.protect(q,delta)
        out.append(prior.stages(q+delta,y,y))
    return np.concatenate((old,np.stack(out,1)),axis=1),ref


def differences(values,mask):
    # Each block compares six trials to one control at exactly the same addresses.
    # Counts for earlier stages are retained, including failures later removed.
    bad = values[mask]>1.+EPS
    after = bad[:,len(BASE):]
    data = {}
    for i,name in enumerate(BASE):
        before = bad[:,i:i+1]
        added = (~before&after).sum(0)
        gone = (before&~after).sum(0)
        kept = (before&after).sum(0)
        np.testing.assert_array_equal(added-gone,after.sum(0)-before.sum(0))
        data[name] = dict(added=added.tolist(),gone=gone.tolist(),kept=kept.tolist())
    return data


def run():
    pins = sources()
    w,meta = final()
    raw = bank.samples()
    assert bank.digest(raw)==bank.PIN
    base,ref = evaluate(raw,w)
    results,proof = {},[]
    for tag,moves in zip(bank.CASES,bank.MOVES,strict=True):
        chunks,v3 = [],[]
        for j,move in enumerate(moves):
            u = raw.copy()
            u[:,1:,1,1] += move
            y,v = evaluate(u,w)
            diff = y-base
            if tag=="Q":
                axis,sign = j//2,2*(j%2)-1
                np.testing.assert_array_equal(move[1],4*sign*np.eye(3)[axis])
                proof.append(prior.bound(diff[:,len(BASE):,0],axis,sign))
            chunks.append(prior.steps(diff))
            v3.append(prior.steps(v-ref))
        out = results[tag] = {}
        for kind in ("colour","rgb"):
            z = np.concatenate([a[kind] for a in chunks])
            r = np.concatenate([a[kind] for a in v3])
            part = out[kind] = dict(v3=dict(peak=int(r.max()),over=int((r>1).sum())))
            for label,mask in (("all",np.ones(len(r),bool)),("stable",r==0)):
                part[label] = dict(**prior.tally(z,mask),changes=differences(z,mask))
    assert pins==sources()
    return dict(inputs=pins,names=list(NAMES),stages=list(STAGES),bank=bank.PIN,centres=bank.N,
                bound=proof,trials=meta,results=results)


def verify(doc):
    assert doc["inputs"]==sources() and doc["names"]==list(NAMES) and doc["stages"]==list(STAGES)
    assert doc["bank"]==bank.PIN and doc["centres"]==bank.N and doc["trials"]==final()[1]
    old = read("crossstep")
    prior.verify(old)
    assert len(doc["bound"])==6
    for i,b in enumerate(doc["bound"]):
        assert b["n"]==bank.N and b["axis"]==i//2 and b["sign"]==2*(i%2)-1
        assert not any(b["violations"]) and max(b["own_error"])<=EPS
        assert min(b["minimum"])>=-EPS and max(b["maximum"])<=1.+EPS and max(b["pair_peak"])<=1.+EPS
    assert tuple(doc["results"])==tuple(bank.CASES)
    for tag,out in doc["results"].items():
        for kind in ("colour","rgb"):
            source = old["results"][tag][kind]
            assert out[kind]["v3"]==source["v3"]
            for subset in ("all","stable"):
                r = out[kind][subset]
                for k,v in source[subset].items():
                    if k=="n":
                        assert v==r[k]
                    else:
                        assert r[k][:len(BASE)]==[v[old["names"].index(name)] for name in BASE]
                cnt = np.asarray(r["over"])
                assert cnt.shape==(len(NAMES),len(STAGES))
                np.testing.assert_array_equal(cnt>0,np.array(r["peak"])>1.+EPS)
                np.testing.assert_array_equal(np.diff(cnt,axis=1),np.subtract(r["added"],r["gone"]))
                np.testing.assert_array_equal(cnt[:,-1],np.sum(r["first_stored"],axis=1))
                if tag=="Q":
                    assert not cnt[len(BASE):,0].any()
                for i,name in enumerate(BASE):
                    d = r["changes"][name]
                    np.testing.assert_array_equal(np.add(d["added"],d["kept"]),cnt[len(BASE):])
                    np.testing.assert_array_equal(np.add(d["gone"],d["kept"]),np.tile(cnt[i],(len(NEW),1)))


if __name__=="__main__":
    if not __debug__:
        raise RuntimeError("Assertions required")
    doc = run()
    verify(doc)
    if "--write" in sys.argv:
        write("roomstep",doc)
    else:
        assert doc==read("roomstep")
    for tag,rows in doc["results"].items():
        print(tag,[(n,a[-1],b[-1]) for n,a,b in zip(NAMES,rows["colour"]["stable"]["over"],
                                                   rows["rgb"]["stable"]["over"],strict=True)])
