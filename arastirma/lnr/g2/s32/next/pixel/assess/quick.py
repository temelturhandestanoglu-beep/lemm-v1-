"""Previously opened ray2 and Light32 only. A regression may veto, never certify."""
import argparse
from pathlib import Path
import numpy as np
import torch

import fit2, identity, pnet
from benefit import base, measure as m
from identity import sha
from . import paired as p

NEXT = identity.ROOT / "s32/next"
ARCHIVES = {
    "R42": "614b23be5cf66c8aa939897cc98a373fb13e32afe277a3e065375f88857a12a6",
    "R50": "907b6708959d903892005063683cf1a4fe2a24c419efc9a1b975954b2ded2695",
    "R52": "859c0face438b9222bc4b26e3e66def63e88c1a912150ee9401988f8e128bc42",
}
REFS = ("X", "S32", "G32", *ARCHIVES)
GROUPS = ("all","static","moving","slow","fast","shadow",*(f"mat{k}" for k in range(1,7)))
AGES = tuple(sign+age for age in m.AGES for sign in ("ghost","reverse"))
CHECK = {
    "ray2": {"R42": ("all","moving","all.gain","moving.gain"), "R52": ("mat4","mat5")},
    "light32": {"R50": ("ghost2","ghost3_6","ghost7p"), "R52": ("reverse2",)}
}


def archive():
    refs = {}
    source = base.model_id()
    for name,expected in ARCHIVES.items():
        f = NEXT / ("benefit/" + name.lower() + ".json.gz")
        if sha(f) != expected:
            raise ValueError("changed archive " + name)
        blob = base.load(f)
        if (not blob["regression_only"] or blob["model"] != sha(NEXT / ("models/"+name.lower()+".lnr"))
                or any(blob["sources"][k] != v for k,v in source.items())):
            raise ValueError("changed controls or metrics " + name)
        refs[name] = blob["sets"]
    return refs


def controls(refs, key, family):
    r = {k:v[key]["rows"][family] for k,v in refs.items()}
    common = {k:r["R42"][k] for k in ("X","S32","G32")}
    if any(q[k] != v for q in r.values() for k,v in common.items()):
        raise ValueError("control rows differ")
    return dict(common, **{name:v["Y"] for name,v in r.items()})


def add_checks(domain, paired, contrast):
    screen, keep, joint, missing, uncertain, worst, gained = [], [], [], [], [], [], []
    # Additional old reliable MAE groups are checked even when not explicit in GROUPS.
    selected = sorted(set(GROUPS) | {k for k,r in paired.items() if r["reliable"]})
    for key in selected:
        r = paired[key]
        if r["A"]["n"] < 8:
            missing.append(key)
            continue
        if r["reliable"]:
            if not r["passes90"]:
                screen.append(key)
            if not r["passes100"] or not r["worst_safe"]:
                keep.append(key)
        elif r["A"]["mean"] < -.001:
            keep.append(key+" vs X")
        ref = "S32" if r["reliable"] else "X"
        z = contrast[ref][key]
        if z["maximum"] > .001:
            worst.append(ref+" "+key)
        if z["ci"][1] > .001:
            uncertain.append(ref+" "+key)
    for name,fields in CHECK[domain].items():
        for key in fields:
            z = contrast[name][key]
            label = name+" "+key
            if z["n"] < 8:
                missing.append(label)
            elif key.endswith(".gain"):
                if z["mean"] < 0:
                    joint.append(label)
                if z["ci"][0] < 0:
                    uncertain.append(label)
            else:
                if z["mean"] > 0:
                    joint.append(label)
                if z["maximum"] > .001:
                    worst.append(label)
                if z["ci"][1] > .001:
                    uncertain.append(label)
    trails, absent = p.trail_flags(contrast["G32"],AGES)
    missing.extend(absent)
    for key in AGES:
        for ext in ("", "_p95", "_area"):
            z = contrast["G32"][key+ext]
            if z["n"] < 8:
                missing.append(key+ext)
            elif not ext and z["maximum"] > .001:
                worst.append("G32 "+key)
    return dict(screen=screen, preservation=keep, joint=joint, trails=trails, worst=worst,
                missing=sorted(set(missing)), uncertain=uncertain)


def summarize(rows, domain, noise):
    row = next(iter(rows.values()))["Y"]
    values = list(row["values"])
    paired = {k:p.retention(rows,k,noise) for k in values}
    contrast = {ref:{k:p.delta(rows,"Y",ref,k) for k in values} for ref in REFS}
    for ref in REFS:
        for k in ("all","moving","brighten","darken"):
            contrast[ref][k+".gain"] = p.delta(rows,"Y",ref,k,"gain")
    flags = add_checks(domain, paired, contrast)
    info = {}
    for name in (*REFS, "Y"):
        directions = {k:{t:p.score(rows,name,k,t) for t in ("gain","energy","cosine","orthogonal")}
                      for k in row["direction"]}
        info[name] = dict(values={k:p.score(rows,name,k) for k in values}, direction=directions)
    return dict(summary=info, paired={"Y":paired}, contrast=contrast, flags=flags, repeat=noise,
                improvement_vs_x={k:bool(v["A"]["ci"] and v["A"]["ci"][0]>max(.0001,noise))
                                  for k,v in paired.items()})


