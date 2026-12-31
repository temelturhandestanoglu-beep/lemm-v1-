"""A controlled two-pass diagnostic, separate from the deployed model."""
import argparse
from copy import deepcopy
import gzip
import hashlib
import json
from pathlib import Path
import time

import numpy as np
import torch

import fit2
import halo2
import measure2
import phase2
import scene2
import spatial

ROOT = Path(fit2.__file__).resolve().parent
PREREG = "3267c95c5ce187df71a99f67a284eb1c283f58be3d9c1896d35b53ea050c595a"


def save(path,data):
    with path.open("xb") as f:
        f.write(gzip.compress(json.dumps(data,allow_nan=False).encode(),mtime=0))


def paired_data(root):
    data = []
    for p in scene2.verify("train",root/"train"):
        d = fit2.npz(p)
        age = measure2.ages(d)
        valid = ~d["hud"] & ~d["ambiguous"]
        match = (valid & (age==1) & ~d["changed"] &
                 (d["x"]==d["x0"]).all(-1) & (d["t"]==d["t0"]).all(-1))
        data.append((d["x"],d["t"],valid,(age==1)|(age==2),d["x0"],match))
    return data


def sample(data,rng):
    # Same draws, in the same order, as fit2.sample(..., aligned=False).
    crops = []
    for _ in range(4):
        seq = data[rng.integers(len(data))]
        frames,h,w = seq[0].shape[:3]
        j,i = (rng.integers(s-24+1) for s in (h,w))
        sel = (rng.integers(frames),slice(j,j+24),slice(i,i+24))
        crops.append([a[sel] for a in seq])
    x,t,valid,age,x0,match = map(np.stack,zip(*crops))
    match[:,[0,1,-2,-1],:] = False
    match[:,:,[0,1,-2,-1]] = False
    return (spatial.tensor(x),spatial.tensor(t),torch.from_numpy(valid[:,None]),
            torch.from_numpy(age[:,None]),spatial.tensor(x0),torch.from_numpy(match[:,None]))


def train(data,dev,out,weight,ref):
    out.mkdir()
    seed = 391
    torch.manual_seed(seed)
    rng = np.random.default_rng(seed)
    model = fit2.make("s32")
    initial = fit2.digest(model)
    if initial!=ref["initial"] or fit2.validation(model,dev)!=ref["initial_dev"]:
        raise ValueError("Control does not match original initialization")
    opt = torch.optim.Adam(model.parameters(),lr=.003)
    digest = hashlib.sha256()
    events = {"primary":0,"twin":0}

    def count(stream):
        def visit(grad):
            events[stream] += 1
        return visit

    history = []
    start = time.monotonic()
    best = float("inf")
    for step in range(1,401):
        batch = sample(data,rng)
        for a in batch:
            digest.update(a.numpy().tobytes())
        x,t,mask,age,x0,match = batch
        opt.zero_grad()
        y = model(x)
        y0 = model(x0)
        y.register_hook(count("primary"))
        y0.register_hook(count("twin"))
        main,terms = fit2.objective(y,t,mask,age,"")
        n = int(match.sum())
        pair = ((y-y0).abs()*match).sum()/max(1,3*n)
        loss = main+weight*pair
        loss.backward()
        norm = torch.nn.utils.clip_grad_norm_(model.parameters(),1.,error_if_nonfinite=True)
        opt.step()
        row = dict(step=step,n=n,loss=float(loss.detach()),pair=float(pair.detach()),
                   primary=float(main.detach()),norm=float(norm),terms=terms)
        history.append(row)
        if step%40==0:
            row["dev"] = fit2.validation(model,dev)
            score = float(np.mean(row["dev"]))
            if score<best:
                best,which,state = score,step,deepcopy(model.state_dict())
            torch.save(dict(step=step,weight=weight,rng=rng.bit_generator.state,
                            torch=torch.get_rng_state(),model=model.state_dict(),optimizer=opt.state_dict(),
                            best_at=which,best=best,best_state=state,history=history),out/"next.pt")
            (out/"next.pt").replace(out/"last.pt")
    if events!={"primary":400,"twin":400}:
        raise ValueError("Unequal backward budget")
    last = fit2.digest(model)
    model.load_state_dict(state)
    spatial.export(model,out/"best.g2")
    save(out/"curve.json.gz",history)
    return dict(initial=initial,last=last,best=fit2.digest(model),best_at=which,dev=best,
                weight=weight,batches_sha256=digest.hexdigest(),rows_with_matches=sum(r["n"]>0 for r in history),
                matched_pixels=sum(r["n"] for r in history),backward_calls=events,
                curve=scene2.sha(out/"curve.json.gz"),checkpoint=scene2.sha(out/"last.pt"),
                validation=[dict(step=r["step"],mae=float(np.mean(r["dev"]))) for r in history if "dev" in r],
                seconds=time.monotonic()-start)


