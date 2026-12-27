"""Extend the eight Latticewall displays with Orchard. Verify every original field."""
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

D = Path(__file__).resolve().parent
H = SimpleNamespace(**runpy.run_path(str(D/"loopshade.py")))
B = SimpleNamespace(**runpy.run_path(str(D/"boughprism.py")))
bind,L,P,V,NEW,CODES = H.bind,H.L,H.P,H.V,H.NEW,H.CODES


def stable_events(n):
    # V.events only writes new_* peak fields in a case where somebody fired.
    # A new method may fire earlier. Keep the prefix's own first zero ties by
    # rerunning the same event arithmetic on just the original methods.
    def events(row,value,mask,top,idx):
        original = {k:v[:n] for k,v in top.items() if k.startswith("new_") and
                    (top[k.removesuffix("_growth")][:n,0]>0.).any()}
        V.events({},value[...,:n,:],mask,original,idx)
        V.events(row,value,mask,top,idx)
        for k,v in original.items():
            if k.startswith("new_"):
                top[k][:n] = v
    return events


def extend(prior,checksum,script):
    base = tuple(prior.NAMES)
    names = [*base,*NEW]
    pairs = prior.MATCH+H.MATCH
    scene = prior.G
    nested = prior is B

    def sources():
        assert V.sha(prior.OUT)==checksum
        return {**prior.sources(),**H.sources(),script:V.sha(D/script),"orchardlattice.py":V.sha(D/"orchardlattice.py"),
                "boughprism.py":V.sha(D/"boughprism.py"),str(prior.OUT.relative_to(D)):checksum}

    load = bind(H.load,L=prior)
    display = bind(H.display,previous=prior.display,NAMES=names)
    render = bind(H.stream,G=scene,display=display)
    contrast = bind(prior.contrast,NAMES=names,MATCH=pairs)

    def stream(images,motion,confidence,op,phase,models):
        raw,target,digest = render(images,motion,confidence,op,phase,models)
        def sha(n):
            return V.digest((raw[...,:n,:],)).hex()
        snapshot = dict(baseline=sha(len(base)))
        if nested:
            snapshot["previous"] = sha(len(prior.BASE))
        models.snapshots.append(snapshot)
        return raw,target,digest

    # The original comparator retains the first four or six control channels.
    proxy = SimpleNamespace(**{**vars(V),"events":stable_events(len(base))})
    paired = P.paired if nested else bind(L.paired,V=proxy)
    measure = bind(P.case if nested else L.case,stream=stream,contrast=contrast,V=proxy,paired=paired)

    def case(geometry,op,phase,guide,models,idx,peaks):
        state = SimpleNamespace(**vars(models),snapshots=[])
        rows = measure(geometry,op,phase,guide,state,idx,peaks)
        for k,snap in zip(scene.STREAMS,state.snapshots,strict=True):
            rows[k].update(snap)
        return rows

    def verify(doc):
        assert V.sha(prior.OUT)==checksum
        old = json.loads(prior.OUT.read_text())
        assert old["names"]==list(base) and old["sha256"]==prior.sources()
        assert doc["names"]==names and doc["contrast"]==[list(pair) for pair in pairs]
        for k in scene.STREAMS:
            part = old if k=="event" else old[k]
            other = doc if k=="event" else doc[k]
            assert list(part["cases"])==list(other["cases"]) and len(part["cases"])==32
            for row in part["cases"].values():
                row["baseline"] = row.pop("outputs")
        # This comparison includes all earlier digests and exact numeric prefixes,
        # including the old per-location contrast and growth addresses.
        B.unchanged(old,doc)

    execute = bind(P.A.run,G=scene,NAMES=names,MATCH=pairs,sources=sources,check_scene=prior.check_scene,
                   load=load,empty_peaks=prior.empty_peaks,case=case)

    def run():
        doc = execute()
        verify(doc)
        return doc

    return SimpleNamespace(BASE=base,NAMES=names,MATCH=pairs,G=scene,SCENE=prior.SCENE,
                           check_scene=prior.check_scene,masks=prior.masks,empty_peaks=prior.empty_peaks,
                           load=load,display=display,contrast=contrast,sources=sources,case=case,
                           verify=verify,run=run)


REFERENCE = "7e4853ee01db20762083bfb3b0ee2fb3da5e75dc6bd08ac9206ffc1febdf7947"
OUT = D/"evidence/latticewall_orchard.json"
CONTROL,PAIR,STEPS,step_masks = L.CONTROL,L.PAIR,L.STEPS,L.step_masks
globals().update(vars(extend(L,REFERENCE,"orchardlattice.py")))


if __name__=="__main__":
    H.main(run,OUT)
