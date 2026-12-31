"""G2-M1 post-selection diagnostic. No training or holdout paths."""
import argparse
import gzip
import hashlib
import json
import os
from pathlib import Path

if __name__ == "__main__":
    for name in ("OPENBLAS_NUM_THREADS","MKL_NUM_THREADS","OMP_NUM_THREADS"):
        os.environ[name] = "1"

import numpy as np
import torch

import fast
import phase2
import scene2
import spatial
import temporal2

N = 80
GROUPS = ("all","skin_like","hair","cloth","metal","stone","plant")
HEADS = ("raw","color","A1","s32","F","T","T_opposite","T_none","T_reset")
PATHS = ("x1","x3","y1","y3","roll")
SPANS = dict(rest=(0,4), forward=(4,8), reverse=(8,12), stop=(12,20))


def sha(file):
    return hashlib.sha256(file.read_bytes()).hexdigest()


def atlas(spec):
    # Static, HUD-free reference before compositing or object occlusion.
    if spec["split"] != "dev":
        raise ValueError("development only")
    x,y = scene2.U,scene2.V
    phase = np.random.default_rng(spec["seed"]).uniform(0,2*np.pi)
    field,norm = scene2.surface(spec,phase,scene2.wind(0))
    z,normal = scene2.sample(field,x,y),scene2.sample(norm,x,y)
    normal /= np.linalg.norm(normal,axis=-1,keepdims=True)
    ids = scene2.panels(x,y,spec["index"])
    base,rough = scene2.materials(ids,(x+24)%16-8,(y+24)%24-12,phase,spec)
    low,high = scene2.shading(spec,0,x,y,z,normal,field,base,rough,ids)[1]
    def pad(a):
        return np.pad(a.astype("f"), ((16,16),(16,16))+((0,0),)*(a.ndim-2), mode="edge")
    return pad(low.clip(0,1)),pad(high.clip(0,1)),pad(.8-.042*z),ids[4:-4,4:-4]


def clip(name):
    # Poses are (screen dx, screen dy, quarter turns counterclockwise).
    vector = {"x1":(1,0,0),"x3":(3,0,0),"y1":(0,1,0),"y3":(0,3,0),"roll":(0,0,1)}
    return [tuple(s*a for a in vector[name]) for s in [0]*4+[1,2,3,4,3,2,1,0]+[0]*8]


def _transform(i,j,pose,inverse=False):
    dx,dy,turn = pose
    if inverse:
        i,j,turn = i-dx,j-dy,-turn
    for _ in range(turn%4):
        i,j = j,N-1-i
    return (i,j) if inverse else (i+dx,j+dy)


def compose(x, depth, poses):
    j,i = np.indices((N,N))
    rgb,z,mv = [],[],[]
    for k,pose in enumerate(poses):
        u,v = _transform(i,j,pose,inverse=True)
        a,b = _transform(u,v,poses[max(0,k-1)])
        mv.append(np.stack((a-i,b-j),-1))
        pixel = v.clip(0,N-1),u.clip(0,N-1)
        rgb.append(x[pixel])
        z.append(depth[pixel])
    return dict(x=np.stack(rgb),depth=np.stack(z),mv=np.asarray(mv,"f"),
                cut=np.arange(len(poses))==0)


def align(image,poses):
    j,i = np.mgrid[20:60,20:60]
    aligned = []
    for frame,pose in zip(image,poses,strict=True):
        u,v = _transform(i,j,pose)
        if min(u.min(),v.min()) < 4 or max(u.max(),v.max()) >= N-4:
            raise ValueError("boundary contamination")
        aligned.append(frame[v,u])
    return np.stack(aligned)


def _luma(a):
    return .2126*a[...,0]+.7152*a[...,1]+.0722*a[...,2]


def _avg(x):
    return float(x.mean(dtype=np.float64)) if x.size else None


def region(y,x,t,mask,lo,hi,phase=False):
    """One fixed material and time span in canonical surface coordinates."""
    err = y-t
    residual = _luma(err)
    start = max(0,lo-1)
    flicker = np.diff(residual[start:hi],axis=0)[:,mask]
    sel = slice(lo,hi)
    luminance = residual[sel]
    padded = np.pad(luminance,((0,0),(1,1),(1,1)),mode="edge")
    detail = luminance-sum(padded[:,i:i+40,j:j+40] for i in range(3) for j in range(3))/9
    a = (y[sel]-x[sel])[:,mask].astype("d")
    b = (t[sel]-x[sel])[:,mask].astype("d")
    active = (b*b).sum(-1) >= .01**2
    protection = _avg(np.abs(a[~active]))
    z,q = a[active],b[active]
    u,v,w = (float(p.sum()) for p in (z*z,q*q,z*q))
    return dict(n=int(active.size),coverage=active.size/((hi-lo)*1600),
                effect_n=int(active.sum()),target_norm2=v,protect=protection,
                gain=w/v if v else None,energy=u/v if v else None,
                cos=w/(u*v)**.5 if u*v else None,
                orthogonal=float(np.sqrt(np.mean((z-q*w/v)**2))) if v else None,
                mae=_avg(np.abs(err[sel][:,mask])),luma=_avg(np.abs(luminance[:,mask])),
                texture=_avg(np.abs(detail[:,mask])),
                flicker=None if phase else _avg(np.abs(flicker)),
                flicker_n=0 if phase else int(flicker.size),
                peak=float(np.max(np.abs(y[sel][:,mask]-y[0,mask]))))


