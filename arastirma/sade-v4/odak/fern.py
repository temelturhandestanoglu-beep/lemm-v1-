"""Fern, strength 3.00. Visibility and colour labels are reserved for scoring."""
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
OUT = D/"evidence/fern.json"
G = SimpleNamespace(**runpy.run_path(str(D/"fern_scene.py")))
R = SimpleNamespace(**runpy.run_path(str(D/"driftwall.py")))
C,V,EPS = R.C,R.V,R.V.EPS
BASE = ("V3","shield","galena","iris","mica")
NEW = ("flint","slate","jasper","chert")
NAMES = [*BASE,*NEW]
MATCH = tuple((k,"mica") for k in NEW)+(("slate","flint"),("chert","jasper"))
CODES = V.CODES
SCENE = "7cf56db5a5609208daf25056332454c647e930151ac13cbf7a1b5983f4839560"
PAIR = ("clear","reveal","alias_reveal","lamp_reveal","open0","open1","open2",
        "illumination","stable_wall","final_wall")
DETAIL = ("alias","alias_neighbours","alias_flat","illumination","other","other_equal",
          "same_unequal","switch","stem","tips","overlap","halt")
CONTRAST = ("all","switch","alias","alias_neighbours","alias_flat","full_alias","illumination",
            "full_light","other","other_equal","other_unequal","same_equal","same_unequal",
            "full_other_equal","reveal","halt","final")
ALIGN = ("alias","alias_neighbours","alias_flat","stable_wall","other_equal","same_equal")
# Only the mask names change in the established detail and paired diagnostics.
event_detail = FunctionType(C.detail.__code__,dict(C.detail.__globals__,DETAIL=C.DETAIL+DETAIL))
paired = FunctionType(R.paired.__code__,dict(R.paired.__globals__,PAIR=PAIR))


def sources():
    deps = ["fern.py","fern_scene.py","lockmodel.py","lockfit.py","lockops.py","evidence/lockfit.json"]
    deps += [f for f in ("lockplan.py","lockbasis.py") if (D/f).is_file()]
    return {**R.sources(),**{k:V.sha(D/k) for k in deps}}


def check_scene():
    assert V.sha(D/"fern_scene.py") == "572e6c937a6ce87d5a93354f57992007e6ea2511d10aadf491b12b36bdc5b07b"
    assert V.sha(D/"driftwall.py") == "da5938e37424eedcce4c2d186d8077fcd77ec572b82ba40ea763c6686b50ae69"
    check = G.check()
    assert check["sha256"]==SCENE==G.PIN
    assert (G.WARM,G.MARGIN,G.PATCH)==(V.scene.WARM,V.scene.MARGIN,V.scene.PATCH)
    return check


def load():
    models = R.load()
    models.lock = V.load_path("lockmodel.py")
    return models


def display(t,models,check):
    assert len(t)==10 and t[3] is None
    assert all(not x.flags.writeable for x in t if isinstance(x,np.ndarray))
    key = V.digest(t)
    shield = models.shield.batch(t)["shield"]
    galena = models.galena.batch(t)["galena"]
    iris = models.spectrum.batch(t)["iris"]
    mica = models.support.batch(t)["mica"]
    new = models.lock.batch(t)
    assert tuple(new)==NEW
    if check:
        fake = np.broadcast_to([-.037,.071,.041],t[0].shape)
        probe = models.lock.batch((*t[:3],fake,*t[4:]))
        for k in NEW:
            np.testing.assert_array_equal(new[k],probe[k])
    assert key == V.digest(t)
    # The V3 readout is computed last. The target is never part of t.
    y = np.stack((t[2]+models.q.boost(*t[:3]),shield,galena,iris,mica,*new.values()),2)
    assert y.shape==(*t[0].shape[:2],len(NAMES),3)
    assert np.isfinite(y).all() and y.min()>=-EPS and y.max()<=1.+EPS
    return key,y


def stream(images,motion,confidence,op,phase,models):
    frames,targets = [],[]
    dig = hashlib.sha256()
    state = None
    for i,(x,mv,trust) in enumerate(zip(images,motion,confidence,strict=True)):
        t,state,target = C.prepare(x,op,(i+phase)%2,mv,trust,state,models.q)
        key,y = display(t,models,i in (G.WARM,G.WARM+1))
        frames.append(y)
        targets.append(target)
        dig.update(key)
    return np.stack(frames),np.stack(targets),dig.hexdigest()


def masks(zones,by_guide):
    result = {**zones,**by_guide}
    result["alias_flat"] = zones["alias"] & ~zones["alias_neighbours"]
    result["other"] = by_guide["other_equal"] | by_guide["other_unequal"]
    return result


