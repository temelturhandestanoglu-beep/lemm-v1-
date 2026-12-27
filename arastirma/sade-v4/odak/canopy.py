"""Canopy 3.00. One event, its equal-luminance counterpart and a clean wall."""
import argparse
import json
import os
from pathlib import Path
import runpy
import sys
from types import FunctionType, SimpleNamespace

if __name__=="__main__":
    sys.dont_write_bytecode = True
    for key in ("OPENBLAS_NUM_THREADS","OMP_NUM_THREADS","MKL_NUM_THREADS","NUMEXPR_NUM_THREADS"):
        os.environ[key] = "1"
import numpy as np

D = Path(__file__).resolve().parent
OUT = D/"evidence/canopy.json"
G = SimpleNamespace(**runpy.run_path(str(D/"canopy_scene.py")))
R = SimpleNamespace(**runpy.run_path(str(D/"ridge.py")))
C,V,EPS,CODES = R.C,R.V,R.EPS,R.CODES
SCENE = "db3eba9fcfc67d4e282850051b1abe3376a2cfbdba15bf5c2699f76d28f64035"
BASE = ("V3","shield","galena","mica","jasper","willow","larch")
NEW = ("elm","cedar","pine","spruce")
NAMES = [*BASE,*NEW]
MATCH = tuple((k,v) for v in ("willow","larch") for k in NEW)+(("cedar","elm"),("spruce","pine"))
PAIR = ("clear","reveal","actor_reveal","plant_reveal","flat_reveal","flat_trail","flat",
        "open0","open1","open2","near","final_wall","still_near","still_far","hue_remote",
        "hue_departed","camera_only","shadow_only","both_change")
REMOTE = ("hue_remote","hue_departed")
HUE = (*REMOTE,"clear","hue_near","hue_far","hue_other","still_near","still_far","constant",
       "camera_only","shadow_only","both_change","reveal","flat_reveal","flat_trail","final_wall")
STABLE = ("constant","still_near","still_far")
SCREEN = (*STABLE,"camera_only","shadow_only","both_change","coverage_change","flat_trail",
          "hue_remote","hue_departed","jitter","restart","final")
CONTRAST = ("all","partial","full","missing","other","hair","plant","thin","reveal","flat_trail",
            "still_near","camera_only","shadow_only","jitter","restart","final",*REMOTE)
# Keep the original sample counts and arithmetic. Only globals for names, geometry
# and group selection are rebound in local copies of these functions.
def bind(fn,**changes):
    return FunctionType(fn.__code__,dict(fn.__globals__,**changes),fn.__name__,fn.__defaults__,fn.__closure__)


paired = bind(C.paired,PAIR=PAIR)
contrast = bind(R.F.contrast,NAMES=NAMES,MATCH=MATCH,CONTRAST=CONTRAST,G=G)
comparison = bind(R.comparison,G=G,envelope=bind(R.envelope,G=G))
aligned = bind(R.aligned,G=G)


def sources():
    files = ["canopy.py","canopy_scene.py","crownmodel.py"]
    files += [f for f in ("crownplan.py","crownbasis.py","crowntrain.py","crownfit.py",
                          "CROWN-PLAN.md","evidence/crownfit.json") if (D/f).is_file()]
    return {**R.sources(),**{f:V.sha(D/f) for f in files}}


def check_scene():
    assert V.sha(D/"canopy_scene.py")=="db07973f4f747e31d416468aa684639c53775bc0a201a1928c2fe24f0e28cd55"
    assert V.sha(D/"ridge.py")=="b28f6e6bc0f6022c223fee76a58a419529c05ca81de2f2f4e6f3b73addef2acd"
    assert (G.MARGIN,G.WARM,G.PATCH,G.EPS)==(V.scene.MARGIN,V.scene.WARM,V.scene.PATCH,V.EPS)
    data = G.check()
    assert data["sha256"]==SCENE==G.PIN
    return data


def load():
    m = R.load()
    m.crown = V.load_path("crownmodel.py")
    assert tuple(getattr(m.crown,"PLAN",NEW))==NEW
    return m


def display(t,m,check):
    assert len(t)==10 and t[3] is None
    assert all(not a.flags.writeable for a in t if isinstance(a,np.ndarray))
    key = V.digest(t)
    controls = [getattr(m,k).batch(t)[k] for k in BASE[1:5]]
    grove = m.grove.batch(t)
    controls.extend(grove[n] for n in BASE[5:])
    new = m.crown.batch(t)
    assert tuple(new)==NEW
    for a,b in zip(NEW[::2],NEW[1::2],strict=True):
        np.testing.assert_array_equal(new[a][t[7]==1.],new[b][t[7]==1.])
    if check:
        dummy = np.broadcast_to([-.062,.019,.084],t[0].shape)
        changed = m.crown.batch((*t[:3],dummy,*t[4:]))
        for k in NEW:
            np.testing.assert_array_equal(new[k],changed[k])
    assert V.digest(t)==key
    # The V3 readout and three-pass target are never in t.
    y = np.stack((t[2]+m.q.boost(*t[:3]),*controls,*new.values()),2)
    assert y.shape==(*t[0].shape[:2],len(NAMES),3)
    assert np.isfinite(y).all() and -EPS<=y.min() and y.max()<=1.+EPS
    return key,y


stream = bind(R.F.stream,G=G,display=display)