def runtime(root):
    models = root/"models"
    ids = {n:sha(models/n) for n in ("s32.g2","fast.g2","gate.json","color.json")}
    ids["A1.lnm"] = phase2.A1_ID
    gate = json.loads((models/"gate.json").read_text())
    for model in ("s32","fast"):
        if ids[model+".g2"] != json.loads((models/(model+".json")).read_text())["sha256"]:
            raise ValueError("model digest")
    if gate["parent"] != ids["s32.g2"]:
        raise ValueError("unmatched temporal body")
    s = spatial.decode((models/"s32.g2").read_bytes())
    f = fast.decode((models/"fast.g2").read_bytes())
    matrix = np.asarray(json.loads((models/"color.json").read_text())["coef"])

    def forward(d):
        x = d["x"]
        y = spatial.predict(s,x)
        out = dict(raw=x,color=(x@matrix[:3]+matrix[3]).clip(0,1).astype("f"),
                   A1=phase2.a1(x),s32=y,F=spatial.predict(f,x))
        for label,guide in (("T","true"),("T_opposite","opposite"),("T_none","none"),("T_reset","reset")):
            out[label] = temporal2.run(d,lambda _:y,"learned",gate,guide)
        if any(a.shape != x.shape or not np.isfinite(a).all() for a in out.values()):
            raise ValueError("invalid result")
        return out
    return forward,ids


def probe(atlas_x,atlas_t,depth,ids,forward):
    groups = {label:(ids>0 if j==0 else ids==j) for j,label in enumerate(GROUPS)}
    if min(m.sum() for m in groups.values()) < 64:
        raise ValueError("insufficient mask")
    result = {method:dict(segments={},phase={},decay={},constant={}) for method in HEADS}
    for name in PATHS+("grid",):
        grid = name=="grid"
        poses = [(i,j,0) for j in range(4) for i in range(4)] if grid else clip(name)
        d = compose(atlas_x,depth,poses)
        if grid:
            d["cut"][:] = True
        x = align(d["x"],poses)
        t = align(compose(atlas_t,depth,poses)["x"],poses)
        if not np.array_equal(x,np.broadcast_to(atlas_x[20:60,20:60],x.shape)) or not np.array_equal(
                t,np.broadcast_to(atlas_t[20:60,20:60],t.shape)):
            raise ValueError("content differs")
        for method,value in forward(d).items():
            records = result[method]
            y = align(value,poses)
            if grid:
                for idx,(i,j,_) in enumerate(poses):
                    records["phase"][str(i)+str(j)] = {
                        k:region(y,x,t,m,idx,idx+1,True) for k,m in groups.items()}
                continue
            for key,(a,b) in SPANS.items():
                records["segments"][name+"_"+key] = {
                    k:region(y,x,t,m,a,b) for k,m in groups.items()}
            records["decay"][name] = {}
            for k,m in groups.items():
                pat = np.abs(y[12:,m]-y[3,m]).max(axis=(1,2))
                records["decay"][name][k] = dict(
                    first=float(pat[0]),end=float(pat[-1]),
                    last_above=int(np.flatnonzero(pat>.001).max(initial=-1)+1),
                    censored=bool(pat[-1]>.001))
    # Re-evaluate every method, changing one guide at a time and holding X fixed.
    fixed = compose(atlas_x,depth,[(0,0,0)]*8)
    baseline = forward(fixed)
    mv,z = fixed["mv"].copy(),fixed["depth"].copy()
    mv[1:,...,0] = -1.
    z[1::2] = .2
    for label,key,a in (("flow","mv",mv),("depth","depth",z)):
        for method,y in forward(dict(fixed,**{key:a})).items():
            diff = np.abs(y-baseline[method])[:,20:60,20:60]
            result[method]["constant"][label] = {k:float(np.max(diff[:,m])) for k,m in groups.items()}
    return result


def _average(values):
    v = list(values)
    return float(np.mean(v)) if v and None not in v else None


def _range(values):
    v = list(values)
    return float(max(v)-min(v)) if v and None not in v else None


