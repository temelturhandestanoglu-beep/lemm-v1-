"""Fixed final-step resolution experiment. Private frame inputs, no blind levels."""
import argparse
import gzip
import json
from pathlib import Path
import resource
import time

import numpy as np
import torch
import fast
import fit2
import game_target as target
from game.proof import codes,floats
import phase2
import spatial

ROOT = Path(fit2.__file__).resolve().parent
PREREG = "ea1dce3d898858a004a62748e6b30705e4f5672f9ac7b3df7c945c2bb3340d84"
LUT = floats(np.arange(256,dtype="u1"))
LEVELS = target.TRAIN[::2]


def checked(m,level,model):
    native = model is not None
    size = [1920,1080] if native else [320,180]
    if not m["valid"] or m["level"]!=level:
        raise ValueError("Rejected or unexpected level "+level)
    if native and (m["resolution"]!=size or m["model"]!=model or m["exit"] or
                   m["counts"]["missed"] or m["errors"] or not m["inputs"]):
        raise ValueError("Invalid native capture "+level)
    if not native and m["exit_code"]:
        raise ValueError("Invalid small capture "+level)
    frames = m["frames" if native else "samples"]
    checks = {"duplicate":0,"unchanged":0,"repeat":0,"presented":0}
    if (len(frames)!=3 or any(not f["valid"] or f["size"]!=size or f["rgb8_max"]!=checks or
            f["pixels"]!=size[0]*size[1] or not 64<=f["edge_n"]<=f["pixels"]-64 for f in frames)
            or any(len({f[k] for f in frames})!=3 for k in ("tick","frame"))
            or any(len({f["hashes"][k] for f in frames})!=3 for k in "XT")):
        raise ValueError("Unmatched frames "+level)
    return m["sol" if native else "sha256"],frames


def records(small,native):
    model = spatial.sha((ROOT/"models/fast.g2").read_bytes())
    seen = {}
    groups = {}
    for name,folder,levels in (("small",small,LEVELS),("large",native/"train",LEVELS),
                               ("dev",native/"dev",target.LEVELS)):
        groups[name] = []
        for i,level in enumerate(levels):
            home = folder/f"L{i*2 if name=='small' else i}"
            m = json.loads((home/"measure.json").read_text())
            sol,frames = checked(m,level,None if name=="small" else model)
            if name=="large":
                if seen.get(sol)!=level:
                    raise ValueError("Training geometries differ")
            elif sol in seen:
                raise ValueError("Duplicated level geometry")
            seen[sol] = level
            groups[name].append((home,frames))
    for key in "XT":
        hashes = [f["hashes"][key] for group in groups.values() for _,frames in group for f in frames]
        if len(hashes)!=72 or len(set(hashes))!=72:
            raise ValueError("Unexpected duplicate capture")
    return groups


def raw(home,row,key):
    path = home/f"{int(row['frame'])}{key}.rgba"
    w,h = row["size"]
    scale = 2 if key=="T" else 1
    data = path.read_bytes()
    if len(data)!=w*h*4*scale**2 or spatial.sha(data)!=row["hashes"][key]:
        raise ValueError("Capture changed: "+str(path))
    return np.frombuffer(data,"u1").reshape(h*scale,w*scale,4)[::-1,:,:3]


