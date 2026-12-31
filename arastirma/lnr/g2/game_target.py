"""Local-only quality measurements on paired pre-HUD gameplay captures."""
from pathlib import Path
import csv
import hashlib

import numpy as np

LEVELS = ("map-easy/easy", "map-medium/accordian", "map-hard/airways", "map-ckk/01",
          "map-fwp/atrium", "map-mym/climb", "map-slippi/03_stepsramps", "map-tones/bigtube")


def _linear(rgb):
    x = rgb.astype("f")/255
    return np.where(x <= .04045, x/12.92, ((x+.055)/1.055)**2.4)


def _luma(rgb):
    return .2126*rgb[...,0]+.7152*rgb[...,1]+.0722*rgb[...,2]


def _metrics(y,t,edge):
    if y.shape != t.shape or not np.isfinite(y).all() or y.min()<0 or y.max()>1:
        raise ValueError("Invalid candidate")
    diff = y-t
    luma = _luma(diff)
    pad = np.pad(luma,1,mode="edge")
    h,w = luma.shape
    blur = sum(pad[i:i+h,j:j+w] for i in range(3) for j in range(3))/9
    def group(m):
        return float(np.abs(diff[m]).mean()) if m.any() else None
    return dict(mae=float(np.mean(np.abs(diff),dtype=np.float64)),
                edges=group(edge), flat=group(~edge),
                luma=float(np.abs(luma).mean()), texture=float(np.abs(luma-blur).mean()),
                chroma=float(np.abs(diff-luma[...,None]).mean()),
                clip=float((((y>=1)|(y<=0))&(t>0)&(t<1)).mean()))


def _sample(row, folder, controls):
    f,w,h = (int(row[k]) for k in ("frame","w","h"))
    if not 0<w<=4096 or not 0<h<=4096:
        raise ValueError("Invalid dimensions")
    hashes = {}

    def image(suffix):
        path = folder/f"{f}{suffix}.rgba"
        scale = 2 if suffix in "TU" else 1
        if path.stat().st_size != h*w*4*scale**2:
            raise ValueError(f"Frame {f}, wrong {suffix} dimensions")
        payload = path.read_bytes()
        hashes[suffix] = hashlib.sha256(payload).hexdigest()
        return np.frombuffer(payload,dtype=np.uint8).reshape(h*scale,w*scale,4)[::-1,:,:3]

    x,d,b,t,u,y = [image(k) for k in "XDBTUY"]
    def worst(a,b):
        return int(abs(a.astype("i2")-b).max())
    diffs = dict(duplicate=worst(x,d), unchanged=worst(x,b), repeat=worst(t,u))
    if (folder/f"{f}P.rgba").exists():
        diffs["presented"] = worst(image("Z"),image("P"))
    ok = not any(diffs.values()) and all(int(row[k])==1 for k in ("play","on","applied"))
    out = dict(frame=f, tick=int(row["tick"]), pixels=w*h, size=[w,h], hashes=hashes,
               rgb8_max=diffs, valid=ok)
    if ok:
        # Downsample after decoding to linear light. No post hoc shifts or fitting.
        target = _linear(t).reshape(h,2,w,2,3).mean((1,3))
        x = _linear(x)
        l = np.pad(_luma(x),1,mode="edge")
        windows = np.lib.stride_tricks.sliding_window_view(l,(3,3))
        edge = np.ptp(windows,axis=(-2,-1))>=.10
        out["edge_n"] = int(edge.sum())
        scores = dict(X=_metrics(x,target,edge),live=_metrics(_linear(y),target,edge))
        for name,fn in controls.items():
            if name in scores:
                raise ValueError("Control name collides")
            scores[name] = _metrics(np.asarray(fn(x[None].copy()))[0],target,edge)
        out.update(raw=scores["X"]["mae"], trained=scores["live"]["mae"], scores=scores)
    return out


def assess(folder, controls=None):
    folder = Path(folder)
    with (folder/"frames.csv").open() as f:
        rows = list(csv.DictReader(f))
    result = [_sample(r,folder,controls or {}) for r in rows
              if (folder/(r["frame"]+"T.rgba")).exists()]
    if not result:
        raise ValueError("No paired captures")
    return result


def aggregate(levels, controls=None):
    """levels maps level identifiers to private directories. Equal weighting by level."""
    cases = {level:assess(path, controls) for level,path in levels.items()}
    if not cases:
        raise ValueError("No levels")
    out = dict(levels=cases, scene_count=len(cases), decision="diagnostic", valid=False)
    if not all(len(rows)==3 and len({r["tick"] for r in rows})==3 and
               len({r["hashes"]["X"] for r in rows})==3 and all(r["valid"] for r in rows)
               for rows in cases.values()):
        return out
    example = next(iter(cases.values()))[0]["scores"]
    def mean(group):
        return float(np.mean(group)) if None not in group else None
    table = {}
    for level,rows in cases.items():
        table[level] = {name:{k:mean([r["scores"][name][k] for r in rows])
                              for k in fields} for name,fields in example.items()}
    avg = {name:{k:mean([s[name][k] for s in table.values()]) for k in fields}
           for name,fields in example.items()}
    # Cluster by level. This describes one game only, never a cross-game interval.
    ci = {}
    for name in avg:
        diffs = np.array([s["X"]["mae"]-s[name]["mae"] for s in table.values()])
        if len(diffs)>=8:
            rng = np.random.default_rng(2027)
            draws = rng.choice(diffs,size=(4000,len(diffs))).mean(1)
            ci[name] = np.percentile(draws,[2.5,97.5]).tolist()
    out.update(valid=True, per_level=table, mean=avg, paired_raw_minus_candidate_95=ci)
    return out


def controls(folder):
    """Frozen candidates only. No fitting on game images."""
    import torch
    import json
    import fit2
    import phase2
    import spatial

    def neighbors(x):
        a = np.pad(x, ((0,0),(1,1),(1,1),(0,0)), mode="edge")
        return .25*(a[:,2:,1:-1]+a[:,:-2,1:-1]+a[:,1:-1,2:]+a[:,1:-1,:-2])

    def net(m):
        return lambda x: spatial.predict(m,x)

    torch.set_num_threads(1)
    matrix = np.asarray(json.loads((folder/"color.json").read_text())["coef"], dtype="f")
    result = dict(A1=phase2.a1, color=lambda x: np.clip(x@matrix[:3]+matrix[3],0,1),
                  local25=lambda x: .75*x+.25*neighbors(x),
                  classic=lambda x: np.clip(1.06*x+.1*(x-neighbors(x)),0,1))
    for name in ("refit","pixel"):
        m = fit2.make(name)
        with np.load(folder/(name+".npz")) as weights:
            m.load_state_dict({k:torch.from_numpy(a) for k,a in weights.items()})
        result[name] = net(m.eval())
    for name in ("pilot","s8","s16","s32"):
        result[name] = net(spatial.decode((folder/(name+".g2")).read_bytes()))
    return result


def report(root, models):
    levels = {name:root/f"L{i}" for i,name in enumerate(LEVELS)}
    result = aggregate(levels, controls(models))
    result["sha256"] = {name:hashlib.sha256((models/name).read_bytes()).hexdigest()
                        for name in ("pilot.g2","s8.g2","s16.g2","s32.g2",
                                     "refit.npz","pixel.npz","color.json")}
    return result
