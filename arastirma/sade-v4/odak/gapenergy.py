"""Sabit çıkışı iki slotta ve iki hassasiyette önceki yöntemlerle bit bit karşılaştır."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import sys
from types import FunctionType

sys.dont_write_bytecode = True
if hasattr(os,"sched_getaffinity"):
    os.sched_setaffinity(0,{min(os.sched_getaffinity(0))})
import nullenergy as previous
import gapmodel as model

e = previous.e
np = e.np
COMMIT = "0f8b89acd9f7e5b55c6773e0221afbf055e0c6b0"
PINS = {
    "gapmodel.py":"a9faa6e56435476e72c880fbf9b7fff336f617c7ec925b55c883fd82b8c71404",
    "gapplan.py":"7354525db24986ea1b0d7d4e16505b5d88b621b965a02169cd798d0dfb0a2b77",
    "evidence/gapfit.json":"77acf90b68cbeba698a9e6f31fc8c6ce6e22f2b4ab018362070169e7a774588f",
    "nullenergy.py":"949a8b719799a6f5c7331819ce87d2304b5d0c8f1e3a72bade6332225cc01b1d",
    "evidence/energy_nullspace.json":"1ee5028266844b40b241800a947c16ed53dab8bcf026360018ff05c2d8a54deb",
}
NEW = ("zircon","opal","galena","umber")
PARENTS = ("helium","horizon")
NAMES = (*previous.NAMES,*NEW)
OUT = e.E/"energy_gap.json"
TYPES = (np.float64,np.float32)
GROUP_CHANNELS = 32*108*108*3
aggregate = FunctionType(e.aggregate.__code__,{**vars(e),"NAMES":NAMES})


def sources():
    hashes = previous.sources()
    for name,h in PINS.items():
        assert e.mat.digest(e.D/name)==h,name
        hashes["odak/"+name] = h
    assert len(NAMES)==29 and tuple(model.PLAN)==NEW
    assert tuple(model.PLAN.values())==tuple((n,k) for k in (False,True) for n in PARENTS)
    fit = e.read("gapfit")
    assert fit["phase"]==0 and fit["tiles"]==96 and fit["strength"]==3.
    for slot in (0,1):
        w = fit["slots"][str(slot)]["weights"]["all"]
        assert model.W[slot]=={p:w[p]["compact"] for p in PARENTS}
    for name,h in fit["inputs"].items():
        path = (e.D/name).resolve()
        assert e.mat.digest(path)==h,name
        hashes[str(path.relative_to(e.ROOT))] = h
    for name in ("gapenergy.py","evidence/stills_gap.json"):
        hashes["odak/"+name] = e.mat.digest(e.D/name)
    return hashes


def bits(y):
    assert y.dtype.type in TYPES and y.shape==(32,108,108,3)
    assert np.isfinite(y).all() and 0.<=y.min() and y.max()<=1.
    return np.ascontiguousarray(y).view(np.uint64 if y.dtype==np.float64 else np.uint32)


def compare(rgb,targets,scores):
    checks = {}
    for dtype in TYPES:
        x,p,q = (z.astype(dtype,copy=False) for z in rgb)
        for z in (x,p,q):
            z.flags.writeable=False
        slots = checks[np.dtype(dtype).name] = {}
        for slot in (0,1):
            controls = dict(slot=slot,past=None,gap=dtype(0),age=dtype(0),change=dtype(-1),
                            usable=True,raw=(q-p if slot else p-x))
            old = previous.model.pic(x,p,q,**controls)
            out = model.pic(x,p,q,**controls)
            assert tuple(out)==NEW
            hashes,changed = {},{}
            for n in (*PARENTS,*NEW):
                y = old[n] if n in PARENTS else out[n]
                assert y.dtype==dtype
                raw = bits(y)
                hashes[n] = hashlib.sha256(raw).hexdigest()
                if n in NEW:
                    parent = model.PLAN[n][0]
                    changed[n] = int(np.count_nonzero(raw!=bits(old[parent])))
                    assert changed[n]==0 and hashes[n]==hashes[parent],(dtype,slot,n)
                if dtype==np.float64 and slot==0:
                    row = e.rms_by_tile(y,targets)
                    if n in NEW:
                        scores[n] = row
                    assert row==scores[model.PLAN[n][0] if n in NEW else n]
            slots[str(slot)] = dict(sha256=hashes,different_channels=changed)
        assert slots["0"]==slots["1"]
    return checks


def split(groups,prior,key):
    def table(cells,old):
        new = aggregate(cells)
        assert new["tiles"]==old["tiles"]
        for n,row in new["methods"].items():
            before = old["methods"][model.PLAN[n][0] if n in NEW else n]
            assert all(v==before[k] for k,v in row.items()),n
            if n in NEW:
                if "training_bounds" in before:
                    row["training_bounds"] = e.meets(row)
                assert row==before
            else:
                new["methods"][n] = before
        return new
    chosen = [g for g in groups if (g["phase"]==0)==(key=="fit")]
    total = table(chosen,prior[key]["all"])
    assert total["tiles"]==(96 if key=="fit" else 288)
    if key=="fit":
        for n in NEW:
            assert all(total["methods"][n]["training_bounds"].values())
    styles = {s:table([g for g in chosen if g["style"]==s],prior[key]["styles"][s])
              for s in e.s.STYLES}
    return dict(all=total,styles=styles)


def verify(data,prior):
    assert prior==e.read("energy_nullspace") and data["sha256"]==sources()
    assert data["methods"]==list(NAMES) and data["commit"]==COMMIT
    assert data["gap_groups"]=={n:list(pair) for n,pair in model.PLAN.items()}
    for k,v in prior.items():
        if k not in ("methods","sha256","commit","groups","fit","test"):
            assert data[k]==v
    archive,stills = e.read("stills_nullspace"),e.read("stills_gap")
    assert len(data["groups"])==12
    for g,old in zip(data["groups"],prior["groups"],strict=True):
        assert all(g[k]==old[k] for k in ("style","phase","ids"))
        assert g["scores"].keys()==old["scores"].keys()|set(NEW)
        assert all(g["scores"][n]==row for n,row in old["scores"].items())
        ref = stills["groups"][g["style"]][str(g["phase"])]
        earlier = archive["groups"][g["style"]][str(g["phase"])]
        assert ref["ids"]==g["ids"]==earlier["ids"]
        assert set(g["identity"])=={"float64","float32"}
        for slots in g["identity"].values():
            assert set(slots)=={"0","1"} and slots["0"]==slots["1"]
            z = slots["0"]
            assert z["different_channels"]==dict.fromkeys(NEW,0)
            hashes = z["sha256"]
            assert set(hashes)==set((*PARENTS,*NEW))
            assert all(len(bytes.fromhex(h))==32 for h in hashes.values())
            assert hashes["helium"]!=hashes["horizon"]
            for name,(parent,_) in model.PLAN.items():
                assert hashes[name]==hashes[parent]
        for name,(parent,_) in model.PLAN.items():
            assert g["scores"][name]==old["scores"][parent]
            assert ref["rows"][name]==earlier["rows"][parent]
            assert ref["rows"][name]["tile_N3"]==g["scores"][name]["N3"]
    assert data["channels_per_method_slot_type"]==len(data["groups"])*GROUP_CHANNELS
    for part in ("fit","test"):
        assert data[part]==split(data["groups"],prior,part)
        for name,(parent,_) in model.PLAN.items():
            assert stills[part][name]==archive[part][parent]
            row = data[part]["all"]["methods"][name]
            assert row["N3_worse"]==stills[part][name]["worse"]
            assert all(abs(row[k]-stills[part][name][k])<e.mat.EPS for k in ("N1","N3"))
            print(part,name,parent,*[f"{k}={row[k]:.6f}" for k in e.FIELDS])


def run(folder,prior):
    data = dict(prior,sha256=sources(),commit=COMMIT,methods=list(NAMES),groups=[],
                gap_groups={n:list(v) for n,v in model.PLAN.items()},
                channels_per_method_slot_type=12*GROUP_CHANNELS)
    assert data["numpy"]==np.__version__ and data["pillow"]==e.PIL.__version__
    for style in e.s.STYLES:
        x,p,q,one,three = e.s.st.read(folder,style)
        v3 = q+e.s.st.boost(x,p,q)
        for old in prior["groups"]:
            if old["style"]!=style:
                continue
            a,b,c,n1,n3,ref = [e.s.sub(v,old["phase"]) for v in (x,p,q,one,three,v3)]
            targets = dict(X=a,Q=c,N3=n3,N1=n1)
            scores = dict(old["scores"])
            for name,z in dict(targets,V3=ref).items():
                assert e.rms_by_tile(z,targets)==scores[name]
            identity = compare((a,b,c),targets,scores)
            data["groups"].append(dict(old,scores=scores,identity=identity))
            print(style,old["phase"],"32",flush=True)
    for key in ("fit","test"):
        data[key] = split(data["groups"],prior,key)
    verify(data,prior)
    OUT.write_text(json.dumps(data,allow_nan=False,separators=(",",":"))+"\n")


if __name__=="__main__":
    if not __debug__:
        raise RuntimeError("Denetimler etkin olmalı")
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("data",type=Path,nargs="?")
    args=parser.parse_args()
    old=e.read("energy_nullspace")
    previous.verify(old,e.read("energy_band"))
    if args.data:
        run(args.data,old)
    else:
        verify(e.read("energy_gap"),old)
