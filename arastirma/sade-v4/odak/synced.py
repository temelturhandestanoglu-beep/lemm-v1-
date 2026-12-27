"""Diagnostic paired decomposition. No output is ever fed back into the histories."""
import sys
sys.dont_write_bytecode = True
import hashlib
import json
import argparse
import unseen as orig
from unseen import u, s
import numpy as np

D = u.D
OUT = D/"evidence/synced.json"
NAMES = orig.NAMES[:10]
CODES = ("raw", "fp16_rgb8")


def sources():
    return {**orig.pins(), "odak/synced.py":s.blind.sha(D/"synced.py"),
            "odak/evidence/unseen.json":s.blind.sha(orig.RECORD)}


def run_batch(x,a,b,slot,mv):
    terms = (a-x, b-a)
    trust = np.ones(x.shape[:2])
    t = (x,a,b,None,slot,terms[1-slot],terms[slot],trust,np.zeros_like(trust),mv)
    for v in t:
        if isinstance(v,np.ndarray):
            v.flags.writeable = False
    extra = orig.candidates(t)
    assert list(extra) == NAMES[1:]
    y = np.stack((orig.v3_batch(t), *extra.values()),axis=2)
    assert np.isfinite(y).all() and y.min() >= -u.EPS and y.max() <= 1.+u.EPS
    return y


def synchronous(frames, first, second, slot, vectors, cache):
    # The scored rectangle is at least four rows from either border. The display
    # equations use at most one neighbour. Batch disjoint frames, then recheck
    # the first scored rectangle in isolation for each phase and sequence.
    keys = [s.digest((x,m,int(k))) for x,m,k in zip(frames,vectors,slot,strict=True)]
    for k in (0,1):
        unique = {}
        for i in np.flatnonzero(slot == k):
            if keys[i] not in cache:
                unique[keys[i]] = i
        indices = list(unique.values())
        for left in range(0,len(indices),6):
            block = indices[left:left+6]
            def stack(arr):
                return np.concatenate([arr[i] for i in block],axis=0)
            y = run_batch(stack(frames),stack(first),stack(second),k,stack(vectors))
            for i,z in zip(block,np.split(y,len(block)),strict=True):
                cache[keys[i]] = z[u.CORE].copy()
        i = int(np.flatnonzero((slot==k) & (np.arange(len(slot)) >= u.WARM+2))[0])
        solo = run_batch(frames[i],first[i],second[i],k,vectors[i])
        np.testing.assert_array_equal(cache[keys[i]],solo[u.CORE])
    return np.stack([cache[key] for key in keys])


def measure_case(key, record, frames, vectors, op, phase, empty, cache):
    a, b, mv, rgb, target = [], [], [], [], []
    state = previous = None
    inp, control, out = (hashlib.sha256() for _ in range(3))
    slots = (np.arange(len(frames))+phase)%2
    for i, (x,dx) in enumerate(zip(frames,vectors,strict=True)):
        slot = int(slots[i])
        args,state,goal = u.step(x,slot,op,dx,state)
        h,current = orig.display(args,previous,i in (u.WARM+2,u.WARM+3))
        old,blank = empty[slot]
        inp.update(h+old)
        control.update(s.digest((current[:,:,:6],blank[:,:,:6],goal)))
        out.update(s.digest((current,blank)))
        rgb.append(current[u.CORE,:len(NAMES),:])
        first = u.q.model(x,op)
        second = u.q.model(first,op)
        assert np.array_equal(goal,u.q.model(second,op))
        a.append(first)
        b.append(second)
        mv.append(args[-1])
        target.append(goal[u.CORE,None,:])
        previous = x
    assert record["frames"] == len(frames)
    assert (inp.hexdigest(),control.hexdigest(),out.hexdigest()) == tuple(
        record[k] for k in ("inputs","controls","outputs")),key
    steady = synchronous(frames,a,b,slots,mv,cache)
    current, target = np.stack(rgb), np.stack(target)
    np.testing.assert_allclose(current[-1],steady[-1],atol=u.EPS,rtol=0.)
    return current, steady, target


FIELDS = ("E2","S2","H2","positive","negative","cross","net","E_abs","S_abs","H_abs")


