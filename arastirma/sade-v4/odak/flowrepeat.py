"""Retrospective Flow repeat on frozen unseen/synced cases. Writes no prior evidence."""
import sys
sys.dont_write_bytecode = True
import argparse
import hashlib
import importlib.util
import json
import multiprocessing as mp
from types import SimpleNamespace
from pathlib import Path
import synced as sy
from synced import orig, s, u
import numpy as np

D = u.D
OUT = D/"evidence/flowrepeat.json"
FLOW = ["drift", "traverse", "axial", "margin"]
BASE = ["V3", *FLOW]
NAMES = [*BASE, *("centre_"+k for k in FLOW)]


def sources(deps):
    return {**sy.sources(), **{"odak/"+k:s.blind.sha(D/k) for k in
            ("flowrepeat.py", "flowmodel.py", "evidence/synced.json", *deps)}}


def read_refs():
    old = json.loads(orig.RECORD.read_text())
    diag = json.loads(sy.OUT.read_text())
    assert old["geometry"] == orig.INPUTS == u.check()
    assert old["sha256"] == orig.pins() and diag["sha256"] == sy.sources()
    assert old["names"] == orig.NAMES and diag["names"] == sy.NAMES
    assert len(old["cases"]) == 120 and list(old["cases"]) == list(diag["cases"])
    return old,diag


def setup():
    global model, sync, baseline, diagnostic
    import flowmodel as model
    baseline,diagnostic = read_refs()
    # A separate module instance keeps the frozen ten-model code and data intact.
    spec = importlib.util.spec_from_file_location("flow_synchronised", D/"synced.py")
    sync = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(sync)
    sync.NAMES = list(BASE)
    sync.orig = SimpleNamespace(candidates=model.batch,v3_batch=orig.v3_batch)


def display(t, before, check):
    x, p, q, missing, slot, _, own, trust, age, mv = t
    assert missing is None and all(not v.flags.writeable for v in t if isinstance(v,np.ndarray))
    token = s.digest(t)
    extra = model.batch(t)
    assert list(extra) == FLOW
    if check:
        fake = model.batch((*t[:3], np.broadcast_to([.05,-.09,.038],x.shape), *t[4:]))
        for k in FLOW:
            np.testing.assert_array_equal(extra[k],fake[k])
    dx = mv[...,0]
    valid = (trust >= .999) & (u.X+dx >= 0.) & (u.X+dx <= u.W-1.)
    if before is None:
        valid[:] = False
        change = np.full_like(x[...,:1], -1.)
    else:
        assert valid[u.CORE].all()
        change = np.where(valid[...,None], abs(u.warp(before,dx)-x).max(-1,keepdims=True),-1.)
    prior = model.pic(x,p,q,slot=slot,past=own,age=age[...,None],gap=1.-trust[...,None],
                      usable=valid[...,None],change=change)
    assert list(prior) == FLOW and s.digest(t) == token
    h,old = orig.display(t,before,check)
    assert h == token
    new = np.stack((old[:,:,0],*extra.values(),*prior.values()),axis=2)
    assert np.isfinite(new).all() and new.min() >= -u.EPS and new.max() <= 1.+u.EPS
    return h,old,new


def static(op):
    x,prev,state = u.wall(),None,None
    result = {}
    for slot in (0,1,0,1):
        args,state,_ = u.step(x,slot,op,np.zeros((u.H,u.W)),state)
        got = display(args,prev,True)
        if slot in result:
            assert result[slot][0] == got[0]
            for i in (1,2):
                np.testing.assert_array_equal(result[slot][i],got[i])
        result[slot] = got
        prev = x
    return result


