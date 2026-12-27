"""Loopshade 3.00. Independent matching of two returns to an identical frame."""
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
OUT = D/"evidence/loopshade.json"
G = SimpleNamespace(**runpy.run_path(str(D/"loopshade_scene.py")))
L = SimpleNamespace(**runpy.run_path(str(D/"latticewall.py")))
bind,P,C,V,R,EPS,CODES = L.bind,L.P,L.C,L.V,L.R,L.EPS,L.CODES
SCENE = "f6b454aa60452f46c359daafaa8195e9cbf5f122d5bd6d99622cc2fa58b5d12f"
BASE = tuple(L.NAMES)
NEW = ("olive","cherry","plum","quince")
NAMES = [*BASE,*NEW]
MATCH = tuple((k,v) for v in ("hazel","aspen") for k in NEW)+(("cherry","olive"),("quince","plum"))
HOME = tuple(f"home{i}"+k for i in (1,2) for k in ("","_wall","_covered","_exposed",
                                                    "_flat","_flat_covered","_flat_exposed"))
PAIR = ("clear","flat","reveal","hair_reveal","flat_reveal","full_wrong_wall","final_wall",
        "open0","open1","open2","shadow","glare","switch","body_on_wall",
        *(k for k in HOME if "_" in k))
CONTRAST = ("all","partial","full","full_wrong","full_lost","thin","slit","switch",
            "home1","home2","reveal","final")
CONTROL = ("all","valid","clear","final","last","final_wall","hair","thin","slit","shadow","glare",
           "motion","brake","halt","pause","reverse1","reverse2","switch","full_wrong","full_lost",*HOME)
DETAIL = ("all","thin","slit","hair","reveal","switch","home1","home2","final")
envelope = bind(R.envelope,G=G)
comparison = bind(R.comparison,G=G,envelope=envelope)
detail = bind(C.detail,DETAIL=DETAIL)
control_detail = bind(C.detail,DETAIL=("all","thin","slit","final"))
contrast = bind(P.contrast,G=G,NAMES=NAMES,MATCH=MATCH,CONTRAST=CONTRAST)
paired = bind(C.paired,PAIR=PAIR)
empty_peaks = bind(R.empty_peaks,G=G)
previous = L.display


def sources():
    files = ["loopshade_scene.py","loopshade.py","evidence/loopshade_scene.json","orchardmodel.py",
             "orchardplan.py","ORCHARD-PLAN.md","evidence/regiontail.json"]
    return {**L.sources(),**{p:V.sha(D/p) for p in files}}


def check_scene():
    assert V.sha(D/"loopshade_scene.py")=="6632e0119eb29a281cf351e861819e69ee9558e9500442598ccd0b199f9c1b0c"
    assert V.sha(D/"latticewall.py")=="e40dd128ab2ef4f36fc5d2e48262e638e74adc32c9cf6f697c960d5dfbefab9c"
    assert (G.WARM,G.MARGIN,G.PATCH,G.EPS)==(V.scene.WARM,V.scene.MARGIN,V.scene.PATCH,EPS)
    result = G.check()
    assert result["sha256"]==G.PIN==SCENE
    assert result==json.loads((D/"evidence/loopshade_scene.json").read_text())
    return result


def load():
    m = L.load()
    m.orchard = V.load_path("orchardmodel.py")
    assert tuple(m.orchard.PLAN)==NEW
    return m


def display(t,m,check):
    assert len(t)==10 and t[3] is None
    assert all(not a.flags.writeable for a in t if isinstance(a,np.ndarray))
    key = V.digest(t)
    if not check and key in m.memo:
        return key,m.memo[key]
    new = m.orchard.batch(t)
    assert tuple(new)==NEW
    fixed = (t[7]>=.999)|(t[7]==0.)|(t[8]==0.)
    for a,b in zip(NEW[::2],NEW[1::2],strict=True):
        np.testing.assert_array_equal(new[a][fixed],new[b][fixed])
    if check:
        dummy = np.broadcast_to([.017,-.021,.067],t[0].shape)
        changed = m.orchard.batch((*t[:3],dummy,*t[4:]))
        for name in NEW:
            np.testing.assert_array_equal(new[name],changed[name])
    # Only the final reference display computes V3. Its tuple must remain unchanged.
    key0,y0 = previous(t,SimpleNamespace(**{**vars(m),"memo":{}}),check)
    assert key0==key==V.digest(t)
    y = np.concatenate((y0,np.stack(tuple(new.values()),axis=2)),axis=2)
    assert y.shape==(*t[0].shape[:2],len(NAMES),3)
    assert np.isfinite(y).all() and -EPS<=y.min() and y.max()<=1.+EPS
    if key in m.memo:
        np.testing.assert_array_equal(y,m.memo[key])
    m.memo[key] = y
    return key,y


stream = bind(R.F.stream,G=G,display=display)