def compact(row, material):
    spans = row["segments"]
    def field(span,metric="gain"):
        return spans[span][material][metric]
    def avg(names,metric="gain"):
        return _average(field(label,metric) for label in names)
    moves = [k+"_"+d for k in PATHS[:4] for d in ("forward","reverse")]
    rolls = ["roll_forward","roll_reverse"]
    def gap(a,b):
        values = [field(a),field(b)]
        return values[0]-values[1] if None not in values else None
    speed = [gap(k+"3_"+d,k+"1_"+d) for k in "xy" for d in ("forward","reverse")]
    reverse = [gap(k+"_reverse",k+"_forward") for k in PATHS[:4]]
    decay = [q[material] for q in row["decay"].values()]
    return dict(rest=field("x1_rest"),moving=avg(moves),stop=avg([k+"_stop" for k in PATHS[:4]]),
                turn=avg(rolls),moving_energy=avg(moves,"energy"),
                orthogonal=avg(moves,"orthogonal"),texture=avg(moves,"texture"),
                flicker=avg(moves,"flicker"),turn_flicker=avg(rolls,"flicker"),
                translation_peak=max(field(k,"peak") for k in moves),
                speed_max=max(abs(a) for a in speed) if None not in speed else None,
                reverse_max=max(abs(a) for a in reverse) if None not in reverse else None,
                phase_span=_range(p[material]["gain"] for p in row["phase"].values()),
                effect_n=field("x1_rest","effect_n")//4,
                flow_only=row["constant"]["flow"][material],
                depth_only=row["constant"]["depth"][material],
                stop_first=max(a["first"] for a in decay),stop_last=max(a["last_above"] for a in decay),
                stop_end=max(a["end"] for a in decay),censored=any(a["censored"] for a in decay))


def summary(raw):
    out = {}
    for method in HEADS:
        out[method] = {}
        for material in GROUPS:
            scenes = [compact(v[method],material) for v in raw.values()]
            combined = {}
            for key in scenes[0]:
                vals = [s[key] for s in scenes]
                if key == "effect_n":
                    combined[key] = min(vals)
                elif key.endswith(("_max","_peak","_only")) or key in (
                        "censored","stop_first","stop_end","stop_last","phase_span"):
                    combined[key] = max(vals) if None not in vals else None
                else:
                    combined[key] = _average(vals)
            out[method][material] = combined
    return out


def rounded(value):
    if isinstance(value,dict):
        return {k:rounded(v) for k,v in value.items()}
    return float(format(value,".8g")) if isinstance(value,float) else value


def experiment(dest):
    torch.set_num_threads(1)
    dest = Path(dest)
    if not dest.resolve().is_relative_to(Path(__file__).resolve().parent):
        raise ValueError("output outside diagnostic root")
    dest.mkdir(exist_ok=False,parents=True)
    root = Path(scene2.__file__).resolve().parent
    forward,models = runtime(root)
    scenes = [s for s in scene2.recipes("dev") if s["asset"] in ("saddle-0","tent-0")]
    if len(scenes) != 2:
        raise ValueError("unexpected development split")
    results = {s["asset"]:probe(*atlas(s),forward) for s in scenes}
    raw = json.dumps(rounded(results),separators=(",",":"),allow_nan=False).encode()
    raw_path = dest/"motion2.json.gz"
    raw_path.write_bytes(gzip.compress(raw,compresslevel=5,mtime=0))
    table = summary(results)
    reference = {k:max(r[k]["segments"][q+"_forward"]["all"]["peak"]
                       for r in results.values() for q in PATHS[:4]) for k in HEADS}
    # Include both directions in the decision. All groups share the same ROI.
    exact = ("raw","color","s32","F")
    passed = {k:table[k]["all"]["translation_peak"] <= 1e-5 and
              table[k]["all"]["flow_only"] <= 1e-5 and table[k]["all"]["depth_only"] <= 1e-5
              for k in exact}
    summary_row = dict(run="G2-M1", split="dev", independent_families=2,
                   assets=list(results), models=models, control_hypothesis=passed,
                   protocol=sha(Path(__file__).resolve().parent/"docs/hareket-onkayit.md"),
                   raw=sha(raw_path), sources={p.name:sha(p) for p in (
                       Path(__file__),root/"scene2.py",root/"temporal2.py",root/"spatial.py",
                       root/"phase2.py",root/"fast.py")}, summary=table)
    (dest/"motion2-summary.json").write_text(
        json.dumps(rounded(summary_row),indent=2,allow_nan=False)+"\n",encoding="utf8")
    if reference["raw"] != 0 or reference["A1"] <= 1e-5:
        raise AssertionError("motion controls")
    return summary_row


if __name__ == "__main__":
    args = argparse.ArgumentParser()
    args.add_argument("output",type=Path)
    r = experiment(args.parse_args().output)
    print(json.dumps({k:v["all"] for k,v in r["summary"].items()},indent=2))
