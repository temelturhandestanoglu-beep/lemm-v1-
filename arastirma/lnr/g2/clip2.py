"""Fixed-compute RGB8 loss diagnostic, using local train/development pairs only."""
import argparse
from copy import deepcopy
import gzip
import hashlib
import json
from pathlib import Path
import time

import numpy as np
import torch
import torch.nn.functional as F

import fast
import fit2
import game_fit
from game.proof import codes,floats
import game_target
import scene2
import spatial

ROOT = Path(fit2.__file__).resolve().parent
PREREG = "409ac2bd2f7cf00d1ae6bb87ecd986389b9583d67c8926e15a7df0dfcb330ceb"
LOW,TOP = floats(np.asarray([.51,254.49]))
HIGH = 1.-float(TOP)


def save(path,data):
    with path.open("xb") as f:
        f.write(gzip.compress(json.dumps(data,allow_nan=False).encode(),mtime=0))


def penalty(x,t,gate):
    p = F.pad(x,(1,)*4,"replicate")
    avg = .25*(p[...,1:-1,:-2]+p[...,1:-1,2:]+p[...,:-2,1:-1]+p[...,2:,1:-1])
    distance = (avg-x).abs()
    margin = torch.where(x==0,float(LOW),HIGH)
    eligible = ((x==0)|(x==1)) & (t>0) & (t<1) & (distance>=margin)
    return ((margin-distance*gate).relu()*eligible).mean(),int(eligible.sum())


def train(data,dev,out,coef,ref):
    out.mkdir()
    torch.manual_seed(391)
    rng = np.random.default_rng(391)
    net = fast.Fast()
    opt = torch.optim.Adam(net.parameters(),lr=.003)
    digest = lambda: spatial.sha(fast.encode(net))
    initial = digest()
    if initial!=ref["initial"]:
        raise ValueError("Seed mismatch")
    batches = hashlib.sha256()
    curve = []
    start = time.monotonic()
    best = float("inf")
    for i in range(1,401):
        x,t,_,_ = fit2.sample(data,rng,False)
        batches.update(x.numpy().tobytes()+t.numpy().tobytes())
        opt.zero_grad()
        # Retain the already-computed pre-clamp scalar for this training step only.
        raw = []
        with net.head.register_forward_hook(lambda _,a,g:raw.append(g.squeeze(-1))):
            y = net(x)
        base = ((y-t).square()+1e-8).sqrt().mean()
        extra,n = penalty(x,t,raw[0])
        loss = base+coef*extra
        loss.backward()
        norm = game_fit.nn_clip(net)
        opt.step()
        row = dict(step=i,base=base.item(),extra=extra.item(),loss=loss.item(),eligible=n,norm=norm)
        curve.append(row)
        if i%40==0:
            row["dev"] = fit2.validation(net,dev)
            score = float(np.mean(row["dev"]))
            if score<best:
                best,chosen,state = score,i,deepcopy(net.state_dict())
            torch.save(dict(step=i,coef=coef,model=net.state_dict(),rng=rng.bit_generator.state,
                            torch=torch.get_rng_state(),opt=opt.state_dict(),history=curve,
                            best=best,best_at=chosen,best_state=state),out/"next.pt")
            (out/"next.pt").replace(out/"last.pt")
    last = digest()
    net.load_state_dict(state)
    fast.export(net,out/"best.g2")
    save(out/"curve.json.gz",curve)
    return dict(initial=initial,best=digest(),last=last,chosen=chosen,dev=best,coef=coef,
                batches=batches.hexdigest(),eligible=sum(r["eligible"] for r in curve),
                checkpoint=scene2.sha(out/"last.pt"),curve=scene2.sha(out/"curve.json.gz"),
                history=[dict(step=r["step"],dev=float(np.mean(r["dev"]))) for r in curve if "dev" in r],
                seconds=time.monotonic()-start)


def methods(out,ref,matrix):
    def apply(m):
        return lambda x:spatial.predict(m,x)
    methods = {"raw":lambda x:x,"color12":lambda x:np.clip(x@matrix[:3]+matrix[3],0,1)}
    for k in ("refit","pixel"):
        m = fit2.make(k)
        m.load_state_dict({n:torch.from_numpy(v) for n,v in fit2.npz(ROOT/("models/game-"+k+".npz")).items()})
        if fit2.digest(m)!=ref[k+"-391"]["best"]:
            raise ValueError("Wrong control: "+k)
        methods[k] = apply(m.eval())
    for k in ("F391","inward"):
        methods[k] = apply(fast.decode((out/k/"best.g2").read_bytes()))
    return methods


def average(rows):
    return {k:float(np.mean([r[k] for r in rows])) for k in rows[0] if all(r[k] is not None for r in rows)}


