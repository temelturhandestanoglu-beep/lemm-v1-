"""Prism 3.00. Four crossed event/lamp streams. No model is loaded on import."""
import argparse
import json
import os
from pathlib import Path
import runpy
import sys
from types import SimpleNamespace

if __name__=="__main__":
    sys.dont_write_bytecode = True
    for key in ("OPENBLAS_NUM_THREADS","OMP_NUM_THREADS","MKL_NUM_THREADS","NUMEXPR_NUM_THREADS"):
        os.environ[key] = "1"
import numpy as np

D = Path(__file__).resolve().parent
OUT = D/"evidence/prism.json"
G = SimpleNamespace(**runpy.run_path(str(D/"prism_scene.py")))
A = SimpleNamespace(**runpy.run_path(str(D/"canopy.py")))
bind,C,V,R,EPS,CODES = A.bind,A.C,A.V,A.R,A.EPS,A.CODES
SCENE = "389808f58fadaf5e6f1abc63831c900986dc8e5309d189eb71392d4e1253b09e"
BASE = ("V3","shield","willow","larch","elm","cedar")
NEW = ("ash","birch","beech","maple")
NAMES = [*BASE,*NEW]
MATCH = tuple((k,v) for v in ("elm","cedar") for k in NEW)+(("birch","ash"),("maple","beech"))
TRIPLES = tuple(k+str(j) for k in ("open","reopen","rise","fall") for j in range(3))
PAIR = ("clear","flat","reveal","flat_reveal","fine_reveal","flat_trail","near","shadow",
        "full_wrong_wall","other","full_other","entirely_other","full_entirely_other",
        "final_wall",*(k for k in TRIPLES if k.startswith(("open","reopen"))))
DETAIL = ("all","thin","fine","reveal","final","full","full_wrong")
CONTROL = ("all","valid","clear","shadow","full_wrong","full_wrong_wall","flat_trail",
           "halt","final","final_wall","last","after",*TRIPLES)
CROSS = ("clear","flat_trail","full_wrong_wall","after","final","last",*TRIPLES)
POST = ("after","fall0","fall1","fall2","final","last")
CONTRAST = ("all","partial","full","full_wrong","reveal","reopen0","thin","final")
BACKGROUND = dict(event="wall",dark="blank")
UNLIT = dict(event="dark",wall="blank")

# Reuse the exact signed patch, RMS, detail, pair and step definitions.
comparison = bind(R.comparison,G=G,envelope=bind(R.envelope,G=G))
paired = bind(C.paired,PAIR=PAIR)
detail = bind(C.detail,DETAIL=DETAIL)
control_detail = bind(C.detail,DETAIL=("all","final","full_wrong"))
empty_peaks = bind(R.empty_peaks,G=G)


def sources():
    files = ["prism_scene.py","prism.py","glademodel.py","gladeplan.py","evidence/gladepair.json"]
    return {**A.sources(),**{p:V.sha(D/p) for p in files}}


def check_scene():
    assert V.sha(D/"prism_scene.py")=="8324951bd919898719b9026ea5d119aff90e8d607cb72e5e5bd5b6a65cfceb3e"
    assert V.sha(D/"canopy.py")=="2fbe5909437dd8190cce126160a16306fffe88feef1282767ce569ac7ac43e9e"
    assert (G.WARM,G.MARGIN,G.PATCH,G.EPS)==(V.scene.WARM,V.scene.MARGIN,V.scene.PATCH,EPS)
    result = G.check()
    assert result["sha256"]==G.PIN==SCENE
    return result


def load():
    return SimpleNamespace(q=V.load_path("../koruma/quiet/quiet.py"),shield=V.load_path("../eksen/axis.py"),
                           grove=V.load_path("grovemodel.py"),crown=V.load_path("crownmodel.py"),
                           glade=V.load_path("glademodel.py"))


def display(t,m,check):
    memo = m.memo
    assert len(t)==10 and t[3] is None
    assert all(not a.flags.writeable for a in t if isinstance(a,np.ndarray))
    key = V.digest(t)
    # Only identical full tuples within the same four-stream case can repeat.
    # Keep the sentinel checks independent of this shortcut.
    if not check and key in memo:
        return key,memo[key]
    shield = m.shield.batch(t)["shield"]
    grove,crown = m.grove.batch(t),m.crown.batch(t)
    new = m.glade.batch(t)
    assert tuple(new)==NEW
    both_zero = (t[7]==1.)&(t[8]==0.)
    for a,b in zip(NEW[::2],NEW[1::2],strict=True):
        np.testing.assert_array_equal(new[a][both_zero],new[b][both_zero])
    if check:
        dummy = np.broadcast_to([.017,-.021,.067],t[0].shape)
        changed = m.glade.batch((*t[:3],dummy,*t[4:]))
        for name in NEW:
            np.testing.assert_array_equal(new[name],changed[name])
    assert key==V.digest(t)
    y = np.stack((t[2]+m.q.boost(*t[:3]),shield,grove["willow"],grove["larch"],
                  crown["elm"],crown["cedar"],*new.values()),2)
    assert y.shape==(*t[0].shape[:2],len(NAMES),3)
    assert np.isfinite(y).all() and -EPS<=y.min() and y.max()<=1.+EPS
    if key in memo:
        np.testing.assert_array_equal(y,memo[key])
    memo[key] = y
    return key,y


