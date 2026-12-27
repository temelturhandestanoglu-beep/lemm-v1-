"""CPU evaluation for Returnlight. No display model is imported until requested."""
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
G = SimpleNamespace(**runpy.run_path(str(D/"returnlight_scene.py")))
H = SimpleNamespace(**runpy.run_path(str(D/"loopshade.py")))
bind,P,C,V,R,EPS,CODES = H.bind,H.P,H.C,H.V,H.R,H.EPS,H.CODES
SCENE = "c5b2494c8aaedb06e54f40ded4c3794c26f7ce9cca90da4be1be14ea5661a8ea"
QUIET = "../koruma/quiet/quiet.py"
IMPORTS = ("loopshade","latticewall","prism","canopy","ridge","fern","driftwall","chase","veil")
FILES = ("returnlight_scene.py","evidence/returnlight_scene.json","returnlight_eval.py",QUIET,
         *(name+suffix for name in IMPORTS for suffix in (".py","_scene.py")))
RELEASE = ("release","reveal","matched3","matched5","matched_flat","matched_mark","odd","even",
           "odd_matched","even_matched","odd_mark","even_mark","odd_flat","even_flat")
OPEN = tuple(k+"_open"+str(j) for k in ("odd","even") for j in range(4))
STILL = ("short","long","final","last","short_matched","long_matched","short_mark","long_mark",
         "short_flat","long_flat",*("short"+str(i) for i in range(1,4)),*("long"+str(i) for i in range(1,9)))
PAIRED = ("clean","clear",*RELEASE,*OPEN,*STILL)
BETWEEN = ("even","even_matched","even_mark","even_flat","long1","long2","long3",
           *("even_open"+str(i) for i in range(4)))
CONTRAST = ("all","active","partial","full","full_wrong","full_lost","thin","matched5",
            "odd_matched","even_matched","short","long","last")
DETAIL = ("all","thin","mark","matched_mark","short_mark","long_mark","last")
envelope = bind(R.envelope,G=G)
comparison = bind(R.comparison,G=G,envelope=envelope)
detail = bind(C.detail,DETAIL=DETAIL)
paired = bind(C.paired,PAIR=PAIRED)
matched = bind(H.matched,envelope=envelope)
empty_peaks = bind(R.empty_peaks,G=G)


def check_scene():
    assert V.sha(D/"returnlight_scene.py")=="d77d3b87cce8896afc8c224d9012029e4c905a252ae10c14e859c2a029fb724e"
    assert V.sha(D/"loopshade.py")=="1ba15c8311ffe87e2d8fd0c5479d4a87618b2aa6c3196c7b3bc6b7b792fb7399"
    assert (G.WARM,G.MARGIN,G.PATCH,G.EPS)==(V.scene.WARM,V.scene.MARGIN,V.scene.PATCH,EPS)
    rec = G.check()
    assert rec["sha256"]==G.PIN==SCENE
    assert rec==json.loads((D/"evidence/returnlight_scene.json").read_text())
    return rec


def methods(names):
    if isinstance(names,str):
        raise ValueError("Yöntem adları liste veya demet olmalı")
    names = tuple(names)
    if not names or any(not isinstance(k,str) or not k or k.lower()=="v3" for k in names):
        raise ValueError("Yöntem adları gerekli. V3 karşılaştırma için ayrılmıştır.")
    if len(set(names))!=len(names):
        raise ValueError("Yöntem adları tekrarlanmamalı")
    return names


def adapters(paths):
    functions,names = [],[]
    for path in paths:
        module = V.load_path(str(Path(path).resolve()))
        fn = getattr(module,"apply",None) or getattr(module,"batch",None)
        if not callable(fn):
            raise ValueError(f"{path} için apply(t) veya batch(t) gerekli")
        expected = methods(getattr(module,"NAMES",None) or getattr(module,"PLAN",()))
        functions.append((fn,expected))
        names.extend(expected)

    def apply(t):
        joined = {}
        for fn,expected in functions:
            out = fn(t)
            if tuple(out)!=expected:
                raise ValueError(f"Beklenen çıktı sırası {expected}")
            joined.update(out)
        return joined
    return apply,methods(names)


def display(t,m,check):
    assert len(t)==10 and t[3] is None
    assert all(not a.flags.writeable for a in t if isinstance(a,np.ndarray))
    key = V.digest(t)
    if not check and key in m.memo:
        return key,m.memo[key]
    result = m.apply(t)
    assert tuple(result)==m.names
    if check:
        result = {k:np.array(v,copy=True) for k,v in result.items()}
        fake = np.broadcast_to([.017,-.021,.067],t[0].shape)
        probe = m.apply((*t[:3],fake,*t[4:]))
        assert tuple(probe)==m.names
        for name in m.names:
            np.testing.assert_array_equal(result[name],probe[name])
    assert key==V.digest(t)
    # The reference display is evaluated after the external callback.
    y = np.stack((t[2]+m.q.boost(*t[:3]),*result.values()),axis=2)
    assert y.shape==(*t[0].shape[:2],len(m.names)+1,3)
    assert np.isfinite(y).all() and -EPS<=y.min() and y.max()<=1.+EPS
    if key in m.memo:
        np.testing.assert_array_equal(y,m.memo[key])
    m.memo[key] = y
    return key,y


stream = bind(R.F.stream,G=G,display=display)


def masks(data,which,guide):
    _,_,z,by,_ = data
    clean = z["wall"] if which=="event" else z["clear"]|z["release"]|z["short"]|z["long"]
    return {**z,**(by[guide] if which=="event" else {}),"clean":clean}


