"""Repeat Veil for the null-space series, plus an isolated history-term diagnostic."""
import argparse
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
v = SimpleNamespace(**runpy.run_path(str(D/"veil.py")))
OUT = D/"evidence/nullveil.json"
EXTRA = ("basalt","lumen","helium","horizon")
NAMES = [*v.BASE,*EXTRA]
REFERENCE = "2def52b480c6b3a65667adb047452de932b30f2e381c103dbdcc7404ea9bd4ba"


def sources():
    return {**v.sources(),**{key:v.sha(D/key) for key in ("nullveil.py","nullmodel.py","nullplan.py",
             "evidence/sensitivity.json","evidence/veil.json")}}


def reference():
    assert v.sha(v.OUT) == REFERENCE
    data = json.loads(v.OUT.read_text())
    assert data["sha256"] == v.sources() and data["names"] == v.NAMES
    assert data["scene"] == v.scene.check() and data["scene"]["sha256"] == v.LOCK
    return data


def load():
    controls = v.load_models()
    model = v.load_path("nullmodel.py")
    # The private Veil instance checks the order of four output slots. Keep its
    # labels local and give the actual public record the four new names.
    def batch(t):
        out = model.batch(t)
        assert tuple(out) == EXTRA
        return dict(zip(v.BAND,out.values(),strict=True))
    controls.band = SimpleNamespace(batch=batch)
    return controls,model


def stream(images,motion,op,phase,models,want_target):
    controls,model = models
    state = None
    native,disabled,targets = [],[],[]
    keys = v.hashlib.sha256()
    for i,(x,mv) in enumerate(zip(images,motion,strict=True)):
        slot = (i+phase)%2
        t,state,goal = v.prepare(x,op,slot,mv,state,controls.q,want_target)
        check = i in (v.scene.WARM+1,v.scene.WARM+2)
        # No changes to p, q, trust, age, motion or the two stored phase contributions.
        off = model.pic(*t[:3],slot=slot,past=t[6],age=t[8][...,None],gap=1.-t[7][...,None],usable=False)
        assert tuple(off) == EXTRA
        if check:
            fresh = t[2]-t[1] if slot else t[1]-x
            verify = model.batch((*t[:6],fresh,*t[7:]))
            for k in EXTRA:
                np.testing.assert_array_equal(off[k],verify[k])
        key,rgb = v.display(t,controls,check)
        altered = np.stack(list(off.values()),axis=2)
        assert np.isfinite(altered).all() and altered.min() >= -v.EPS and altered.max() <= 1.+v.EPS
        keys.update(key)
        native.append(rgb)
        disabled.append(altered)
        if want_target:
            targets.append(goal)
    rgb = np.stack(native)
    alternate = np.concatenate((rgb[...,:len(v.BASE),:],np.stack(disabled)),axis=3)
    args = (np.stack(targets) if want_target else None,keys.hexdigest())
    return (rgb,*args),(alternate,*args)


def masks(zones):
    first = zones["reveal"]
    follow = np.roll(first,1,axis=0) & zones["clear"]
    follow[0] = False
    aligned = np.roll(follow,-1,axis=0)
    count = first.cumsum(0)
    assert (first[aligned]).all() and aligned.sum() == follow.sum()
    extra = dict(open0=aligned,open1=follow,event1=first & (count==1),event2=first & (count==2))
    assert all(m.any() for m in extra.values())
    return {**zones,**extra}


