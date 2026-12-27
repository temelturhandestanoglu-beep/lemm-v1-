"""Extend the frozen Prism stream with four Bough outputs and check the original ten."""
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
OUT = D/"evidence/prism_bough.json"
L = SimpleNamespace(**runpy.run_path(str(D/"latticewall.py")))
P,bind,V,NEW = L.P,L.bind,L.V,L.NEW
G,CODES,SCENE = P.G,P.CODES,P.SCENE
BASE = tuple(P.NAMES)
NAMES = [*BASE,*NEW]
MATCH = P.MATCH+L.MATCH
BACKGROUND,PAIR,POST,CROSS,UNLIT = P.BACKGROUND,P.PAIR,P.POST,P.CROSS,P.UNLIT
masks,empty_peaks,check_scene = P.masks,P.empty_peaks,P.check_scene
REFERENCE = "f66fe53de1bc627e0e30716a1b954fdb410fe4c27a34dcd0e6bc671a34ae795c"


def sources():
    assert V.sha(P.OUT)==REFERENCE
    return {**L.sources(),"boughprism.py":V.sha(D/"boughprism.py"),"evidence/prism.json":REFERENCE}


def load():
    m = P.load()
    m.bough = V.load_path("boughmodel.py")
    assert tuple(m.bough.PLAN)==NEW
    return m


def display(t,m,check):
    assert len(t)==10 and t[3] is None
    key = V.digest(t)
    if not check and key in m.memo:
        return key,m.memo[key]
    new = m.bough.batch(t)
    assert tuple(new)==NEW
    endpoints = (t[7]==1.)|(t[7]==0.)
    for a,b in zip(NEW[::2],NEW[1::2],strict=True):
        np.testing.assert_array_equal(new[a][endpoints],new[b][endpoints])
    if check:
        dummy = np.broadcast_to([.017,-.021,.067],t[0].shape)
        changed = m.bough.batch((*t[:3],dummy,*t[4:]))
        for k in NEW:
            np.testing.assert_array_equal(new[k],changed[k])
    # A separate memo preserves Prism's original tuple and checks, including V3 last.
    prior = SimpleNamespace(**{**vars(m),"memo":{}})
    key0,y0 = P.display(t,prior,check)
    assert key0==key
    y = np.concatenate((y0,np.stack(tuple(new.values()),axis=2)),axis=2)
    assert y.shape==(*t[0].shape[:2],len(NAMES),3)
    assert np.isfinite(y).all() and -V.EPS<=y.min() and y.max()<=1.+V.EPS
    if key in m.memo:
        np.testing.assert_array_equal(y,m.memo[key])
    m.memo[key] = y
    return key,y


render = bind(P.stream,display=display)
contrast = bind(P.contrast,NAMES=NAMES,MATCH=MATCH)


def stream(images,motion,confidence,op,phase,models):
    raw,target,digest = render(images,motion,confidence,op,phase,models)
    models.previous.append(V.digest((raw[...,:len(BASE),:],)).hex())
    return raw,target,digest


measure = bind(P.case,stream=stream,contrast=contrast)


def case(geometry,op,phase,guide,models,idx,peaks):
    state = SimpleNamespace(**vars(models),previous=[])
    record = measure(geometry,op,phase,guide,state,idx,peaks)
    for k,checksum in zip(G.STREAMS,state.previous,strict=True):
        record[k]["previous"] = checksum
    return record


def unchanged(old,new,path=()):
    # Old arrays are a prefix of the method or comparison dimension.
    if isinstance(old,dict):
        for key,value in old.items():
            name = "previous" if key=="outputs" else key
            unchanged(value,new[name],path+(key,))
    elif isinstance(old,list):
        assert len(new)>=len(old),path
        if old and isinstance(old[0],list):
            for i,value in enumerate(old):
                unchanged(value,new[i],path+(i,))
        else:
            assert old==new[:len(old)],path
    else:
        assert old==new,path


def verify(result):
    assert V.sha(P.OUT)==REFERENCE
    old = json.loads(P.OUT.read_text())
    assert old["names"]==list(BASE) and old["sha256"]==P.sources()
    assert result["names"]==NAMES
    for source in (old,result):
        assert len(source["cases"])==32
    unchanged(old,result)


execute = bind(P.A.run,G=G,NAMES=NAMES,MATCH=MATCH,sources=sources,check_scene=check_scene,
               load=load,empty_peaks=empty_peaks,case=case)


def run():
    result = execute()
    verify(result)
    return result


if __name__=="__main__":
    if not __debug__:
        raise RuntimeError("Run without -O")
    app = argparse.ArgumentParser(description=__doc__)
    app.add_argument("--check",action="store_true")
    args = app.parse_args()
    result = run()
    if args.check:
        assert result==json.loads(OUT.read_text())
        print("prism_bough.json matched")
    else:
        OUT.write_text(json.dumps(result,separators=(",",":"),allow_nan=False)+"\n")
        print(OUT)
