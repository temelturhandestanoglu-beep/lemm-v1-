"""X=T stress checks. Identity can pass here without useful image enhancement."""
import argparse
from pathlib import Path

import numpy as np
import torch

import exposure, pnet
from benefit import base
from geometry import evaluate as g
from identity import sha
from temporal import evaluate as t
from . import paired
from .quick import NEXT, AGES

PRIOR = {
    "R42":"4c2776afd5be8a30f4487225d0f2ef38a2b53d21b8f84f81ea441f542c9392a0",
    "R50":"c2c06a491a027c67d87a16f3c6ee55659cf3bc87cd3ac1ccc3f6bfcbd9304f5c",
    "R52":"9f05bb511ae93baedb3b93efefb9f613775f186c56076991cd86bbdc470d633e",
}


def archived():
    refs = {}
    for name,digest in PRIOR.items():
        root = NEXT / "temporal/evidence"
        path = root / (name.lower()+"-temporal.json.gz")
        if sha(path)!=digest:
            raise ValueError("changed temporal controls")
        d = base.load(path)
        if (d["tools"]["evaluate.py"]!=sha(t.__file__) or d["tools"]["measure2.py"]!=sha(t.m.__file__)
                or d["sha256"]!=sha(NEXT/"models"/(name.lower()+".lnr"))):
            raise ValueError("incompatible controls")
        for mode in t.MODES:
            original = d["rows"][mode]
            q = refs.setdefault(mode,{k:original[k] for k in ("X","G32","S32")})
            if any(q[k]!=original[k] for k in ("X","G32","S32")):
                raise ValueError("changed X=T samples")
            q[name]=original["Y"]
    return refs


def zero_violations(entries):
    if set(entries["Y"]) != set(t.FAMILIES):
        raise ValueError("missing families")
    bad = []
    for family,r in entries["Y"].items():
        if any(rows[family]["input_sha256"] != r["input_sha256"] for rows in entries.values()):
            raise ValueError("misaligned temporal sequence")
        for pole in ("normal","inverted"):
            a = r[pole]
            for k in AGES:
                if a[k+"_n"]<64 or a[k]!=0 or a[k+"_area"]!=0 or a[k+"_p95"]!=0:
                    bad.append([family,pole,k])
            if a["surface_jump23_n"]<64:
                bad.append([family,pole,"surface_jump23_n"])
    return bad


def dark(fn,mode):
    rows = []
    for scale in exposure.SCALES:
        y0 = fn(exposure.case(scale,mode,False)["x0"])
        for pole in (False,True):
            src = exposure.case(scale,mode,pole)
            y = fn(src["x"])
            z = t.measure(src,y,y0)
            mask = src["id"]!=7
            rows.append(dict(scale=scale,inverted=pole,metrics=z,
                             mae=float(abs(y-src["t"])[mask].mean()),
                             effect_without_occluder=float(abs(y0-src["t0"]).mean())))
    return rows


def temporal(model):
    refs = archived()
    check = t.controls()
    if not (abs(check["jump"]-.07)<1.e-6 and check["n"]==128 and check["fractional"]<=1e-6
            and check["excluded_taps"]>0 and check["censored"] and check["lighting_excluded"] is None):
        raise ValueError("broken age controls")
    result,detail,exposures = {},{},{}
    for mode in t.MODES:
        fn = lambda x:t.transfer(pnet.infer(model,x),mode)
        entries = dict(refs[mode],Y=t.trial(fn,mode))
        failures = zero_violations(entries)
        summary = t.compare(entries)
        summary["camera"] = t.same_surface(fn,mode)
        detail[mode] = entries["Y"]
        exposures[mode] = dark(fn,mode)
        summary["zero_failures"] = failures
        summary["unresolved_dark"] = sum(a["metrics"]["any_unresolved"] for a in exposures[mode])
        summary["pass"] = bool(summary["age_support"] and summary["causal"] and summary["bounded_context"]
            and not summary["failed"] and summary["unresolved"]==0 and summary["camera"]["peak"]<=1.e-6
            and not failures and not summary["unresolved_dark"])
        result[mode]=summary
        print("temporal",mode,summary["pass"],"zero failures",len(failures),
              "dark",summary["unresolved_dark"],flush=True)
    return dict(rows=detail,summary=result,exposure=exposures,exposure_families=1,
                reference_sha256=PRIOR,controls=check,hz=t.CLOCK)


MOTIFS = ("fork","knot","spiral","sprout","ripple","mesh","stripe","shard")


