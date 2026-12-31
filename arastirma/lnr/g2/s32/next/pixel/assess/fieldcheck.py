"""Full, open field-dev repetitions and prior paired controls, neither training nor test."""
import argparse
from pathlib import Path

import numpy as np
import torch

import pnet
from benefit import base
from controls import score
from identity import sha
from . import paired as p
from .quick import NEXT, extract, forward

FROZEN = "c2c7dfa69f9049c9eade8c77d76fcac705b1448c48620bdaccbf8c0ebd9fa06e"
MANDATORY = ("X","color","refit-391","pixel-391","classic","random")


def reference():
    f = NEXT/"controls/development.json.gz"
    if sha(f)!=FROZEN:
        raise ValueError("field control archive mismatch")
    ref = base.load(f)
    cfg = ref["config"]
    for k,module in [("stage",score.stage),("probe",score.probe),("training",score.train),
                     ("measurement",score.m),("script",score)]:
        if cfg[k]!=sha(module.__file__):
            raise ValueError("changed field measurement")
    if cfg["geometry"]!=list(score.probe.FAMILIES["dev"]):
        raise ValueError("field family mismatch")
    return ref


def rank_gain(info,rows,name,key):
    families,(reference,candidate) = p.common(rows,(name,"Y"),key)
    changes = (reference-candidate).tolist()
    if len(changes)!=info["n"] or (changes and min(changes)!=info["minimum"]):
        raise ValueError("gain group mismatch")
    info["worst3"] = sorted(zip(families,changes),key=lambda pair:pair[1])[:3]
    info["worst"] = info["worst3"][0][0] if changes else None
    return info


def table(rows):
    keys = next(iter(rows.values()))
    methods = {name:{k:rank_gain(p.delta(rows,name,"Y",k),rows,name,k) for k in keys["Y"]["values"]}
               for name in keys if name!="Y"}
    failed,missing = [],[]
    for name in MANDATORY:
        rec = methods[name]["mae"]
        if rec["n"]<8:
            missing.append(name)
        elif rec["minimum"]<-.001 or rec["ci"][0]<=.0001:
            failed.append(name)
    return dict(gain=methods,failed=failed,missing=missing,
                summary={k:p.score(rows,"Y",k) for k in keys["Y"]["values"]})


def details(scene,x,y):
    d = scene.d
    a = y-x
    b = d["t"]-x
    error = y-d["t"]
    active = (b*b).sum(-1)>=.01**2
    motion = scene.groups
    masks = dict(active=active,protected=~active,
                 physical_shadow=motion["physical_shadow"],
                 dark_metal=motion["mat4"] & motion["shadow"],
                 lit_skin=motion["mat1"] & active & (score.m._luma(b)>0),
                 plant_edge=motion["mat6"] & (score.m._gradient(score.m._luma(d["t"]))>.1),
                 contact=motion["contact"],invalid_motion=~scene.links[0]&~scene.links[1])
    for k,label in (("mat4","metal"),("mat5","stone")):
        for shift in ("static","moving"):
            masks[label+"_"+shift]=motion[k]&motion[shift]
    out={}
    mae = abs(error).mean(-1,dtype=float)
    raw = abs(b).mean(-1,dtype=float)
    amp = abs(a).mean(-1,dtype=float)
    for k,mask in masks.items():
        out[k]=dict(n=int(mask.sum()),mae=score.m._mean(mae[mask]),
                    effect=score.m._mean(amp[mask]),raw=score.m._mean(raw[mask]))
    return out


def batch(paths, student=None):
    torch.set_num_threads(1)
    names = [Path(f) for f in paths]
    if not names:
        raise ValueError("missing candidate")
    sources = {f:sha(f) for f in names}
    if student:
        student=Path(student)
        sources[student]=sha(student)
    if len(set(sources.values()))!=len(names)+int(bool(student)):
        raise ValueError("same candidate twice")
    nets = {f:pnet.load(f) for f in sources}
    if student and nets[student].version!=18:
        raise ValueError("direct control must have one correction head")
    ref = reference()
    modes = ("fp32","srgb8")
    tests = {mode:{} for mode in modes}
    extra = {f:{mode:{} for mode in modes} for f in names}
    for idx,family in enumerate(score.probe.FAMILIES["dev"]):
        data = score.stage.sequence("dev",idx)
        scene = score.Scene(data)
        for mode in tests:
            old = ref["rows"][mode][family]
            if old["X"]!=old["zero"] or scene.score(lambda x:x,mode)!=old["X"]:
                raise ValueError("field input/target alignment")
            pairs = []
            for name in ("x","x0"):
                x = score.convert(data[name],mode)
                pred = forward(nets,x,extract(x))
                if idx==0:
                    for key,net in nets.items():
                        if not np.array_equal(pred[key],pnet.infer(net,x)):
                            raise ValueError("field parity")
                pairs.append((x,pred))
            tests[mode][family] = {}
            for key in nets:
                inputs = iter(pairs)
                def evaluate(actual):
                    sample,output = next(inputs)
                    if not np.array_equal(sample,actual):
                        raise ValueError("wrong input order")
                    return output[key]
                tests[mode][family][key] = scene.score(evaluate,mode)
                if key in extra:
                    x,pred = pairs[0]
                    extra[key][mode][family] = details(scene,x,score.convert(pred[key],mode))
        print(family,"fp32",[tests["fp32"][family][k]["values"]["mae"] for k in names],flush=True)
    if {f:sha(f) for f in sources}!=sources:
        raise ValueError("model changed")
    reports = {}
    for model in names:
        scope={"Y":model}
        if student:
            scope["student"]=student
        result = {}
        for mode,bundle in tests.items():
            data = {k:{name:r[f] for name,f in scope.items()} for k,r in bundle.items()}
            full = {f:dict(ref["rows"][mode][f],**r) for f,r in data.items()}
            result[mode] = table(full)
            result[mode]["rows"] = data
            result[mode]["extra"] = extra[model][mode]
            print(mode,result[mode]["failed"],result[mode]["missing"],flush=True)
        reports[model] = dict(model=sources[model],models={k:sources[f] for k,f in scope.items()},
             archive=FROZEN,split="field-dev",regression_only=True,sets=result,tools={k:sha(v) for k,v in
                [("pnet",pnet.__file__),("fieldcheck",__file__),("paired",p.__file__)]})
    return reports


def run(path,student=None):
    return batch([path],student)[Path(path)]


if __name__=="__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("model",type=Path)
    cli.add_argument("out",type=Path)
    cli.add_argument("--student",type=Path)
    args=cli.parse_args()
    if args.out.exists():
        raise FileExistsError(args.out)
    base.save(args.out,run(args.model,args.student))