def masks(data,which,guide):
    _,_,z,groups,_ = data
    return {**z,**groups[guide]} if which=="event" else {k:z[k] for k in CONTROL}


def home_frames(z,anchor):
    first,last = [int(np.flatnonzero(z[k].any((1,2))).item()) for k in ("home1","home2")]
    assert G.WARM<=first<last and anchor[first]==anchor[last]<G.WARM
    assert (last-first)%2==(first-anchor[first])%2==0
    return first,last


def check_inputs(images,targets,z,anchor):
    first,last = home_frames(z,anchor)
    for source in (images,targets):
        for v in source.values():
            for i in (first,last):
                np.testing.assert_array_equal(v[i],v[anchor[i]])
        for tag in ("home1","home2","final"):
            np.testing.assert_array_equal(source["event"][z[tag]],source["steady"][z[tag]])
    clear = z["clear"]
    np.testing.assert_array_equal(images["event"][clear],images["wall"][clear])


def matched(value,name,tags,z,rows,top,idx):
    # Differences are signed before any reduction. Also measure coherent changes.
    box = V.patch(value)
    for tag in tags:
        mask = z[tag]
        coords = np.argwhere(mask)
        e,n = envelope(top[tag],value,box,mask,idx,name+"_")
        row = rows[tag]
        assert n==row["patches"]
        for suffix,signal in (("rgb",e),("colour",V.opponent(e))):
            key = name+"_"+suffix
            row[key] = abs(signal).mean((0,2)).tolist()
            peak = abs(signal).max(-1)
            P.A.count_event(row,key,peak)
            V.extrema(top[tag],key,peak,coords,idx)


def cycles(y,z,anchor,rows,top,idx):
    first,last = home_frames(z,anchor)
    # Warm images 2 and 3 are used only as phase-matched references.
    change = np.zeros_like(y)
    for t in (first,last):
        change[t] = y[t]-y[anchor[t]]
    matched(change,"cycle",HOME,z,rows,top,idx)
    change[last] = y[last]-y[first]
    matched(change,"between",tuple(k for k in HOME if k.startswith("home2")),z,rows,top,idx)


def case(geometry,op,phase,guide,models,idx,peaks):
    images,guides,_,_,d = geometry
    zones = {k:masks(geometry,k,guide) for k in G.STREAMS}
    state = SimpleNamespace(**vars(models),memo={})
    streams = {k:stream(images[k],guides[k][guide],d["trust"],op,phase,state) for k in G.STREAMS}
    check_inputs(images,{k:v[1] for k,v in streams.items()},zones["event"],d["anchor"])
    result = {}
    for k,(raw,target,digest) in streams.items():
        still = zones[k]["final"]
        np.testing.assert_array_equal(images[k][still],np.roll(images[k],1,axis=0)[still])
        rec = result[k] = dict(inputs=digest,frames=len(raw),target=V.digest((target,)).hex(),
                                controls=V.digest((raw[...,:len(BASE),:],)).hex(),
                                outputs=V.digest((raw,)).hex())
        if k=="event":
            rec["contrast"] = {}
    for code in CODES:
        ys = {k:C.encode(v[0],code) for k,v in streams.items()}
        goals = {k:C.encode(v[1],code) for k,v in streams.items()}
        for k in G.STREAMS:
            z,top = zones[k],peaks[k][code]
            y,goal = ys[k],goals[k]
            rows = result[k][code] = comparison(y,goal,guides[k]["exact"],z,idx,top)
            (detail if k=="event" else control_detail)(y,goal,z,rows,top,idx)
            cycles(y,z,d["anchor"],rows,top,idx)
            V.events(rows["final"],y,z["final"],top.setdefault("final_steps",{}),idx)
            if k=="event":
                diff = y-ys["wall"]
                paired(diff,goal-goals["wall"],z,rows,top,idx)
                clear = z["clear"]&np.roll(z["clear"],1,axis=0)
                V.events(rows["clear"],diff,clear,top.setdefault("clear_steps",{}),idx)
                matched(y-ys["steady"],"post",(*HOME,"final","last"),z,rows,top,idx)
                result[k]["contrast"][code] = contrast(y,goal,z,idx,phase)
    return result


run = bind(P.A.run,G=G,NAMES=NAMES,MATCH=MATCH,sources=sources,check_scene=check_scene,
           load=load,empty_peaks=empty_peaks,case=case)


def main(run,out):
    if not __debug__:
        raise RuntimeError("Run without -O")
    app = argparse.ArgumentParser()
    app.add_argument("--check",action="store_true")
    args = app.parse_args()
    result = run()
    if args.check:
        assert result==json.loads(out.read_text())
        print(out.name,"matched")
    else:
        out.write_text(json.dumps(result,separators=(",",":"),allow_nan=False)+"\n")
        print(out)


if __name__=="__main__":
    main(run,OUT)