def evaluate(paths,weights=None):
    if weights:
        m = spatial.decode(weights.read_bytes())
        fn = lambda x: spatial.predict(m,x)
    else:
        fn = lambda x:x
    scenes = {}
    for p in paths:
        d = fit2.npz(p)
        y,y0 = fn(d["x"]),fn(d["x0"])
        support = halo2.support(d,y,y0)
        row = measure2.score(d,y,y0)
        for name in ("ghost","reverse"):
            total = sum(s[name+"_sum"] for s in support.values())
            if abs(total-row[name+"1"]*row[name+"1_n"])>1e-6:
                raise ValueError("Support mismatch")
        scenes[p.stem] = dict(score=row,support=support)
    rows = [s["score"] for s in scenes.values()]
    average = {k:float(np.mean([r[k] for r in rows])) for k in rows[0]
               if all(r[k] is not None for r in rows) and not k.endswith("_n")}
    return dict(scenes=scenes,average=average,phase=phase2.sweep(fn))


def main(root,out):
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    if scene2.sha(Path(__file__).parent/"docs/ikiz-on-kayit.md")!=PREREG:
        raise ValueError("Registration mismatch")
    identity = spatial.sha(b"".join((root/s/"manifest.json").read_bytes() for s in ("train","dev")))
    ref = json.loads((ROOT/"evidence/training.json").read_text())["s32-391"]
    if identity!=ref["data_id"] or ref["best"]!=halo2.BASE:
        raise ValueError("Expected original data and control")
    out.mkdir(parents=True,exist_ok=False)
    data,dev = paired_data(root),fit2.dataset(root,"dev")
    control = train(data,dev,out/"control",0.,ref)
    if (control["best_at"]!=ref["chosen"] or control["dev"]!=ref["dev"] or
            control["last"]!=ref["last"] or control["best"]!=ref["best"]):
        raise ValueError("Zero coefficient diverged from original")
    candidate = train(data,dev,out/"paired",.2,ref)
    for k in ("initial","batches_sha256","matched_pixels","rows_with_matches","backward_calls"):
        if control[k]!=candidate[k]:
            raise ValueError("Mismatched "+k)
    if candidate["best"]==control["best"] or not candidate["matched_pixels"]:
        raise ValueError("No intervention")
    result = dict(registration=PREREG,seed=391,data_id=identity,split="dev",families=2,
                  sufficient=False,diagnostic=True,steps=400,batch=4,side=24,pixels_per_arm=2*400*4*24**2,
                  torch=torch.__version__,training=dict(control=control,paired=candidate))
    print(json.dumps(result),flush=True)
    paths = scene2.verify("dev",root/"dev")
    result["raw"] = evaluate(paths)
    for k in ("control","paired"):
        result[k] = evaluate(paths,out/k/"best.g2")
    save(out/"ikiz.json.gz",result)


if __name__=="__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("root",type=Path)
    ap.add_argument("out",type=Path)
    args = ap.parse_args()
    main(args.root,args.out)