def shape(index):
    f = (np.arange(13)+1)/8.
    offsets = np.r_[0.,0.,f,2.,3.,1.,0.,-1.,0.,0.]
    j,i = np.indices((33,47),dtype="f")
    x = i[None]-23-offsets[:,None,None]
    y = j[None]-16
    theta = (index*17+11)*np.pi/180.
    c,s = np.cos(theta),np.sin(theta)
    q = np.zeros_like(x)
    for dx in (np.arange(8)-3.5)/8.:
        for dy in (np.arange(8)-3.5)/8.:
            u = (x+dx)*c + (y+dy)*s
            v = (y+dy)*c - (x+dx)*s
            if index==0:
                target = abs(abs(u)-np.maximum(v,0)*.56)<.59
            elif index==1:
                target = abs(np.hypot(abs(u)-5.,v)-6.)<.53
            elif index==2:
                target = (abs(np.hypot(u,v)-8.+np.arctan2(v,u)*1.2)<.58)
            elif index==3:
                target = (abs(u)<.59)|((abs(u)<8.)&(abs((v-.62*abs(u))%6.-3.)<.62))
            elif index==4:
                target = abs(np.hypot(u,v)%5.-2.5)<.53
            elif index==5:
                target = (abs(v%8.-4.)<.54)|(abs(u%6.-3.)<.51)
            elif index==6:
                target = (abs(v-2.8*np.sin(u*.54))<.70)|(abs(v-5.-2.8*np.sin(u*.54))<.64)
            else:
                target = (abs(v)<12)&(abs(u-.6*v)<(.06*(v+12)+.15))
            q += target
    a,b = np.array([[.077,.036,.042],[.73,.91,.82]],"f")
    if index%2:
        a,b=b,a
    return (a+(b-a)*(q[...,None]/64)).astype("f"),a,b,offsets


def new_shapes(fn,mode):
    samples = {}
    for i,name in enumerate(MOTIFS):
        z,a,b,offset = shape(i)
        x,pre,y = g.response(fn,z,mode)
        q,o = g.s.project(x,a,b),g.s.project(y,a,b)
        n = int((q>.1).sum())
        motion = g.align_moving((y-x)@g.L,offset)
        axes = [g.lines(q,o),g.lines(q.swapaxes(1,2),o.swapaxes(1,2))]
        back = float(abs(motion[-1]-motion[0]).max())
        samples[name]=dict(n=n,axes=axes,light=g.s.stats((y-x)@g.L),chroma=g.s.stats(
            (y-x)-((y-x)@g.L)[...,None]),flicker=g.s.stats(np.diff(motion,axis=0)),
            raw_range=g.s.stats(pre-pre.clip(0,1)),return_peak=back,
            passed=n>=64 and all(g.line_pass(r) for r in axes) and back<=5.e-5)
    return dict(families=samples,passed=all(r["passed"] for r in samples.values()),
                flicker=paired.stats([r["flicker"]["mean"] for r in samples.values()],MOTIFS))


def geometry(model):
    fn = lambda x:pnet.pre(model,np.ascontiguousarray(x,dtype="f"))
    result = g.assess(fn)
    for mode,r in result["summary"].items():
        extra = new_shapes(fn,mode)
        result["transfers"][mode]["new_shapes"]=extra
        r["checks"]["new_shapes"]=extra["passed"]
        r["pass"]=r["passed"]=r["passed"] and extra["passed"]
        print("geometry",mode,r["checks"],flush=True)
    return result


def run(path,kind):
    torch.set_num_threads(1)
    path = Path(path)
    tag = sha(path)
    model = pnet.load(path)
    out = {"temporal":temporal,"geometry":geometry}[kind](model)
    if sha(path)!=tag:
        raise ValueError("model changed")
    files = [__file__,pnet.__file__,g.__file__,t.__file__,t.m.__file__,g.s.__file__,
             exposure.__file__,g.s.profile2.__file__,g.phase2.__file__,paired.__file__]
    out.update(sha256=tag,model=tag,synthetic=True,blind=False,regression_only=True,
               kind=kind,version=model.version,
               tools={Path(p).parent.name+"/"+Path(p).name:sha(p) for p in files})
    out["pass"] = all(q["pass"] for q in out["summary"].values())
    return out


if __name__=="__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("kind",choices=("temporal","geometry"))
    parser.add_argument("model",type=Path)
    parser.add_argument("out",type=Path)
    args = parser.parse_args()
    if args.out.exists():
        raise FileExistsError(args.out)
    base.save(args.out,run(args.model,args.kind))
