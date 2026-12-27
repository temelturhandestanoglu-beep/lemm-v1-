"""Aynı tek adımlarda yansımanın ham renk sınırını ve saklama etkisini ölç."""
import sys
import guardprobe as g
import numpy as np
import orbitband as b
from summary import D,read,write,sha

bank=g.bank
BASE=("olive","guard.turn")
NEW=("zero","free","low","high")
NAMES=BASE+NEW
PRIOR={"ORBITBAND-PLAN.md":"79f8e3435d0c68638bb9265a45429ffff8be2c589323df52f7faeb155123f186",
       "evidence/guardprobe.json":"49767d0b4a7bc87a6db858e6d2f23e726faffb7135d18552b9a3cba04b22cba5"}
FIELDS=tuple(k+"_"+m for k in g.STAGES for m in ("colour","rgb"))

def sources():
    assert all(sha(D/k)==v for k,v in PRIOR.items())
    files=("orbitband.py","test_orbitband.py","evidence/orbitband.json",
           "orbitbandprobe.py","test_orbitbandprobe.py")
    return {**PRIOR,**g.sources(),**{k:sha(D/k) for k in files}}

def params():
    trials=read("orbitband")["trials"]
    assert tuple(b.CASES)==tuple(trials)==NEW
    out={}
    for key in NEW:
        row=trials[key][-1]
        w=np.asarray(row["w"],dtype=float)
        assert w.shape==(30,) and np.isfinite(w).all()
        limits=1.-b.margins(w)
        out[key]=dict(w=w.tolist(),valid=bool(b.valid(w)),training=bool(row["passed"]),
                      limits=dict(zip(bank.CASES,limits.tolist(),strict=True)))
    return out

def display(x,p,q,current,old):
    prior=g.display(x,p,q,old)
    out={n:prior[n] for n in (*BASE,"turn/0.25")}
    m,h=b.design(x,p,q)
    for n,r in current.items():
        d=b.output(m,h,np.asarray(r["w"]))
        assert d.shape==q.shape and np.isfinite(d).all()
        out[n]=g.stages(q,d)
        # Ortak ışığı ve eğitim tasarımını kullanmadan aynı renk farkını yeniden kur.
        a=p-x
        w=np.asarray(r["w"])
        y=q+g.old.m.signed(a,w[17:23])-g.old.m.signed(a+(q-x),w[23:29])+w[29]*b.mirror(a,q-p)
        np.testing.assert_allclose(g.old.opp(out[n]["raw"]),g.old.opp(255.*y),rtol=0.,atol=1.e-11)
    return out

def raw_colour(a,b):
    # Önce RGB adımı, sonra kanal farkı. Ana sayaç ters işlem sırasını kullanır.
    d=b-a
    return np.maximum(abs(d[:,0]-d[:,1]),abs(d[:,2]-d[:,1]))

def checks(rows,current):
    out={}
    for n,r in current.items():
        selected=[v[n]["all"] for v in rows.values()]
        total=sum(t["n"] for t in selected)
        violations=sum(t["raw_colour"] for t in selected)
        peak=max(t["peak"]["raw_colour"]["value"] for t in selected)
        assert total==18*bank.N
        analytic=all(v[n]["all"]["peak"]["raw_colour"]["value"]<=r["limits"][label]+1.e-10
                     for label,v in rows.items())
        out[n]=dict(steps=total,peak=peak,over=violations,valid=r["valid"],under_limit=analytic,
                    raw_passed=r["valid"] and violations==0 and analytic,training=r["training"])
    return out

def run():
    pins=sources()
    patches=bank.samples()
    assert bank.digest(patches)==bank.PIN
    current,old=params(),g.weights()
    def show(v):
        x,p,q=v[:,:,1,1].transpose(1,0,2)/1020.
        return display(x,p,q,current,old)
    before=show(patches)
    first=g.old.quant(g.old.v3(patches/1020.))
    rows={}
    for label,moves in zip(bank.CASES,bank.MOVES,strict=True):
        group=rows[label]={n:{tag:{} for tag in g.MASKS} for n in NAMES}
        for move in moves:
            trial=patches.copy()
            trial[:,1:,1,1]+=move
            after=show(trial)
            masks=g.masks(first,g.old.quant(g.old.v3(trial/1020.)))
            values={n:g.steps(before[n],after[n]) for n in before}
            for n in NAMES:
                if n in NEW:
                    direct=raw_colour(before[n]["raw"],after[n]["raw"])
                    np.testing.assert_allclose(direct,values[n]["raw_colour"],rtol=0.,atol=1.e-11)
                    np.testing.assert_array_equal(direct>g.LIMIT,values[n]["raw_colour"]>g.LIMIT)
                reference=values["turn/0.25" if n=="guard.turn" else "guard.turn"]
                for tag,select in masks.items():
                    g.collect(group[n][tag],values[n],select,move,reference)
        for n in ("olive",*NEW):
            for t in group[n].values():
                t["vs_guard"]=t.pop("vs_turn")
    return dict(inputs=pins,bank=bank.PIN,centres=bank.N,params=current,rows=rows,
                checks=checks(rows,current))

def verify(data):
    previous=read("guardprobe")
    assert g.verify(previous)
    assert data["inputs"]==sources() and data["bank"]==bank.PIN and data["centres"]==bank.N
    assert data["params"]==params() and tuple(data["rows"])==tuple(bank.CASES)
    assert data["checks"]==checks(data["rows"],data["params"])
    for label,moves in zip(bank.CASES,bank.MOVES,strict=True):
        rows=data["rows"][label]
        ref=previous["rows"][label]
        assert tuple(rows)==NAMES and rows["guard.turn"]==ref["guard.turn"]
        for tag in g.MASKS:
            assert {k:v for k,v in rows["olive"][tag].items() if k!="vs_guard"}==ref["olive"][tag]
        for n,record in rows.items():
            assert tuple(record)==g.MASKS
            for tag,t in record.items():
                prior=rows["guard.turn"][tag]
                assert t["n"]==prior["n"] and tuple(t["peak"])==FIELDS
                assert t["both"]+t["opposing"]==t["byte_colour"] and t["opposing"]>=0
                assert 0<=t["both"]<=min(t["byte_rgb"],t["byte_colour"])
                for metric in FIELDS:
                    value=t[metric]
                    assert 0<=value<=t["n"]
                    assert record["rgb"][metric]<=record["colour"][metric]<=record["all"][metric]
                    top=t["peak"][metric]
                    assert 0<=top["index"]<bank.N and top["move"] in moves.tolist()
                    assert 0.<=top["value"] and (top["value"]>g.LIMIT)==bool(value)
                    if n=="guard.turn":continue
                    change=t["vs_guard"][metric]
                    added,removed=change["added"],change["removed"]
                    assert value==prior[metric]+added-removed
                    assert 0<=added<=min(value,t["n"]-prior[metric])
                    assert 0<=removed<=min(prior[metric],t["n"]-value)
                    for key in ("added","removed"):
                        a,c,d=(record[z]["vs_guard"][metric][key] for z in g.MASKS)
                        assert 0<=d<=c<=a
    return True

if __name__=="__main__":
    if not __debug__:raise RuntimeError("Denetimler açık olmalı")
    if sys.argv[1:]==["--rerun"]:
        result=run()
        assert verify(result)
        write("orbitbandprobe",result)
    elif sys.argv[1:]==["--check"]:assert run()==read("orbitbandprobe")
    elif sys.argv[1:]:raise SystemExit("--rerun veya --check")
    assert verify(read("orbitbandprobe"))
