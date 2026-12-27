"""Driftwall 3.00. Paired support test, isolated from candidate fitting."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import runpy
import sys
from types import FunctionType,SimpleNamespace

if __name__ == "__main__":
    sys.dont_write_bytecode = True
    for k in ("OPENBLAS_NUM_THREADS","MKL_NUM_THREADS","OMP_NUM_THREADS","NUMEXPR_NUM_THREADS"):
        os.environ[k] = "1"
import numpy as np

D = Path(__file__).resolve().parent
OUT = D/"evidence/driftwall.json"
G = SimpleNamespace(**runpy.run_path(str(D/"driftwall_scene.py")))
C = SimpleNamespace(**runpy.run_path(str(D/"chase.py")))
V = C.V
SCENE = "f0ef11d221608f3a3ce5c2522361ae9ddd3bcd17e26dccd9756bf3f8dd827b80"
BASE = ("V3","shield","galena","iris")
NEW = ("cairn","talus","mica","shale")
NAMES = [*BASE,*NEW]
CODES = V.CODES
PAIR = ("clear","reveal","shadow_reveal","open0","open1","open2","final_wall","mixed_reveal","wrong_wall")
HISTORY = ("partial","same","wrong","wrong_all","wrong_some","wrong_wall","wrong_wheel","wrong_wire",
           "wrong_shadow","late_only","both_bad","mixed_reveal","halt_partial","full_wrong")
DETAIL = ("same","wrong","wrong_all","wrong_some","wrong_wall","wrong_wire","late_only","halt_partial")
CONTRAST = ("mica-cairn","shale-talus")
# Keep the established detail measure, extending just the list of masks.
event_detail = FunctionType(C.detail.__code__,dict(C.detail.__globals__,DETAIL=C.DETAIL+DETAIL))


def sources():
    files = ["driftwall.py","driftwall_scene.py","supportmodel.py","supportplan.py","supportfit.py",
             "evidence/supportfit.json"]
    return {**C.sources(),**{k:V.sha(D/k) for k in files}}


def load(controls_only=False):
    models = C.load()
    models.support = None if controls_only else V.load_path("supportmodel.py")
    return models


def display(t,models,check):
    assert t[3] is None and all(not x.flags.writeable for x in t if isinstance(x,np.ndarray))
    key = V.digest(t)
    shield = models.shield.batch(t)["shield"]
    galena = models.galena.batch(t)["galena"]
    iris = models.spectrum.batch(t)["iris"]
    new = {}
    if models.support is not None:
        new = models.support.batch(t)
        assert tuple(new)==NEW
        if check:
            dummy = np.broadcast_to([-.02,.037,.013],t[0].shape)
            probe = models.support.batch((*t[:3],dummy,*t[4:]))
            for k in NEW:
                np.testing.assert_array_equal(new[k],probe[k])
        for k in NEW[1:]:
            np.testing.assert_array_equal(new[NEW[0]][t[7]==1.],new[k][t[7]==1.])
        for a,b in zip(NEW[:2],NEW[2:],strict=True):
            np.testing.assert_array_equal(new[a][t[7]==0.],new[b][t[7]==0.])
    assert key == V.digest(t)
    rgb = np.stack((t[2]+models.q.boost(*t[:3]),shield,galena,iris,*new.values()),2)
    assert rgb.shape==(*t[0].shape[:2],len(BASE)+len(new),3)
    assert np.isfinite(rgb).all() and rgb.min()>=-G.EPS and rgb.max()<=1.+G.EPS
    return key,rgb


def transport(i,t,state,mv,d,guide,op,models):
    # Isolate the actual weighted contribution from the wrong surface.
    # Neither this decomposition nor the current two-pass target enters t.
    x,p,b,_,slot,other,_,trust,_,_ = t
    q = models.q
    a = q.model(x,op)
    second = q.model(a,op)
    goal = a-x if slot else second-a
    wheel = d["wheel"]
    if state is None:
        wrong = np.zeros_like(other)
    else:
        previous = state[1-slot]
        w = V.warp(previous*wheel[i-1,...,None],mv)*trust[...,None]
        wall = V.warp(previous*~wheel[i-1,...,None],mv)*trust[...,None]
        np.testing.assert_allclose(w+wall,other,rtol=0.,atol=5.e-16)
        wrong = np.where(wheel[i,...,None],wall,w)
    mass = d["wrong_mass"][guide][i]
    weight = mass*trust
    def l1(z):
        return abs(z).mean(-1)*255.
    err = l1(wrong-weight[...,None]*goal)
    residual = l1(other-trust[...,None]*goal)
    mag = l1(wrong)
    assert (mag[mass <= G.EPS] < 1.e-7).all()
    restored = []
    if models.support is not None:
        pairs = models.support.restore(x,p,b,slot,1.-trust[...,None])
        for first,both in pairs.values():
            if slot:
                np.testing.assert_allclose(both-first,b-p,atol=3.e-16,rtol=0.)
            else:
                np.testing.assert_array_equal(first,p)
            restored.append(l1(both-second))
    return np.stack((mass,weight,mag,err,residual,l1(b-second),*restored),axis=-1)


def stream(which,geometry,op,phase,guide,models):
    images,guides,_,_,d = geometry
    frames,targets,hist = [],[],[]
    digest = hashlib.sha256()
    state = None
    for i,(image,mv,trust) in enumerate(zip(images[which],guides[which][guide],d["trust"],strict=True)):
        slot = (phase+i)%2
        t,saved,goal = C.prepare(image,op,slot,mv,trust,state,models.q)
        key,rgb = display(t,models,i in (G.WARM,G.WARM+1))
        if which == "event":
            hist.append(transport(i,t,state,mv,d,guide,op,models))
        state = saved
        frames.append(rgb)
        targets.append(goal)
        digest.update(key)
    return np.stack(frames),np.stack(targets),digest.hexdigest(),np.asarray(hist)


def paired(pair,goal,zones,rows,peaks,idx):
    for tag in PAIR:
        row,top = rows[tag],peaks[tag]
        mask = zones[tag]
        p = pair[mask]
        e = p-goal[mask][:,None,:]
        points = np.argwhere(mask)
        pix = abs(p).max(-1)
        if "trail" not in row:
            row["trail"] = abs(p).mean((0,2)).tolist()
            row["new_area"] = ((pix[:,:1]<=2.+G.EPS)&(pix>2.+G.EPS)).sum(0).tolist()
            V.extrema(top,"trail",pix,points,idx)
        row["pair_error"] = abs(e).mean((0,2)).tolist()
        row["pair_colour"] = abs(V.opponent(e)).mean((0,2)).tolist()
        V.extrema(top,"pair_error",abs(e).max(-1),points,idx)
        V.extrema(top,"pair_colour",abs(V.opponent(e)).max(-1),points,idx)


def contrast(y,goal,zones,idx,phase):
    # Compare robust and ordinary estimates at identical locations.
    signed = y[...,len(BASE):,:]-goal[...,None,:]
    slot = (np.arange(len(y))[:,None,None]+phase)%2
    result = {}
    for tag in HISTORY:
        e = signed[zones[tag]]
        steps = np.broadcast_to(slot,y.shape[:3])[zones[tag]]
        points = np.argwhere(zones[tag])
        row = result[tag] = {"n":len(e),"slots":np.bincount(steps,minlength=2).tolist()}
        for key,values in (("mae",abs(e).mean(-1)),("colour",abs(V.opponent(e)).mean(-1))):
            diff = values[:,2:]-values[:,:2]
            out = row[key] = dict(sum=diff.sum(0).tolist(),worse=(diff>G.EPS).sum(0).tolist(),
                    better=(diff < -G.EPS).sum(0).tolist(),
                    by_slot=[diff[steps==s].sum(0).tolist() for s in G.PHASES],peaks=[])
            for j in range(2):
                at = int(np.argmax(diff[:,j]))
                t,b,a = map(int,points[at])
                out["peaks"].append([float(diff[at,j]),float(values[at,j]),float(values[at,2+j]),idx,t,a,b])
    return result


def score(which,streams,geometry,phase,guide,idx,peaks):
    images,guides,zones,groups,d = geometry
    event = which=="event"
    selected = {**zones,**groups[guide]} if event else zones
    current,target,digest,hist = streams[which]
    row = dict(inputs=digest,frames=len(current),target=V.digest((target,)).hex(),
               controls=V.digest((current[...,:len(BASE),:],)).hex(),outputs=V.digest((current,)).hex())
    if event:
        row["transport"] = {}
        for tag in HISTORY:
            vals = hist[selected[tag]]
            row["transport"][tag] = dict(n=len(vals),mean=vals.mean(0).tolist(),peak=vals.max(0).tolist(),
                                         nonzero=int((vals[:,2]>G.EPS).sum()))
        row["contrast"] = {}
    for code in CODES:
        y,goal = C.encode(current,code),C.encode(target,code)
        ref = C.encode(streams["wall"][0],code) if event else y
        top = peaks[code]
        rows = row[code] = V.compare(y,ref,goal,guides[which]["exact"],selected,images[which],idx,top)
        (event_detail if event else C.detail)(y,goal,selected,rows,top,idx)
        if event:
            paired(y-ref,goal-C.encode(streams["wall"][1],code),selected,rows,top,idx)
            if len(NAMES)==y.shape[-2]:
                row["contrast"][code] = contrast(y,goal,selected,idx,phase)
        else:
            top.pop("clear_steps")
            for tag in ("clear","reveal","final_wall"):
                for field in ("trail","trail_growth"):
                    del top[tag][field]
                for key in ("trail","new_area","steps","stable_step","stable_colour","new_step","new_colour"):
                    rows[tag].pop(key,None)
    return row


def case(geometry,op,phase,guide,models,idx,peaks):
    streams = {k:stream(k,geometry,op,phase,guide,models) for k in G.STREAMS}
    return {k:score(k,streams,geometry,phase,guide,idx,peaks[k]) for k in G.STREAMS}


def empty_peaks():
    return {k:{c:{} for c in CODES} for k in G.STREAMS}


def run():
    pins = sources()
    assert pins["driftwall_scene.py"] == "ac38a0f6335b4f2eaaef6f86dba56caa987a206d21587ee62734debb4ce7a71c"
    assert pins["chase.py"] == "70d6a95b1b62d93360b35f1089278622158b4e52d7d02964998ef3b5736549bd"
    check = G.check()
    assert check["sha256"] == G.PIN == SCENE
    assert (G.WARM,G.MARGIN,G.PATCH)==(V.scene.WARM,V.scene.MARGIN,V.scene.PATCH)
    models = load()
    peaks = empty_peaks()
    docs = {k:dict(names=NAMES,cases={},peaks=peaks[k]) for k in G.STREAMS}
    for w,h in G.SIZES:
        for r in G.RATES:
            geo = G.layers(w,h,r)
            for op in G.NETWORKS:
                for phase in G.PHASES:
                    for guide in G.GUIDES:
                        key = f"{w}x{h}/{r}/{op}/{phase}/{guide}"
                        result = case(geo,op,phase,guide,models,len(docs["event"]["cases"]),peaks)
                        for tag in G.STREAMS:
                            docs[tag]["cases"][key] = result[tag]
            print(w,h,r,"complete",flush=True)
    for stream in peaks.values():
        for groups in stream.values():
            for metrics in groups.values():
                for field,z in metrics.items():
                    metrics[field] = [[float(a),float(b),float(c),int(i),int(t),int(x),int(y)]
                                      for a,b,c,i,t,x,y in z]
    assert pins==sources() and check==G.check()
    return dict(**docs.pop("event"),**docs,sha256=pins,scene=check,numpy=np.__version__,
                transport=["surface_weight","weighted_surface","foreign_magnitude","foreign_error",
                           "history_error","pair_to_two",*NEW],contrast=list(CONTRAST))


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Run without -O")
    app = argparse.ArgumentParser(description=__doc__)
    app.add_argument("--check",action="store_true")
    args = app.parse_args()
    result = run()
    if args.check:
        assert result == json.loads(OUT.read_text())
        print("driftwall.json matched")
    else:
        OUT.write_text(json.dumps(result,separators=(",",":"),allow_nan=False)+"\n")
        print(OUT)
