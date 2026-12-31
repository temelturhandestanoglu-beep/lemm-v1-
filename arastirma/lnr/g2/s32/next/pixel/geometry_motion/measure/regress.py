"""Full-frame GM1 replay over the already disclosed regression data only."""
import argparse
from pathlib import Path
import numpy as np
import torch
import fit2, measure2, pnet
from assess import paired, quick
from benefit import base, measure as meter
from identity import sha
from . import inputs, fault


# Include the comparisons missing from quick.add_checks. G32 veto and P1 remain
# independent of meeting these controls. K uses the legacy paired estimator.
CONDITIONS = {
    "ray2": (("all","R42"),("moving","R42"),("mat4","P07m"),("mat4","R52"),
             ("mat5","P07m"),("mat5","R52"),("mat5","S32")),
    "light32": (("ghost2","R50"),("ghost3_6","R50"),("ghost7p","R50"),
                ("ghost3_6","P07m"),("ghost7p","P07m"),("reverse2","R52")),
}


def checks(rows, domain, noise):
    if len(rows)!=8:
        raise ValueError("incomplete regression")
    out = quick.summarize(rows,domain,noise)
    out["summary"]["P07m"] = {
        "values":{k:paired.score(rows,"P07m",k) for k in out["summary"]["Y"]["values"]}}
    margins = {}
    for metric,ref in CONDITIONS[domain]:
        test = paired.delta(rows,"Y",ref,metric)
        key = metric+"."+ref
        margins[key] = test
        label = ref+" "+metric
        flags = out["flags"]
        if test["n"]<8 and label not in flags["missing"]:
            flags["missing"].append(label)
        if test["n"]==8:
            if test["mean"]>0 and label not in flags["joint"]:
                flags["joint"].append(label)
            if test["maximum"]>.001 and label not in flags["worst"]:
                flags["worst"].append(label)
    out["strict"] = margins
    return out


def review(record):
    """Recompute decisions from raw family rows and pinned controls."""
    p07 = fault.checked()
    refs = quick.archive()
    if (record["files"]!=p07["files"] or record["archives"]!=quick.ARCHIVES
            or record["p07m"]!=sha(fault.REPLAY)
            or set(record["sets"])!=set(p07["sets"])):
        raise ValueError("data/metric identity")
    result = {}
    for domain in base.DOMAINS:
        for mode in meter.MODES:
            key = domain+"_"+mode
            block = record["sets"][key]
            families = p07["files"][domain]
            if (set(block["rows"])!=set(families) or
                    block["repeat"]!=p07["sets"][key]["repeat"]):
                raise ValueError("family or noise mismatch")
            rows = {}
            for name in families:
                ref = quick.controls(refs,key,name)
                initial = p07["sets"][key]["rows"][name]["Y"]
                y = block["rows"][name]["Y"]
                if y["n"]!=initial["n"] or set(y["values"])!=set(initial["values"]):
                    raise ValueError("mask mismatch")
                rows[name] = dict(ref,P07m=initial,Y=y)
            result[key] = checks(rows,domain,block["repeat"])
    return result