def aligned(y,images,guides,guide,zones,rows,peaks,idx):
    # A screen-stationary comparison and a material-coordinate step are distinct.
    for tag in ALIGN:
        mv = guides[guide if tag in ("other_equal","same_equal") else "exact"]
        mask = zones[tag]
        points = np.argwhere(mask)
        t,b,a = points.T
        u,v = a+mv[t,b,a,0],b+mv[t,b,a,1]
        np.testing.assert_array_equal(images[t,b,a],images[t-1,v,u])
        d = y[t,b,a]-y[t-1,v,u]
        row = rows[tag]
        for name,signal in (("step",d),("colour",V.opponent(d))):
            values = np.max(abs(signal),axis=-1)
            stable = values[:,:1]<EPS
            added = stable & (values>1.+EPS)
            row["still_"+name] = int(stable.sum())
            row["new_moved_"+name] = added.sum(0).tolist()
            row["moved_"+name] = abs(signal).mean((0,2)).tolist()
            V.extrema(peaks[tag],"moved_"+name,values,points,idx)


def contrast(y,target,zones,idx,phase):
    # Mica and the corresponding unguarded candidates at the same point.
    slots = np.broadcast_to((np.arange(len(y))[:,None,None]+phase)%2,y.shape[:3])
    method = NAMES.index("mica")
    right,left = zip(*[(NAMES.index(k)-method,NAMES.index(v)-method) for k,v in MATCH],strict=True)
    err = y[...,method:,:]-target[...,None,:]
    result = {}
    for tag in CONTRAST:
        mask = zones[tag]
        e,s = err[mask],slots[mask]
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


def score(which,streams,geometry,phase,guide,idx,peaks):
    images,guides,zones,groups,_ = geometry
    event = which=="event"
    selected = masks(zones,groups[guide]) if event else zones
    current,target,digest = streams[which]
    record = dict(inputs=digest,frames=len(current),target=V.digest((target,)).hex(),
                  controls=V.digest((current[...,:len(BASE),:],)).hex(),outputs=V.digest((current,)).hex())
    if event:
        record["contrast"] = {}
    for code in CODES:
        y,goal = C.encode(current,code),C.encode(target,code)
        ref = C.encode(streams["wall"][0],code) if event else y
        top = peaks[code]
        rows = record[code] = V.compare(y,ref,goal,guides[which]["exact"],selected,images[which],idx,top)
        (event_detail if event else C.detail)(y,goal,selected,rows,top,idx)
        if event:
            paired(y-ref,goal-C.encode(streams["wall"][1],code),selected,rows,top,idx)
            aligned(y,images[which],guides[which],guide,selected,rows,top,idx)
            record["contrast"][code] = contrast(y,goal,selected,idx,phase)
        else:
            top.pop("clear_steps")
            for tag in ("clear","reveal","final_wall"):
                for field in ("trail","trail_growth"):
                    del top[tag][field]
                for key in ("trail","new_area","steps","stable_step","stable_colour","new_step","new_colour"):
                    rows[tag].pop(key,None)
    return record


def case(geometry,op,phase,guide,models,idx,peaks):
    images,guides,_,_,d = geometry
    streams = {k:stream(images[k],guides[k][guide],d["trust"],op,phase,models) for k in G.STREAMS}
    return {k:score(k,streams,geometry,phase,guide,idx,peaks[k]) for k in G.STREAMS}


def empty_peaks():
    return {k:{c:{} for c in CODES} for k in G.STREAMS}


def run():
    before = sources()
    check = check_scene()
    models = load()
    peaks = empty_peaks()
    docs = {k:dict(names=NAMES,cases={},peaks=peaks[k]) for k in G.STREAMS}
    for w,h in G.SIZES:
        for r in G.RATES:
            geometry = G.layers(w,h,r)
            for op in G.NETWORKS:
                for phase in G.PHASES:
                    for guide in G.GUIDES:
                        key = f"{w}x{h}/{r}/{op}/{phase}/{guide}"
                        result = case(geometry,op,phase,guide,models,len(docs["event"]["cases"]),peaks)
                        for k in G.STREAMS:
                            docs[k]["cases"][key] = result[k]
            print(w,h,r,"complete",flush=True)
    for stream_peaks in peaks.values():
        for groups in stream_peaks.values():
            for metrics in groups.values():
                for field,z in metrics.items():
                    metrics[field] = [[float(a),float(b),float(c),int(i),int(t),int(x),int(y)]
                                      for a,b,c,i,t,x,y in z]
    assert before==sources() and check==check_scene()
    return dict(**docs.pop("event"),**docs,sha256=before,scene=check,numpy=np.__version__,
                strength=3.,contrast=[list(pair) for pair in MATCH])


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Run without -O")
    app = argparse.ArgumentParser(description=__doc__)
    app.add_argument("--check",action="store_true")
    args = app.parse_args()
    result = run()
    if args.check:
        assert result==json.loads(OUT.read_text())
        print("fern.json matched")
    else:
        OUT.write_text(json.dumps(result,separators=(",",":"),allow_nan=False)+"\n")
        print(OUT)
