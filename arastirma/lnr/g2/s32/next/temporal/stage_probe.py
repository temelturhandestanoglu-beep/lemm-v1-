"""Identify the first local response to a changed occluder within a single frame."""
import argparse
import json
from pathlib import Path

import numpy as np
import torch
import torch.nn.functional as F
import contextnet
import frame
import identity
import radiance
from silver import look

if __package__:
    from . import evaluate as e
else:
    import evaluate as e


def legacy(path,x):
    data=path.read_bytes()
    w=identity.parse(data)["width"]
    raw=torch.from_numpy(np.frombuffer(data[20:],"<f4").copy())
    dims=[(w,3,3,3),(w,),(w,w,3,3),(w,),(3,w,1,1),(3,)]
    p=[a.reshape(s) for a,s in zip(raw.split([int(np.prod(s)) for s in dims]),dims)]
    a=F.conv2d(F.pad(x,(1,)*4,mode="replicate"),*p[:2]).relu()
    b=F.conv2d(F.pad(a,(1,)*4,mode="replicate"),*p[2:4]).relu()
    return dict(first=a,second=b,residual=F.conv2d(b,*p[4:]))


def inputs(mode):
    source=[]
    areas={"reveal":[],"far":[]}
    for index in range(len(e.FAMILIES)):
        u,v=e.episode(index,mode),e.episode(index,mode,True)
        source.append([u["x"][9],v["x"][9]])
        areas["reveal"].append(u["occluded"][9])
        obj=(u["id"][9]==7)
        visible=np.lib.stride_tricks.sliding_window_view(np.pad(obj.any(0),31),63).any(-1)
        areas["far"].append(np.broadcast_to(~visible,obj.shape))
    return np.asarray(source,dtype="f"),{k:np.stack(m) for k,m in areas.items()}


@torch.no_grad()
def inspect(model,fn,mode):
    pair,areas=inputs(mode)
    source=pair.reshape((-1,)+pair.shape[2:])
    x=radiance.tensor(source)
    levels={"source":x}
    if isinstance(model,Path):
        levels.update(legacy(model,x))
    else:
        f=contextnet.stencil(x,9 if model.version==13 else model.version)
        if model.version==14:
            import projection
            f=projection.features(x)
        a,b,r=model.layers(x)
        levels.update(local=f[:,:6],neighborhood=f[:,6:],first=a,second=b,residual=r)
        if model.version in (13,14):
            gate=model.weight(x)
            levels["meter"]=gate[...,None,None].expand_as(x)
            forced=gate[::2].repeat_interleave(2,0)
            levels["shared_residual"]=model.layers(x,gate=forced)[-1]
    output=(x+levels["residual"]).clamp(0,1)
    levels["output"]=output
    array=output.permute(0,2,3,1).numpy()
    difference=e.maxerr(fn(source)-array)
    if difference>1.e-6:
        raise ValueError("instrumented forward mismatch")
    levels["display"]=radiance.tensor(e.transfer(array,mode))
    rows={}
    for region,mask in areas.items():
        table={}
        for stage,t in levels.items():
            delta=(t[1::2]-t[::2]).abs().amax(dim=1).numpy()
            table[stage]=[e.maxerr(d[m]) if m.any() else None for d,m in zip(delta,mask)]
        if any(v!=0 for v in table["source"] if v is not None):
            raise ValueError("different target inputs")
        peaks={k:max(peak for peak in values if peak is not None) for k,values in table.items()}
        rows[region]=dict(n=mask.sum((1,2)).tolist(),by_family=table,peaks=peaks)
    return dict(forward_error=difference,regions=rows)


def run(paths):
    torch.set_num_threads(1)
    look.check_pins()
    table={}
    for path in map(Path,paths):
        name=path.stem
        if name in table:
            raise ValueError("duplicate candidate")
        digest=e.sha(path)
        model=radiance.load(path)
        runner=look.inference(path)["Y"]
        table[name]=dict(sha256=digest,summary={m:inspect(model,runner,m) for m in e.MODES})
        if digest!=e.sha(path):
            raise ValueError("changed weights")
    for name,pin in (("S32","models/s32.g2"),("G32","s32/models/g32.g2")):
        path=look.old.ROOT/pin
        forward=look.legacy(path)
        table[name]=dict(sha256=e.sha(path),summary={m:inspect(path,forward,m) for m in e.MODES})
    files=[Path(__file__),Path(__file__).with_name("ASAMA.md")]
    files.extend(Path(mod.__file__) for mod in (e,look,radiance,frame,contextnet))
    return dict(synthetic=True,split="dev",frame_index=9,families=e.FAMILIES,results=table,
                tools={p.name:e.sha(p) for p in files},pins=look.PINS)


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--models",type=Path,nargs="+",required=True)
    parser.add_argument("--out",type=Path,required=True)
    args=parser.parse_args()
    if args.out.exists():
        parser.error("select new output")
    report=run(args.models)
    with args.out.open("x") as stream:
        json.dump(report,stream,allow_nan=False,separators=(",",":"))