def observations(d,y,y0,scene,geo):
    masks = scene.groups
    depth,v,prev,expected = geo
    valid = masks["all"]
    speed = np.linalg.norm(d["mv"],axis=-1)
    has_flow = np.isfinite(v).all(-1)
    buckets = dict(valid_geometry=valid & has_flow & np.isfinite(depth),
                   missing_geometry=valid & (~has_flow|~np.isfinite(depth)),
                   mixed=valid & d["mixed"], revealed=valid & d["occluded"],
                   still_revealed=valid & d["occluded"] & (speed<=.05),
                   persistent=valid & scene.links[0],
                   outside=valid & scene.links[-1]["outside"],
                   unknown=valid & ~has_flow & ~scene.links[-1]["outside"])
    err = y-d["t"]
    l = measure2._luma(err)
    chroma = abs(err-l[...,None]).mean(-1,dtype=float)
    texture = abs(l-measure2._box(l))
    grad = measure2._gradient(l)
    row = {}
    for key,mask in {**buckets,**{k:masks[k] for k in quick.GROUPS}}.items():
        row[key]=dict(n=int(mask.sum()),frames=int(mask.any((1,2)).sum()),
                      error=measure2._mean(abs(err[mask])),luma=measure2._mean(abs(l[mask])),
                      texture=measure2._mean(texture[mask]),chroma=measure2._mean(chroma[mask]),
                      gradient=measure2._mean(grad[mask]))
    timing = {}
    measure2._recovery(timing,d,abs(l),valid)
    same = scene.links[0]
    stationary = same[1:] & (speed[1:]<=.05)
    ticks = (l[1:]-l[:-1])[stationary]
    timing["screen_flicker"] = measure2._mean(abs(ticks))
    timing["screen_flicker_n"] = int(ticks.size)
    signs = fault.signed(y,y0,scene.old-d["t0"])
    known = (np.linalg.norm(scene.old-d["t0"],axis=-1)>=.02) & ~d["changed"]
    timing["peaks"] = {}
    for age in meter.AGES:
        mask = known & masks["age"+age]
        for key,sign in (("ghost",1),("reverse",-1)):
            if mask.any():
                x = np.where(mask,sign*signs,-np.inf)
                k = tuple(map(int,np.unravel_index(x.argmax(),x.shape)))
                timing["peaks"][key+age]=dict(value=max(0.,float(x[k])),frame_y_x=k,n=int(mask.sum()))
    return dict(subgroups=row,timing=timing,physical=fault.views(scene,y,y0),
                extra=quick.extras(scene,y,y0))


@torch.no_grad()
def run(path):
    import gmnet
    torch.set_num_threads(1)
    path = Path(path)
    tag = sha(path)
    net = gmnet.load(path)
    p07 = fault.checked()
    refs = quick.archive()
    files,sets = {},{}
    for domain in base.DOMAINS:
        paths,noise = base.legacy(domain)
        files[domain]={p.stem:sha(p) for p in paths}
        if files[domain]!=p07["files"][domain]:
            raise ValueError("regression data changed")
        for mode in meter.MODES:
            key = domain+"_"+mode
            rows,extra = {},{}
            for src in paths:
                name = src.stem
                d = fit2.npz(src)
                scene = meter.Scene(d,mode)
                ref = quick.controls(refs,key,name)
                if ref["X"]!=scene.score(scene.x,scene.x0):
                    raise ValueError("input or masks changed")
                geo = inputs.geometry(d)
                twin = inputs.geometry(d,twin=True)
                y = meter.code(gmnet.infer(net,scene.x,*geo),mode)
                y0 = meter.code(gmnet.infer(net,scene.x0,*twin),mode)
                initial = p07["sets"][key]["rows"][name]["Y"]
                rows[name] = dict(ref,P07m=initial,Y=scene.score(y,y0))
                extra[name] = observations(d,y,y0,scene,geo)
            panel = checks(rows,domain,noise)
            panel.update(rows={name:dict(Y=row["Y"]) for name,row in rows.items()},extra=extra)
            sets[key] = panel
            print(key,{k:panel["summary"]["Y"]["values"][k]["mean"]
                       for k in ("all","moving","mat4","mat5","ghost2","reverse2","ghost7p")},
                  "G32 veto",panel["flags"]["trails"],flush=True)
    if sha(path)!=tag:
        raise ValueError("model changed")
    return dict(model=tag,regression_only=True,files=files,sets=sets,archives=quick.ARCHIVES,
                p07m=sha(fault.REPLAY),sources={**base.model_id(),"gmnet":sha(gmnet.__file__),
                "geometry":sha(inputs.__file__),"fault":sha(fault.__file__),"replay":sha(__file__),
                "paired":sha(paired.__file__),"quick":sha(quick.__file__),"pnet":sha(pnet.__file__)})


if __name__=="__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("model",type=Path)
    parser.add_argument("out",type=Path)
    args = parser.parse_args()
    result = run(args.model)
    for name,raw in review(result).items():
        if any(v!=result["sets"][name][k] for k,v in raw.items()):
            raise ValueError("recalculated decision mismatch")
    base.save(args.out,result)
