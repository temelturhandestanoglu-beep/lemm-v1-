"""Crossleaf final-iterate screen. Both RGB and opponent steps, before and after storage."""
import sys
import numpy as np
import crossleaf as leaf
import glademodel as ash
import sprigcarry as carrier
from summary import D,read,sha,write

bank,cell = carrier.bank,carrier.cell
MODELS = (*leaf.TRIALS,"b/many/free/first")
NAMES = ("common/16","ash",*MODELS)
STAGES = ("raw","box","carrier","half","stored")
EPS = 1.e-10


def sources():
    names = ("crossstep.py","test_crossstep.py","evidence/crossleaf.json","evidence/sprigjoint.json",
        "evidence/sprigscreen.json","evidence/gladeprobe.json","glademodel.py","gladeplan.py",
        "evidence/gladepair.json","supportmodel.py","supportplan.py","evidence/supportfit.json",
        "arborstep.py","sprigcarry.py","sprigcell.py","cell.py","sparsegrey.py","groveplan.py",
        "test_nullprobe.py","nullprobe.py","../koruma/quiet/quiet.py")
    return {**leaf.pins(),**{k:sha(D/k) for k in names}}


def final():
    source = read("crossleaf")
    assert source["pins"]==leaf.pins() and tuple(source["trials"])==leaf.TRIALS
    assert source["tiles"]==96 and source["phase"]==0
    control = read("sprigjoint")["trials"]["common/16"][-1]
    assert control["passed"]
    weights = {"common/16":np.asarray(control["weights"])}
    index = {}
    ref = read("stylepair")["reference"]
    for label in MODELS:
        key = label.removesuffix("/first")
        hist = source["trials"][key]["history"]
        iteration = 0 if key!=label else len(hist)-1
        r = hist[iteration]
        w = weights[label] = np.asarray(r["weights"])
        assert leaf.valid(w,key)
        cost = np.array([leaf.st.targets(row,ref,"no_loss") for row in r["scores"].values()])
        assert int((cost>=0.).sum())==r["miss"] and bool(cost.max()<0.)==r["passed"]
        index[label] = dict(iteration=iteration,passed=r["passed"],miss=r["miss"],at=r["at"],
                          max_sum=float(w[46:].reshape(leaf.size(key)).sum(1).max()))
    return weights,index


def stages(raw,box,out):
    half = out.astype(np.float16).astype(float)*255.
    assert np.isfinite(raw).all() and (box>=0.).all() and (box<=1.).all()
    assert np.isfinite(out).all() and (out>=0.).all() and (out<=1.).all()
    return np.stack((raw*255.,box*255.,out*255.,half,np.rint(half)),axis=1)


def evaluate(raw,weights):
    a = raw/1020.
    x,p,q = a[:,:,1,1].transpose(1,0,2)
    m = carrier.matrix(x,p,q)
    e,d,y = leaf.sc.outputs(m,x,p,q,"signed",weights["common/16"])
    results = [stages(q+d,y,carrier.carry(q,e,y,"common"))]
    d = ash.centres(x,p,q)[ash.SELECT["ash"]]
    y = q+leaf.sc.protect(q,d)
    np.testing.assert_array_equal(y,ash.pic(x,p,q,slot=0,age=0.,gap=0.,change=0.)["ash"])
    results.append(stages(q+d,y,y))
    m = leaf.brightness(x,p)
    for label in MODELS:
        key = label.removesuffix("/first")
        d = leaf.raw(m,leaf.channels(x,p,q,key),weights[label])
        y = q+leaf.sc.protect(q,d)
        results.append(stages(q+d,y,y))
    # Only the comparison masks and reference statistics see the V3 readout.
    return np.stack(results,axis=1),cell.encode(carrier.v3(a))


def bound(z,axis,sign):
    # z has the signed raw RGB change in code units, before the box.
    d = sign*z
    own = abs(d[...,axis]-1.)
    all_pairs = np.ptp(d,-1)
    bad = (own>EPS)|(d.min(-1)<-EPS)|(d.max(-1)>1.+EPS)|(all_pairs>1.+EPS)
    assert not bad.any()
    return dict(n=len(z),axis=axis,sign=sign,minimum=d.min((0,2)).tolist(),
                maximum=d.max((0,2)).tolist(),own_error=own.max(0).tolist(),
                pair_peak=all_pairs.max(0).tolist(),violations=bad.sum(0).tolist())


def steps(diff):
    return dict(rgb=abs(diff).max(-1),colour=abs(cell.opp(diff)).max(-1))


