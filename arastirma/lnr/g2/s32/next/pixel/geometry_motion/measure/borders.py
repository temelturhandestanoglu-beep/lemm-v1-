"""Legacy shape meter and an analytical D,V counterpart on the identical chart."""
import argparse
from pathlib import Path
import numpy as np
import torch
import gmnet
from assess import identity_scene
from benefit import base
from geometry import evaluate as g
from identity import sha
from .inputs import previous


def stream(depth, mv, cuts=None):
    n,h,w = depth.shape
    depth = depth.astype("f",copy=True)
    p = previous(depth)
    v = mv.astype("f",copy=True)
    if cuts is None:
        cuts = np.arange(n)==0
    p[cuts] = np.nan
    j,i = np.indices((h,w))
    x,y = i+v[...,0], j+v[...,1]
    valid = ((x>=0)&(x<=w-1)&(y>=0)&(y<=h-1)&np.isfinite(depth))
    v[~valid] = np.nan
    v[cuts] = np.nan
    expected = np.where(np.isfinite(v).all(-1),depth,np.nan)
    return depth,v,p,expected


def plane(shape, path=None, axis=0):
    """A moving orthographic textured panel at distance 8, 1 unit per pixel."""
    depth = np.full(shape,8.,"f")
    v = np.zeros((*shape,2),"f")
    if path is not None:
        v[1:,...,axis] = -np.diff(path)[:,None,None]
    # A batch of unrelated stills has a preceding identical static exposure
    # for each image. The moving sequence starts without its predecessor.
    if path is None:
        return depth,v,depth.copy(),depth.copy()
    return stream(depth,v)


def first_change(x, y, a, b):
    ref,img = g.s.project(x,a,b),g.s.project(y,a,b)
    for (k,j) in np.ndindex(ref.shape[:2]):
        p,up = g.s.detect(ref[k,j])
        q,face = g.s.detect(img[k,j])
        pairs = g.match(p,up,q,face)
        if len(p)==len(q)==len(pairs):
            continue
        lost = [float(t) for i,t in enumerate(p) if i not in pairs]
        extra = [float(t) for i,t in enumerate(q) if i not in pairs.values()]
        i = int((lost or extra)[0])
        band = slice(max(i-2,0),i+4)
        src = g.codes(x[k,j,band])
        out = g.codes(y[k,j,band])
        return dict(frame=int(k),row=int(j),x0=band.start,lost=lost,extra=extra,
                    in_codes=src.tolist(),out_codes=out.tolist())
    return None


def pre(net,x,geo):
    raw = gmnet.pre(net,np.ascontiguousarray(x,dtype="f"),*geo)
    return raw-x,raw


def moving(net,name,variant,dv):
    frames,a,b,offsets = g.pattern(name,variant)
    vertical = variant=="bright"
    view = lambda x:x.swapaxes(1,2) if vertical else x
    geo = plane(view(frames).shape[:3],offsets,int(vertical)) if dv else ()
    observed = []
    def render(x):
        result = pre(net,x,geo)
        observed.append((view(x),view(result[1].clip(0,1))))
        return result
    row = g.motion(render,name,variant)
    for mode,(x,y) in zip(g.SIGNALS,observed,strict=True):
        y = g.transfer(y,mode)
        rec = row["signals"][mode]
        rec["black"] = int(((x>0)&(y<=0)).sum())
        rec["white"] = int(((x<1)&(y>=1)).sum())
        rec["first"] = first_change(x,y,a,b) if rec["lost"] or rec["extra"] else None
    return row


def p1(net):
    """Use original P1 source and measurements. Calibrators start new streams."""
    ref = g.s.profile2
    raw,screen = {},{}
    for name,case in ref.CASES.items():
        x = ref.images(case)
        offsets = np.r_[ref.C,ref.C[-1],ref.C[-1]]
        for j,axis in enumerate(("x","y")):
            view = lambda a:a.swapaxes(1,2) if j else a
            geo = plane(view(x).shape[:3],offsets,j)
            for array in geo[1:]:
                array[-2:] = np.nan
            for mode,dst in zip(g.SIGNALS,(raw,screen),strict=True):
                src = g.transfer(x,mode)
                y = gmnet.infer(net,view(src),*geo)
                dst[name+"_"+axis] = ref.measure(src,g.transfer(view(y),mode),case)
    return dict(totals=ref.aggregate(list(raw.values())),screen_totals=ref.aggregate(list(screen.values())),
                by_case=raw,screen_cases=screen)