def linear(rgb,scale):
    if scale==1:
        return LUT[rgb]
    h,w = rgb.shape[:2]
    z = np.empty((h//2,w//2,3),"f")
    for j in range(0,h,128):
        v = LUT[rgb[j:j+128]]
        z[j//2:j//2+64] = v.reshape(-1,2,w//2,2,3).mean((1,3))
    return z


def plan(h,w,steps=400):
    rng = np.random.default_rng(391)
    table = np.empty((steps,4,4),"i")
    for row in table.reshape(-1,4):
        a,j,i,f = [rng.integers(n) for n in (8,h-23,w-23,3)]
        row[:] = a,f,j,i
    return table,rng.bit_generator.state


def training_data(group,large):
    w,h = group[0][1][0]["size"]
    table,state = plan(h,w)
    patches = [np.empty((400,4,24,24,3),"f") for _ in range(2)]
    gram = np.zeros((4,4))
    rhs = np.zeros((4,3))
    for level,(home,frames) in enumerate(group):
        for frame,row in enumerate(frames):
            x,t = (linear(raw(home,row,k),s) for k,s in (("X",1),("T",2)))
            valid = (table[...,0]==level)&(table[...,1]==frame)
            for step,q in np.argwhere(valid):
                j,i = table[step,q,2:]
                for dest,source in zip(patches,(x,t)):
                    dest[step,q] = source[j:j+24,i:i+24]
            if large:
                for j in range(0,h,64):
                    z = x[j:j+64].reshape(-1,3)
                    v = np.column_stack((z,np.ones(len(z))))
                    gram += v.T@v
                    rhs += v.T@t[j:j+64].reshape(-1,3).astype("d")
    return patches,state,np.linalg.solve(gram,rhs) if large else None


def train(group,out,large):
    out.mkdir()
    torch.manual_seed(391)
    net = fast.Fast()
    opt = torch.optim.Adam(net.parameters(),lr=.003)
    initial = spatial.sha(fast.encode(net))
    (x,t),state,color = training_data(group,large)
    history = []
    for i in range(400):
        opt.zero_grad()
        error = net(spatial.tensor(x[i]))-spatial.tensor(t[i])
        loss = (error.square()+1e-8).sqrt().mean()
        loss.backward()
        norm = torch.nn.utils.clip_grad_norm_(net.parameters(),1.,error_if_nonfinite=True)
        opt.step()
        history.append([loss.item(),float(norm)])
    torch.save(dict(net=net.state_dict(),opt=opt.state_dict(),initial=initial,step=400,
                    rng_after_crop_plan=state,torch=torch.get_rng_state(),history=history),out/"last.pt")
    fast.export(net,out/"final.g2")
    return net.eval(),initial,color


def roundtrip(fn,x,size=96):
    if size<4 or size%4:
        raise ValueError("Expected 4-aligned tile")
    out = np.empty_like(x)
    for j in range(0,len(x),size):
        a,b = max(0,j-4),min(j+size,len(x))
        data = x[None,a:b+4]
        y = fn(data)
        if y.shape!=data.shape or not np.isfinite(y).all() or y.min()<0 or y.max()>1:
            raise ValueError("Invalid linear prediction")
        out[j:b] = LUT[codes(y[0,j-a:b-a])]
    return out


def edges(x):
    p = np.pad(target._luma(x),1,mode="edge")
    lo = np.minimum(np.minimum(p[:-2],p[1:-1]),p[2:])
    hi = np.maximum(np.maximum(p[:-2],p[1:-1]),p[2:])
    return (np.maximum(np.maximum(hi[:,:-2],hi[:,1:-1]),hi[:,2:])-
            np.minimum(np.minimum(lo[:,:-2],lo[:,1:-1]),lo[:,2:]))>=.1


def methods(small,large,color):
    def net(m):
        return lambda x:spatial.predict(m,x)
    funcs = dict(small=net(small),large=net(large),color12=lambda x:(x@color[:3]+color[3]).clip(0,1),
                 A1=phase2.a1)
    for kind in ("refit","pixel"):
        m = fit2.make(kind)
        weights = fit2.npz(ROOT/("models/game-"+kind+".npz"))
        m.load_state_dict({k:torch.from_numpy(v) for k,v in weights.items()})
        funcs["game_"+kind] = net(m.eval())
    return funcs


def score(group,funcs):
    home,frames = group
    results = []
    for row in frames:
        x = linear(raw(home,row,"X"),1)
        t = linear(raw(home,row,"T"),2)
        raw(home,row,"Y")  # verify the captured live output against acquisition metadata
        edge = edges(x)
        if edge.sum()!=row["edge_n"]:
            raise ValueError("Edge mask mismatch")
        # Capture already scored these exact three SHA-checked images using target._metrics.
        values = {k:row["scores"][k] for k in ("X","live")}
        for name,fn in funcs.items():
            values[name] = target._metrics(roundtrip(fn,x),t,edge)
        results.append(values)
    return {name:{key:float(np.mean([r[name][key] for r in results])) for key in first}
            for name,first in results[0].items()}


def summary(rows):
    if len(rows)!=8:
        raise ValueError("Expected eight complete levels")
    index = np.random.default_rng(2027).integers(8,size=(4000,8))
    mean = {}
    pairs = {}
    for method,fields in rows[0].items():
        mean[method] = {}
        pairs[method] = {}
        for key in fields:
            val = np.array([r[method][key] for r in rows])
            mean[method][key] = float(val.mean())
            if method=="large":
                continue
            delta = val-np.array([r["large"][key] for r in rows])
            ci = np.percentile(delta[index].mean(1),[2.5,97.5])
            pairs[method][key] = dict(gain=float(delta.mean()),ci=ci.tolist(),
                      worst=target.LEVELS[int(delta.argmin())],worst_gain=float(delta.min()),
                      improved=bool(ci[0]>.0001),safe=bool(delta.min()>=-.001))
    enough = all(m[k]["improved"] for m in pairs.values() if m for k in ("mae","texture"))
    safe = all(r["safe"] for m in pairs.values() for r in m.values())
    return dict(mean=mean,vs_large=pairs,diagnostic_thresholds=bool(enough and safe))


def main(small,native,out):
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    if spatial.sha((Path(__file__).parent/"docs/olcek-on-kayit.md").read_bytes())!=PREREG:
        raise ValueError("Registration mismatch")
    groups = records(small,native)
    start = time.monotonic()
    out.mkdir(parents=True,exist_ok=False)
    low,a,_ = train(groups["small"],out/"small",False)
    high,b,color = train(groups["large"],out/"large",True)
    if a!=b:
        raise ValueError("Initialization mismatch")
    funcs = methods(low,high,color)
    case = []
    print("fit complete",round(time.monotonic()-start,1),flush=True)
    for label,group in zip(target.LEVELS,groups["dev"]):
        row = score(group,funcs)
        case.append(row)
        print(label,round(row["large"]["mae"],8),flush=True)
    result = dict(registration=PREREG,seed=391,steps=400,patches=1600,shape=[1080,1920,3],
                  train_levels=list(LEVELS),coefficient_count=41,split="dev",per_level=dict(zip(target.LEVELS,case)),
                  equal_start=True,final_step=True,seconds=time.monotonic()-start,
                  rss_kib=resource.getrusage(0).ru_maxrss,**summary(case))
    with (out/"olcek.json.gz").open("xb") as f:
        f.write(gzip.compress(json.dumps(result,allow_nan=False).encode(),mtime=0))


if __name__=="__main__":
    ap = argparse.ArgumentParser()
    for name in ("small","native","out"):
        ap.add_argument(name,type=Path)
    opts = ap.parse_args()
    main(opts.small,opts.native,opts.out)
