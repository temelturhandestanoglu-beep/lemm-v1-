"""Latticewall 3.00. Three crossed streams, two separately matched effects."""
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
OUT = D/"evidence/latticewall.json"
G = SimpleNamespace(**runpy.run_path(str(D/"latticewall_scene.py")))
P = SimpleNamespace(**runpy.run_path(str(D/"prism.py")))
bind,C,V,R,EPS,CODES = P.bind,P.C,P.V,P.R,P.EPS,P.CODES
SCENE = "a72e17b8c6f1b518b03209399385048e9f768c501037e70d70e27ae8ced4e925"
BASE = ("V3","shield","ash","beech")
NEW = ("hazel","holly","aspen","rowan")
NAMES = [*BASE,*NEW]
MATCH = tuple((k,v) for v in ("ash","beech") for k in NEW)+(("holly","hazel"),("rowan","aspen"))
CONTRAST = ("all","partial","full","full_wrong","full_lost","thin","crossing","uncover_actor",
            "halt1","halt2","restart","reveal","final")
CONTROL = ("all","valid","clear","final","last","final_wall","actor","fence","thin","knot",
           "halt1","pause","restart","halt2","pan","motion","full_wrong","full_lost","crossing")
DETAIL = ("all","thin","knot","actor","fence","crossing","halt1","halt2","final")
BRAKES = ("halt1","restart","halt2")
STEPS = ("clear","halt1_wall","restart_wall","halt2_wall","final_wall","open1","open2")
COMMON = (*STEPS,"flat","reveal","flat_reveal","actor_reveal","fence_reveal","joint_reveal",
          "open0","full_wrong_wall","actor_on_wall","wire_on_wall")
PAIR = dict(actor=(*COMMON,"wire_only"),fence=(*COMMON,"body_only","uncover_actor","wire_on_actor"))
WITHOUT = dict(actor="fence",fence="actor")

# Reuse Prism's RMS, temporal warp, signed patch, detail, and contrast calculations.
comparison = bind(R.comparison,G=G,envelope=bind(R.envelope,G=G))
detail = bind(C.detail,DETAIL=DETAIL)
control_detail = bind(C.detail,DETAIL=("all","thin","final"))
contrast = bind(P.contrast,G=G,NAMES=NAMES,MATCH=MATCH,CONTRAST=CONTRAST)
empty_peaks = bind(R.empty_peaks,G=G)


def sources():
    files = ["latticewall_scene.py","latticewall.py","boughmodel.py","boughplan.py","BOUGH-PLAN.md",
             "evidence/boughfit.json","evidence/branchfit.json","supportmodel.py","supportplan.py",
             "nullplan.py","evidence/sensitivity.json","evidence/supportfit.json","rgbprojection.py",
             "echomodel.py"]
    return {**P.sources(),**{p:V.sha(D/p) for p in files}}


def check_scene():
    assert V.sha(D/"latticewall_scene.py")=="af68a22151d49afd257f7ea5fce99179c39333af3c6f88721ace3b40ae6f488a"
    assert V.sha(D/"prism.py")=="fb73a02cc5e45c1065dd1992838e8d1ae2adb243956cbe470c6ed2a671b42dfa"
    assert (G.WARM,G.MARGIN,G.PATCH,G.EPS)==(V.scene.WARM,V.scene.MARGIN,V.scene.PATCH,EPS)
    result = G.check()
    assert result["sha256"]==G.PIN==SCENE
    return result


def load():
    m = SimpleNamespace(q=V.load_path("../koruma/quiet/quiet.py"),shield=V.load_path("../eksen/axis.py"),
                        glade=V.load_path("glademodel.py"),bough=V.load_path("boughmodel.py"))
    assert tuple(m.bough.PLAN)==NEW
    return m