def profile(net,dv):
    def render(x):
        geo = plane(x.shape[:3]) if dv else ()
        return pre(net,x,geo)

    charts = p1(net) if dv else g.s.profiles(render)
    cases = {name:{kind:moving(net,name,kind,dv) for kind in ("near","far","dim","bright")}
             for name in g.s.FAMILIES}
    transfers,stats = {},{}
    for mode in g.SIGNALS:
        # Preserve the published phase2.sweep definitions, including subpixel
        # diagnostic baselines and the sRGB8 equal-code step correction.
        history = []
        def simulate(x):
            result = g.response(render,x,mode)[2]
            if mode=="srgb8" and x.shape==(18,40,40,3):
                history.append(result)
            return result
        sweep = g.phase2.sweep(simulate)
        if mode=="srgb8":
            names,x,d = g.phase2._cases(36)
            area = (slice(None),slice(6,-6),slice(6,-6))
            for entry,replay in zip(sweep["shifts"],history,strict=True):
                i,j = entry["dx"],entry["dy"]
                out = replay[:,j:j+36,i:i+36]
                entry["halos"] = g.phase2._halos(out[area],g.transfer(x,mode)[area],d[area])
            sweep["bright_peak"] = max(q[0] for e in sweep["shifts"] for q in e["halos"])
            sweep["dark_peak"] = max(q[1] for e in sweep["shifts"] for q in e["halos"])
            sweep["subpixel_target"] = "continuous_unquantized_control"
        step = g.halos(render,mode)
        align = g.geometry(render,mode)
        color = g.colors(render,mode)
        extra = {}
        for i,name in enumerate(identity_scene.MOTIFS):
            x,a,b,path = identity_scene.shape(i)
            geo = plane(x.shape[:3],path) if dv else ()
            raw,_,y = g.response(lambda q:pre(net,q,geo),x,mode)
            q,o = g.s.project(raw,a,b),g.s.project(y,a,b)
            motion = g.align_moving((y-raw)@g.L,path)
            axes = [g.lines(q,o),g.lines(q.swapaxes(1,2),o.swapaxes(1,2))]
            back = float(abs(motion[-1]-motion[0]).max())
            n = int((q>.1).sum())
            extra[name]=dict(axes=axes,return_peak=back,n=n,flicker=g.s.stats(np.diff(motion,axis=0)),
                             passed=n>=64 and all(g.line_pass(r) for r in axes) and back<=5.e-5)
        transfers[mode]=dict(steps=step,alignment=align,colors=color,legacy_phase=sweep,new_shapes=extra)
        summary = summarize(mode,charts,cases,transfers[mode])
        print("D,V" if dv else "missing",mode,summary["checks"],summary["ordered"],flush=True)
        stats[mode]=summary
    return dict(p1=charts,moving=cases,transfers=transfers,summary=stats)


def summarize(mode,charts,cases,transfer):
    if (set(cases)!=set(g.s.FAMILIES) or
            any(set(v)!={"near","far","dim","bright"} for v in cases.values()) or
            set(transfer["new_shapes"])!=set(identity_scene.MOTIFS) or len(transfer["steps"])!=18):
        raise ValueError("incomplete chart")
    # Serialized JSON keys are sorted. Restore the meter's family order for
    # bootstrap draws, equal worst-family ties, and exact floating reductions.
    cases = {k:{v:cases[k][v] for v in ("near","far","dim","bright")} for k in g.s.FAMILIES}
    r = g.summary(mode,transfer["steps"],charts,cases,transfer["alignment"],
                  transfer["colors"],transfer["legacy_phase"])
    if mode=="srgb8" and r["ordered"]["edge_n"]!=74830:
        raise ValueError("ordered support")
    r["checks"].update(new_shapes=all(a["passed"] for a in transfer["new_shapes"].values()),
                       no_new_clip=all(not c["signals"][mode][k] for v in cases.values()
                                       for c in v.values() for k in ("white","black")))
    r["passed"] = all(r["checks"].values())
    return r


def review(record):
    return {group:{mode:summarize(mode,row["p1"],row["moving"],row["transfers"][mode])
                   for mode in g.SIGNALS} for group in ("missing","plane")
            for row in [record[group]]}


@torch.no_grad()
def run(path):
    torch.set_num_threads(1)
    tag = sha(path)
    net = gmnet.load(path)
    output = dict(model=tag,regression_only=True,missing=profile(net,False),plane=profile(net,True))
    output["sources"]={Path(p).name:sha(p) for p in
                       (__file__,gmnet.__file__,g.__file__,g.s.__file__,g.s.profile2.__file__,
                        g.phase2.__file__,identity_scene.__file__)}
    if sha(path)!=tag:
        raise ValueError("model changed")
    return output


if __name__=="__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("model",type=Path)
    parser.add_argument("out",type=Path)
    args = parser.parse_args()
    result = run(args.model)
    if any(result[key]["summary"]!=v for key,v in review(result).items()):
        raise ValueError("inconsistent summary")
    base.save(args.out,result)