def opening(record,fig,blank,zones,peaks,idx):
    start,follow = zones["open0"],zones["open1"]
    for code in v.CODES:
        def encode(z):
            return z*255. if code == "raw" else np.rint(255.*z.astype(np.float16).astype(float))
        error = encode(fig)-encode(blank)
        for label in ("open0","open1","event1","event2"):
            region = zones[label]
            e = error[region]
            z = abs(e).max(-1)
            row = record[code][label]
            row["trail"] = abs(e).mean((0,2)).tolist()
            row["trail_rg"] = abs(e[...,0]-e[...,1]).mean(0).tolist()
            row["trail_bg"] = abs(e[...,2]-e[...,1]).mean(0).tolist()
            row["new_area"] = ((z[:,:1] <= 2.+v.EPS) & (z > 2.+v.EPS)).sum(0).tolist()
            v.extrema(peaks[code][label],"trail",z,np.argwhere(region),idx)
        a,b = error[start],error[follow]
        t,y,x = np.where(follow)
        np.testing.assert_array_equal(a,error[t-1,y,x])
        size = abs(b)-abs(a)
        growth = np.maximum(size,0.)
        decay = np.maximum(-size,0.)
        flip = np.where(a*b < 0.,2.*np.minimum(abs(a),abs(b)),0.)
        np.testing.assert_allclose(abs(b-a),growth+decay+flip,rtol=0.,atol=v.EPS)
        out = record[code]["open1"]
        for k,z in (("growth",growth),("decay",decay),("flip",flip),("change",abs(b-a))):
            out[k] = z.mean((0,2)).tolist()
        v.events(out,error,follow,peaks[code].setdefault("open_steps",{}),idx)


def check_prior(row,prior):
    for key in ("inputs","blank","frames","controls","target"):
        assert row[key] == prior[key],key
    for code in v.CODES:
        for group,r in prior[code].items():
            for metric,x in r.items():
                y = row[code][group][metric]
                if isinstance(x,list):
                    assert y[:len(v.BASE)] == x[:len(v.BASE)],(code,group,metric)
                else:
                    assert x == y,(code,group,metric)


def measure(key,idx,pair,drawn,old,peaks):
    _,_,op,phase,guide = key.split("/")
    images,wall,real,blanks,zones = drawn
    zones = masks(zones)
    f = stream(images,real[guide],op,int(phase),pair,True)
    b = stream(wall,blanks[guide],op,int(phase),pair,False)
    result = []
    for current,empty,p in zip(f,b,peaks,strict=True):
        row = v.score(current,empty,real["dominant"],zones,images,idx,p)
        check_prior(row,old)
        opening(row,current[0],empty[0],zones,p,idx)
        result.append(row)
    return result


def finish(g):
    for groups in g.values():
        for signals in groups.values():
            for field,z in signals.items():
                signals[field] = [[float(a),float(b),float(c),int(i),int(t),int(x),int(y)]
                                  for a,b,c,i,t,x,y in z]


def run():
    pins = sources()
    old = reference()
    models = load()
    docs = [dict(names=NAMES,cases={},peaks={c:{} for c in v.CODES}) for _ in range(2)]
    peaks = [r["peaks"] for r in docs]
    for w,h in v.scene.SIZES:
        for rate in v.scene.RATES:
            drawn = v.scene.draw(w,h,rate)
            for op in v.scene.NETWORKS:
                for phase in v.scene.PHASES:
                    for guide in v.scene.GUIDES:
                        key = f"{w}x{h}/{rate}/{op}/{phase}/{guide}"
                        rows = measure(key,len(docs[0]["cases"]),models,drawn,old["cases"][key],peaks)
                        for d,row in zip(docs,rows,strict=True):
                            d["cases"][key] = row
            print(w,h,rate,"matched",flush=True)
    for d in docs:
        assert list(d["cases"]) == list(old["cases"])
        finish(d["peaks"])
    assert pins == sources() and old["scene"] == v.scene.check()
    return dict(**docs[0],off=docs[1],sha256=pins,scene=old["scene"],numpy=np.__version__)


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Run without -O")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check",action="store_true")
    args = parser.parse_args()
    doc = run()
    if args.check:
        assert doc == json.loads(OUT.read_text())
        print("nullveil.json matched")
    else:
        OUT.write_text(json.dumps(doc,separators=(",",":"),allow_nan=False)+"\n")
        print(OUT)
