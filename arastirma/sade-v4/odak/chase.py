"""3.00 CPU proxy with partial confidence and a physically missing contribution."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import runpy
import sys
from types import SimpleNamespace

if __name__ == "__main__":
    sys.dont_write_bytecode = True
    for k in ("OPENBLAS_NUM_THREADS","MKL_NUM_THREADS","OMP_NUM_THREADS","NUMEXPR_NUM_THREADS"):
        os.environ[k] = "1"
import numpy as np

D = Path(__file__).resolve().parent
OUT = D/"evidence/chase.json"
G = SimpleNamespace(**runpy.run_path(str(D/"chase_scene.py")))
V = SimpleNamespace(**runpy.run_path(str(D/"veil.py")))
SCENE = "e8d497800fbb0780184a2a282d8cfdba34d5784b8ed5d5f30fd1b44f5e2ef4bb"
BASE = ("V3","shield","galena")
NEW = ("prizm","amber","iris","topaz")
NAMES = [*BASE,*NEW]
CODES = V.CODES
LEVELS = ("missing","quarter","half","three_quarters","full")
DETAIL = ("all","missing","partial","full","reveal","border","track","final")
PAIR = ("clear","reveal","lit_reveal","open0","open1","open2","final_wall","rise","fall","shadow","sun")


def sources():
    files = ["chase.py","chase_scene.py","veil.py","veil_scene.py","../koruma/quiet/quiet.py",
             "../eksen/axis.py","../omuz/candidates.py","../eksen/evidence/fit.json",
             "../eksen/evidence/joint.json","bandmodel.py","bandbasis.py","bandplan.py","echomodel.py",
             "nullmodel.py","nullplan.py","gapmodel.py","gapplan.py","evidence/bandfit.json",
             "evidence/sensitivity.json","evidence/gapfit.json","evidence/weights.json",
             "evidence/gradweights.json","spectrummodel.py","spectrumbasis.py","spectrumplan.py",
             "rgbprojection.py","evidence/spectrumfit.json"]
    return {f:V.sha(D/f) for f in files}


def load(controls_only=False):
    q,shield,galena = [V.load_path(k) for k in ("../koruma/quiet/quiet.py","../eksen/axis.py","gapmodel.py")]
    spectrum = None if controls_only else V.load_path("spectrummodel.py")
    return SimpleNamespace(q=q,shield=shield,galena=galena,spectrum=spectrum)


def prepare(x,op,slot,mv,trust,state,q):
    # The fresh network call for slot 1 sees only the surviving part of A.
    # The 0.6 fill is a readout estimate. Never store it as an observation.
    first = q.model(x,op)
    second = q.model(first,op)
    if state is None:
        assert np.all(trust == 1.)
        old = [first-x,second-first]
    else:
        old = [V.warp(z,mv)*trust[...,None] for z in state]
    put = q.sat(x+old[0]) if slot else x
    result = q.model(put,op) if slot else first
    fresh = result-put
    missing = old[1-slot]+(.6*(1.-trust[...,None]))*fresh
    if slot:
        p = q.sat(x+missing)
        base = np.where((trust == 1.)[...,None],result,q.sat(p+fresh))
    else:
        p = first
        base = q.sat(p+missing)
    saved = old.copy()
    saved[slot] = fresh
    t = (x,p,base,None,slot,old[1-slot],old[slot],trust,1.-trust,mv)
    for v in t:
        if isinstance(v,np.ndarray):
            v.flags.writeable = False
    return t,saved,q.model(second,op)


def display(t,m,check):
    assert t[3] is None and all(not v.flags.writeable for v in t if isinstance(v,np.ndarray))
    key = V.digest(t)
    shield = m.shield.batch(t)["shield"]
    galena = m.galena.batch(t)["galena"]
    new = {}
    if m.spectrum is not None:
        new = m.spectrum.batch(t)
        assert tuple(new) == NEW
        if check:
            fake = np.broadcast_to([-.063,.091,.017],t[0].shape)
            probe = m.spectrum.batch((*t[:3],fake,*t[4:]))
            for k in NEW:
                np.testing.assert_array_equal(new[k],probe[k])
    assert V.digest(t) == key
    rgb = np.stack((t[2]+m.q.boost(*t[:3]),shield,galena,*new.values()),2)
    assert rgb.shape == (*t[0].shape[:2],len(BASE)+len(new),3)
    assert np.isfinite(rgb).all() and rgb.min() >= -V.EPS and rgb.max() <= 1.+V.EPS
    return key,rgb


def stream(images,guide,op,phase,models):
    state = None
    frames,targets = [],[]
    inputs = hashlib.sha256()
    for i,(x,mv,trust) in enumerate(zip(images,guide["mv"],guide["trust"],strict=True)):
        t,state,target = prepare(x,op,(phase+i)%2,mv,trust,state,models.q)
        key,value = display(t,models,i in (G.WARM,G.WARM+1))
        frames.append(value)
        targets.append(target)
        inputs.update(key)
    return np.stack(frames),np.stack(targets),inputs.hexdigest()


def detail(y,target,zones,rows,peaks,idx):
    # Right and lower neighbours must also be inside the five-pixel margin.
    # A group is selected by its anchor, not by the adjacent pixel.
    for label in DETAIL:
        row,top = rows[label],peaks[label]
        centres = zones[label]
        t,b,a = np.where(centres)
        e = y[t,b,a]
        f = target[t,b,a,None,:]
        chroma = np.ptp(e,axis=-1)-np.ptp(f,axis=-1)
        row["chroma_loss"] = np.maximum(-chroma,0.).mean(0).tolist()
        row["chroma_gain"] = np.maximum(chroma,0.).mean(0).tolist()
        V.extrema(top,"chroma_loss",np.maximum(-chroma,0.),np.argwhere(centres),idx)
        pairs = []
        for direction,dy,dx in (("x",0,1),("y",1,0)):
            keep = zones["all"][t,b+dy,a+dx]
            where = t[keep],b[keep],a[keep]
            u,v,w = where
            out = y[u,v+dy,w+dx]-e[keep]
            ref = target[u,v+dy,w+dx,None,:]-f[keep]
            diff = out-ref
            pairs.append((out,ref))
            coords = np.column_stack(where)
            V.extrema(top,"detail_"+direction,abs(diff).max(-1),coords,idx)
            V.extrema(top,"hue_detail_"+direction,abs(V.opponent(diff)).max(-1),coords,idx)
        out,ref = (np.concatenate(both,axis=0) for both in zip(*pairs,strict=True))
        diff = out-ref
        sign = abs(out)-abs(ref)
        row["edges"] = len(diff)
        row["reference_detail"] = float(abs(ref).mean())
        row["detail"] = abs(diff).mean((0,2)).tolist()
        row["hue_detail"] = abs(V.opponent(diff)).mean((0,2)).tolist()
        row["luma_detail"] = abs(diff@V.L).mean(0).tolist()
        row["detail_loss"] = np.maximum(-sign,0.).mean((0,2)).tolist()
        row["detail_gain"] = np.maximum(sign,0.).mean((0,2)).tolist()
        row["output_detail"] = abs(out).mean((0,2)).tolist()


def paired(pair,goal_pair,zones,rows,peaks,idx):
    # Subtract the difference of the two three-pass targets to remove legitimate
    # neighbouring contributions from the signed residual, in addition to raw trail.
    for tag in PAIR:
        row,top = rows[tag],peaks[tag]
        mask = zones[tag]
        p = pair[mask]
        err = p-goal_pair[mask][:,None,:]
        points = np.argwhere(mask)
        peak = abs(p).max(-1)
        if "trail" not in row:
            row["trail"] = abs(p).mean((0,2)).tolist()
            row["new_area"] = ((peak[:,:1] <= 2.+V.EPS) & (peak > 2.+V.EPS)).sum(0).tolist()
            V.extrema(top,"trail",peak,points,idx)
        row["pair_error"] = abs(err).mean((0,2)).tolist()
        row["pair_colour"] = abs(V.opponent(err)).mean((0,2)).tolist()
        V.extrema(top,"pair_error",abs(err).max(-1),points,idx)
        V.extrema(top,"pair_colour",abs(V.opponent(err)).max(-1),points,idx)


def encode(v,code):
    return v*255. if code=="raw" else np.rint(255.*v.astype(np.float16).astype(float))


def score(which,streams,images,guides,guide,zones,phase,idx,peaks):
    current,target,inputs = streams[which]
    trust = guides[which][guide]["trust"]
    selected = dict(zones)
    for label,a in zip(LEVELS,G.LEVELS,strict=True):
        selected[label] = zones["all"] & (trust==a)
    selected["partial"] = zones["all"] & (trust > 0.) & (trust < 1.)
    slot = ((np.arange(len(current))+phase)%2)[:,None,None]
    for s in G.PHASES:
        for label in ("missing","partial","full"):
            selected[f"slot{s}_{label}"] = selected[label] & (slot==s)
    record = dict(inputs=inputs,target=V.digest((target,)).hex(),frames=len(current),
                  controls=V.digest((current[...,:len(BASE),:],)).hex(),outputs=V.digest((current,)).hex())
    record["trust"] = {name:[[int(np.sum(mask & (slot==s) & (trust==v))) for v in G.LEVELS]
                              for s in G.PHASES] for name,mask in zones.items()}
    for code in CODES:
        y,goal = encode(current,code),encode(target,code)
        wall = encode(streams["wall"][0],code) if which == "event" else y
        top = peaks[code]
        rows = record[code] = V.compare(y,wall,goal,guides[which]["exact"]["mv"],selected,
                                        images[which],idx,top)
        detail(y,goal,selected,rows,top,idx)
        if which == "event":
            paired(y-wall,goal-encode(streams["wall"][1],code),zones,rows,top,idx)
        else:
            top.pop("clear_steps")
            for zone in ("clear","reveal","final_wall"):
                for field in ("trail","trail_growth"):
                    del top[zone][field]
                for field in ("trail","new_area","steps","stable_step","stable_colour","new_step","new_colour"):
                    rows[zone].pop(field,None)
    return record


def empty_peaks():
    return {k:{c:{} for c in CODES} for k in G.STREAMS}


def case(geometry,op,phase,guide,models,idx,peaks):
    images,guides,zones,_ = geometry
    streams = {k:stream(images[k],guides[k][guide],op,phase,models) for k in G.STREAMS}
    for i in (0,1):
        np.testing.assert_array_equal(streams["event"][i][:G.WARM],streams["wall"][i][:G.WARM])
    return {k:score(k,streams,images,guides,guide,zones,phase,idx,peaks[k]) for k in G.STREAMS}


def run():
    before = sources()
    assert before["chase_scene.py"] == "3e55c8ea5624ea967f05701972013090728502d701965d31db9a7865c601ac9d"
    check = G.check()
    assert check["sha256"] == SCENE == G.PIN
    assert (G.WARM,G.MARGIN,G.PATCH) == (V.scene.WARM,V.scene.MARGIN,V.scene.PATCH)
    models = load()
    peaks = empty_peaks()
    docs = {k:dict(names=NAMES,cases={},peaks=peaks[k]) for k in G.STREAMS}
    for w,h in G.SIZES:
        for hz in G.RATES:
            geometry = G.layers(w,h,hz)
            for op in G.NETWORKS:
                for phase in G.PHASES:
                    for guide in G.GUIDES:
                        key = f"{w}x{h}/{hz}/{op}/{phase}/{guide}"
                        rows = case(geometry,op,phase,guide,models,len(docs["event"]["cases"]),peaks)
                        for k in G.STREAMS:
                            docs[k]["cases"][key] = rows[k]
            print(w,h,hz,"complete",flush=True)
    for stream in peaks.values():
        for groups in stream.values():
            for metrics in groups.values():
                for field,z in metrics.items():
                    metrics[field] = [[float(a),float(b),float(c),int(i),int(t),int(x),int(y)]
                                      for a,b,c,i,t,x,y in z]
    assert before == sources() and check == G.check()
    return dict(**docs.pop("event"),**docs,sha256=before,scene=check,numpy=np.__version__)


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Run without -O")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check",action="store_true")
    args = parser.parse_args()
    result = run()
    if args.check:
        assert result == json.loads(OUT.read_text())
        print("chase.json matched")
    else:
        OUT.write_text(json.dumps(result,separators=(",",":"),allow_nan=False)+"\n")
        print(OUT)
