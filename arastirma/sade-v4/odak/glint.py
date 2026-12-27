"""Frozen glint test. Four independent histories, one common set of display inputs."""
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
OUT = D/"evidence/glint.json"
V = SimpleNamespace(**runpy.run_path(str(D/"veil.py")))
G = SimpleNamespace(**runpy.run_path(str(D/"glint_scene.py")))
SCENE = "b08edf2421673e17fb8e8c8a96b0607af8335a9ddcb9d554bdbf8762732d38fe"
BASE = ("V3","shield","ellipse","helium","horizon")
NEW = ("zircon","opal","galena","umber")
NAMES = [*BASE,*NEW]
CODES = V.CODES


def sources():
    files = ["glint.py","glint_scene.py","veil.py","../koruma/quiet/quiet.py","../eksen/axis.py",
             "../omuz/candidates.py","../eksen/evidence/fit.json","../eksen/evidence/joint.json",
             "bandmodel.py","bandbasis.py","bandplan.py","echomodel.py","nullmodel.py","nullplan.py",
             "gapmodel.py","gapplan.py","evidence/bandfit.json","evidence/sensitivity.json",
             "evidence/gapfit.json","evidence/weights.json","evidence/gradweights.json"]
    return {name:V.sha(D/name) for name in files}


def load():
    q,shield,band,prior,gap = [V.load_path(k) for k in ("../koruma/quiet/quiet.py","../eksen/axis.py",
                                                       "bandmodel.py","nullmodel.py","gapmodel.py")]
    return SimpleNamespace(q=q,shield=shield,band=band,prior=prior,gap=gap)


def display(t,m,check):
    assert t[3] is None and all(not a.flags.writeable for a in t if isinstance(a,np.ndarray))
    assert (t[7] == 1.).all() and not t[8].any()
    key = V.digest(t)
    shield = m.shield.batch(t)["shield"]
    ellipse = m.band.batch(t)["ellipse"]
    old = m.prior.batch(t)
    new = m.gap.batch(t)
    assert tuple(new) == NEW
    # gap = 0 in the unchanged Veil driver. Check the two unchanged outputs
    # by actual evaluation, not by substituting a copy of the parent output.
    assert np.array_equal(old["helium"],new["zircon"])
    assert np.array_equal(old["horizon"],new["opal"])
    if check:
        dummy = np.broadcast_to([-.072,.015,.033],t[0].shape)
        again = m.gap.batch((*t[:3],dummy,*t[4:]))
        for k in NEW:
            np.testing.assert_array_equal(new[k],again[k])
    assert V.digest(t) == key
    rgb = np.stack((t[2]+m.q.boost(*t[:3]),shield,ellipse,old["helium"],old["horizon"],*new.values()),2)
    assert np.isfinite(rgb).all() and rgb.min() >= -G.EPS and rgb.max() <= 1.+G.EPS
    return key,rgb


def stream(images,motion,op,phase,models):
    frames,targets = [],[]
    state = None
    dig = hashlib.sha256()
    for i,(image,mv) in enumerate(zip(images,motion,strict=True)):
        t,state,goal = V.prepare(image,op,(phase+i)%2,mv,state,models.q,True)
        h,value = display(t,models,i in (G.WARM+1,G.WARM+2))
        frames.append(value)
        targets.append(goal)
        dig.update(h)
    return np.stack(frames),np.stack(targets),dig.hexdigest()


def light_masks(details,zones):
    # Additional diagnostic for the light going out. It does not alter any
    # preselected character masks or the one-code incident-light threshold.
    lit = details["flash"].max(-1) > 0.
    off = zones["all"] & ~lit
    start = np.zeros_like(off)
    start[1:] = lit[:-1] & off[1:]
    assert not start[-2:].any()
    out = {"off":off}
    for age in range(3):
        aged = np.roll(start,age,axis=0)
        assert aged.any() and not (aged & ~off).any()
        out["off"+str(age)] = aged
    return out


def paired(rows,peaks,error,mask,label,idx):
    e = error[mask]
    pix = abs(e).max(-1)
    item = rows.setdefault(label,dict(n=len(e)))
    assert item["n"] == len(e)
    item.update(trail=abs(e).mean((0,2)).tolist(),trail_rg=abs(e[...,0]-e[...,1]).mean(0).tolist(),
                trail_bg=abs(e[...,2]-e[...,1]).mean(0).tolist(),
                new_area=((pix[:,:1] <= 2.+G.EPS) & (pix > 2.+G.EPS)).sum(0).tolist())
    V.extrema(peaks.setdefault(label,{}),"trail",pix,np.argwhere(mask),idx)


