"""Ridge 3.00. Paired camera cuts, surface motion and partial trust. No model on import."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import runpy
import sys
from types import FunctionType, SimpleNamespace

if __name__ == "__main__":
    sys.dont_write_bytecode = True
    for k in ("OPENBLAS_NUM_THREADS","OMP_NUM_THREADS","MKL_NUM_THREADS","NUMEXPR_NUM_THREADS"):
        os.environ[k] = "1"
import numpy as np

D = Path(__file__).resolve().parent
OUT = D/"evidence/ridge.json"
G = SimpleNamespace(**runpy.run_path(str(D/"ridge_scene.py")))
F = SimpleNamespace(**runpy.run_path(str(D/"fern.py")))
C,V,EPS,CODES = F.C,F.V,F.EPS,F.CODES
SCENE = "acc8a5b0c3566c3f1ebedcce2712c50a78426cf628a8d30ed57439ae6708d928"
BASE = ("V3","shield","galena","mica","jasper")
NEW = ("reed","willow","larch","alder")
NAMES = [*BASE,*NEW]
MATCH = tuple((k,"jasper") for k in NEW)+(("willow","reed"),("alder","larch"))
PAIR = ("clear","reveal","open0","open1","open2","final_wall","stable_halt","illumination",
        "aperture","track","groove","other_wall","smooth","rough","cut_wall","cut1_wall","cut2_wall")
CONTRAST = ("all","missing","missing_valid","partial","full","other","partial_other","thin",
            "aperture","reveal","cut","cut1","cut2","halt","illumination","final","smooth","rough")
ALIGN = ("aligned","aligned_motion")
# Reuse the frozen Fern/Chase definitions without changing any module global.
paired = FunctionType(C.paired.__code__,dict(C.paired.__globals__,PAIR=PAIR))
contrast = FunctionType(F.contrast.__code__,dict(F.contrast.__globals__,NAMES=NAMES,
                                                MATCH=MATCH,CONTRAST=CONTRAST,G=G))


def sources():
    deps = ["ridge.py","ridge_scene.py","GROVE-PLAN.md","grovemodel.py","evidence/sparsegrey.json"]
    deps += [p for p in ("groveplan.py","grovetrain.py","grovebasis.py","evidence/grovefit.json")
             if (D/p).is_file()]
    return {**F.sources(),**{k:V.sha(D/k) for k in deps}}


def check_scene():
    assert V.sha(D/"ridge_scene.py")=="28374b82c64d3210f86a1118b36fb3ea67bf61d5979d22cf2565b4aa8d0f9d00"
    assert V.sha(D/"fern.py")=="27634254712332034d75992749665412bd8fbb58959e4d8698f8374a48a4f3e7"
    assert V.sha(D/"chase.py")=="70d6a95b1b62d93360b35f1089278622158b4e52d7d02964998ef3b5736549bd"
    assert (G.WARM,G.MARGIN,G.PATCH)==(V.scene.WARM,V.scene.MARGIN,V.scene.PATCH)
    doc = G.check()
    assert doc["sha256"]==G.PIN==SCENE
    return doc


def load():
    m = C.load(controls_only=True)
    m.mica = V.load_path("supportmodel.py")
    m.jasper = V.load_path("lockmodel.py")
    m.grove = V.load_path("grovemodel.py")
    assert tuple(m.grove.PLAN)==NEW
    return m


def display(t,m,check):
    assert len(t)==10 and t[3] is None
    assert all(not a.flags.writeable for a in t if isinstance(a,np.ndarray))
    key = V.digest(t)
    old = [getattr(m,k).batch(t)[k] for k in BASE[1:]]
    new = m.grove.batch(t)
    assert tuple(new)==NEW
    for a,b in zip(NEW[::2],NEW[1::2],strict=True):
        np.testing.assert_array_equal(new[a][t[7]==1.],new[b][t[7]==1.])
    if check:
        dummy = np.broadcast_to([.072,-.011,.029],t[0].shape)
        changed = m.grove.batch((*t[:3],dummy,*t[4:]))
        for k in NEW:
            np.testing.assert_array_equal(new[k],changed[k])
    assert V.digest(t)==key
    # Independent final readout, never available in the candidate tuple.
    y = np.stack((t[2]+m.q.boost(*t[:3]),*old,*new.values()),axis=2)
    assert y.shape==(*t[0].shape[:2],len(NAMES),3)
    assert np.isfinite(y).all() and -EPS<=y.min() and y.max()<=1.+EPS
    return key,y


def stream(images,motion,confidence,op,phase,models):
    frames,targets = [],[]
    dig = hashlib.sha256()
    state = None
    for i,(x,mv,c) in enumerate(zip(images,motion,confidence,strict=True)):
        t,state,goal = C.prepare(x,op,(i+phase)%2,mv,c,state,models.q)
        reset = not c.any()
        if reset:
            # A cut zeroes both old contributions. Do not seed two fresh observations.
            assert not t[5].any() and not t[6].any() and not state[1-t[4]].any()
        key,y = display(t,models,i in (G.WARM,G.WARM+1) or reset)
        frames.append(y)
        targets.append(goal)
        dig.update(key)
    return np.stack(frames),np.stack(targets),dig.hexdigest()


def masks(data,which,guide,phase):
    images,guides,z,groups,d = data
    out = dict(z)
    if which=="event":
        out.update(groups[guide])
    # The texture split uses the same unoccluded wall in both streams.
    wall = images["wall"]
    smooth = np.logical_and.reduce([(wall==np.roll(wall,j,k)).all(-1)
                                     for j in (-1,1) for k in (1,2)])
    out["smooth"] = z["clear"]&smooth
    out["rough"] = z["clear"]&~smooth
    out["missing_valid"] = z["missing"]&z["valid"]
    for tag in ("cut","cut1","cut2"):
        out[tag+"_wall"] = z[tag]&z["clear"]
    c = d["trust"]
    slot = ((np.arange(len(c))+phase)%2)[:,None,None]
    for s in G.PHASES:
        for tag in ("missing","partial","full"):
            out[f"slot{s}_{tag}"] = z[tag]&(slot==s)
    for tag,v in zip(("eighth","half","seven_eighths"),G.LEVELS[1:-1],strict=True):
        out[tag] = z["partial"]&(c==v)
    x = images[which]
    previous = G.backward(x,guides[which]["exact"])
    out["aligned"] = z["valid"]&(abs(x-previous).max(-1)*255.<EPS)
    out["aligned_motion"] = out["aligned"]&z["motion"]
    return out


def envelope(top,e,box,mask,idx,prefix=""):
    # Compute frame RMS over the selected locations, then measure signed 5x5
    # means at interior centres. The group is determined by the centre only.
    points = np.argwhere(mask)
    z = e[mask]
    counts = np.bincount(points[:,0])
    ticks = np.flatnonzero(counts)
    bounds = counts.cumsum()[ticks]-counts[ticks]
    power = np.add.reduceat(np.mean(z*z,-1),bounds,axis=0)
    frames = np.column_stack((ticks,np.full_like(ticks,-1),np.full_like(ticks,-1)))
    V.extrema(top,prefix+"frame",np.sqrt(power/counts[ticks,None]),frames,idx)
    k = G.PATCH//2
    h,w = mask.shape[1:]
    t,b,a = points.T
    m = G.MARGIN+k
    inside = points[(b>=m)&(b<h-m)&(a>=m)&(a<w-m)]
    t,b,a = inside.T
    V.extrema(top,prefix+"patch",box[t,b-k,a-k],inside,idx)
    return z,len(inside)


def comparison(y,goal,mv,zones,idx,top):
    # A cut is a scored spatial sample but never a temporal transition.
    err = y-goal[...,None,:]
    dt = err-G.backward(err,mv)
    box,time_box = V.patch(err),V.patch(dt)
    rows = {}
    for name,mask in zones.items():
        peaks = top.setdefault(name,{})
        e,npatch = envelope(peaks,err,box,mask,idx)
        points = np.argwhere(mask)
        colour = abs(V.opponent(e))
        V.extrema(peaks,"pixel",abs(e).max(-1),points,idx)
        V.extrema(peaks,"colour",colour.max(-1),points,idx)
        valid = mask&zones["valid"]
        r = rows[name] = dict(n=len(e),patches=npatch,time_n=int(valid.sum()),time_patches=0,
            mae=abs(e).mean((0,2)).tolist(),rgb=np.sqrt((e**2).mean((0,2))).tolist(),
            rg=colour[...,0].mean(0).tolist(),bg=colour[...,1].mean(0).tolist(),
            luma=abs(e@V.L).mean(0).tolist())
        if r["time_n"]:
            step,r["time_patches"] = envelope(peaks,dt,time_box,valid,idx,"time_")
            r["temporal"] = np.sqrt((step**2).mean((0,2))).tolist()
    return rows


def aligned(y,mv,zones,rows,top,idx):
    # Actual output steps in codes after reprojection, with unchanged centre RGB.
    diff = y-G.backward(y,mv)
    for key in ALIGN:
        mask = zones[key]
        assert not (mask&~zones["valid"]).any()
        dy = diff[mask]
        for field,z in (("step",dy),("colour",V.opponent(dy))):
            peak = abs(z).max(-1)
            quiet = peak[:,:1]<EPS
            added = quiet&(peak>1.+EPS)
            rows[key]["still_"+field] = int(quiet.sum())
            rows[key]["new_moved_"+field] = added.sum(0).tolist()
            rows[key]["moved_"+field] = abs(z).mean((0,2)).tolist()
            V.extrema(top[key],"moved_"+field,peak,np.argwhere(mask),idx)


def score(which,streams,geometry,phase,guide,idx,peaks):
    images,guides,_,_,_ = geometry
    event = which=="event"
    zones = masks(geometry,which,guide,phase)
    exact = guides[which]["exact"]
    current,target,digest = streams[which]
    rec = dict(inputs=digest,frames=len(current),target=V.digest((target,)).hex(),
               controls=V.digest((current[...,:len(BASE),:],)).hex(),outputs=V.digest((current,)).hex())
    if event:
        rec["contrast"] = {}
    detail = FunctionType(C.detail.__code__,dict(C.detail.__globals__,DETAIL=tuple(zones)))
    for code in CODES:
        y,goal = C.encode(current,code),C.encode(target,code)
        top = peaks[code]
        rows = rec[code] = comparison(y,goal,exact,zones,idx,top)
        detail(y,goal,zones,rows,top,idx)
        aligned(y,exact,zones,rows,top,idx)
        still = zones["final"]
        assert not (still&~zones["valid"]).any()
        x = images[which]
        np.testing.assert_array_equal(x[still],np.roll(x,1,axis=0)[still])
        V.events(rows["final"],y,still,top.setdefault("final_steps",{}),idx)
        if event:
            diff = y-C.encode(streams["wall"][0],code)
            paired(diff,goal-C.encode(streams["wall"][1],code),zones,rows,top,idx)
            clear = zones["clear"]
            valid = zones["valid"]&clear&np.roll(clear,1,axis=0)
            V.events(rows["clear"],diff,valid,top.setdefault("clear_steps",{}),idx)
            rec["contrast"][code] = contrast(y,goal,zones,idx,phase)
    return rec


def case(geometry,op,phase,guide,models,idx,peaks):
    images,guides,_,_,d = geometry
    streams = {k:stream(images[k],guides[k][guide],d["trust"],op,phase,models) for k in G.STREAMS}
    return {k:score(k,streams,geometry,phase,guide,idx,peaks[k]) for k in G.STREAMS}


def empty_peaks():
    return {k:{c:{} for c in CODES} for k in G.STREAMS}


def run():
    before = sources()
    scene = check_scene()
    models = load()
    peaks = empty_peaks()
    docs = {k:dict(names=NAMES,cases={},peaks=peaks[k]) for k in G.STREAMS}
    for w,h in G.SIZES:
        for hz in G.RATES:
            data = G.layers(w,h,hz)
            for op in G.NETWORKS:
                for phase in G.PHASES:
                    for guide in G.GUIDES:
                        key = f"{w}x{h}/{hz}/{op}/{phase}/{guide}"
                        sample = case(data,op,phase,guide,models,len(docs["event"]["cases"]),peaks)
                        for k in G.STREAMS:
                            docs[k]["cases"][key] = sample[k]
            print(w,h,hz,"complete",flush=True)
    for part in peaks.values():
        for groups in part.values():
            for metrics in groups.values():
                for field,items in metrics.items():
                    metrics[field] = [[float(a),float(b),float(c),int(i),int(t),int(x),int(y)]
                                      for a,b,c,i,t,x,y in items]
    assert before==sources() and scene==check_scene()
    return dict(**docs.pop("event"),**docs,sha256=before,scene=scene,numpy=np.__version__,
                strength=3.,contrast=[list(k) for k in MATCH])


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Run without -O")
    app = argparse.ArgumentParser(description=__doc__)
    app.add_argument("--check",action="store_true")
    args = app.parse_args()
    result = run()
    if args.check:
        assert result==json.loads(OUT.read_text())
        print("ridge.json matched")
    else:
        OUT.write_text(json.dumps(result,separators=(",",":"),allow_nan=False)+"\n")
        print(OUT)