def measure(key, idx, frames, layout, dx, op, phase, empty, cache, aggregated):
    scene, _, _, _, guide = key.split("/")
    inputs,control,old_digest,new_digest = (hashlib.sha256() for _ in range(4))
    a,b,mv = [],[],[]
    state = prev = None
    slots = (np.arange(len(frames))+phase)%2
    streams = [[],[]]
    for i,(x,v) in enumerate(zip(frames,dx,strict=True)):
        slot = int(slots[i])
        t,state,target = u.step(x,slot,op,v,state)
        h,old,new = display(t,prev,i in (u.WARM+2,u.WARM+3))
        bh,ref0,ref1 = empty[slot]
        if i < u.WARM or i == len(frames)-1:
            assert bh == h and np.array_equal(old,ref0) and np.array_equal(new,ref1)
        inputs.update(h+bh)
        control.update(s.digest((old[:,:,:6],ref0[:,:,:6],target)))
        old_digest.update(s.digest((old,ref0)))
        new_digest.update(s.digest((new,ref1)))
        for j,(rgb,ref) in enumerate(((old,ref0),(new,ref1))):
            streams[j].append(np.concatenate((rgb,ref,target[:,:,None]),axis=2))
        a.append(u.q.model(x,op))
        b.append(u.q.model(a[-1],op))
        assert np.array_equal(target,u.q.model(b[-1],op))
        mv.append(t[-1])
        prev = x
    record = dict(frames=len(frames),inputs=inputs.hexdigest(),controls=control.hexdigest(),
                  outputs=old_digest.hexdigest())
    assert all(baseline["cases"][key][k] == v for k,v in record.items()), key
    sync_groups = [{},{}]
    extra = {}
    for j,engine in enumerate((sy,sync)):
        stack = np.stack(streams[j])
        m = len(orig.NAMES) if j == 0 else len(NAMES)
        vals = (stack[...,:m,:],stack[...,m:2*m,:],stack[...,-1:,:],layout)
        score = u.surface_metrics.score(vals,idx,aggregated[j],scene,guide)
        steady = engine.synchronous(frames,a,b,slots,mv,cache[j])
        seq = (stack[:,u.CORE,:len(engine.NAMES),:],steady,stack[:,u.CORE,-1:,:])
        np.testing.assert_allclose(seq[0][-1],seq[1][-1],atol=u.EPS,rtol=0.)
        decomposition = engine.analyse(sync_groups[j],seq,layout,{"summary":score},scene,guide)
        if not j:
            record["summary"] = score
            assert record == baseline["cases"][key],key
            assert decomposition == diagnostic["cases"][key],key
        else:
            extra = dict(frames=len(frames),inputs=record["inputs"],old_outputs=record["outputs"],
                         outputs=new_digest.hexdigest(),summary=score,synced=decomposition)
    return extra,sync_groups


def worker(job):
    scene,guide = job
    aggregate = [{},{}]
    records = {}
    blank = {op:static(op) for op in u.q.MODELS}
    for hz in u.RATES:
        frames,vectors,layout = u.draw(scene,hz)
        for op in u.q.MODELS:
            cache = [{},{}]
            for phase in (0,1):
                key = f"{scene}/{hz}/{op}/{phase}/{guide}"
                idx = list(baseline["cases"]).index(key)
                records[key] = measure(key,idx,frames,layout,vectors[guide],op,phase,blank[op],cache,aggregate)
    old,new = (u.surface_metrics.finish(table) for table in aggregate)
    assert all(baseline["groups"][k] == val for k,val in old.items())
    assert set(new) == set(old) and len(old) == 2 and len(records) == 12
    print("verified",scene,guide,flush=True)
    return records,new


def execute(jobs,deps):
    pins = sources(deps)
    old,diag = read_refs()
    tasks = [(scene,guide) for scene in u.SCENES
             for guide in (u.GUIDES if scene != "shadow" else ("true",))]
    groups,records = {},{}
    with mp.get_context("spawn").Pool(jobs,initializer=setup) as pool:
        for rows,table in pool.imap(worker,tasks):
            groups.update(table)
            records.update(rows)
    assert groups.keys() == old["groups"].keys() and records.keys() == old["cases"].keys()
    # Reduce per-case sums in the exact ordering of the archived single-worker test.
    global_groups = [{},{}]
    cases = {}
    for k in old["cases"]:
        cases[k],pair = records[k]
        for i,part in enumerate(pair):
            for tag,(n,sums) in part.items():
                target = global_groups[i].setdefault(tag,[0,np.zeros_like(sums)])
                target[0] += n
                target[1] += sums
    def finish(acc):
        return {tag:dict(n=n,**sy.compact(z/n)) for tag,(n,z) in acc.items()}
    assert finish(global_groups[0]) == diag["groups"]
    assert sources(deps) == pins
    return dict(sha256=pins,geometry=orig.INPUTS,dependencies=deps,frames=old["frames"],
                numpy=np.__version__,names=NAMES,synced_names=BASE,
                reproduced=dict(unseen=old["names"],synced=diag["names"],cases=len(cases),
                                groups=len(groups),synced_groups=len(diag["groups"])),
                cases=cases,groups=groups,synced=finish(global_groups[1]))


def main():
    if not __debug__:
        raise RuntimeError("Run without -O")
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--jobs",type=int,choices=(1,2),default=2)
    p.add_argument("--dependency",nargs="+",default=["evidence/agreementfit.json"])
    opts = p.parse_args()
    result = execute(opts.jobs,opts.dependency)
    OUT.write_text(json.dumps(result,allow_nan=False,separators=(",",":"))+"\n")
    print("verified",result["reproduced"])


if __name__ == "__main__":
    main()
