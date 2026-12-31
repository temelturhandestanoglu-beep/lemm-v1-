"""Single gain-matching coefficient per control, frozen before regression."""
import argparse
from pathlib import Path
import numpy as np
import torch
import fit2, scene2, radiance, gmnet
from assess import quick, power as original
from benefit import base, measure as m
from identity import sha
from . import inputs


def calibration(net,controls):
    files=scene2.verify("dev",base.RAY/"dev")
    def sweep(alpha=None):
        data={mode:{} for mode in m.MODES}
        for src in files:
            d=fit2.npz(src)
            geo=inputs.geometry(d)
            for mode in data:
                x=m.code(d["x"],mode)
                raw={k:fn(x) for k,fn in controls.items()}
                raw["Y"]=gmnet.infer(net,x,*geo)
                y={k:m.code(a,mode) for k,a in raw.items()}
                if alpha is not None:
                    for k,a in alpha.items():
                        y[k+"_match"]=base.mix(x,raw[k],a,mode)
                data[mode][src.stem]={k:original.gain(x,d["t"],a,~d["hud"]) for k,a in y.items()}
        return data
    first=sweep()
    gain=original.average(first["fp32"])
    alpha={k:original.choose(gain[k],gain["Y"]) for k in original.NAMES}
    result=dict(alpha=alpha,files={p.stem:sha(p) for p in files},
                dev="ray2_dev_fp32",lineages=len({p.stem.split("-")[0] for p in files}))
    for mode,rows in sweep(alpha).items():
        avg=original.average(rows)
        checks={}
        for k in original.NAMES:
            delta=max(abs(original.average(first[mode])[a]-avg[a]) for a in (k,"Y"))
            checks[k]=dict(repeat=delta,tolerance=delta+1e-6,
                           equal=abs(avg["Y"]-avg[k+"_match"])<=delta+1e-6)
        result[mode]=dict(first=first[mode],rows=rows,gains=avg,checks=checks)
    return result


@torch.no_grad()
def sweep(path):
    torch.set_num_threads(1)
    tag=sha(path)
    net=gmnet.load(path)
    r42=radiance.load(quick.NEXT/"models/r42.lnr")
    controls={"S32":base.net("s32"),"R42":lambda x:radiance.infer(r42,x)}
    dev=calibration(net,controls)
    refs=quick.archive()
    sets,files={},{}
    for domain in base.DOMAINS:
        paths,_=base.legacy(domain)
        files[domain]={p.stem:sha(p) for p in paths}
        for mode in m.MODES:
            key=domain+"_"+mode
            rows={}
            for p in paths:
                scene=m.Scene(fit2.npz(p),mode)
                pair={k:(fn(scene.x),fn(scene.x0)) for k,fn in controls.items()}
                values=original.family(scene,pair,mode,dev["alpha"])
                reference=quick.controls(refs,key,p.stem)
                for name in original.NAMES:
                    if (values[name+"1.0"]!=original.compact(reference[name]) or
                            values[name+"0.0"]!=original.compact(reference["X"])):
                        raise ValueError("endpoints")
                rows[p.stem]=values
            sets[key]=dict(rows=rows)
            print("controls",key,flush=True)
    if sha(path)!=tag:
        raise ValueError("changed model")
    return dict(regression_only=True,model=tag,files=files,alignment=dev,sets=sets,
                source=sha(__file__),legacy_source=sha(original.__file__),executor=sha(gmnet.__file__))


def combine(control,report):
    prior=base.load(report)
    if (prior["model"]!=control["model"] or prior["sources"]["gmnet"]!=control["executor"]
            or prior["files"]!=control["files"] or control["source"]!=sha(__file__)
            or set(prior["sets"])!=set(control["sets"])):
        raise ValueError("model, input, or executor mismatch")
    for key,r in control["sets"].items():
        mode=key.split("_")[-1]
        data=prior["sets"][key]["rows"]
        if set(r["rows"])!=set(data) or len(data)!=8:
            raise ValueError("different families")
        for name,values in r["rows"].items():
            values["Y"]=original.compact(data[name]["Y"])
        r["summary"]=original.summarize(r["rows"],mode,control["alignment"])
        print(key,{k:r["summary"][k+"match"]["same_power"] for k in original.NAMES},flush=True)
    return dict(control,companion=sha(report))


def run(path,report):
    return combine(sweep(path),report)


if __name__=="__main__":
    p=argparse.ArgumentParser()
    for name in ("model","report","out"):
        p.add_argument(name,type=Path)
    args=p.parse_args()
    base.save(args.out,run(args.model,args.report))
