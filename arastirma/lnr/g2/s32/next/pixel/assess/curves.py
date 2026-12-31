"""Equivalent control sweep shared across model files. All coefficients stay offline."""
from pathlib import Path
import argparse

import pnet,radiance,torch
from benefit import base
from identity import sha
from . import quick,power as w


def shared(scene,pred,mode,alpha,measured):
    result={}
    for model,raw in pred.items():
        for label,a in w.strengths(alpha[model]).items():
            key=(model,a)
            if key not in measured:
                z=base.mix(scene.x,raw[0],a,mode)
                z0=base.mix(scene.x0,raw[1],a,mode)
                measured[key]=w.measured(scene,z,z0)
            result[model+label]=measured[key]
    return result


def run(inputs,cache=None):
    torch.set_num_threads(1)
    tags={f:sha(f) for f in inputs}
    refs={f:base.load(inputs[f]) for f in inputs}
    if not inputs or len(set(tags.values()))!=len(inputs):
        raise ValueError("distinct models required")
    for f,d in refs.items():
        if (d["model"]!=tags[f] or d["sources"]["pnet"]!=sha(pnet.__file__) or
                not d["regression_only"] or d["archives"]!=quick.ARCHIVES):
            raise ValueError("unverified companion")
    ref=radiance.load(quick.NEXT/"models/r42.lnr")
    nets={"S32":base.net("s32"),"R42":lambda x:radiance.infer(ref,x)}
    engines={f:dict(nets,Y=lambda x,m=pnet.load(f):pnet.infer(m,x)) for f in inputs}
    dev={f:w.alignment(q) for f,q in engines.items()}
    result={f:{} for f in inputs}
    for domain,mode,key,name,_,ids,scene,row,a,b in quick.prepare() if cache is None else cache:
        pred={"S32":(nets["S32"](scene.x),nets["S32"](scene.x0)),
              "R42":(w.cached_r42(ref,scene.x,a),w.cached_r42(ref,scene.x0,b))}
        measured={}
        for f,d in refs.items():
            if d["files"][domain]!=ids:
                raise ValueError("family mismatch")
            values=shared(scene,pred,mode,dev[f]["alpha"],measured)
            for ctrl in w.NAMES:
                if values[ctrl+"1.0"]!=w.compact(row[ctrl]) or values[ctrl+"0.0"]!=w.compact(row["X"]):
                    raise ValueError("archived endpoint mismatch")
            values["Y"]=w.compact(d["sets"][key]["rows"][name]["Y"])
            group=result[f].setdefault(key,dict(rows={}))
            group["rows"][name]=values
            if len(group["rows"])==len(ids):
                group["summary"]=w.summarize(group["rows"],mode,dev[f])
                print(f.parent.name,key,[group["summary"][k+"match"]["same_power"] for k in w.NAMES],flush=True)
    for f,sets in result.items():
        if tags[f]!=sha(f) or len(sets)!=4 or any("summary" not in q for q in sets.values()):
            raise ValueError("incomplete regression")
        yield f,dict(model=tags[f],companion=sha(inputs[f]),alignment=dev[f],sets=sets,
                     regression_only=True,halos={mode:w.halos(engines[f],dev[f],mode) for mode in w.m.MODES},
                     tools=dict(curves=sha(__file__),power=sha(w.__file__),quick=sha(quick.__file__),
                        candidate=sha(pnet.__file__),paired=sha(w.paired.__file__),halo=sha(w.phase2.__file__)))


if __name__=="__main__":
    cli=argparse.ArgumentParser()
    cli.add_argument("runs",type=Path)
    cli.add_argument("folder",type=Path)
    cli.add_argument("jobs",nargs="+")
    args=cli.parse_args()
    inputs={args.runs/k/"model.lnr":args.folder/(k+".json.gz") for k in args.jobs}
    for path,result in run(inputs):
        base.save(args.folder/(path.parent.name+"-power.json.gz"),result)