def extras(scene, y, y0):
    d, g = scene.d, scene.groups
    valid = g["all"]
    groups = dict(moving_stone=g["mat5"] & g["moving"], dark_metal=g["mat4"] & g["shadow"],
                  lit_skin=g["mat1"] & g["brighten"], plant_edge=g["mat6"] & g["contrast"],
                  invalid_motion=valid & ~scene.links[0] & ~scene.links[1],
                  flash=valid & d["flash"][:,None,None], strong=scene.strong, protect=g["protect"])
    for name in ("changed","unchanged"):
        mask = valid & (d["id"]!=7)
        same = np.max(abs(scene.x-scene.x0),axis=-1)==0
        same &= (np.max(abs(d["t"]-d["t0"]),axis=-1)<=1e-5) & ~d["changed"]
        groups[name] = mask & (same if name=="unchanged" else d["changed"])
    zero = y-scene.x
    err = y-d["t"]
    l = m.m._luma(err)
    metrics = dict(mae=abs(err).mean(-1,dtype=float),
                   raw=abs(scene.b).mean(-1,dtype=float),
                   effect=abs(zero).mean(-1,dtype=float),
                   chroma=abs(err-l[...,None]).mean(-1,dtype=float),
                   texture=abs(l-m.m._box(l)),
                   twin=abs((y-y0)-(d["t"]-d["t0"])).mean(-1,dtype=float),
                   saturation=abs(np.ptp(y,axis=-1)-np.ptp(d["t"],axis=-1)))
    result = {}
    for name, mask in groups.items():
        result[name] = dict(n=int(mask.sum()), **{k:m.m._mean(v[mask]) for k,v in metrics.items()})
    result["motion_counts"] = {k:int(v.sum()) for k,v in scene.links[-1].items()}
    return result


@torch.no_grad()
def extract(x):
    block = max(1,150000//(x.shape[1]*x.shape[2]))
    return [pnet.features(pnet.r.tensor(x[i:i+block])).permute(0,2,3,1)
            for i in range(0,len(x),block)]


@torch.no_grad()
def forward(nets, x, features=None):
    if features is None:
        features = extract(x)
    if not np.array_equal(torch.cat([t[...,:3] for t in features]).numpy(),x):
        raise ValueError("feature image mismatch")
    return {name:(x+torch.cat([net.parts(t)["delta"] for t in features]).numpy()).clip(0,1)
            for name,net in nets.items()}


def prepare():
    """Optional RAM-only reuse of full-frame, label-independent inputs."""
    torch.set_num_threads(1)
    refs = archive()
    for domain in base.DOMAINS:
        paths, noise = base.legacy(domain)
        files = {f.stem:sha(f) for f in paths}
        for mode in m.MODES:
            key = domain+"_"+mode
            for ref in refs.values():
                if set(ref[key]["rows"]) != set(files) or ref[key]["repeat"] != noise:
                    raise ValueError("family list or repeat mismatch")
            for f in paths:
                scene = m.Scene(fit2.npz(f),mode)
                row = controls(refs,key,f.stem)
                if row["X"] != scene.score(scene.x, scene.x0):
                    raise ValueError("raw input, target or mask mismatch")
                yield domain,mode,key,f.stem,noise,files,scene,row,extract(scene.x),extract(scene.x0)


def batch(paths, cache=None):
    torch.set_num_threads(1)
    hashes = {Path(f):sha(f) for f in paths}
    if not hashes or len(hashes) != len(paths):
        raise ValueError("expected distinct paths")
    nets = {path:pnet.load(path) for path in hashes}
    sets = {path:{} for path in hashes}
    files, updated = {}, {}
    for domain,mode,key,family,noise,ids,scene,ref,a,b in prepare() if cache is None else cache:
        files[domain] = ids
        y,y0 = forward(nets,scene.x,a),forward(nets,scene.x0,b)
        if key not in updated:
            # Require exact agreement on each first full sequence against
            # unmodified pnet.infer. This never creates a partial-frame input.
            for path,net in nets.items():
                if not np.array_equal(y[path],pnet.infer(net,scene.x)):
                    raise ValueError("pnet forward mismatch")
            updated[key] = {path:({}, {}) for path in hashes}
        for path in hashes:
            rows, extra = updated[key][path]
            z,z0 = m.code(y[path],mode),m.code(y0[path],mode)
            rows[family] = dict(ref, Y=scene.score(z,z0))
            extra[family] = extras(scene,z,z0)
            if len(rows) == len(ids):
                out = summarize(rows,domain,noise)
                out.update(rows={k:{"Y":r["Y"]} for k,r in rows.items()}, extra=extra)
                sets[path][key] = out
                vals = out["summary"]["Y"]["values"]
                print(path.stem,key,"MAE",vals["all"]["mean"],"K",out["paired"]["Y"]["all"]["K"],
                      "joint",out["flags"]["joint"],"G32",out["flags"]["trails"],flush=True)
    if any(tag != sha(path) or set(sets[path])!={k+"_"+t for k in base.DOMAINS for t in m.MODES}
           for path,tag in hashes.items()):
        raise ValueError("model changed or missing set")
    return {path:dict(model=tag,regression_only=True,sets=sets[path],archives=ARCHIVES,files=files,
                       sources=dict(**base.model_id(),quick=sha(__file__),paired=sha(p.__file__),
                                    pnet=sha(pnet.__file__))) for path,tag in hashes.items()}


def run(path):
    return batch([Path(path)])[Path(path)]


if __name__=="__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("model",type=Path,nargs="+")
    parser.add_argument("out",type=Path)
    parser.add_argument("--batch",action="store_true")
    args = parser.parse_args()
    if not args.batch and len(args.model)!=1:
        parser.error("multiple models need --batch and an output folder")
    targets = {f:args.out/(f.stem+".json.gz") if args.batch else args.out for f in args.model}
    if len(set(targets.values()))!=len(args.model) or any(t.exists() for t in targets.values()):
        raise FileExistsError(args.out)
    for path,result in batch(args.model).items():
        base.save(targets[path],result)