def contributions(values, code, temporal):
    def encode(z):
        return z*255. if code == "raw" else np.rint(z.astype(np.float16).astype(float)*255.)
    y, steady, target = (encode(z) for z in values)
    e, a, b = y-target, steady-target, y-steady
    if temporal:
        e,a,b = (np.diff(z,axis=0) for z in (e,a,b))
    skip = u.WARM-int(temporal)
    e,a,b = (z[skip:].reshape(-1,len(NAMES),3) for z in (e,a,b))
    cross = 2.*a*b
    balance = abs(e*e-(a*a+b*b+cross)).max()
    assert balance < u.EPS
    terms = [e*e, a*a, b*b, np.maximum(cross,0.), np.minimum(cross,0.), cross,
             e*e-a*a, abs(e),abs(a),abs(b)]
    return np.stack([x.mean(-1) for x in terms],axis=1),float(balance)


def compact(values):
    result = {k:v.tolist() for k,v in zip(FIELDS,values,strict=True)}
    a,b,c,p,n,r,net = values[:7]
    for residual in (p+n-r, a-b-c-r, net-c-r):
        assert abs(residual).max() < u.EPS
    return result


def append(groups, group, stats, mask):
    if group not in groups:
        groups[group] = [0,np.zeros_like(stats[0])]
    groups[group][0] += int(mask.sum())
    groups[group][1] += stats[mask].sum(0)


def analyse(groups, values, layout, record, scene, guide):
    _,masks,*_ = layout
    use = ("all","moving","stopped","partial_stop","centre_stop","age0","age1","age2","halt","resume")
    split = {tag:masks[tag] for tag in use}
    split["last"] = layout[0][0] == len(values[0])-1
    split["scene/"+scene] = split["all"]
    split["vector/"+guide] = split["all"]
    split["stop/"+scene] = split["stopped"]
    assert split["all"].all() and len(split["all"]) == (len(values[0])-u.WARM)*int(u.CORE.sum())
    result = {}
    for code in CODES:
        for temporal in (False,True):
            label = code+("/delta" if temporal else "/rgb")
            stats,err = contributions(values,code,temporal)
            row = compact(stats.mean(0))
            if code == "fp16_rgb8":
                key = "delta" if temporal else "mae"
                prior = record["summary"]["target"]["all"][key][:len(NAMES)]
                np.testing.assert_allclose(row["E_abs"],prior,rtol=0.,atol=u.EPS)
                for region in ("stopped","age0"):
                    old = record["summary"]["target"][region][key][:len(NAMES)]
                    np.testing.assert_allclose(stats[split[region],7].mean(0),old,rtol=0.,atol=u.EPS)
            result[label] = dict(n=len(stats),max_residual=err,**row)
            for tag,mask in split.items():
                append(groups,label+"/"+tag,stats,mask)
    return result


def execute():
    pins = sources()
    data = json.loads(orig.RECORD.read_text())
    assert data["sha256"] == orig.pins() and data["geometry"] == u.check() == orig.INPUTS
    assert data["names"] == orig.NAMES
    cases,groups = {},{}
    blank = {op:orig.static(op) for op in u.q.MODELS}
    for hz in u.RATES:
        for scene in u.SCENES:
            frames,guides,layout = u.draw(scene,hz)
            cache = {op:{} for op in u.q.MODELS}
            for guide, dx in guides.items():
                for op in u.q.MODELS:
                    for phase in (0,1):
                        key = f"{scene}/{hz}/{op}/{phase}/{guide}"
                        row = data["cases"][key]
                        values = measure_case(key,row,frames,dx,op,phase,blank[op],cache[op])
                        cases[key] = analyse(groups,values,layout,row,scene,guide)
            print(hz,scene,"verified",flush=True)
    assert list(cases) == list(data["cases"]) and pins == sources()
    pooled = {k:dict(n=n,**compact(a/n)) for k,(n,a) in groups.items()}
    assert pooled["raw/rgb/all"]["n"] == 725040
    return dict(sha256=pins,names=NAMES,frames=data["frames"],numpy=np.__version__,cases=cases,groups=pooled)


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Run without -O")
    doc = execute()
    OUT.write_text(json.dumps(doc,allow_nan=False,separators=(",",":"))+"\n")
