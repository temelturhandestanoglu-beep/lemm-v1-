"""Time, visibility and polarity probes. Identity targets only."""
import argparse
from hashlib import sha256
from pathlib import Path
import numpy as np
import torch
import gmnet, exposure
from temporal import evaluate as t
from assess import identity_scene as legacy
from benefit import base
from identity import sha
from .borders import plane, stream


def render(net,x,geo,mode):
    out = gmnet.infer(net,x,*geo)
    if not np.isfinite(out).all() or out.shape!=x.shape:
        raise ValueError("non-finite/missing frame")
    return t.transfer(out,mode)


def inputs(q,twin=False):
    if twin:
        # The analytic card moves relative to the camera. Removing it leaves
        # a plane of depth .8 following just the camera translation.
        return stream(
            np.full_like(q["depth"],.8),plane(q["depth"].shape,t.TIME)[1])
    return stream(q["depth"],q["mv"])


def trial(net,mode):
    rows = {}
    for index,name in enumerate(t.FAMILIES):
        a = t.episode(index,mode)
        b = t.episode(index,mode,True)
        geo = inputs(a)
        def predict(x):
            # Frozen cause() also evaluates frame 9 by itself. The geometry
            # input retains the previous D for that instant, never previous X.
            fields = tuple(z[9:10] for z in geo) if len(x)==1 else geo
            return render(net,x,fields,mode)
        y = predict(a["x"])
        inv = predict(b["x"])
        y0 = render(net,a["x0"],inputs(a,True),mode)
        rows[name]=dict(normal=t.measure(a,y,y0),inverted=t.measure(b,inv,y0),
                        attribution=t.cause(a,predict,b["x"],(y,inv)),
                        input_sha256=sha256(a["x"].tobytes()+b["x"].tobytes()).hexdigest())
    return rows


def dark(net,mode):
    rows = []
    for scale in exposure.SCALES:
        raw = exposure.case(scale,mode,False)
        y0 = render(net,raw["x0"],inputs(raw,True),mode)
        for polarity in (False,True):
            d = exposure.case(scale,mode,polarity)
            y = render(net,d["x"],inputs(d),mode)
            z = t.measure(d,y,y0)
            mask = d["id"]!=7
            rows.append(dict(scale=scale,inverted=polarity,metrics=z,
                             mae=float(abs(y-d["t"])[mask].mean()),
                             effect_without_occluder=float(abs(y0-d["t0"]).mean())))
    return rows


def review(record):
    refs = legacy.archived()
    output = {}
    for mode in t.MODES:
        if set(record["rows"][mode])!=set(t.FAMILIES):
            raise ValueError("unpaired motion family")
        ordered = {k:record["rows"][mode][k] for k in t.FAMILIES}
        rows = dict(refs[mode],Y=ordered)
        failures = legacy.zero_violations(rows)
        compare = t.compare(rows)
        trials = record["exposure"][mode]
        if [(r["scale"],r["inverted"]) for r in trials] != [
                (s,v) for s in exposure.SCALES for v in (False,True)]:
            raise ValueError("incomplete dark controls")
        unresolved = sum(int(r["metrics"]["any_unresolved"]) for r in trials)
        camera = record["camera"][mode]
        compare.update(unresolved_dark=unresolved,zero_failures=failures,camera=camera)
        compare["passed"] = (compare["age_support"] and compare["causal"]
                             and compare["bounded_context"] and not compare["failed"]
                             and compare["unresolved"]==0 and camera["peak"]<=1.e-6
                             and not failures and not unresolved)
        output[mode]=compare
    return output


@torch.no_grad()
def run(path):
    torch.set_num_threads(1)
    tag = sha(path)
    net = gmnet.load(path)
    check = t.controls()
    if not (abs(check["jump"]-.07)<1.e-6 and check["n"]==128 and check["fractional"]<=1e-6
            and check["excluded_taps"]>0 and check["censored"] and check["lighting_excluded"] is None):
        raise ValueError("legacy temporal calibration")
    rows,exposure_rows,camera = {},{},{}
    for mode in t.MODES:
        rows[mode] = trial(net,mode)
        exposure_rows[mode] = dark(net,mode)
        camera[mode] = t.same_surface(lambda x:render(net,x,plane(x.shape[:3],t.TIME),mode),mode)
    if tag!=sha(path):
        raise ValueError("changed model")
    result = dict(regression_only=True,rows=rows,exposure=exposure_rows,exposure_families=1,
                  camera=camera,controls=check,hz=t.CLOCK,archives=legacy.PRIOR,model=tag,
                  sources={Path(f).name:sha(f) for f in
                           (__file__,gmnet.__file__,t.__file__,t.m.__file__,legacy.__file__,
                            exposure.__file__,Path(__file__).with_name("borders.py"))})
    result["summary"]=review(result)
    for mode,s in result["summary"].items():
        print(mode,"unresolved dark",s["unresolved_dark"],"nonzero identity",
              len(s["zero_failures"]),"camera",s["camera"]["peak"],flush=True)
    return result


if __name__=="__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("model",type=Path)
    parser.add_argument("out",type=Path)
    args = parser.parse_args()
    base.save(args.out,run(args.model))