def evaluate(dev,functions):
    levels = {}
    for name,(x,t,_,_) in zip(game_target.LEVELS,dev):
        if x.shape!=(3,180,320,3) or not np.array_equal(x,floats(codes(x))):
            raise ValueError("Expected intact RGB8 input")
        p = np.pad(x,((0,0),(1,1),(1,1),(0,0)),mode="edge")
        avg = .25*(p[:,1:-1,:-2]+p[:,1:-1,2:]+p[:,:-2,1:-1]+p[:,2:,1:-1])
        lo,hi = codes(x),codes(avg)
        interior = (t>0)&(t<1)
        fixed = ((lo==hi)&((lo==0)|(lo==255)))&interior
        lum = np.pad(game_target._luma(x),((0,0),(1,1),(1,1)),mode="edge")
        edge = np.ptp(np.lib.stride_tricks.sliding_window_view(lum,(3,3),axis=(1,2)),(-2,-1))>=.10
        candidates = {k:fn(x) for k,fn in functions.items()}
        candidates.update(local25=.75*x+.25*avg,classic=(1.06*x+.1*(x-avg)).clip(0,1))
        scores = {}
        for k,y in candidates.items():
            if not np.isfinite(y).all() or y.shape!=x.shape:
                raise ValueError("Invalid prediction")
            rgb = codes(y)
            decoded = floats(rgb)
            samples = [game_target._metrics(a,b,e) for a,b,e in zip(decoded,t,edge)]
            row = average(samples)
            dark = (rgb==0)&interior
            light = (rgb==255)&interior
            if abs((dark|light).mean()-row["clip"])>1e-12:
                raise ValueError("Unexpected clipping definition")
            if k in ("F391","inward") and np.any(fixed&~(dark|light)):
                raise ValueError("Convexity bound violated")
            row.update(black_clip=float(dark.mean()),white_clip=float(light.mean()),
                       new_clip=float(((dark|light)&(lo>0)&(lo<255)).mean()))
            scores[k] = row
        levels[name] = dict(samples=x.size,edge_n=int(edge.sum()),floor=float(fixed.mean()),
                            fixed_n=int(fixed.sum()),scores=scores)
    return levels


def comparison(levels):
    names = list(levels)
    first = levels[names[0]]["scores"]
    indices = np.random.default_rng(2027).integers(len(names),size=(4000,len(names)))
    means = {}
    report = {}
    for method in first:
        rows = [levels[name]["scores"][method] for name in names]
        means[method] = average(rows)
        report[method] = {}
        for key in ("mae","texture","clip"):
            val = np.asarray([row[key] for row in rows])
            new = np.asarray([levels[n]["scores"]["inward"][key] for n in names])
            delta = val-new
            ci = np.quantile(delta[indices].mean(1),[.025,.975])
            worst = int(np.argmin(delta))
            report[method][key] = dict(max=float(val.max()),level=names[int(val.argmax())],
                    gain=float(delta.mean()),ci=ci.tolist(),worst_gain=float(delta[worst]),
                    worst_pair=names[worst],no_regression=bool(delta.min()>=-.001),better=bool(ci[0]>.0001))
    rules = dict(
        enough=len(names)==8 and all(r["samples"]>=64 for r in levels.values()),
        clip_vs_F=report["F391"]["clip"]["better"],
        preserve_F=all(report["F391"][key]["gain"]>=0 for key in ("mae","texture")),
        vs_controls=all(report[k][key]["better"] for k in ("raw","color12","pixel","refit")
                        for key in ("mae","texture")),
        worst=all(r["no_regression"] for m in report.values() for r in m.values()))
    return dict(mean=means,control_minus_inward=report,rules=rules,advance=all(rules.values()),
                mean_floor=float(np.mean([r["floor"] for r in levels.values()])))


def main(train_root,dev_root,out):
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    if scene2.sha(Path(__file__).parent/"docs/kirpma-on-kayit.md")!=PREREG:
        raise ValueError("Registration mismatch")
    ref = json.loads((ROOT/"evidence/game-training.json").read_text())
    manifest = json.loads((ROOT/"evidence/game-train.json").read_text())
    data_id = spatial.sha(json.dumps(manifest,sort_keys=True).encode())
    if data_id!=ref["fast-391"]["data_id"]:
        raise ValueError("Unexpected training identity")
    train_data,training = game_fit.inputs(train_root,game_target.TRAIN)
    dev,development = game_fit.inputs(dev_root,game_target.LEVELS)
    if training!=manifest["train"] or development!=manifest["dev"]:
        raise ValueError("Unmatched captures")
    matrix = np.asarray(manifest["color"])
    if not np.allclose(matrix,game_fit.color(train_data),atol=1e-9,rtol=0):
        raise ValueError("Color control mismatch")
    out.mkdir(parents=True,exist_ok=False)
    # Validate frozen controls before admitting a variant.
    for k in ("refit","pixel"):
        m = fit2.make(k)
        m.load_state_dict({n:torch.from_numpy(v) for n,v in fit2.npz(ROOT/("models/game-"+k+".npz")).items()})
        if fit2.digest(m)!=ref[k+"-391"]["best"]:
            raise ValueError("Wrong control: "+k)
    base = train(train_data,dev,out/"F391",0.,ref["fast-391"])
    if any(base[k]!=ref["fast-391"][k] for k in ("best","last","dev","chosen","initial")):
        raise ValueError("Original F replay failed")
    print("control",base,flush=True)
    var = train(train_data,dev,out/"inward",2.,ref["fast-391"])
    if any(base[k]!=var[k] for k in ("initial","eligible","batches")) or not var["eligible"]:
        raise ValueError("Unpaired optimization")
    print("variant",var,flush=True)
    levels = evaluate(dev,methods(out,ref,matrix))
    result = dict(registration=PREREG,torch=torch.__version__,data_id=data_id,seed=391,lr=.003,steps=400,
                  params=41,pixels_per_arm=400*4*24**2,training=dict(F391=base,inward=var),
                  low=float(LOW),high=float(HIGH),split="dev",repeat_floor=0.,offline=True,
                  levels=levels,**comparison(levels))
    save(out/"kirpma.json.gz",result)
    print(result["rules"],flush=True)


if __name__=="__main__":
    ap = argparse.ArgumentParser()
    for name in ("train_root","dev_root","out"):
        ap.add_argument(name,type=Path)
    args = ap.parse_args()
    main(args.train_root,args.dev_root,args.out)