def check_inputs(images,targets,d,zones):
    refs,cuts = d["refs"],d["cuts"]
    np.testing.assert_array_equal((cuts-refs)%2,[1,0])
    p = d["phase_ref"]
    assert (p<G.WARM).all() and (p>=0).all() and not ((np.arange(len(p))-p)%2).any()
    rest = d["stage"]==0
    for group in (images,targets):
        for value in group.values():
            np.testing.assert_array_equal(value[rest],group["wall"][p[rest]])
    for k in ("event","lamp"):
        mask = zones[k]["clean"]
        np.testing.assert_array_equal(images[k][mask],images["wall"][mask])
    same = (images["event"]==images["lamp"]).all(-1)
    assert G.local(same&np.roll(same,1,axis=0),5)[zones["event"]["matched5"]].all()


def returns(y,d,z,rows,top,idx):
    # Phase-matched warm frame versus local start and corresponding time in the first stop.
    first,last = d["cuts"]
    tags = (*RELEASE,*OPEN,*STILL)
    matched(y-y[d["phase_ref"]],"cycle",tags,z,rows,top,idx)
    ref = np.where(np.arange(len(y))<last,d["refs"][0],d["refs"][1])
    matched(y-y[ref],"localref",tags,z,rows,top,idx)
    change = np.zeros_like(y)
    change[last:last+4] = y[last:last+4]-y[first:first+4]
    matched(change,"between",BETWEEN,z,rows,top,idx)


def steps(y,mask,row,top,idx):
    V.events(row,y,mask,top,idx)
    t,b,a = np.where(mask)
    delta = y[t,b,a]-y[t-1,b,a]
    row["step_rgb"] = abs(delta).mean((0,2)).tolist()
    row["step_colour"] = abs(V.opponent(delta)).mean((0,2)).tolist()


def score(streams,data,zones,guide,phase,idx,peaks,contrast):
    images,guides,_,_,d = data
    check_inputs(images,{k:v[1] for k,v in streams.items()},d,zones)
    result = {}
    for k,(raw,target,digest) in streams.items():
        rec = result[k] = dict(inputs=digest,frames=len(raw),target=V.digest((target,)).hex(),
            controls=V.digest((raw[...,:1,:],)).hex(),outputs=V.digest((raw,)).hex())
        if k=="event":
            rec["contrast"] = {}
    for code in CODES:
        ys = {k:C.encode(v[0],code) for k,v in streams.items()}
        goals = {k:C.encode(v[1],code) for k,v in streams.items()}
        for k in G.STREAMS:
            z,top = zones[k],peaks[k][code]
            y,goal = ys[k],goals[k]
            rows = result[k][code] = comparison(y,goal,guides[k]["exact"],z,idx,top)
            detail(y,goal,z,rows,top,idx)
            returns(y,d,z,rows,top,idx)
            for tag in STILL:
                steps(y,z[tag],rows[tag],top.setdefault(tag+"_steps",{}),idx)
            if k!="wall":
                diff = y-ys["wall"]
                paired(diff,goal-goals["wall"],z,rows,top,idx)
                clean = z["clean"]&np.roll(z["clean"],1,axis=0)
                steps(diff,clean,rows["clean"],top.setdefault("clean_steps",{}),idx)
            if k=="event":
                matched(y-ys["lamp"],"cause",(*RELEASE,*OPEN,*STILL,"matched_guide"),z,rows,top,idx)
                result[k]["contrast"][code] = contrast(y,goal,z,idx,phase)
    return result


def case(data,op,phase,guide,models,idx,peaks):
    images,guides,_,_,d = data
    state = SimpleNamespace(**vars(models),memo={})
    streams = {k:stream(images[k],guides[k][guide],d["trust"],op,phase,state) for k in G.STREAMS}
    zones = {k:masks(data,k,guide) for k in G.STREAMS}
    return score(streams,data,zones,guide,phase,idx,peaks,models.contrast)


def runner(apply,names,dependencies=()):
    names = methods(names)
    all_names = ["V3",*names]
    pairs = tuple((k,"V3") for k in names)
    contrast = bind(P.contrast,G=G,NAMES=all_names,MATCH=pairs,CONTRAST=CONTRAST)
    files = [D/p for p in FILES]+[Path(p).resolve() for p in dependencies]

    def sources():
        return {os.path.relpath(p,D):V.sha(p) for p in files}

    def load():
        return SimpleNamespace(apply=apply,names=names,contrast=contrast,q=V.load_path(QUIET))

    run = bind(P.A.run,G=G,NAMES=all_names,MATCH=pairs,sources=sources,check_scene=check_scene,
               load=load,empty_peaks=empty_peaks,case=case)
    return SimpleNamespace(run=run,load=load,sources=sources,contrast=contrast,names=all_names)


def evaluate(apply,names,dependencies=()):
    if not __debug__:
        raise RuntimeError("Run without -O")
    return runner(apply,names,dependencies).run()


if __name__=="__main__":
    app = argparse.ArgumentParser(description=__doc__)
    app.add_argument("--adapter",nargs="+",required=True,type=Path)
    app.add_argument("--dependency",nargs="*",default=[],type=Path)
    mode = app.add_mutually_exclusive_group(required=True)
    mode.add_argument("--out",type=Path)
    mode.add_argument("--check",type=Path)
    args = app.parse_args()
    deps = [*args.adapter,*args.dependency]
    if args.out and args.out.resolve() in {*(p.resolve() for p in deps),*((D/p).resolve() for p in FILES)}:
        app.error("Bir girdi dosyasının üstüne yazılamaz")
    model,names = adapters(args.adapter)
    doc = evaluate(model,names,deps)
    if args.check:
        assert doc==json.loads(args.check.read_text())
        print(args.check,"matched")
    else:
        args.out.write_text(json.dumps(doc,separators=(",",":"),allow_nan=False)+"\n")
        print(args.out)