def masks(data,which,guide,phase):
    images,guides,z,groups,d = data
    out = dict(z)
    if which!="wall":
        out.update(groups[guide])
    x = images[which]
    previous = G.backward(x,guides[which]["exact"])
    out["aligned"] = z["valid"]&(abs(x-previous).max(-1)*255.<EPS)
    out["aligned_motion"] = out["aligned"]&z["motion"]
    slot = ((np.arange(len(x))+phase)%2)[:,None,None]
    for s in G.PHASES:
        for tag in ("missing","partial","full"):
            out[f"slot{s}_{tag}"] = z[tag]&(slot==s)
    for tag,level in zip(("quarter","half","three_quarters"),G.LEVELS[1:-1],strict=True):
        out[tag] = z["partial"]&(d["trust"]==level)
    return out


def count_event(row,key,peak):
    # The same zero-to-over-one criterion as the earlier chroma and RGB tests.
    same = peak[:,:1]<EPS
    event = same&(peak>1.+EPS)
    row["stable_"+key] = int(same.sum())
    row["new_"+key] = event.sum(0).tolist()
    assert row["new_"+key][0]==0


def check_remote(images,targets,zones):
    # Guard before encoding: equal bytes are insufficient evidence of equal targets.
    for z in REMOTE:
        mask = zones[z]
        assert mask.any() and not (mask&~zones["clear"]).any()
        for pair in (images,targets):
            np.testing.assert_array_equal(pair["event"][mask],pair["hue"][mask])


def contamination(y,hue,goal,hue_goal,zones,rows,top,idx):
    # Raw paired response and paired error are different close to a painted edge.
    difference = y-hue
    target = goal-hue_goal
    for tag in HUE:
        mask = zones[tag]
        coords = np.argwhere(mask)
        v = difference[mask]
        t = target[mask]
        row = rows[tag]
        row["hue_target"] = float(abs(t).mean())
        if tag in REMOTE:
            assert not t.any()
        for field,q in (("hue",v),("leak",v-t[:,None,:])):
            for name,signal in (("rgb",q),("colour",V.opponent(q))):
                key = field+"_"+name
                row[key] = abs(signal).mean((0,2)).tolist()
                peak = abs(signal).max(-1)
                count_event(row,key,peak)
                V.extrema(top[tag],key,peak,coords,idx)


def screen(y,goal,x,zones,rows,top,idx):
    # Fixed-screen changes include real motion and lighting. Subtract the target
    # transition before assigning error, even on an unchanged input centre.
    for tag in SCREEN:
        points = np.argwhere(zones[tag])
        t,b,a = points.T
        assert len(t) and t.min()>0
        def change(z):
            return z[t,b,a]-z[t-1,b,a]
        dy,dgoal,dx = change(y),change(goal),255.*change(x)
        row = rows[tag]
        row["input_delta"] = float(abs(dx).mean())
        row["target_delta"] = float(abs(dgoal).mean())
        err = dy-dgoal[:,None,:]
        for key,v in (("screen_output",dy),("screen_error",err),("screen_colour",V.opponent(err))):
            row[key] = abs(v).mean((0,2)).tolist()
            V.extrema(top[tag],key,abs(v).max(-1),points,idx)
        if tag in STABLE:
            assert abs(dx).max()<=EPS
            for key,v in (("fixed_step",dy),("fixed_colour",V.opponent(dy))):
                count_event(row,key,abs(v).max(-1))


def score(which,streams,geometry,phase,guide,idx,peaks):
    images,guides,_,_,_ = geometry
    x = images[which]
    zones = masks(geometry,which,guide,phase)
    exact = guides[which]["exact"]
    current,target,digest = streams[which]
    rec = dict(inputs=digest,frames=len(current),target=V.digest((target,)).hex(),
               controls=V.digest((current[...,:len(BASE),:],)).hex(),outputs=V.digest((current,)).hex())
    if which=="event":
        rec["contrast"] = {}
    detail = bind(C.detail,DETAIL=tuple(zones))
    for code in CODES:
        y,goal = C.encode(current,code),C.encode(target,code)
        top = peaks[code]
        rows = rec[code] = comparison(y,goal,exact,zones,idx,top)
        detail(y,goal,zones,rows,top,idx)
        aligned(y,exact,zones,rows,top,idx)
        screen(y,goal,x,zones,rows,top,idx)
        still = zones["final"]
        np.testing.assert_array_equal(x[still],np.roll(x,1,axis=0)[still])
        V.events(rows["final"],y,still,top.setdefault("final_steps",{}),idx)
        if which!="wall":
            diff = y-C.encode(streams["wall"][0],code)
            paired(diff,goal-C.encode(streams["wall"][1],code),zones,rows,top,idx)
            clear = zones["clear"]
            valid = zones["valid"]&clear&np.roll(clear,1,axis=0)
            V.events(rows["clear"],diff,valid,top.setdefault("clear_steps",{}),idx)
        if which=="event":
            hue,other,_ = streams["hue"]
            contamination(y,C.encode(hue,code),goal,C.encode(other,code),zones,rows,top,idx)
            rec["contrast"][code] = contrast(y,goal,zones,idx,phase)
    return rec


def case(geometry,op,phase,guide,models,idx,peaks):
    images,guides,z,_,d = geometry
    streams = {k:stream(images[k],guides[k][guide],d["trust"],op,phase,models) for k in G.STREAMS}
    check_remote(images,{k:q[1] for k,q in streams.items()},z)
    return {k:score(k,streams,geometry,phase,guide,idx,peaks[k]) for k in G.STREAMS}


empty_peaks = bind(R.empty_peaks,G=G)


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


if __name__=="__main__":
    if not __debug__:
        raise RuntimeError("Run without -O")
    app = argparse.ArgumentParser(description=__doc__)
    app.add_argument("--check",action="store_true")
    args = app.parse_args()
    result = run()
    if args.check:
        assert result==json.loads(OUT.read_text())
        print("canopy.json matched")
    else:
        OUT.write_text(json.dumps(result,separators=(",",":"),allow_nan=False)+"\n")
        print(OUT)