def display(t,m,check):
    assert len(t)==10 and t[3] is None
    assert all(not a.flags.writeable for a in t if isinstance(a,np.ndarray))
    key = V.digest(t)
    if not check and key in m.memo:
        return key,m.memo[key]
    shield = m.shield.batch(t)["shield"]
    glade = m.glade.batch(t)
    new = m.bough.batch(t)
    assert tuple(new)==NEW
    # A pair's additional innovation is zero at both endpoints of confidence.
    endpoints = (t[7]==1.)|(t[7]==0.)
    for a,b in zip(NEW[::2],NEW[1::2],strict=True):
        np.testing.assert_array_equal(new[a][endpoints],new[b][endpoints])
    if check:
        dummy = np.broadcast_to([.017,-.021,.067],t[0].shape)
        changed = m.bough.batch((*t[:3],dummy,*t[4:]))
        for name in NEW:
            np.testing.assert_array_equal(new[name],changed[name])
    assert key==V.digest(t)
    y = np.stack((t[2]+m.q.boost(*t[:3]),shield,glade["ash"],glade["beech"],*new.values()),2)
    assert y.shape==(*t[0].shape[:2],len(NAMES),3)
    assert np.isfinite(y).all() and -EPS<=y.min() and y.max()<=1.+EPS
    if key in m.memo:
        np.testing.assert_array_equal(y,m.memo[key])
    m.memo[key] = y
    return key,y


stream = bind(R.F.stream,G=G,display=display)


def masks(data,which,guide):
    _,_,z,groups,_ = data
    if which!="event":
        return {k:z[k] for k in CONTROL}
    return {**z,**groups[guide],**{k+"_wall":z[k]&z["clear"] for k in BRAKES}}


def step_masks(z):
    prev = np.roll(z["clear"],1,axis=0)
    return {k:z[k]&prev for k in STEPS}


def check_centres(images,z):
    for name,back in WITHOUT.items():
        mask = np.logical_or.reduce([z[k] for k in PAIR[name]])
        np.testing.assert_array_equal(images["event"][mask],images[back][mask])


def paired(name,pair,goal_pair,z,rows,top,idx):
    # Same direct and target-adjusted measurements as Chase, stored by added layer.
    for tag in PAIR[name]:
        row,peaks = rows[tag],top[tag]
        mask = z[tag]
        p = pair[mask]
        err = p-goal_pair[mask][:,None,:]
        coords = np.argwhere(mask)
        peak = abs(p).max(-1)
        row["new_"+name+"_area"] = ((peak[:,:1]<=2.+EPS)&(peak>2.+EPS)).sum(0).tolist()
        for suffix,signal in (("trail",p),("pair_error",err),("pair_colour",V.opponent(err))):
            key = name+"_"+suffix
            row[key] = abs(signal).mean((0,2)).tolist()
            V.extrema(peaks,key,abs(signal).max(-1),coords,idx)
    for tag,mask in step_masks(z).items():
        temp = {}
        V.events(temp,pair,mask,top.setdefault(name+"_"+tag+"_steps",{}),idx)
        for field,v in temp.items():
            key = name+"_steps" if field=="steps" else field.replace("_","_"+name+"_",1)
            rows[tag][key] = v


def case(geometry,op,phase,guide,models,idx,peaks):
    images,guides,_,_,d = geometry
    zones = {k:masks(geometry,k,guide) for k in G.STREAMS}
    check_centres(images,zones["event"])
    state = SimpleNamespace(**vars(models),memo={})
    streams = {k:stream(images[k],guides[k][guide],d["trust"],op,phase,state) for k in G.STREAMS}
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
            V.events(rows["final"],y,z["final"],top.setdefault("final_steps",{}),idx)
            if k=="event":
                for name,back in WITHOUT.items():
                    paired(name,y-ys[back],goal-goals[back],z,rows,top,idx)
                result[k]["contrast"][code] = contrast(y,goal,z,idx,phase)
    return result


run = bind(P.A.run,G=G,NAMES=NAMES,MATCH=MATCH,sources=sources,check_scene=check_scene,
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
        print("latticewall.json matched")
    else:
        OUT.write_text(json.dumps(result,separators=(",",":"),allow_nan=False)+"\n")
        print(OUT)
