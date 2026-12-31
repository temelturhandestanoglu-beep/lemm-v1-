"""Open synthetic full-frame and crop compatibility experiment for LNG3 v13."""
import argparse
import hashlib
import json
from pathlib import Path

import numpy as np
import torch
import radiance
import frame
import photometry
import contextnet
from game import proof
from field import probe,stage

HERE=Path(__file__).resolve().parent
CORE=16
PAD=31
COLORS={"dark":(.05,.05,.05),"bright":(.86,.86,.86),"cool":(.07,.72,.85),
        "warm":(.16,.075,.036),"red":(1.,0.,.1),"green":(.1,.95,.1),
        "blue":(.01,.1,.96),"yellow":(.87,.71,.05)}


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def crop(x,pad=0):
    w=CORE+2*pad
    j,i=(x.shape[0]-w)//2,(x.shape[1]-w)//2
    if min(i,j)<0:
        raise ValueError("missing tile context")
    return x[j:j+w,i:i+w]


def cases():
    j,i=np.indices((128,160))
    pattern=np.stack([.33+.22*np.sin(i*.75),.29+.17*np.cos(i*.43+j*.07),
                      .35+.25*np.sin(j*.41)],-1).astype("f")
    for name,rgb in COLORS.items():
        x=np.full_like(pattern,rgb)
        crop(x,PAD)[:]=crop(pattern,PAD)
        yield name,x
    yield "gray",np.where(i[...,None]>=80,.8,.1).repeat(3,-1).astype("f")
    for idx,family in enumerate(probe.FAMILIES["dev"]):
        for k in (0,10,20):
            yield family+"-"+str(k),stage.frame("dev",idx,k)["x"].astype("f")


def quantize(x,mode):
    if mode=="srgb8":
        return proof.floats(proof.codes(x))
    if mode!="fp32":
        raise ValueError("precision")
    return x


def delta(reference,out):
    if reference.shape!=out.shape or not out.size or not np.isfinite(out-reference).all():
        raise ValueError("invalid metric")
    d=out-reference
    a=np.abs(d)
    p99=float(np.percentile(a,99))
    peak=float(a.max())
    return {"n":int(a.size),"signed_rgb":d.mean((0,1),dtype=float).tolist(),
            "mae":float(a.mean(dtype=float)),"p99":p99,"peak":peak,
            "pass":peak<=5.e-5 and p99<=1.e-5}


def compare(full,tile,mode):
    a,b=full.clip(0,1),tile.clip(0,1)
    codes=np.abs(proof.codes(a).astype(int)-proof.codes(b).astype(int))
    return dict(raw=delta(full,tile),display=delta(quantize(a,mode),quantize(b,mode)),
                code_peak=int(codes.max()),code_changed=int(np.count_nonzero(codes)))


@torch.no_grad()
def inspect(model,source,mode):
    image=quantize(source,mode)
    tile=crop(image,PAD)
    if not np.array_equal(crop(image),crop(tile)):
        raise ValueError("support")
    a,b=radiance.tensor(image[None]),radiance.tensor(tile[None])
    gate=model.weight(a)
    local=model.weight(b)
    full=crop(radiance.pre(model,image[None])[1][0])
    independent=crop(radiance.pre(model,tile[None])[1][0])
    shared=crop((b+model.layers(b,gate=gate)[-1])[0].permute(1,2,0).numpy())
    stats=dict(full=float(gate.item()),local=float(local.item()),delta_gate=float((local-gate).item()),
               width=image.shape[1],height=image.shape[0],
               sha256=hashlib.sha256(image.tobytes()).hexdigest(),
               tile_sha256=hashlib.sha256(tile.tobytes()).hexdigest(),
               independent=compare(full,independent,mode),shared=compare(full,shared,mode))
    return stats,tuple(quantize(x.clip(0,1),mode) for x in (full,independent))


def summarize(rows,method):
    cases={n:r[method] for n,r in rows.items()}
    worst=max(cases,key=lambda name:cases[name]["display"]["peak"])
    bad=[n for n,r in cases.items() if not r["display"]["pass"]]
    return {"cases":len(cases),"failed":bad,"worst":worst,
            "peak":cases[worst]["display"]["peak"],
            "raw_peak":max(v["raw"]["peak"] for v in cases.values()),
            "p99":max(v["display"]["p99"] for v in cases.values()),
            "mae":float(np.mean([v["display"]["mae"] for v in cases.values()])),
            "code_peak":max(r["code_peak"] for r in cases.values()),
            "pass":not bad}


def run(model_path):
    torch.set_num_threads(1)
    model_path=Path(model_path)
    digest=sha(model_path)
    model=radiance.load(model_path)
    if model.version not in (13,14):
        raise ValueError("requires global photometry LNG3 v13")
    inputs=dict(cases())
    result={}
    for mode in ("fp32","srgb8"):
        rows={}
        hold=[]
        for name,x in inputs.items():
            rows[name],pair=inspect(model,x,mode)
            if name in COLORS:
                hold.append(pair)
        if len({rows[n]["tile_sha256"] for n in COLORS})!=1 or len(hold)!=len(COLORS):
            raise ValueError("support mismatch")
        full,tile=np.stack(hold).transpose(1,0,2,3,4)
        result[mode]={"rows":rows,"independent":summarize(rows,"independent"),
                      "shared":summarize(rows,"shared"),
                      "peak_delta_gate":max(abs(row["delta_gate"]) for row in rows.values()),
                      "fixed_tile":{"cases":len(hold),"outer_delta_full":float(np.ptp(full,axis=0).max()),
                                    "outer_delta_tile":float(np.ptp(tile,axis=0).max())}}
    modules=(radiance,frame,contextnet,photometry,stage,probe,proof)
    files=[Path(__file__),HERE/"KESIT.md"]+[Path(m.__file__) for m in modules]
    if sha(model_path)!=digest:
        raise ValueError("changed model")
    return {"label":model_path.stem,"sha256":digest,"version":model.version,
            "synthetic":True,"split":"dev","core":CORE,"pad":PAD,"summary":result,
            "tools":{p.name:sha(p) for p in files},
            "pass":all(r["independent"]["pass"] for r in result.values())}


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--model",type=Path,required=True)
    p.add_argument("--out",type=Path,required=True)
    args=p.parse_args()
    if args.out.exists():
        p.error("select a new output")
    report=run(args.model)
    with args.out.open("x") as f:
        f.write(json.dumps(report,allow_nan=False,separators=(",",":"))+"\n")
    for mode,q in report["summary"].items():
        print(report["label"],mode,q["independent"],q["shared"],q["fixed_tile"])