def follow(rows,peaks,error,mask,label,idx):
    V.events(rows[label],error,mask,peaks.setdefault(label+"_steps",{}),idx)
    t,y,x = np.where(mask)
    rows[label]["delta"] = abs(error[t,y,x]-error[t-1,y,x]).mean((0,2)).tolist()


def score_one(which,streams,images,guides,zones,off,idx,peaks):
    current,goal,inputs = streams[which]
    actor = which in ("event","character")
    reference = {"event":"light","character":"blank"}.get(which)
    wall = streams[reference][0] if actor else current
    row = dict(inputs=inputs,frames=len(current),target=V.digest((goal,)).hex(),
               controls=V.digest((current[...,:5,:],)).hex(),outputs=V.digest((current,)).hex())
    for code in CODES:
        def encode(z):
            return z*255. if code == "raw" else np.rint(255.*z.astype(np.float16).astype(float))
        y = encode(current)
        ref = encode(wall) if actor else y
        top = peaks[code]
        stats = row[code] = V.compare(y,ref,encode(goal),guides[which]["dominant"],zones,images[which],idx,top)
        if actor:
            e = y-ref
            for prefix in ("open","lit_open"):
                for age in range(3):
                    label = prefix+str(age)
                    paired(stats,top,e,zones[label],label,idx)
                    if age:
                        follow(stats,top,e,zones[label],label,idx)
        else:
            # No fictitious trail against the same image. The character-defined
            # regions still sample direct target errors at the identical points.
            top.pop("clear_steps")
            for label in ("clear","reveal","final_wall"):
                for k in ("trail","trail_growth"):
                    del top[label][k]
                for k in ("trail","new_area","steps","stable_step","stable_colour","new_step","new_colour"):
                    stats[label].pop(k,None)
        if which in ("event","light"):
            no_flash = "character" if which == "event" else "blank"
            residual = y-encode(streams[no_flash][0])
            for label,mask in off.items():
                paired(stats,top,residual,mask,label,idx)
                if label in ("off1","off2"):
                    follow(stats,top,residual,mask,label,idx)
            follow(stats,top,residual,off["off"] & np.roll(off["off"],1,axis=0),"off",idx)
        if which == "event":
            clear = off["off"] & zones["clear"]
            paired(stats,top,y-encode(streams["blank"][0]),clear,"empty",idx)
    return row


def case(geometry,op,phase,guide,models,idx,peaks):
    images,guides,zones,details = geometry
    off = light_masks(details,zones)
    streams = {k:stream(images[k],guides[k][guide],op,phase,models) for k in G.STREAMS}
    for k in G.STREAMS:
        for field in (0,1):
            np.testing.assert_array_equal(streams[k][field][:G.WARM],streams["blank"][field][:G.WARM])
    for a,b in (("event","character"),("light","blank")):
        for field in (0,1):
            np.testing.assert_array_equal(streams[a][field][-1],streams[b][field][-1])
    return {k:score_one(k,streams,images,guides,zones,off,idx,peaks[k]) for k in G.STREAMS}


def empty_peaks():
    return {k:{code:{} for code in CODES} for k in G.STREAMS}


def run():
    pins = sources()
    assert pins["glint_scene.py"] == "2ce2d6d099e0ddd50094ba289be71f47e9b0fa720dba34950ba6380645dd8ea9"
    check = G.check()
    assert check["sha256"] == SCENE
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
                        result = case(geometry,op,phase,guide,models,len(docs["event"]["cases"]),peaks)
                        for k in G.STREAMS:
                            docs[k]["cases"][key] = result[k]
            print(w,h,hz,"complete",flush=True)
    for streams in peaks.values():
        for sections in streams.values():
            for group in sections.values():
                for key,z in group.items():
                    group[key] = [[float(a),float(b),float(c),int(i),int(t),int(x),int(y)]
                                  for a,b,c,i,t,x,y in z]
    assert pins == sources() and check == G.check()
    return dict(**docs.pop("event"),**docs,scene=check,sha256=pins,numpy=np.__version__)


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Run without -O")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check",action="store_true")
    args = parser.parse_args()
    result = run()
    if args.check:
        assert result == json.loads(OUT.read_text())
        print("glint.json matched")
    else:
        OUT.write_text(json.dumps(result,separators=(",",":"),allow_nan=False)+"\n")
        print(OUT)
