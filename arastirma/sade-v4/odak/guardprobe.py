"""Bilinen çeyrek kodlu bankada tam güven merkezinin tek adımlı duyarlılığı."""
import os
import sys
for k in ("OPENBLAS_NUM_THREADS","MKL_NUM_THREADS","OMP_NUM_THREADS"):
    os.environ[k]="1"
import numpy as np
import orchardjac as old
import orbitfit as o
import rgbprojection as rgb
from summary import D,read,write,sha

bank=old.bank
CONTROLS={"olive":"single","plum":"fork"}
NAMES=(*CONTROLS,"fixed/0.25","turn/0.25","guard.turn")
STAGES=("raw","box","half","byte")
MASKS=("all","colour","rgb")
LIMIT=1.+1.e-10

def sources():
    paths=("guardprobe.py","test_guardprobe.py","evidence/orchardjac.json","orbitfit.py",
           "orbitguard.py","evidence/orbitguard.json","evidence/orbitfit.json","regiontail.py",
           "forkedaxis.py","slopefamily.py","sprigfit.py","gladepair.py")
    return {**old.pins(),**{k:sha(D/k) for k in paths}}

def weights():
    original=read("orbitfit")["laws"]
    fits=[original[t]["trials"]["0.25"][-1] for t in ("fixed","turn")]
    fits.append(read("orbitguard")["trials"]["turn"][-1])
    assert all(r["passed"] and r["miss"]==0 and len(r["w"])==24 for r in fits)
    return dict(zip(NAMES[2:],[r["w"] for r in fits],strict=True))

def stages(q,d):
    y=q+rgb.protect(q,d)
    assert np.all((y>=0.)&(y<=1.))
    return dict(raw=255.*(q+d),box=255.*y,half=255.*y.astype(np.float16).astype(float),
                byte=old.quant(y))

def display(x,p,q,w):
    ds=old.m.centres(x,p,q)
    out={n:stages(q,ds[key]) for n,key in CONTROLS.items()}
    base=o.base(x,p,q)
    for law,c in o.actions(p-x,q-p).items():
        if law=="rank":continue
        matrix=o.add(*base,c)
        for name in (("fixed/0.25",) if law=="fixed" else ("turn/0.25","guard.turn")):
            out[name]=stages(q,o.output(*matrix,np.asarray(w[name])))
    return out

def masks(a,b):
    return dict(all=np.ones(len(a),bool),colour=old.delta(a,b)==0,rgb=(a==b).all(-1))

def steps(a,b):
    out={}
    for key in STAGES:
        out[key+"_colour"]=old.delta(a[key],b[key])
        out[key+"_rgb"]=np.abs(a[key]-b[key]).max(-1)
    return out

def collect(row,values,select,move,prior=None):
    row["n"]=row.get("n",0)+int(select.sum())
    for metric,v in values.items():
        event=(v>LIMIT)&select
        row[metric]=row.get(metric,0)+int(event.sum())
        which=np.where(select,v,-1.)
        index=int(which.argmax())
        peak=row.setdefault("peak",{})
        if metric not in peak or which[index]>peak[metric]["value"]:
            peak[metric]=dict(index=index,move=move.tolist(),value=float(which[index]))
        if prior is not None:
            base=prior[metric]>LIMIT
            diff=row.setdefault("vs_turn",{}).setdefault(metric,dict(added=0,removed=0))
            diff["added"]+=int((event&~base).sum())
            diff["removed"]+=int((~event&base&select).sum())
    both=int(((values["byte_colour"]>LIMIT)&(values["byte_rgb"]>LIMIT)&select).sum())
    row["both"]=row.get("both",0)+both
    row["opposing"]=row["byte_colour"]-row["both"]

def run():
    patches=bank.samples()
    assert bank.digest(patches)==bank.PIN
    w=weights()
    def show(v):
        x,p,q=v[:,:,1,1].transpose(1,0,2)/1020.
        return display(x,p,q,w)
    before=show(patches)
    first=old.quant(old.v3(patches/1020.))
    rows={}
    for label,moves in zip(bank.CASES,bank.MOVES,strict=True):
        result=rows[label]={n:{s:{} for s in MASKS} for n in NAMES}
        for move in moves:
            trial=patches.copy()
            trial[:,1:,1,1]+=move
            after=show(trial)
            sel=masks(first,old.quant(old.v3(trial/1020.)))
            values={n:steps(before[n],after[n]) for n in NAMES}
            for n in NAMES:
                for tag,m in sel.items():
                    collect(result[n][tag],values[n],m,move,values["turn/0.25"] if n=="guard.turn" else None)
    return dict(inputs=sources(),bank=bank.PIN,centres=bank.N,weights=w,rows=rows)

def verify(d):
    ref=read("orchardjac")
    assert ref["inputs"]==old.pins() and ref["bank"]==d["bank"]==bank.PIN==bank.digest(bank.samples())
    assert d["inputs"]==sources() and d["centres"]==32768 and d["weights"]==weights()
    assert tuple(d["rows"])==tuple(bank.CASES)
    for label,rows in d["rows"].items():
        assert tuple(rows)==NAMES
        for name,record in rows.items():
            assert tuple(record)==MASKS
            for group,t in record.items():
                before=ref["rows"][label][CONTROLS.get(name,"single")][group]
                assert t["n"]==before["n"] and t["both"]+t["opposing"]==t["byte_colour"]
                assert 0<=t["both"]<=min(t["byte_colour"],t["byte_rgb"]) and t["opposing"]>=0
                assert tuple(t["peak"])==tuple(k+"_"+a for k in STAGES for a in ("colour","rgb"))
                for metric,peak in t["peak"].items():
                    assert 0<=record["rgb"][metric]<=record["colour"][metric]<=record["all"][metric]
                    assert 0<=t[metric]<=t["n"] and (peak["value"]>LIMIT)==bool(t[metric])
                    assert 0<=peak["index"]<bank.N and peak["move"] in bank.MOVES[list(bank.CASES).index(label)].tolist()
                    if name=="guard.turn":
                        change=t["vs_turn"][metric]
                        n0=rows["turn/0.25"][group][metric]
                        assert n0+change["added"]-change["removed"]==t[metric]
                        assert 0<=change["added"]<=t[metric] and 0<=change["removed"]<=n0
                if name in CONTROLS:
                    for field in (*t["peak"],"both","opposing"):assert t[field]==before[field]
    return True

if __name__=="__main__":
    if not __debug__:raise RuntimeError("Denetimler açık olmalı")
    if sys.argv[1:]==["--rerun"]:
        data=run()
        assert verify(data)
        write("guardprobe",data)
    elif sys.argv[1:]==["--check"]:
        assert run()==read("guardprobe")
    elif sys.argv[1:]:raise SystemExit("--rerun veya --check")
    assert verify(read("guardprobe"))