def tally(v,mask):
    # Count by address, retaining transitions where failures disappear and return.
    i = np.flatnonzero(mask)
    a = v[i]
    over = a>1.+EPS
    counts = over.sum(0)
    before = over[:,:,:-1]
    next_ = over[:,:,1:]
    added = (~before&next_).sum(0)
    removed = (before&~next_).sum(0)
    np.testing.assert_array_equal(added-removed,np.diff(counts,axis=1))
    first = over.argmax(2)
    origin = np.stack([(over[:,:,-1]&(first==j)).sum(0) for j in range(len(STAGES))],axis=1)
    np.testing.assert_array_equal(origin.sum(1),counts[:,-1])
    worst = i[a.argmax(0)]
    address = np.stack((worst%bank.N,worst//bank.N//2,2*((worst//bank.N)%2)-1),axis=-1)
    return dict(n=len(i),over=counts.tolist(),added=added.tolist(),gone=removed.tolist(),
                first_stored=origin.tolist(),peak=a.max(0).tolist(),worst=address.tolist(),
                final_after_carrier=(over[:,:,-1]&~over[:,:,2]).sum(0).tolist())


def run():
    before = sources()
    w,trials = final()
    raw = bank.samples()
    assert bank.digest(raw)==bank.PIN
    initial,v3 = evaluate(raw,w)
    results,proof = {},[]
    for tag,moves in zip(bank.CASES,bank.MOVES,strict=True):
        portions,ref = [],[]
        for i,move in enumerate(moves):
            u = raw.copy()
            u[:,1:,1,1] += move
            cur,v = evaluate(u,w)
            diff = cur-initial
            if tag=="Q":
                axis,sign = i//2,2*(i%2)-1
                np.testing.assert_array_equal(move[1],4*sign*np.eye(3)[axis])
                proof.append(bound(diff[:,2:,0,:],axis,sign))
            portions.append(steps(diff))
            ref.append(steps(v-v3))
        out = results[tag] = {}
        for key in ("colour","rgb"):
            z = np.concatenate([r[key] for r in portions])
            r = np.concatenate([row[key] for row in ref])
            out[key] = dict(v3=dict(peak=int(r.max()),over=int((r>1).sum())),
                            all=tally(z,np.ones(len(r),bool)),stable=tally(z,r==0))
    assert sources()==before
    return dict(inputs=before,bank=bank.PIN,centres=bank.N,names=list(NAMES),stages=list(STAGES),
                trials=trials,bound=proof,results=results)


def verify(doc):
    assert doc["inputs"]==sources() and doc["bank"]==bank.PIN and doc["centres"]==bank.N
    assert doc["names"]==list(NAMES) and doc["stages"]==list(STAGES)
    assert final()[1]==doc["trials"]
    assert len(doc["bound"])==6 and sum(v["n"] for v in doc["bound"])==6*bank.N
    for i,b in enumerate(doc["bound"]):
        assert b["axis"]==i//2 and b["sign"]==2*(i%2)-1 and not any(b["violations"])
        assert max(b["own_error"])<=EPS and max(b["pair_peak"])<=1.+EPS
        assert min(b["minimum"])>=-EPS and max(b["maximum"])<=1.+EPS
    old = read("sprigscreen")
    index = old["names"].index(NAMES[0])
    glade = read("gladeprobe")
    i = glade["names"].index("ash")
    assert tuple(doc["results"])==tuple(bank.CASES)
    for tag,row in doc["results"].items():
        cm = old["results"][tag]
        ref = glade["ordinary"]["results"][tag]["100"]["0"]["all"]
        for name,stage in (("colour",4),("rgb",4),("raw",2)):
            rec = row["rgb" if name=="rgb" else "colour"]["stable"]
            assert rec["n"]==cm[name]["stable"] and rec["over"][0][stage]==cm[name]["over"][index]
            assert abs(rec["peak"][0][stage]-cm[name]["peak"][index])<=EPS
        c = row["colour"]["stable"]
        assert c["n"]==ref["stable"] and row["rgb"]["stable"]["n"]==ref["rgb_stable"]
        assert c["over"][1][2]==ref["raw_over"][i] and c["over"][1][4]==ref["new"][i]
        assert c["final_after_carrier"][1]==ref["rounding_required"][i]
        for key in ("colour","rgb"):
            for subset in ("all","stable"):
                rec = row[key][subset]
                assert rec["n"]== (6*bank.N if subset=="all" else cm[key]["stable"])
                cnt = np.asarray(rec["over"])
                assert cnt.shape==(len(NAMES),len(STAGES))
                np.testing.assert_array_equal(cnt>0,np.array(rec["peak"])>1.+EPS)
                np.testing.assert_array_equal(np.diff(cnt,axis=1),np.subtract(rec["added"],rec["gone"]))
                np.testing.assert_array_equal(cnt[:,-1],np.sum(rec["first_stored"],axis=1))
                assert not np.any(np.asarray(rec["added"])[1:,1]) and not np.any(np.asarray(rec["gone"])[1:,1])
                if tag=="Q":
                    assert not cnt[2:,0].any()


if __name__=="__main__":
    if not __debug__:
        raise RuntimeError("Assertions required")
    doc = run()
    verify(doc)
    if "--write" in sys.argv:
        write("crossstep",doc)
    else:
        assert read("crossstep")==doc
    for tag,row in doc["results"].items():
        print(tag,[f"{n}: {a[-1]}/{b[-1]}" for n,a,b in zip(NAMES,row["colour"]["stable"]["over"],
                                                                row["rgb"]["stable"]["over"],strict=True)])