stream = bind(R.F.stream,G=G,display=display)


def masks(data,which,guide):
    _,_,z,groups,_ = data
    if which in BACKGROUND:
        return {k:v for k,v in {**z,**groups[guide]}.items() if k not in ("rise","fall")}
    return {k:z[k] for k in CONTROL}


def check_light(images,targets,d):
    for source in (images,targets):
        for lit,dark in UNLIT.items():
            np.testing.assert_array_equal(source[lit][~d["lamp"]],source[dark][~d["lamp"]])


def contrast(y,goal,zones,idx,phase):
    # Fern's same-location comparison with current method indices.
    slot = np.broadcast_to((np.arange(len(y))[:,None,None]+phase)%2,y.shape[:3])
    right,left = zip(*[(NAMES.index(k),NAMES.index(v)) for k,v in MATCH],strict=True)
    err = y-goal[...,None,:]
    result = {}
    for tag in CONTRAST:
        mask = zones[tag]
        e,s = err[mask],slot[mask]
        coords = np.argwhere(mask)
        row = result[tag] = dict(n=len(e),slots=np.bincount(s,minlength=2).tolist())
        for k,z in (("mae",abs(e).mean(-1)),("colour",abs(V.opponent(e)).mean(-1))):
            diff = z[:,right]-z[:,left]
            out = row[k] = dict(sum=diff.sum(0).tolist(),worse=(diff>EPS).sum(0).tolist(),
                                better=(diff < -EPS).sum(0).tolist(),
                                by_slot=[diff[s==j].sum(0).tolist() for j in G.PHASES],peaks=[])
            for j,i in enumerate(diff.argmax(0)):
                t,b,a = map(int,coords[i])
                out["peaks"].append([float(diff[i,j]),float(z[i,left[j]]),float(z[i,right[j]]),idx,t,a,b])
    return result


def response(error,which,zones,rows,top,idx):
    # First remove each stream's own three-pass target. On POST the raw
    # targets for lit and unlit already match, including every neighbour.
    delta = error[which]-error[UNLIT[which]]
    def add(name,value,groups):
        for tag in groups:
            mask = zones[tag]
            coords = np.argwhere(mask)
            e = value[mask]
            row = rows[tag]
            for suffix,signal in (("rgb",e),("colour",V.opponent(e))):
                key = name+"_"+suffix
                row[key] = abs(signal).mean((0,2)).tolist()
                peak = abs(signal).max(-1)
                A.count_event(row,key,peak)
                V.extrema(top[tag],key,peak,coords,idx)
    add("post",delta,POST)
    if which=="event":
        add("interaction",delta-(error["wall"]-error["blank"]),CROSS)


def case(geometry,op,phase,guide,models,idx,peaks):
    images,guides,_,_,d = geometry
    state = SimpleNamespace(**vars(models),memo={})
    streams = {k:stream(images[k],guides[k][guide],d["trust"],op,phase,state) for k in G.STREAMS}
    check_light(images,{k:q[1] for k,q in streams.items()},d)
    result = {}
    for k,(raw,target,digest) in streams.items():
        rec = result[k] = dict(inputs=digest,frames=len(raw),target=V.digest((target,)).hex(),
                                controls=V.digest((raw[...,:len(BASE),:],)).hex(),
                                outputs=V.digest((raw,)).hex())
        if k=="event":
            rec["contrast"] = {}
    for code in CODES:
        ys = {k:C.encode(v[0],code) for k,v in streams.items()}
        goals = {k:C.encode(v[1],code) for k,v in streams.items()}
        error = {k:ys[k]-goals[k][...,None,:] for k in G.STREAMS}
        for k in G.STREAMS:
            z = masks(geometry,k,guide)
            top = peaks[k][code]
            y,goal = ys[k],goals[k]
            rows = result[k][code] = comparison(y,goal,guides[k]["exact"],z,idx,top)
            (detail if k in BACKGROUND else control_detail)(y,goal,z,rows,top,idx)
            still = z["final"]
            np.testing.assert_array_equal(images[k][still],np.roll(images[k],1,axis=0)[still])
            V.events(rows["final"],y,still,top.setdefault("final_steps",{}),idx)
            if k in BACKGROUND:
                back = BACKGROUND[k]
                diff = y-ys[back]
                paired(diff,goal-goals[back],z,rows,top,idx)
                clear = z["clear"]&np.roll(z["clear"],1,axis=0)
                V.events(rows["clear"],diff,clear,top.setdefault("clear_steps",{}),idx)
            if k in UNLIT:
                response(error,k,z,rows,top,idx)
            if k=="event":
                result[k]["contrast"][code] = contrast(y,goal,z,idx,phase)
    return result


# Preserve Canopy's ordering, source and scene recheck, and peak address format.
run = bind(A.run,G=G,NAMES=NAMES,MATCH=MATCH,sources=sources,check_scene=check_scene,
           load=load,empty_peaks=empty_peaks,case=case)


if __name__=="__main__":
    if not __debug__:
        raise RuntimeError("Run without -O")
    app = argparse.ArgumentParser(description=__doc__)
    app.add_argument("--check",action="store_true")
    args = app.parse_args()
    result = run()
    if args.check:
        assert result==json.loads(OUT.read_text())
        print("prism.json matched")
    else:
        OUT.write_text(json.dumps(result,separators=(",",":"),allow_nan=False)+"\n")
        print(OUT)
