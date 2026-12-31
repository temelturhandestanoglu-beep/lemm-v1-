"""The open temporal protocol with shared input features and separate networks."""
import argparse
from pathlib import Path

import numpy as np
import torch
import pnet
from identity import sha
from benefit import base
from . import together
from . import identity_scene as probe


def assess(fn,references,mode):
    t = probe.t
    pred = lambda x:t.transfer(fn(x),mode)
    entries = dict(references,Y=t.trial(pred,mode))
    failures = probe.zero_violations(entries)
    out = t.compare(entries)
    out["camera"] = t.same_surface(pred,mode)
    dark = probe.dark(pred,mode)
    out["zero_failures"] = failures
    out["unresolved_dark"] = sum(a["metrics"]["any_unresolved"] for a in dark)
    out["pass"] = bool(out["age_support"] and out["causal"] and out["bounded_context"]
        and not out["failed"] and out["unresolved"]==0 and out["camera"]["peak"]<=1.e-6
        and not failures and not out["unresolved_dark"])
    return out,dark,entries["Y"]


def run(paths):
    torch.set_num_threads(1)
    refs = probe.archived()
    t = probe.t
    check = t.controls()
    if not (abs(check["jump"]-.07)<1.e-6 and check["n"]==128 and check["fractional"]<=1e-6
            and check["excluded_taps"]>0 and check["censored"] and check["lighting_excluded"] is None):
        raise ValueError("broken age controls")
    tags = {Path(f):sha(f) for f in paths}
    if not tags or len(tags)!=len(paths):
        raise ValueError("distinct files required")
    models = {f:pnet.load(f) for f in tags}
    arrays = together.Inputs(models)
    files = [__file__,probe.__file__,together.__file__,pnet.__file__,t.__file__,
             t.m.__file__,probe.exposure.__file__,together.quick.__file__]
    for path,tag in tags.items():
        summary,dark,rows = {},{},{}
        for mode in t.MODES:
            def fn(x):
                return arrays.apply(path,x)[1].clip(0,1)
            summary[mode],dark[mode],rows[mode] = assess(fn,refs[mode],mode)
            print(path.parent.name,mode,len(summary[mode]["zero_failures"]),summary[mode]["unresolved_dark"],flush=True)
        if path not in arrays.checked or sha(path)!=tag:
            raise ValueError("model changed")
        doc = dict(model=tag,sha256=tag,synthetic=True,blind=False,regression_only=True,
                   kind="temporal",version=models[path].version,rows=rows,summary=summary,exposure=dark,
                   exposure_families=1,reference_sha256=probe.PRIOR,controls=check,hz=t.CLOCK,
                   tools={Path(p).parent.name+"/"+Path(p).name:sha(p) for p in files})
        doc["pass"] = all(v["pass"] for v in summary.values())
        arrays.release(path)
        yield path,doc


if __name__=="__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("runs",type=Path)
    cli.add_argument("folder",type=Path)
    cli.add_argument("jobs",nargs="+")
    args=cli.parse_args()
    for path,data in run([args.runs/k/"model.lnr" for k in args.jobs]):
        base.save(args.folder/(path.parent.name+"-temporal.json.gz"),data)
